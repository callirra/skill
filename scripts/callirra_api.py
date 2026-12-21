#!/usr/bin/env python3
"""Thin Callirra API CLI for AI agents and terminal users.

Zero third-party dependencies. Uses the same public /v1 endpoints as @callirra/cli.
"""

import argparse
import base64
import getpass
import http.client
import json
import mimetypes
import math
import os
import re
import sys
import time
import urllib.error
import urllib.request
from email.utils import format_datetime, parsedate_to_datetime
from pathlib import Path
import uuid
from urllib.parse import quote, urlencode, urlsplit

API_BASE = os.environ.get("CALLIRRA_API_BASE", "https://api.callirra.com").rstrip("/")
KEY_PREFIX = "sk-cal-"
CONFIG_FILE = Path.home() / ".config" / "callirra" / "api_key"

USER_AGENT = os.environ.get("CALLIRRA_USER_AGENT", "callirra-skill/1.5.2 (+https://callirra.com/skill)")
ERRORS = json.loads((Path(__file__).resolve().parents[1] / "references" / "public-errors.json").read_text(encoding="utf-8"))
MESSAGES = dict(ERRORS["messages"])
for prefix in ("constellation.", "stories."):
    MESSAGES.update({prefix + code: text for code, text in ERRORS["project"].items()})
TASK_CODES = MESSAGES.keys() | ERRORS["reasons"].keys() | ERRORS["project"].keys() | set(ERRORS["taskCodes"])


def save_key(key: str) -> Path:
    key = key.strip()
    if not key.startswith(KEY_PREFIX):
        raise SystemExit(f"API key must start with {KEY_PREFIX}.")
    CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(CONFIG_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(key)
    try:
        CONFIG_FILE.chmod(0o600)
    except OSError:
        pass
    return CONFIG_FILE


def load_key(explicit: str | None = None) -> str:
    key = (explicit or os.environ.get("CALLIRRA_API_KEY") or "").strip()
    if not key and CONFIG_FILE.exists():
        key = CONFIG_FILE.read_text(encoding="utf-8").strip()
    if not key:
        raise SystemExit("Missing API key. Run setup-api-key or set CALLIRRA_API_KEY.")
    if not key.startswith(KEY_PREFIX):
        raise SystemExit(f"API key must start with {KEY_PREFIX}.")
    return key


def public_credits(value: object) -> str:
    """Format a balance, usage or video amount expressed in hundredths of a credit."""
    try:
        raw = int(str(value))
    except (TypeError, ValueError):
        return str(value)
    sign = "-" if raw < 0 else ""
    raw = abs(raw)
    whole, fraction = divmod(raw, 100)
    return f"{sign}{whole}.{fraction:02d}".rstrip("0").rstrip(".")


def public_job(job: dict) -> dict:
    """Copy a job for terminal display without changing the API response."""
    out = dict(job)
    for field in ("credits_reserved", "credits_settled", "credits_used"):
        if field in out:
            out[field] = public_credits(out[field])
    return out


def redact_secrets(value: object, key: str | None = None) -> str:
    message = str(value)
    if key:
        message = message.replace(key, "[REDACTED]")
    return re.sub(r"sk-cal-[A-Za-z0-9_-]+", "[REDACTED]", message)


def public_id(value: object) -> str | None:
    if not isinstance(value, str) or value in (".", "..") or not re.fullmatch(r"[A-Za-z0-9._:-]{1,128}", value):
        return None
    if re.search(r"sk-cal-|(?:^|[^a-z0-9])sk-|bearer|secret|provider|upstream|supplier|\.(?:com|org|net|io|dev|internal|invalid)$", value, re.I):
        return None
    return value


def retry_header(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    if re.fullmatch(r"[0-9]{1,16}", value) and int(value) <= 2**53 - 1:
        return value
    try:
        if len(value) == 29 and format_datetime(parsedate_to_datetime(value), usegmt=True) == value:
            return value
    except (ValueError, TypeError, OverflowError):
        pass
    return None


def public_message(code: str | None, reason: str | None) -> str:
    if code in ("upstream_error", "content_policy") and reason and reason != "unknown":
        return ERRORS["reasons"].get(reason, MESSAGES["internal_error"])
    return MESSAGES.get(code, MESSAGES["internal_error"])


def clean_task_errors(result: dict, path: str) -> None:
    """A successful status lookup can still describe a failed job."""
    def clean(task):
        if not isinstance(task, dict):
            return
        for code, message, reason, subject in (
            ("error_code", "error_message", "failure_reason", "failure_subject"),
            ("errorCode", "errorMessage", "failureReason", "failureSubject"),
        ):
            if task.get(code) is not None and (not isinstance(task[code], str) or task[code] not in TASK_CODES):
                task[code] = "internal_error"
            if task.get(reason) is not None and (not isinstance(task[reason], str) or task[reason] not in ERRORS["reasons"]):
                task[reason] = None
            if task.get(subject) is not None and task[subject] not in ERRORS["subjects"]:
                task[subject] = None
            if task.get(message) is not None:
                task[message] = public_message(task.get(code), task.get(reason))
        if isinstance(task.get("steps"), list):
            for step in task["steps"]:
                clean(step)

    clean(result.get("job"))
    clean(result.get("run"))
    for tasks in (result.get("jobs"), result.get("runs"), path.partition("?")[0] == "/v1/videos" and result.get("data")):
        if isinstance(tasks, list):
            for item in tasks:
                clean(item)


def api_error_message(payload: object, status: int, headers=None) -> str:
    """Only local messages and validated public fields may reach the terminal."""
    error = payload.get("error") if isinstance(payload, dict) else None
    if not isinstance(error, dict):
        error = {}
    headers = headers or {}
    code = error.get("code")
    if not isinstance(code, str) or code not in MESSAGES:
        code = None
    recovery = {}
    error_type = "rate_limit_error" if status == 429 else "server_error" if status >= 500 else "invalid_request_error"
    if error.get("type") == error_type:
        recovery["type"] = error_type
    for name, options in (("param", ERRORS["fields"]), ("failure_reason", ERRORS["reasons"]),
                          ("failure_subject", ERRORS["subjects"])):
        if isinstance(error.get(name), str) and error[name] in options:
            recovery[name] = error[name]
    request_id = public_id(error.get("request_id")) or public_id(headers.get("x-request-id") or headers.get("X-Request-Id"))
    if request_id:
        recovery["request_id"] = request_id
    job_id = public_id(error.get("job_id"))
    if job_id:
        recovery["job_id"] = job_id
        if error.get("status_url") == "/v1/images/jobs/" + quote(job_id, safe=""):
            recovery["status_url"] = error["status_url"]
    retry = retry_header(headers.get("retry-after") or headers.get("Retry-After"))
    if retry:
        recovery["retry_after"] = retry
    concurrent = status == 429 and (code == "concurrency_limit" or
                                    (code == "rate_limit_exceeded" and recovery.get("param") == "concurrency"))
    if concurrent:
        for name, minimum in (("active", 0), ("limit", 1), ("required", 2)):
            value = error.get(name)
            if type(value) is int and minimum <= value <= 2**53 - 1:
                recovery[name] = value
    message = public_message("concurrency_limit" if concurrent else code, recovery.get("failure_reason"))
    if "active" in recovery and "limit" in recovery:
        active, limit = recovery["active"], recovery["limit"]
        if "required" in recovery:
            required = recovery["required"]
            action = "Reduce the number of shots." if required > limit else "Wait for enough jobs to finish."
            message = f"This request needs {required} slots. {active} of {limit} are in use. {action}"
        else:
            message = f"Generation concurrency limit reached ({active}/{limit}). Wait for a job to finish before submitting again."
    if code:
        message = f"[{code}] {message}"
    return f"{message} Recovery: {json.dumps(recovery)}" if recovery else message


def http_failure(error: urllib.error.HTTPError, api_key: str) -> SystemExit:
    try:
        payload = json.loads(error.read())
    except (OSError, ValueError, http.client.HTTPException):
        payload = None
    message = api_error_message(payload, error.code, error.headers)
    return SystemExit(redact_secrets(f"Error {error.code}: {message}", api_key))


def request(path: str, method: str = "GET", body: dict | None = None, key: str | None = None, timeout: float = 120,
            headers: dict | None = None) -> dict:
    api_key = load_key(key)
    parsed = urlsplit(API_BASE)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise SystemExit("Invalid API base URL.")
    if not path.startswith("/") or path.startswith("//") or "\\" in path:
        raise SystemExit("API path must start with one slash.")
    if not math.isfinite(timeout) or timeout <= 0:
        raise SystemExit("Request timeout must be positive.")
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(
        f"{API_BASE}{path}",
        data=data,
        method=method,
        headers={
            **(headers or {}),
            **({"Content-Type": "application/json"} if data is not None else {}),
            "User-Agent": USER_AGENT,
        },
    )
    req.add_unredirected_header("Authorization", f"Bearer {api_key}")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            payload = res.read().decode("utf-8")
            result = json.loads(payload) if payload else {}
            if not isinstance(result, dict):
                raise SystemExit("Unexpected API response. Check the task before resubmitting.")
            clean_task_errors(result, path)
            if path == "/v1/images/generations":
                request_id = public_id(res.headers.get("x-request-id"))
                if request_id:
                    result.setdefault("request_id", request_id)
            return result
    except urllib.error.HTTPError as err:
        raise http_failure(err, api_key) from None
    except (OSError, ValueError, http.client.HTTPException):
        raise SystemExit("Request interrupted. Check the existing task by its request ID before submitting again.") from None


def multipart_upload(path: str, file_path: Path, content_type: str | None = None, space: str | None = None, key: str | None = None, collection_id: str | None = None, model: str | None = None) -> dict:
    """Upload a reference file without base64 inflation.

    The JSON reference endpoint is intentionally capped at about 8 MB.  The
    multipart route accepts the documented 20 MB image / 15 MB audio / 100 MB
    video limits, so the skill must use it for local files instead of reading
    the whole file into a base64 JSON body.
    """
    api_key = load_key(key)
    parsed = urlsplit(f"{API_BASE}{path}")
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise SystemExit("Invalid API base URL.")
    boundary = f"----CallirraSkill{os.urandom(12).hex()}"
    filename = file_path.name.replace('\"', '').replace('\r', '').replace('\n', '')
    mime = content_type or mimetypes.guess_type(filename)[0] or "application/octet-stream"

    parts: list[bytes] = []
    if model:
        if not re.fullmatch(r"[A-Za-z0-9_.-]+", model):
            raise SystemExit("Invalid upload model.")
        parts.append((
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"model\"\r\n\r\n{model}\r\n"
        ).encode("utf-8"))
    if collection_id:
        parts.append((
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"collection_id\"\r\n\r\n{collection_id}\r\n"
        ).encode("utf-8"))
    if space:
        parts.append((
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"space\"\r\n\r\n{space}\r\n"
        ).encode("utf-8"))
    parts.append((
        f"--{boundary}\r\n"
        f"Content-Disposition: form-data; name=\"file\"; filename=\"{filename}\"\r\n"
        f"Content-Type: {mime}\r\n\r\n"
    ).encode("utf-8"))
    closing = f"\r\n--{boundary}--\r\n".encode("ascii")
    content_length = sum(len(part) for part in parts) + file_path.stat().st_size + len(closing)
    connection_class = http.client.HTTPSConnection if parsed.scheme == "https" else http.client.HTTPConnection
    connection = connection_class(parsed.netloc, timeout=120)
    target = parsed.path or "/"
    if parsed.query:
        target += f"?{parsed.query}"
    try:
        connection.putrequest("POST", target)
        connection.putheader("Authorization", f"Bearer {api_key}")
        connection.putheader("User-Agent", USER_AGENT)
        connection.putheader("Content-Type", f"multipart/form-data; boundary={boundary}")
        connection.putheader("Content-Length", str(content_length))
        connection.endheaders()
        for part in parts:
            connection.send(part)
        with file_path.open("rb") as source:
            while True:
                chunk = source.read(1024 * 1024)
                if not chunk:
                    break
                connection.send(chunk)
        connection.send(closing)
        response = connection.getresponse()
        raw = response.read().decode("utf-8", errors="replace")
    except (OSError, http.client.HTTPException):
        raise SystemExit("Upload interrupted. Check the asset library before trying again.") from None
    finally:
        connection.close()

    try:
        payload = json.loads(raw) if raw else {}
    except json.JSONDecodeError:
        raise SystemExit(f"Upload failed (HTTP {response.status}). Check the asset library before retrying.")
    if response.status >= 400:
        message = api_error_message(payload, response.status, response.headers)
        raise SystemExit(redact_secrets(f"Error {response.status}: {message}", api_key))
    return payload


def run_models(as_json: bool = False, offline: bool = False, model_id: str | None = None,
               category: str | None = None, operation: str | None = None) -> None:
    catalog = _load(RECIPES_PATH.with_name("models.json")) if offline else request("/v1/models")
    if category:
        catalog = {**catalog, "data": [m for m in catalog["data"] if m.get("category") == category]}
    if operation and not model_id:
        raise SystemExit("--operation requires --model.")
    if model_id:
        found = next((m for m in catalog["data"] if m["id"] == model_id), None)
        if not found:
            raise SystemExit("Model unavailable in this catalog. Run models to check accessible IDs.")
        if operation:
            found = next((op for op in found["operations"] if op["key"] == operation), None)
            if not found:
                raise SystemExit("Operation unavailable for this model.")
        print(json.dumps(found, indent=2, ensure_ascii=False))
        return
    if as_json:
        print(json.dumps(catalog, indent=2))
        return
    for model in catalog["data"]:
        print(f"{model['id']}\t{model['owned_by']}")


def daily_allowance(response: dict) -> dict | None:
    """Return only the four documented allowance fields, including a zero balance."""
    daily = response.get("daily_free_images")
    if not isinstance(daily, dict):
        return None
    counts = ("limit", "used", "remaining")
    if any(type(daily.get(k)) is not int or daily[k] < 0 for k in counts):
        return None
    reset = daily.get("resets_at")
    if not isinstance(reset, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z", reset):
        return None
    return {key: daily[key] for key in (*counts, "resets_at")}


def run_balance() -> None:
    balance = request("/v1/balance")
    print(f"credits: {public_credits(balance['credits'])}")
    print(f"available: {public_credits(balance['available'])}")
    daily = daily_allowance(balance)
    if daily is not None:
        print(f"daily_free_images: {daily['remaining']}/{daily['limit']} remaining, resets {daily['resets_at']}")


def run_usage(limit: int) -> None:
    data = request(f"/v1/usage?limit={limit}")["data"]
    for row in data:
        print(f"{row['created_at']}\t{row['model']}\t{row['category']}\t{public_credits(row['cost_credits'])} credits\t{row['status']}")
    if not data:
        print("No usage found.")


MEDIA_FIELDS = {
    "images": frozenset("model prompt operation parameters image_asset_ids scene studio n size resolution quality "
                        "aspect_ratio image_input reference_images google_search output_format expected_free_image".split()),
    "videos": frozenset("model prompt operation parameters mode resolution duration duration_seconds aspect_ratio "
                        "generate_audio frame_images input_references input_images input_videos audio_input seed "
                        "seedance_mode kling_mode camera_fixed kling_orientation background_source output_format "
                        "return_last_frame audio_setting".split()),
}


def media_parameters(body: dict) -> dict:
    parameters = body.get("parameters", {})
    if not isinstance(parameters, dict):
        raise SystemExit("parameters must be a JSON object.")
    return parameters


def check_media_fields(namespace: str, body: dict) -> None:
    unsupported = body.keys() - MEDIA_FIELDS[namespace]
    if unsupported:
        raise SystemExit("Unsupported generation fields: " + ", ".join(sorted(unsupported)))
    if namespace == "images" and body.get("output_format", "png") not in ("png", "jpeg", "webp"):
        raise SystemExit("Choose png, jpeg or webp for image output.")
    if "expected_free_image" in media_parameters(body):
        raise SystemExit("Set expected_free_image at the top level of an image request.")
    if "expected_free_image" in body and type(body["expected_free_image"]) is not bool:
        raise SystemExit("expected_free_image must be a JSON boolean.")


def set_media_option(body: dict, field: str, value: object, *parameter_keys: str) -> None:
    """Override an existing catalog option in place, preserving top-level flag inputs otherwise."""
    if value is None:
        return
    parameters = media_parameters(body)
    key = next((key for key in parameter_keys or (field,) if key in parameters), None)
    if key is None:
        body[field] = value
        return
    body.pop(field, None)
    # These aliases have different value types. Let the API translate the flag.
    if (key, field) in {("sound", "generate_audio"), ("gen_mode", "resolution"),
                        ("keep_original_sound", "audio_setting")}:
        del parameters[key]
        body[field] = value
    else:
        parameters[key] = value


def run_generate_image(args: argparse.Namespace) -> None:
    body = read_json_file(getattr(args, "input", None))
    if getattr(args, "expected_free_image", False):
        body["expected_free_image"] = True
    if getattr(args, "operation", None):
        body["operation"] = args.operation
    if args.model is not None:
        body["model"] = args.model
    if args.prompt is not None:
        body["prompt"] = args.prompt
    if args.size and "x" in args.size:
        set_media_option(body, "size", args.size)
    else:
        set_media_option(body, "size", args.size, "size", "resolution")
    set_media_option(body, "resolution", getattr(args, "resolution", None), "resolution", "size")
    for field in ("aspect_ratio", "output_format", "quality", "scene"):
        set_media_option(body, field, getattr(args, field, None))
    if args.n is not None:
        body["n"] = args.n
    if args.reference or args.image_input:
        # The two URL flags can be combined. Keep their order and send a single reference source.
        media_parameters(body).pop("image_urls", None)
        body.pop("image_asset_ids", None)
        if args.reference:
            body["reference_images"] = [x.strip() for x in args.reference.split(",") if x.strip()]
        if args.image_input:
            body["image_input"] = args.image_input
    set_media_option(body, "google_search", args.google_search, "google_search", "enable_search")
    check_media_fields("images", body)
    is_tool = body.get("model") in ("image-remove-bg", "image-enhance", "image-upscale")
    if not body.get("model") or (not is_tool and not body.get("prompt")):
        raise SystemExit("Provide model and prompt through flags or --input; image tools accept no prompt.")
    image_key = getattr(args, "request_id", None)
    if image_key is not None and not re.fullmatch(r"[!-~]{1,128}", image_key):
        raise SystemExit("Image request ID must contain 1–128 visible ASCII characters without spaces.")
    if image_key is not None:
        print(json.dumps({"image_idempotency_key": image_key}), file=sys.stderr, flush=True)
    result = request("/v1/images/generations", "POST", body, headers={"Idempotency-Key": image_key}) if image_key is not None else request("/v1/images/generations", "POST", body)
    if result.get("request_id"):
        print(json.dumps({"request_id": result["request_id"]}), file=sys.stderr)
    if getattr(args, "json", False):
        print(json.dumps(result, ensure_ascii=False))
        return
    images = result.get("data", [])
    urls = [img.get("url") for img in images if img.get("url")]
    first = images[0] if images else {}
    if args.out and first.get("b64_json"):
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(base64.b64decode(first["b64_json"]))
        print(f"Saved image to {args.out}")
        for url in urls:
            print(url)
    elif args.out and urls:
        # The live API returns signed URLs (no b64) — fetch so --out always
        # writes a file as advertised.
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(urls[0], headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=120) as res:
                out.write_bytes(res.read())
        except (OSError, http.client.HTTPException):
            raise SystemExit("Image generated. Download failed. Recover the image from your assets.") from None
        print(f"Saved image to {args.out}")
        for url in urls[1:]:
            print(url)
    elif urls:
        for url in urls:
            print(url)
    else:
        print(json.dumps(result, indent=2))


def download_video(job_id: str, out_path: str) -> None:
    api_key = load_key()
    req = urllib.request.Request(
        f"{API_BASE}/v1/videos/{quote(job_id, safe='')}/content",
        headers={"User-Agent": USER_AGENT},
    )
    req.add_unredirected_header("Authorization", f"Bearer {api_key}")
    try:
        with urllib.request.urlopen(req, timeout=120) as res:
            out = Path(out_path)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(res.read())
    except urllib.error.HTTPError as err:
        raise http_failure(err, api_key) from None
    except (OSError, http.client.HTTPException):
        raise SystemExit("Video download interrupted. Recover the video using the existing job ID.") from None


def run_generate_video(args: argparse.Namespace) -> None:
    body = read_json_file(getattr(args, "input", None))
    if getattr(args, "operation", None):
        body["operation"] = args.operation
    if args.model is not None:
        body["model"] = args.model
    if args.prompt is not None:
        body["prompt"] = args.prompt
    if args.duration is not None:
        body.pop("duration", None)
        set_media_option(body, "duration_seconds", args.duration, "duration")
    set_media_option(body, "resolution", args.resolution, "resolution", "gen_mode")
    if args.mode:
        body["mode"] = args.mode
    set_media_option(body, "aspect_ratio", args.aspect, "aspect_ratio", "ratio")
    set_media_option(body, "generate_audio", args.generate_audio, "audio", "sound")
    if args.frame_image or args.input_reference or args.input_images:
        for key in ("image_urls", "first_frame"):
            media_parameters(body).pop(key, None)
    if args.frame_image:
        body["frame_images"] = [x.strip() for x in args.frame_image.split(",") if x.strip()]
    if args.input_reference:
        body["input_references"] = [x.strip() for x in args.input_reference.split(",") if x.strip()]
    if args.input_images:
        body["input_images"] = [x.strip() for x in args.input_images.split(",") if x.strip()]
    if args.input_videos:
        videos = [x.strip() for x in args.input_videos.split(",") if x.strip()]
        set_media_option(body, "input_videos", videos, "input_video_urls", "input_video")
    if args.audio_input:
        tracks = [x.strip() for x in args.audio_input.split(",") if x.strip()]
        set_media_option(body, "audio_input", tracks, "input_audio_urls")
    set_media_option(body, "seed", args.seed)
    if args.seedance_mode:
        body["seedance_mode"] = args.seedance_mode
    set_media_option(body, "kling_mode", args.kling_mode, "gen_mode")
    set_media_option(body, "kling_orientation", args.kling_orientation, "character_orientation")
    set_media_option(body, "background_source", args.background_source)
    set_media_option(body, "output_format", args.output_format)
    set_media_option(body, "audio_setting", args.audio_setting, "keep_original_sound")
    set_media_option(body, "return_last_frame", args.return_last_frame)
    set_media_option(body, "camera_fixed", args.camera_fixed, "camerafixed")
    if not body.get("model"):
        raise SystemExit("Provide a model through --model or --input.")
    check_media_fields("videos", body)
    if args.wait:
        validate_wait(args.timeout_seconds, args.interval_seconds)
    elif args.out:
        raise SystemExit("Use --out with --wait or download an existing completed job.")
    job = request("/v1/videos", "POST", body)["job"]
    print(f"Job created: {job['id']} ({job['status']})", file=sys.stderr, flush=True)
    if args.wait:
        run_task(job["id"], True, args.timeout_seconds, args.interval_seconds, args.out)
    else:
        print(json.dumps(public_job(job), indent=2))


def run_task(task_id: str, wait: bool = False, timeout: float = 900, interval: float = 5,
             out: str | None = None) -> None:
    path = "/v1/videos/" + quote(task_id, safe="")
    result = wait_for_result(path, "job", timeout_seconds=timeout, interval_seconds=interval) if wait else request(path)
    job = result["job"]
    print(json.dumps(public_job(job), indent=2))
    if job["status"] == "completed":
        if out:
            download_video(task_id, out)
    elif wait or out:
        raise SystemExit(1 if job["status"] in {"failed", "cancelled", "expired"} else 2)


def run_cancel(task_id: str) -> None:
    path = "/v1/videos/" + quote(task_id, safe="") + "/cancel"
    print(json.dumps(public_job(request(path, "POST", {})["job"]), indent=2))


def compose_storyboard(job_ids: list[str]) -> None:
    if not 2 <= len(job_ids) <= 6 or len(set(job_ids)) != len(job_ids) or any(not item.strip() for item in job_ids):
        raise SystemExit("Choose 2–6 distinct completed video jobs.")
    result = request("/v1/templates/storyboard/compose", "POST", {"jobIds": job_ids}, timeout=660)
    print(json.dumps(result, indent=2))


def refresh_references(ids: list[str]) -> None:
    if not 1 <= len(ids) <= 50 or any(not re.fullmatch(r"[a-zA-Z0-9_-]+", item) for item in ids):
        raise SystemExit("Provide 1–50 storage IDs from your uploads.")
    print(json.dumps(request("/v1/media/references/batch?" + urlencode({"ids": ",".join(ids)})), indent=2))


def run_upload(args: argparse.Namespace) -> None:
    file_path = Path(args.file)
    if not file_path.is_file():
        raise SystemExit(f"File not found: {args.file}")
    result = multipart_upload(
        "/v1/media/references/upload",
        file_path,
        content_type=args.content_type,
        space=args.space,
        collection_id=args.collection,
        model=args.model,
    )
    print(json.dumps(result, indent=2))


OPERATIONS = {
    "videos": {"quote": ("POST", "/quote"), "list": ("GET", "")},
    "images": {"quote": ("POST", "/quote"), "list": ("GET", "/jobs"), "get": ("GET", "/jobs/{id}")},
    "assets": {
        "list": ("GET", ""), "get": ("GET", "/{id}"), "create": ("POST", ""),
        "update": ("PATCH", "/{id}"), "organize": ("POST", "/organize"),
        "delete": ("DELETE", "/{id}"), "delete-many": ("POST", "/delete"),
    },
    "collections": {
        "list": ("GET", ""), "create": ("POST", ""),
        "update": ("PATCH", "/{id}"), "delete": ("DELETE", "/{id}"),
    },
    "workflow": {
        "catalog": ("GET", "/catalog"), "projects": ("GET", "/projects"),
        "create": ("POST", "/projects"), "project": ("GET", "/projects/{id}"),
        "update": ("PATCH", "/projects/{id}"), "delete": ("DELETE", "/projects/{id}"),
        "quote": ("POST", "/quote"), "run": ("POST", "/projects/{id}/runs"),
        "runs": ("GET", "/projects/{id}/runs"), "status": ("GET", "/runs/{id}"),
        "cancel": ("POST", "/runs/{id}/cancel"), "plan": ("POST", "/projects/{id}/plan"),
        "plan-status": ("GET", "/plans/{id}"), "tools": ("POST", "/tools"),
    },
}
PREFIXES = {"videos": "/v1/videos", "images": "/v1/images", "assets": "/v1/assets",
            "collections": "/v1/asset-collections", "workflow": "/v1/constellation"}
REQUEST_IDS = {("workflow", "create"): "requestId",
               ("workflow", "run"): "requestId", ("workflow", "plan"): "requestId",
               ("workflow", "tools"): "requestId"}


def read_json_file(filename: str | None) -> dict:
    if not filename:
        return {}
    try:
        data = json.loads(Path(filename).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as err:
        raise SystemExit(f"Cannot read JSON object from input file: {redact_secrets(err)}")
    if not isinstance(data, dict):
        raise SystemExit("Input must be a JSON object.")
    return data


def stable_request_id(body: dict, field: str, explicit: str | None = None) -> dict:
    result = dict(body)
    current = result.get(field)
    if explicit is not None and current is not None and explicit != current:
        raise SystemExit("--request-id conflicts with the input file request ID.")
    selected = explicit if explicit is not None else current
    if selected is None:
        selected = uuid.uuid4().hex
    if not isinstance(selected, str) or not re.fullmatch(r"[A-Za-z0-9_-]{8,100}", selected):
        raise SystemExit("Request ID must contain 8–100 letters, digits, underscores or hyphens.")
    result[field] = selected
    return result


def build_operation(namespace: str, action: str, *, identifier: str | None = None,
                    body: dict | None = None, query: dict | None = None,
                    request_id: str | None = None) -> tuple[str, str, dict | None]:
    """Build only known public operations; keep modern public credit values unchanged."""
    if namespace not in OPERATIONS or action not in OPERATIONS[namespace]:
        raise SystemExit("Unknown API operation.")
    method, suffix = OPERATIONS[namespace][action]
    if "{id}" in suffix:
        if not identifier or len(identifier) > 200:
            raise SystemExit("This operation requires --id.")
        suffix = suffix.replace("{id}", quote(identifier, safe=""))
    elif identifier is not None:
        raise SystemExit("This operation does not take --id.")
    payload = None if method in {"GET", "DELETE"} else dict(body or {})
    if namespace in MEDIA_FIELDS and action == "quote":
        check_media_fields(namespace, payload or {})
    if payload is None and body:
        raise SystemExit("Use --query for list filters; this operation does not accept a body.")
    field = REQUEST_IDS.get((namespace, action))
    if field:
        payload = stable_request_id(payload or {}, field, request_id)
    elif request_id is not None:
        raise SystemExit("This operation does not use a request ID.")
    filters = dict(query or {})
    if filters and method != "GET":
        raise SystemExit("Query filters apply only to GET operations.")
    for key, value in filters.items():
        if value is None or isinstance(value, (dict, list)):
            raise SystemExit("Query values must be scalar.")
        if key in {"take", "limit"}:
            maximum = 200 if namespace == "assets" else 100
            if isinstance(value, bool) or not str(value).isdigit() or not 1 <= int(value) <= maximum:
                raise SystemExit(f"{key} must be between 1 and {maximum}.")
        if key in {"cursor", "skip"} and (not str(value).isdigit() or int(value) > 2147483647):
            raise SystemExit(f"{key} must be a bounded nonnegative offset.")
    encoded = urlencode({key: str(value).lower() if isinstance(value, bool) else value for key, value in filters.items()})
    path = PREFIXES[namespace] + suffix + ("?" + encoded if encoded else "")
    return method, path, payload


def validate_wait(timeout_seconds: float, interval_seconds: float) -> None:
    if not math.isfinite(timeout_seconds) or not 0 < timeout_seconds <= 3600:
        raise SystemExit("Wait timeout must be greater than zero and at most 3600 seconds.")
    if not math.isfinite(interval_seconds) or not 0 < interval_seconds <= 60:
        raise SystemExit("Poll interval must be greater than zero and at most 60 seconds.")


def wait_for_result(path: str, envelope: str | None, *, timeout_seconds: float = 900,
                    interval_seconds: float = 3) -> dict:
    """Poll the same accepted task with GET; never submit another paid operation."""
    validate_wait(timeout_seconds, interval_seconds)
    deadline = time.monotonic() + timeout_seconds
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise SystemExit(f"Wait timed out. Existing task remains available at {path}; query it again to resume.")
        response = request(path, timeout=min(120, remaining))
        state = response.get(envelope, {}) if envelope else response
        if not isinstance(state, dict):
            raise SystemExit("Unexpected task response.")
        if state.get("status") in {"completed", "failed", "cancelled", "expired", "partial", "blocked", "submission_unknown"}:
            return response
        if state.get("billingStatus", state.get("billing_status")) in {"awaiting_payment", "receipt_pending"}:
            return response
        remaining = deadline - time.monotonic()
        if remaining > 0:
            time.sleep(min(interval_seconds, remaining))


def wait_target(namespace: str, action: str, response: dict) -> tuple[str, str | None]:
    if namespace == "workflow" and action in {"run", "status", "cancel", "tools"}:
        identifier = response.get("run", {}).get("id")
        envelope, prefix = "run", "/v1/constellation/runs/"
    elif namespace == "workflow" and action in {"plan", "plan-status"}:
        identifier = response.get("runId")
        envelope, prefix = None, "/v1/constellation/plans/"
    else:
        raise SystemExit("--wait requires a task, run or planning operation.")
    if not isinstance(identifier, str) or not identifier:
        raise SystemExit("Task ID missing from response; recover by the saved request ID before resubmitting.")
    return prefix + quote(identifier, safe=""), envelope


def run_operation(args: argparse.Namespace) -> None:
    namespace = args.command
    if args.wait:
        validate_wait(args.timeout_seconds, args.interval_seconds)
    body = read_json_file(args.input)
    filters = read_json_file(args.query)
    for field in ("take", "cursor", "before"):
        value = getattr(args, field)
        if value is not None:
            filters[field] = value
    if args.wait and (namespace, args.action) not in {
        ("workflow", "run"), ("workflow", "status"), ("workflow", "cancel"),
        ("workflow", "tools"), ("workflow", "plan"), ("workflow", "plan-status"),
    }:
        raise SystemExit("--wait requires a task, run or planning operation.")
    method, path, payload = build_operation(namespace, args.action, identifier=args.id,
                                          body=body, query=filters, request_id=args.request_id)
    field = REQUEST_IDS.get((namespace, args.action))
    if field:
        print(json.dumps({field: payload[field]}), file=sys.stderr, flush=True)
    response = request(path, method, payload)
    if namespace == "videos" and args.action == "list":
        limit = int(filters.get("take", filters.get("limit", 20)))
        response["data"] = [public_job(j) for j in response["data"][:limit]]
    if namespace in MEDIA_FIELDS and args.action == "quote":
        quote = {k: response[k] for k in ("model", "operation", "credits") if k in response}
        if namespace == "images":
            if isinstance(response.get("uses_daily_free_image"), bool):
                quote["uses_daily_free_image"] = response["uses_daily_free_image"]
            daily = daily_allowance(response)
            if daily is not None:
                quote["daily_free_images"] = daily
        response = quote
    if args.wait:
        target, envelope = wait_target(namespace, args.action, response)
        response = wait_for_result(target, envelope, timeout_seconds=args.timeout_seconds,
                                   interval_seconds=args.interval_seconds)
    print(json.dumps(response, indent=2, ensure_ascii=False))
    if args.wait:
        state = response.get(envelope, {}) if envelope else response
        if state.get("status") != "completed":
            raise SystemExit(2 if state.get("status") in {"blocked", "partial", "submission_unknown"}
                             or state.get("billingStatus", state.get("billing_status")) in {"awaiting_payment", "receipt_pending"} else 1)


RECIPES_PATH = Path(__file__).resolve().parent.parent / "references" / "prompt-recipes.json"
SCENES_PATH = Path(__file__).resolve().parent.parent / "references" / "scene-recipes.json"


def _load(path: Path) -> dict:
    """The recipe snapshots ship with the skill; nothing to fetch and no key needed."""
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


def run_recipes(args: argparse.Namespace) -> None:
    """List the curated video prompt library offline."""
    data = _load(RECIPES_PATH)
    rows = [
        r
        for r in data["recipes"]
        if (not args.category or r["category"] == args.category)
        and (not args.scene or r["scene"] == args.scene)
    ]
    print(f"{len(rows)} recipe(s) — categories: {', '.join(sorted(data['byCategory']))}")
    for r in rows[: args.limit]:
        print(f"{r['slug']}\t{r['title']}\t{r['category']}\t{r['scene']}\t{r['credits']} credits")


def run_recipe(args: argparse.Namespace) -> None:
    """One recipe in full: the prompt, its settings, the credits, and the deep link."""
    data = _load(RECIPES_PATH)
    found = next((r for r in data["recipes"] if r["slug"] == args.slug), None)
    if found is None:
        raise SystemExit(f"No recipe '{args.slug}'. Run 'recipes' to list them.")
    print(f"{found['title']}\n{found['category']} · {found['scene']} · {found['credits']} credits\n")
    print(found["prompt"])
    print(f"\nSettings: {json.dumps(found['config'])}")
    if found.get("deepLink"):
        print(f"Open in the generator: {found['deepLink']}")


def run_scenes(args: argparse.Namespace) -> None:
    """Six current Seedance atlas scenes with prompts, settings and credit quotes."""
    data = _load(SCENES_PATH)
    if not args.slug:
        print(f"{data['count']} worked scenes — {', '.join(data['slugs'])}")
        for s in data["scenes"]:
            st = s["settings"]
            print(f"  {s['slug']:<11} {s['title']}  ({st['modelLabel']} · {st['aspectRatio']} · {st['duration']}s · {st['credits']} credits)")
        print("\nShow one with: scenes <slug>")
        return
    found = next((s for s in data["scenes"] if s["slug"] == args.slug), None)
    if found is None:
        raise SystemExit(f"No scene '{args.slug}'. Available: {', '.join(data['slugs'])}")
    print(f"{found['title']}\n")
    print(found["prompt"])
    print(f"\nSettings: {json.dumps(found['settings'])}")
    print(f"Review considerations: {' | '.join(found['refused'])}")
    print(f"Page: {found['page']}")


def run_creative(args: argparse.Namespace) -> None:
    data = _load(Path(__file__).resolve().parent.parent / "references" / "creative-knowledge.json")
    if args.full:
        print(json.dumps(data, indent=2))
        return
    print(f"version: {data.get('version')}")
    print(f"categories: {len(data.get('categories', []))}")
    print(f"resources: {len(data.get('resources', []))}")
    print(f"styles: {len(data.get('styles', []))}")


def main() -> None:
    parser = argparse.ArgumentParser(prog="callirra-api", description="Callirra API CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("setup-api-key")
    p.add_argument("key", nargs="?")
    p.set_defaults(func=lambda a: print(f"API key saved to {save_key(a.key or getpass.getpass())}"))

    p = sub.add_parser("models")
    p.add_argument("--json", action="store_true", help="Show the full model catalog and operation settings")
    p.add_argument("--offline", action="store_true", help="Use the bundled snapshot without an API key")
    p.add_argument("--model", help="Show the full operation schema for a single model ID")
    p.add_argument("--operation", help="Show one operation in the specified model")
    p.add_argument("--category", choices=["image", "video", "tool"])
    p.set_defaults(func=lambda a: run_models(a.json, a.offline, a.model, a.category, a.operation))
    sub.add_parser("balance").set_defaults(func=lambda a: run_balance())

    p = sub.add_parser("capabilities", help="Discover deployed public API features before using a new surface")
    p.set_defaults(func=lambda a: print(json.dumps(request("/v1/capabilities"), indent=2)))

    for namespace, operations in OPERATIONS.items():
        p = sub.add_parser(namespace, help=f"Public {namespace} operations")
        p.add_argument("action", choices=sorted(operations))
        p.add_argument("--id", help="Session, asset, collection, project, run or task ID")
        p.add_argument("--input", help="Request-body JSON file (exact endpoint fields)")
        p.add_argument("--query", help="GET-filter JSON file")
        p.add_argument("--take", type=int)
        p.add_argument("--cursor")
        p.add_argument("--before")
        p.add_argument("--request-id", help="Stable recovery ID; preserve it after an uncertain response")
        p.add_argument("--wait", action="store_true")
        p.add_argument("--timeout-seconds", type=float, default=900)
        p.add_argument("--interval-seconds", type=float, default=3)
        p.set_defaults(func=run_operation)

    p = sub.add_parser("usage")
    p.add_argument("--limit", type=int, default=20)
    p.set_defaults(func=lambda a: run_usage(a.limit))

    p = sub.add_parser("generate-image")
    p.add_argument("--expected-free-image", action="store_true",
                   help="Submit only if a daily image task is available. Otherwise stop before spending credits.")
    p.add_argument("--operation", help="Operation key from the model catalog")
    p.add_argument("--request-id", help="Stable image idempotency key; inspect images list/get after a timeout")
    p.add_argument("--input", help="Complete native request JSON; flags override supplied fields")
    p.add_argument("--model")
    p.add_argument("--prompt")
    p.add_argument("--resolution")
    p.add_argument("--aspect", "--aspect-ratio", dest="aspect_ratio")
    p.add_argument("--quality")
    p.add_argument("--scene", choices=["text-to-image", "image-to-image"])
    p.add_argument("--output-format", choices=["png", "jpeg", "webp"])
    p.add_argument("--size")
    p.add_argument("--n", type=int)
    p.add_argument("--reference")
    p.add_argument("--image-input")
    p.add_argument("--google-search", action=argparse.BooleanOptionalAction, default=None)
    output = p.add_mutually_exclusive_group()
    output.add_argument("--out")
    output.add_argument("--json", action="store_true", help="Return the full response including request ID")
    p.set_defaults(func=run_generate_image)

    p = sub.add_parser("generate-video")
    p.add_argument("--operation", help="Video or enhancement operation from the catalog")
    p.add_argument("--input", help="Complete native request JSON; flags override supplied fields")
    p.add_argument("--model")
    p.add_argument("--prompt")
    p.add_argument("--duration", type=int)
    p.add_argument("--resolution")
    p.add_argument("--mode")
    p.add_argument("--aspect", "--aspect-ratio", dest="aspect")
    p.add_argument("--generate-audio", action=argparse.BooleanOptionalAction, default=None)
    p.add_argument("--frame-image")
    p.add_argument("--input-reference")
    p.add_argument("--input-images")
    p.add_argument("--input-videos")
    p.add_argument("--audio-input")
    p.add_argument("--seed", type=int)
    p.add_argument("--seedance-mode")
    p.add_argument("--kling-mode")
    p.add_argument("--kling-orientation")
    p.add_argument("--background-source")
    p.add_argument("--output-format")
    p.add_argument("--audio-setting")
    p.add_argument("--return-last-frame", action=argparse.BooleanOptionalAction, default=None)
    p.add_argument("--camera-fixed", action=argparse.BooleanOptionalAction, default=None)
    p.add_argument("--out")
    p.add_argument("--wait", action="store_true", default=None)
    p.add_argument("--timeout-seconds", type=float, default=900)
    p.add_argument("--interval-seconds", type=float, default=5)
    p.set_defaults(func=run_generate_video)

    p = sub.add_parser("task")
    p.add_argument("id")
    p.add_argument("--wait", action="store_true")
    p.add_argument("--timeout-seconds", type=float, default=900)
    p.add_argument("--interval-seconds", type=float, default=5)
    p.add_argument("--out")
    p.set_defaults(func=lambda a: run_task(a.id, a.wait, a.timeout_seconds, a.interval_seconds, a.out))

    p = sub.add_parser("refresh-references", help="Refresh owned media links using storage IDs")
    p.add_argument("ids", nargs="+")
    p.set_defaults(func=lambda a: refresh_references(a.ids))

    p = sub.add_parser("storyboard", help="Combine 2–6 completed video jobs into a new asset")
    p.add_argument("ids", nargs="+")
    p.set_defaults(func=lambda a: compose_storyboard(a.ids))

    p = sub.add_parser("cancel")
    p.add_argument("id")
    p.set_defaults(func=lambda a: run_cancel(a.id))

    p = sub.add_parser("upload")
    p.add_argument("--file", required=True)
    p.add_argument("--content-type")
    p.add_argument("--model", help="Check image limits for the intended model")
    p.add_argument("--space", choices=["tools", "studio", "image-studio"])
    p.add_argument("--collection", help="Owned destination collection ID")
    p.set_defaults(func=run_upload)

    p = sub.add_parser("recipes", help="List the bundled curated prompt library offline")
    p.add_argument("--category")
    p.add_argument("--scene", choices=["text-to-video", "image-to-video"])
    p.add_argument("--limit", type=int, default=20)
    p.set_defaults(func=run_recipes)

    p = sub.add_parser("recipe", help="Show one recipe in full")
    p.add_argument("slug")
    p.set_defaults(func=run_recipe)

    p = sub.add_parser("scenes", help="Show the worked Seedance scene recipes")
    p.add_argument("slug", nargs="?")
    p.set_defaults(func=run_scenes)

    p = sub.add_parser("creative")
    p.add_argument("--full", action="store_true")
    p.set_defaults(func=run_creative)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
