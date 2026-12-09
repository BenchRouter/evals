import json
import os
import unittest
from unittest import mock

from runner import openrouter_client as oc


class FakeResp:
    def __init__(self, body):
        self.body = body

    def read(self):
        return json.dumps(self.body).encode()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class CallSiteTest(unittest.TestCase):
    def _call(self, base_url, **kw):
        seen = {}

        def fake_urlopen(req, timeout=None):
            seen["url"] = req.full_url
            seen["auth"] = req.get_header("Authorization")
            seen["body"] = json.loads(req.data)
            return FakeResp({"model": "served/model", "choices": [{"message": {"content": "ok"}, "finish_reason": "stop"}], "usage": {}})

        with mock.patch.dict(os.environ, {"BENCHROUTER_API_KEY": "test-br", "OPENROUTER_API_KEY": "test-or"}, clear=False), \
                mock.patch("urllib.request.urlopen", fake_urlopen):
            client = oc.OpenRouterClient(base_url=base_url)
            client.chat_completions([{"role": "user", "content": "hi"}], **kw)
        return client, seen

    def test_activated_sends_unprefixed_route_as_model(self):
        client, seen = self._call("https://api.benchrouter.com/v1", route="benchrouter-task-complexity-benchmark/json-field-extract")
        self.assertTrue(client.activated)
        self.assertEqual(seen["url"], "https://api.benchrouter.com/v1/chat/completions")
        self.assertEqual(seen["auth"], "Bearer test-br")
        self.assertEqual(seen["body"]["model"], "benchrouter-task-complexity-benchmark/json-field-extract")
        self.assertNotIn("route", seen["body"])
        self.assertIs(seen["body"]["stream"], False)

    def test_direct_mode_sends_incumbent(self):
        _, seen = self._call("https://openrouter.ai/api/v1")
        self.assertEqual(seen["auth"], "Bearer test-or")
        self.assertEqual(seen["body"]["model"], "x-ai/grok-4.6")

    def test_default_base_url_is_benchrouter(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("OPENROUTER_BASE_URL", None)
            with mock.patch.object(oc, "load_env", lambda: None):
                self.assertEqual(oc.OpenRouterClient().base_url, "https://api.benchrouter.com/v1")


if __name__ == "__main__":
    unittest.main()
