"""Non-streaming provider evidence must reflect the actual server response."""
from dataclasses import replace

from apex.errors import ModelProviderError
from apex.models.model import GenerationRequest
from apex.models.ollama import OllamaProvider
from apex.obs.status import DataStatus
from tests.test_models_ollama import _FakeOllamaTestCase, an_endpoint


class TestCompletionIntegrity(_FakeOllamaTestCase):
    def generate(self):
        endpoint = an_endpoint(self.url)
        return OllamaProvider(endpoint).generate(GenerationRequest(endpoint, "fixture"))

    def test_missing_identity_is_never_fabricated(self):
        del self.server.generate_response["model"]
        with self.assertRaises(ModelProviderError):
            self.generate()

    def test_incomplete_or_invalid_payload(self):
        for response in ([1], {"model": "x", "done": False, "response": "42"},
                         {"model": "x", "done": True, "response": 42}):
            self.server.generate_response = response
            with self.subTest(response=response), self.assertRaises(ModelProviderError):
                self.generate()

    def test_invalid_token_counts_unknown(self):
        self.server.generate_response.update(prompt_eval_count=True, eval_count=-1)
        value = self.generate()
        self.assertEqual(value.tokens_prompt.status, DataStatus.UNKNOWN)
        self.assertEqual(value.tokens_completion.status, DataStatus.UNKNOWN)

    def test_differing_identity_not_substituted(self):
        self.server.generate_response["model"] = "actual-model"
        self.assertEqual(self.generate().model_used, "actual-model")

    def test_request_endpoint_mismatch(self):
        endpoint = an_endpoint(self.url)
        with self.assertRaises(ModelProviderError):
            OllamaProvider(endpoint).generate(GenerationRequest(replace(endpoint, served_model="other"), "fixture"))

    def test_invalid_tags_not_available(self):
        self.server.tags = None
        self.assertFalse(OllamaProvider(an_endpoint(self.url)).detect().is_available)
