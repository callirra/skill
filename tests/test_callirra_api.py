import argparse
from contextlib import redirect_stderr, redirect_stdout
import importlib.util
import io
import json
from pathlib import Path
import unittest
from unittest.mock import patch
import urllib.error


HELPER = Path(__file__).resolve().parents[1] / "scripts" / "callirra_api.py"
SPEC = importlib.util.spec_from_file_location("callirra_api", HELPER)
api = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(api)


class OperationTests(unittest.TestCase):
    def submitted_media(self, kind, settings, *flags):
        argv = ["helper", "generate-" + kind, "--input", "job.json", *flags]
        with patch.object(api.sys, "argv", argv), \
             patch.object(api, "read_json_file", return_value=settings), \
             patch.object(api, "request", return_value={"job": {"id":"v","status":"queued"}}) as send, \
             redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            api.main()
        self.assertEqual(send.call_count, 1)
        return send.call_args.args[2]

    def test_image_flags_override_catalog_settings_in_place(self):
        poster = api._load(HELPER.parents[1] / "examples" / "nano-poster.json")
        sent = self.submitted_media("image", poster, "--resolution", "4K", "--aspect-ratio", "16:9")
        self.assertEqual(sent["parameters"], {"resolution":"4K", "aspect_ratio":"16:9"})
        self.assertNotIn("resolution", sent)
        self.assertNotIn("aspect_ratio", sent)

    def test_video_flags_override_catalog_settings_without_duplicate_fields(self):
        clip = api._load(HELPER.parents[1] / "examples" / "seedance-ferry.json")
        sent = self.submitted_media("video", clip, "--resolution", "1080p", "--duration", "10",
                                    "--generate-audio", "--aspect", "9:16")
        self.assertEqual(sent["parameters"], {"resolution":"1080p", "duration":10,
                                               "audio":True, "aspect_ratio":"9:16"})
        self.assertEqual(set(sent), {"model","operation","prompt","parameters"})

    def test_media_flags_keep_compatible_top_level_fields_and_false_values(self):
        sent = self.submitted_media("video", {"model":"seedance-2.5", "duration":8},
                                    "--duration","5","--no-generate-audio")
        self.assertEqual(sent, {"model":"seedance-2.5", "duration_seconds":5, "generate_audio":False})
        sent = self.submitted_media("video", {"model":"kling-3.0", "parameters":{"gen_mode":"std","sound":"on"}},
                                    "--resolution","1080p","--no-generate-audio")
        self.assertEqual(sent, {"model":"kling-3.0", "parameters":{}, "resolution":"1080p", "generate_audio":False})
        with self.assertRaisesRegex(SystemExit, "parameters must be a JSON object"):
            self.submitted_media("image", {"model":"nano-banana-3", "parameters":[]}, "--resolution", "1K")

    def test_new_reference_flags_replace_the_previous_source(self):
        sent = self.submitted_media("image", {"model":"image-upscale","image_asset_ids":["old"]},
                                    "--image-input","https://media.example/new.png")
        self.assertEqual(sent, {"model":"image-upscale","image_input":"https://media.example/new.png"})
        sent = self.submitted_media("video", {"model":"video-super-resolution",
                                               "parameters":{"input_video":["https://media.example/old.mp4"]}},
                                    "--input-videos","https://media.example/new.mp4")
        self.assertEqual(sent["parameters"]["input_video"], ["https://media.example/new.mp4"])
        self.assertNotIn("input_videos", sent)

    def test_model_listing_and_operation_discovery(self):
        model = {"id": "seedream-5-5", "owned_by": "callirra", "primary": "t2i",
                 "operations": [{"key": "t2i", "params": {"resolution": {"values": ["1K"]}}}]}
        catalog = {"object": "list", "data": [model]}
        for flags in ([], ["--json"]):
            with self.subTest(flags=flags), patch.object(api.sys, "argv", ["callirra_api.py", "models", *flags]), \
                 patch.object(api, "request", return_value=catalog) as send, redirect_stdout(io.StringIO()) as output:
                api.main()
                send.assert_called_once_with("/v1/models")
                if flags:
                    self.assertEqual(json.loads(output.getvalue()), catalog)
                else:
                    self.assertEqual(output.getvalue(), "seedream-5-5\tcallirra\n")

    def test_image_job_reads_preserve_request_filters_and_encode_job_id(self):
        self.assertEqual(api.build_operation('images', 'list', query={'take': 10, 'skip': 2, 'request_id': 'image_request_001'}),
                         ('GET', '/v1/images/jobs?take=10&skip=2&request_id=image_request_001', None))
        self.assertEqual(api.build_operation('images', 'get', identifier='image/job'), ('GET', '/v1/images/jobs/image%2Fjob', None))
        with self.assertRaises(SystemExit):
            api.build_operation('images', 'list', query={'skip': -1})

    def test_image_generation_keeps_stable_key_in_header(self):
        args = ['callirra_api.py', 'generate-image', '--model', 'nano-banana-2-1', '--prompt', 'A book', '--request-id', 'image_request_001']
        with patch.object(api.sys, 'argv', args), patch.object(api, 'request', return_value={}) as send, redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            api.main()
        self.assertEqual(send.call_args.args, ('/v1/images/generations', 'POST', {'model': 'nano-banana-2-1', 'prompt': 'A book'}))
        self.assertEqual(send.call_args.kwargs['headers'], {'Idempotency-Key': 'image_request_001'})

    def test_image_recovery_cli_uses_authenticated_get_and_exact_encoded_ids(self):
        operations = [
            (['images', 'list', '--query', 'filters.json'],
             {'take': 10, 'skip': 2, 'status': 'running', 'model': 'nano-banana-2-1', 'request_id': 'owner/request?one&two'},
             '/v1/images/jobs?take=10&skip=2&status=running&model=nano-banana-2-1&request_id=owner%2Frequest%3Fone%26two'),
            (['images', 'get', '--id', 'image/job'], {}, '/v1/images/jobs/image%2Fjob'),
        ]
        for command, filters, expected_path in operations:
            with self.subTest(command=command), \
                 patch.object(api.sys, 'argv', ['callirra_api.py', *command]), \
                 patch.object(api, 'read_json_file', side_effect=lambda filename: filters if filename == 'filters.json' else {}), \
                 patch.object(api, 'load_key', return_value='sk-cal-fixture'), \
                 patch.object(api.urllib.request, 'urlopen') as send, redirect_stdout(io.StringIO()):
                send.return_value.__enter__.return_value.read.return_value = b'{"jobs":[],"total":0}'
                api.main()
                sent = send.call_args.args[0]
                self.assertEqual(sent.full_url, api.API_BASE + expected_path)
                self.assertEqual(sent.get_method(), 'GET')
                self.assertIsNone(sent.data)
                self.assertEqual(sent.get_header('Authorization'), 'Bearer sk-cal-fixture')
                self.assertIsNone(sent.get_header('Idempotency-key'))
                self.assertEqual(send.call_count, 1)

    def test_image_replay_error_exposes_existing_job_and_preserves_auth_header(self):
        recovery = {'code': 'image_request_exists', 'message': 'Already accepted', 'request_id': 'durable-owner-request', 'job_id': 'image-job', 'status_url': '/v1/images/jobs/image-job'}
        error = urllib.error.HTTPError('https://api.callirra.com', 409, 'Conflict', {}, io.BytesIO(json.dumps({'error': recovery}).encode()))
        with patch.object(api, 'load_key', return_value='sk-cal-fixture'), patch.object(api.urllib.request, 'urlopen', side_effect=error) as send:
            with self.assertRaises(SystemExit) as caught:
                api.request('/v1/images/generations', 'POST', {}, headers={'Idempotency-Key': 'image_request_001'})
        self.assertIn('[image_request_exists]', str(caught.exception))
        request = send.call_args.args[0]
        self.assertEqual(request.get_header('Authorization'), 'Bearer sk-cal-fixture')
        self.assertEqual(request.get_header('Idempotency-key'), 'image_request_001')
        self.assertIn('image-job', str(caught.exception))
        self.assertIn('durable-owner-request', str(caught.exception))
        self.assertNotIn('sk-cal-fixture', str(caught.exception))
        self.assertEqual(send.call_count, 1)

    def test_prompt_free_video_enhancement_quote(self):
        body = {'model':'video-super-resolution','operation':'vsr','parameters':{'input_video':['https://example.com/v.mp4'],'fps':'24'}}
        self.assertEqual(api.build_operation('videos','quote',body=body), ('POST','/v1/videos/quote',body))

    def test_image_json_input_preserves_controls_for_models_without_a_prompt(self):
        fields = dict(model=None, prompt=None, size=None, n=None, reference=None, image_input=None,
                      google_search=False, input="image.json", out=None)
        settings = {"model": "image-remove-bg", "operation": "image-remove-bg",
                    "image_input": "https://media.example/owned.png"}
        with patch.object(api, "read_json_file", return_value=settings), patch.object(api, "request", return_value={}) as send, redirect_stdout(io.StringIO()):
            api.run_generate_image(argparse.Namespace(**fields))
        self.assertEqual(send.call_args.args, ("/v1/images/generations", "POST", settings))

    def test_video_json_input_preserves_operation_and_false_controls(self):
        fields = dict(model=None, prompt=None, duration=None, resolution=None, mode=None, aspect=None,
                      generate_audio=None, frame_image=None, input_reference=None, input_images=None, input_videos=None,
                      audio_input=None, seed=None, seedance_mode=None, kling_mode=None, kling_orientation=None,
                      background_source=None, output_format=None, audio_setting=None, return_last_frame=None,
                      camera_fixed=None, input="video.json", wait=False, out=None)
        settings = {"model": "minimax-h3", "prompt": "A cinematic scene", "mode": "image_to_video", "resolution": "768P",
                    "operation": "f2v", "frame_images": ["https://media.example/first.png", "https://media.example/last.png"],
                    "duration_seconds": 15, "generate_audio": False, "camera_fixed": False}
        with patch.object(api, "read_json_file", return_value=settings), patch.object(api, "request", return_value={"job": {"id": "v1", "status": "queued"}}) as send, redirect_stdout(io.StringIO()):
            api.run_generate_video(argparse.Namespace(**fields))
        self.assertEqual(send.call_args.args, ("/v1/videos", "POST", settings))

    def test_workflow_recovery_and_removed_namespaces(self):
        method, path, body = api.build_operation("workflow", "run", identifier="p1", body={"requestId":"workflow_001"})
        self.assertEqual((method, path, body["requestId"]), ("POST", "/v1/constellation/projects/p1/runs", "workflow_001"))
        self.assertEqual(api.wait_target("workflow", "run", {"run":{"id":"r/1"}}), ("/v1/constellation/runs/r%2F1", "run"))
        for namespace in ["polish", "chat", "assistant", "legacy-chat", "audio"]:
            self.assertNotIn(namespace, api.OPERATIONS)
            with self.assertRaises(SystemExit):
                api.build_operation(namespace, "send", identifier="session", body={})

    def test_free_image_guard_reaches_the_server_only_at_top_level(self):
        body = {"model": "nano-banana-3", "prompt": "A porcelain cat"}
        self.assertEqual(self.submitted_media("image", dict(body), "--expected-free-image"),
                         {**body, "expected_free_image": True})
        for expected in (True, False):
            payload = {**body, "expected_free_image": expected}
            self.assertEqual(self.submitted_media("image", dict(payload)), payload)
            self.assertEqual(api.build_operation("images", "quote", body=payload)[2], payload)
        self.assertNotIn("expected_free_image", self.submitted_media("image", dict(body)))
        for value in (None, 1, "false", {}):
            with self.assertRaisesRegex(SystemExit, "JSON boolean"):
                self.submitted_media("image", {**body, "expected_free_image": value})
        with self.assertRaisesRegex(SystemExit, "top level"):
            self.submitted_media("image", {**body, "parameters": {"expected_free_image": True}})
        with self.assertRaisesRegex(SystemExit, "Unsupported"):
            self.submitted_media("video", {"model": "seedance-2.5", "expected_free_image": True})

    def test_daily_image_quote_and_balance_preserve_public_fields_only(self):
        for free, remaining in [(True, 1), (False, 0)]:
            daily = {"limit": 15, "used": 15 - remaining, "remaining": remaining, "resets_at": "2026-12-23T00:00:00.000Z"}
            payload = {"model": "nano-banana-3", "operation": "t2i", "credits": 0 if free else 1,
                       "uses_daily_free_image": free, "daily_free_images": daily}
            result = {**payload, "internal": "private", "daily_free_images": {**daily, "debug": "private"}}
            with patch.object(api.sys, "argv", ["helper", "images", "quote"]), \
                 patch.object(api, "request", return_value=result), redirect_stdout(io.StringIO()) as out:
                api.main()
            self.assertEqual(json.loads(out.getvalue()), payload)
            with patch.object(api, "request", return_value={**result, "available": "100", "credits": "100"}), \
                 redirect_stdout(io.StringIO()) as out:
                api.run_balance()
            self.assertIn(f"{remaining}/15 remaining", out.getvalue())
            self.assertNotIn("private", out.getvalue())

    def test_lost_daily_slot_is_reported_without_paid_retry(self):
        problem = {"error": {"code": "daily_free_images_changed", "message": "private details"}}
        error = urllib.error.HTTPError(api.API_BASE, 409, "Conflict", {}, io.BytesIO(json.dumps(problem).encode()))
        with patch.object(api, "load_key", return_value="sk-cal-fixture"), \
             patch.object(api.urllib.request, "urlopen", side_effect=error) as send, \
             self.assertRaises(SystemExit) as stopped:
            api.request("/v1/images/generations", "POST", {"expected_free_image": True})
        self.assertEqual(send.call_count, 1)
        self.assertIn("[daily_free_images_changed]", str(stopped.exception))
        self.assertIn("Refresh the quote", str(stopped.exception))
        self.assertNotIn("private", str(stopped.exception))

    def test_retired_generation_controls_do_not_reach_paid_operations(self):
        self.assertNotIn("audio", api.OPERATIONS)
        for field in ["background", "layer_size", "mask_url", "markup", "image_variant", "complexity"]:
            with self.assertRaises(SystemExit):
                api.build_operation("images", "quote", body={"model": "gpt-image-2-6", field: "unused"})
        for fmt in ["svg", "gif"]:
            with self.assertRaises(SystemExit):
                api.check_media_fields("images", {"model": "gpt-image-2-6", "output_format": fmt})
        with self.assertRaises(SystemExit):
            api.check_media_fields("videos", {"model": "seedance-2.5", "nsfw_checker": False})
        api.check_media_fields("videos", {"generate_audio": True, "audio_input": ["https://example.org/ref.wav"]})


    def test_invalid_ids_and_conflicting_retry_ids_are_rejected(self):
        with self.assertRaises(SystemExit):
            api.build_operation("assistant", "chat", body={})
        with self.assertRaises(SystemExit):
            api.build_operation("workflow", "create", body={"requestId": "original_001"}, request_id="different_001")
        with self.assertRaises(SystemExit):
            api.build_operation("workflow", "unknown")

    def test_asset_query_limits_and_encoding(self):
        method, path, body = api.build_operation("assets", "list", query={"take": 200, "q": "a & b", "favorite": True})
        self.assertEqual(method, "GET")
        self.assertIn("q=a+%26+b", path)
        self.assertIn("favorite=true", path)
        self.assertIsNone(body)
        for value in (0, 201, True):
            with self.assertRaises(SystemExit):
                api.build_operation("assets", "list", query={"take": value})

    def test_pending_billing_returns_state_for_follow_up(self):
        for status in ("receipt_pending", "awaiting_payment"):
            state = {"run": {"id": "run1", "status": "generated", "billingStatus": status}}
            with patch.object(api, "request", return_value=state) as get:
                self.assertEqual(api.wait_for_result("/v1/constellation/runs/run1", "run"), state)
                self.assertEqual(get.call_count, 1)

    def test_offline_models_and_every_operation_survive_quote_and_submission(self):
        catalog = api._load(api.RECIPES_PATH.with_name("models.json"))["data"]
        self.assertEqual(len({m["id"] for m in catalog}), len(catalog))
        for model in catalog:
            kind = model.get("toolMedia", model["category"])
            for op in model["operations"]:
                with self.subTest(model=model["id"], operation=op["key"]):
                    body = {"model": model["id"], "operation": op["key"],
                            "parameters": {k:v["default"] for k,v in op["params"].items() if "default" in v}}
                    if op["promptRequired"]:
                        body["prompt"] = "An origami lighthouse on a lake"
                    for key, spec in op["params"].items():
                        if spec["type"] == "urls" and spec.get("required"):
                            body["parameters"][key] = ["https://example.com/owned"]
                    original = json.loads(json.dumps(body))
                    self.assertEqual(api.build_operation(kind+"s", "quote", body=body)[2], original)
                    with patch.object(api.sys, "argv", ["helper", "generate-"+kind, "--input", "job.json"]),                             patch.object(api, "read_json_file", return_value=body),                             patch.object(api, "request", return_value={"job": {"id":"v","status":"queued"}}) as send,                             redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                        api.main()
                        self.assertEqual(send.call_args.args[2], original)

    def test_select_one_offline_operation(self):
        with patch.object(api, "request", side_effect=AssertionError()), redirect_stdout(io.StringIO()) as out:
            api.run_models(offline=True, model_id="nano-banana-3", operation="i2i")
        self.assertEqual(json.loads(out.getvalue())["inputBounds"]["maxImages"], 7)

    def test_video_examples_match_offline_contracts_without_contacting_api(self):
        models = api._load(api.RECIPES_PATH.with_name("models.json"))["data"]
        catalog = {m["id"]: m for m in models}
        filenames = {
            "kling-cable-car": "kling-4.5-preview",
            "pixverse-cable-car": "pixverse-v7",
            "magi-cable-car": "magi-2",
            "seedance-ferry": "seedance-2.5",
        }
        for filename, model_id in filenames.items():
            with self.subTest(filename=filename):
                body = api._load(HELPER.parents[1] / "examples" / (filename + ".json"))
                self.assertEqual(body["model"], model_id)
                self.assertEqual(body["operation"], "t2v")
                op = next(o for o in catalog[model_id]["operations"] if o["key"] == "t2v")
                for key, value in body["parameters"].items():
                    spec = op["params"][key]
                    if spec["type"] == "boolean":
                        self.assertIsInstance(value, bool)
                    else:
                        self.assertIn(value, spec["values"])
                self.assertEqual(api.build_operation("videos", "quote", body=body)[2], body)
                self.assertEqual(self.submitted_media("video", body), body)

    def test_existing_video_is_not_resubmitted(self):
        state = {"job": {"id":"v", "status":"submission_unknown"}}
        with patch.object(api,"request", return_value=state) as send, redirect_stdout(io.StringIO()):
            with self.assertRaises(SystemExit) as stopped:
                api.run_task("a/b", wait=True)
            self.assertEqual(stopped.exception.code, 2)
            self.assertEqual(send.call_args.args, ("/v1/videos/a%2Fb",))
            self.assertEqual(send.call_count, 1)

    def test_refresh_and_compose(self):
        with patch.object(api,"request", return_value={}) as send, redirect_stdout(io.StringIO()):
            with self.assertRaises(SystemExit):
                api.compose_storyboard(["a", "a"])
            with self.assertRaises(SystemExit):
                api.refresh_references(["bad,id"])
            send.assert_not_called()
            api.refresh_references(["a","b"])
            send.assert_called_with("/v1/media/references/batch?ids=a%2Cb")
            api.compose_storyboard(["a", "b"])
            send.assert_called_with("/v1/templates/storyboard/compose", "POST", {"jobIds":["a", "b"]}, timeout=660)

    def test_polling_timeout_does_not_resubmit_and_bounds_request_time(self):
        clock = [100.0]

        def pause(seconds):
            clock[0] += seconds

        with patch.object(api.time, "monotonic", side_effect=lambda: clock[0]), \
             patch.object(api.time, "sleep", side_effect=pause), \
             patch.object(api, "request", return_value={"job": {"status": "running"}}) as get:
            with self.assertRaisesRegex(SystemExit, "Existing task remains available"):
                api.wait_for_result("/v1/constellation/runs/job1", "run", timeout_seconds=1, interval_seconds=3)
        self.assertEqual(get.call_count, 1)
        self.assertEqual(get.call_args.kwargs["timeout"], 1)

    def test_invalid_wait_settings_do_not_make_requests(self):
        with patch.object(api, "request") as get:
            for timeout in (0, -1, float("nan"), 3601):
                with self.assertRaises(SystemExit):
                    api.wait_for_result("/v1/constellation/runs/a", "run", timeout_seconds=timeout)
            with self.assertRaises(SystemExit):
                api.wait_for_result("/v1/constellation/runs/a", "run", interval_seconds=0)
        get.assert_not_called()

    def test_invalid_wait_is_rejected_before_paid_submission(self):
        args = argparse.Namespace(command="workflow", action="run", input=None, query=None,
                                  take=None, cursor=None, before=None, id="project", request_id="workflow_request_001",
                                  wait=True, timeout_seconds=0, interval_seconds=3)
        with patch.object(api, "request") as send:
            with self.assertRaises(SystemExit):
                api.run_operation(args)
        send.assert_not_called()

    def test_post_transport_error_is_redacted_and_never_retried(self):
        secret = "sk-cal-test_secret_key"
        with patch.object(api, "load_key", return_value=secret), \
             patch.object(api.urllib.request, "urlopen", side_effect=urllib.error.URLError(secret)) as send:
            with self.assertRaises(SystemExit) as error:
                api.request("/v1/constellation/tools", "POST", {"requestId": "workflow_request_001"})
        self.assertEqual(send.call_count, 1)
        self.assertEqual(send.call_args.args[0].get_method(), "POST")
        self.assertNotIn(secret, str(error.exception))
        self.assertIn("Check the existing task", str(error.exception))

    def test_distinct_public_failures_never_repeat_paid_posts(self):
        for code, status, hint in (
            ("concurrency_limit", 429, "Wait for a job to finish"),
            ("rate_limit_exceeded", 429, "Too many requests"),
            ("moderation_unavailable", 503, "content check could not finish"),
            ("billing_sync_unavailable", 503, "balance could not be verified"),
        ):
            headers = {"Retry-After": "7"} if code == "rate_limit_exceeded" else {}
            detail = {"code": code, "active": 2, "limit": 2, "message": "private text", "param": "private",
                      "failure_subject": "private", "failure_reason": "private", "request_id": "task-1",
                      "status_url": "https://private.invalid", "debug": "private"}
            error = urllib.error.HTTPError(api.API_BASE, status, "private", headers,
                                           io.BytesIO(json.dumps({"error": detail}).encode()))
            with self.subTest(code=code), patch.object(api, "load_key", return_value="sk-cal-fixture"), \
                 patch.object(api.urllib.request, "urlopen", side_effect=error) as send:
                with self.assertRaises(SystemExit) as caught:
                    api.request("/v1/videos", "POST", {})
                self.assertEqual(send.call_count, 1)
                text = str(caught.exception)
                self.assertIn(f"[{code}]", text)
                self.assertIn(hint, text)
                self.assertNotIn("private", text)
                expected = {"request_id": "task-1"}
                if code == "concurrency_limit":
                    expected.update(active=2, limit=2)
                    self.assertNotIn("Retry-After", text)
                if code == "rate_limit_exceeded":
                    expected["retry_after"] = "7"
                self.assertEqual(json.loads(text.split(" Recovery: ")[1]), expected)

    def test_optional_counts_and_unknown_errors_are_safe(self):
        for active, limit, required in ((-1, 0, 1), (1.2, "4", False), (True, 2**53, 2**53)):
            error = {"code": "concurrency_limit", "active": active, "limit": limit, "required": required}
            text = api.api_error_message({"error": error}, 429)
            self.assertIn("Wait for a job", text)
            self.assertNotIn("Recovery", text)
        for required, hint in ((2, "Wait for enough jobs"), (4, "Reduce the number of shots")):
            error = {"code": "concurrency_limit", "active": 2, "limit": 3, "required": required}
            text = api.api_error_message({"error": error}, 429)
            self.assertIn(hint, text)
            self.assertIn(f'"required": {required}', text)
        for code in ("private_error", ["private"], None):
            error = {"code": code, "request_id": "sk-cal-secret", "message": "private text", "job_id": "../private"}
            text = api.api_error_message({"error": error}, 500, {"Retry-After": "private"})
            self.assertIn("Check recent tasks", text)
            self.assertNotRegex(text, "private|secret|Recovery")

    def test_malformed_response_does_not_echo_http_diagnostics(self):
        date = "Wed, 21 Oct 2015 07:28:00 GMT"
        error = urllib.error.HTTPError(api.API_BASE, 502, "private", {"X-Request-Id": "task-2", "Retry-After": date},
                                       io.BytesIO(b"<html>private</html>"))
        with patch.object(api, "load_key", return_value="sk-cal-fixture"), \
             patch.object(api.urllib.request, "urlopen", side_effect=error) as send:
            with self.assertRaises(SystemExit) as caught:
                api.request("/v1/videos", "POST", {})
        self.assertEqual(send.call_count, 1)
        self.assertNotIn("private", str(caught.exception))
        self.assertIn("task-2", str(caught.exception))
        self.assertIn(date, str(caught.exception))

    def test_upload_and_status_lookups_do_not_echo_free_form_messages(self):
        with patch.object(api, "load_key", return_value="sk-cal-fixture"), \
             patch.object(api.http.client, "HTTPSConnection") as connect:
            response = connect.return_value.getresponse.return_value
            response.status = 429
            response.headers = {"retry-after": "7"}
            response.read.return_value = b'{"error":{"code":"rate_limit_exceeded","message":"private"}}'
            with self.assertRaises(SystemExit) as caught:
                api.multipart_upload("/v1/media/references/upload", HELPER)
            self.assertIn('"retry_after": "7"', str(caught.exception))
            self.assertNotIn("private", str(caught.exception))
            self.assertEqual(connect.return_value.putrequest.call_count, 1)
        with patch.object(api, "load_key", return_value="sk-cal-fixture"), \
             patch.object(api.urllib.request, "urlopen") as send:
            send.return_value.__enter__.return_value.read.return_value = json.dumps({"job": {
                "status": "failed", "error_code": "moderation_unavailable", "error_message": "private text",
                "failure_reason": "private", "failure_subject": "private",
            }}).encode()
            job = api.wait_for_result("/v1/videos/v", "job")["job"]
            self.assertEqual(job["status"], "failed")
            self.assertIn("content check", job["error_message"])
            self.assertNotIn("private", json.dumps(job))
            self.assertEqual(send.call_count, 1)

    def test_http_error_redacts_server_echo_of_key(self):
        secret = "sk-cal-server_echo_key"
        error = urllib.error.HTTPError("https://api.callirra.com", 500, "failed", {},
                                      io.BytesIO(json.dumps({"error": {"message": secret}}).encode()))
        with patch.object(api, "load_key", return_value=secret), \
             patch.object(api.urllib.request, "urlopen", side_effect=error) as send:
            with self.assertRaises(SystemExit) as caught:
                api.request("/v1/images/generations", "POST", {})
        self.assertEqual(send.call_count, 1)
        self.assertNotIn(secret, str(caught.exception))

    def test_modern_result_preserves_endpoint_units(self):
        args = argparse.Namespace(command="images", action="get", input=None, query=None,
                                  take=None, cursor=None, before=None, id="job1", request_id=None,
                                  wait=False, timeout_seconds=900, interval_seconds=3)
        result = {"job": {"id": "job1", "creditsConsumed": 0.01}}
        out = io.StringIO()
        with patch.object(api, "request", return_value=result), redirect_stdout(out):
            api.run_operation(args)
        self.assertEqual(json.loads(out.getvalue()), result)

    def test_recovery_id_is_printed_before_submission(self):
        args = argparse.Namespace(command="workflow", action="run", input=None, query=None,
                                  take=None, cursor=None, before=None, id="project1", request_id="workflow_request_001",
                                  wait=False, timeout_seconds=900, interval_seconds=3)
        err, out = io.StringIO(), io.StringIO()

        def submit(*unused, **kwargs):
            self.assertIn("workflow_request_001", err.getvalue())
            return {"run": {"id": "run1", "status": "queued"}}

        with patch.object(api, "request", side_effect=submit), redirect_stderr(err), redirect_stdout(out):
            api.run_operation(args)

    def test_offline_resources_need_no_key(self):
        with patch.object(api, "load_key", side_effect=AssertionError("Offline access requested a key")), \
             redirect_stdout(io.StringIO()):
            api.run_recipes(argparse.Namespace(category=None, scene=None, limit=1))
            api.run_scenes(argparse.Namespace(slug=None))
            api.run_creative(argparse.Namespace(full=False))


if __name__ == "__main__":
    unittest.main()
