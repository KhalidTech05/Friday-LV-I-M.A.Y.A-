import unittest
from maya.modeling.router import ModelCandidate, ModelRouter, candidates_from_registry

class RouterTests(unittest.TestCase):
    def setUp(self):
        self.local = ModelCandidate("ollama", "qwen", frozenset({"chat"}), True, 1, 0.0, 8192)
        self.cloud = ModelCandidate("gemini", "flash", frozenset({"chat", "vision"}), False, 2, 0.1, 100000)
        self.r = ModelRouter(failure_threshold=1, cooldown=20, clock=lambda: 100.0)
    def test_capability_filter(self):
        self.assertEqual(self.r.choose([self.local, self.cloud], required={"vision"}).candidate, self.cloud)
    def test_local_preference(self):
        self.assertTrue(self.r.choose([self.cloud, self.local], prefer_local=True).candidate.local)
    def test_fallback_and_health(self):
        result, route = self.r.run([self.local, self.cloud], lambda c: (_ for _ in ()).throw(ValueError()) if c.local else "ok", max_attempts=2, prefer_local=True)
        self.assertEqual(result, "ok")
        self.assertEqual(route.candidate.provider_id, "gemini")
        self.assertTrue(self.r.health(self.local)["open"])
    def test_registry_adapter_expands_catalog(self):
        class FakeRegistry:
            @staticmethod
            def discover(kind):
                return [{"id":"compat", "kind":"llm", "caps":{"tools":True},
                         "catalog":[{"id":"ollama", "local":True, "values":{}},
                                    {"id":"hosted", "local":False, "values":{}}]}]
        candidates = candidates_from_registry(FakeRegistry, {
            "compat@ollama":{"model":"qwen"}, "compat@hosted":{"model":"hosted-model"}})
        self.assertEqual(len(candidates), 2)
        self.assertTrue(next(c for c in candidates if c.provider_id.endswith("ollama")).local)
        self.assertIn("tools", next(c for c in candidates if c.provider_id.endswith("hosted")).capabilities)

    def test_no_match(self):
        with self.assertRaises(LookupError): self.r.choose([self.local], required={"vision"})
    def test_success_resets_breaker(self):
        self.r.record_failure(self.local, "offline")
        self.r.record_success(self.local)
        self.assertFalse(self.r.health(self.local)["open"])

if __name__ == "__main__": unittest.main()
