import json
import os
import unittest
from unittest.mock import patch

import httpx
from openai import AuthenticationError, OpenAI

from engine.sim.llm_client import chat_session


class ProviderRoutingTests(unittest.TestCase):
    def setUp(self):
        self.requests = []
        self.groq_status = 429
        self.enterContext(patch.dict(os.environ, {
            "GROQ_API_KEY": "groq-test",
            "OPENROUTER_API_KEY": "openrouter-test",
        }, clear=True))
        self.enterContext(patch("engine.sim.llm_client.OpenAI", side_effect=self.client))

    def client(self, **kwargs):
        http_client = httpx.Client(transport=httpx.MockTransport(self.respond))
        self.addCleanup(http_client.close)
        return OpenAI(http_client=http_client, **kwargs)

    def respond(self, request):
        self.requests.append(request)
        if request.url.host == "api.groq.com" and self.groq_status != 200:
            return httpx.Response(self.groq_status, json={"error": {"message": "Test error"}})
        return httpx.Response(200, json={
            "id": "test-response",
            "model": json.loads(request.content)["model"],
            "choices": [{"message": {"content": '{"ok":true}', "role": "assistant"}, "finish_reason": "stop"}],
        })

    def test_rate_limit_switches_to_openrouter_for_the_rest_of_the_session(self):
        session = chat_session(timeout=1)
        messages = [{"role": "user", "content": "Return JSON"}]
        session.complete(messages, temperature=0, json_object=True)
        session.complete(messages, temperature=0)

        self.assertEqual([r.url.host for r in self.requests], ["api.groq.com", "openrouter.ai", "openrouter.ai"])
        self.assertEqual([r.headers["Authorization"] for r in self.requests],
                         ["Bearer groq-test", "Bearer openrouter-test", "Bearer openrouter-test"])
        request = json.loads(self.requests[1].content)
        self.assertEqual(request["model"], "openrouter/free")
        self.assertEqual(request["provider"], {"require_parameters": True})
        self.assertEqual(request["response_format"], {"type": "json_object"})

    def test_groq_success_uses_only_groq(self):
        self.groq_status = 200
        chat_session(timeout=1).complete([{"role": "user", "content": "Hello"}], temperature=0)
        self.assertEqual([r.url.host for r in self.requests], ["api.groq.com"])

    def test_explicit_openrouter_mode_bypasses_groq(self):
        with patch.dict(os.environ, {"LLM_PROVIDER": "openrouter", "OPENROUTER_MODEL": "example/model:free"}):
            chat_session(timeout=1).complete([{"role": "user", "content": "Hello"}], temperature=0)
        self.assertEqual([r.url.host for r in self.requests], ["openrouter.ai"])
        self.assertEqual(json.loads(self.requests[0].content)["model"], "example/model:free")

    def test_invalid_groq_credentials_do_not_trigger_fallback(self):
        self.groq_status = 401
        with self.assertRaises(AuthenticationError):
            chat_session(timeout=1).complete([{"role": "user", "content": "Hello"}], temperature=0)
        self.assertEqual([r.url.host for r in self.requests], ["api.groq.com"])

    def test_no_credentials_allow_non_ai_fallback(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertIsNone(chat_session(timeout=1))
