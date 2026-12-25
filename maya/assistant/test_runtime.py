"""Tests for the universal assistant runtime; all adapters are deterministic fakes."""
import unittest
from unittest.mock import patch

from maya.assistant.contracts import RequestContext, RequestEnvelope, RequestKind
from maya.assistant.router import classify_request
from maya.assistant.runtime import AssistantRuntime, RuntimeLimits


class RuntimeTests(unittest.TestCase):
    def test_request_validation(self):
        with self.assertRaises(ValueError):
            RequestEnvelope(" ")
        with self.assertRaises(ValueError):
            RequestEnvelope("x" * 100_001)

    def test_router_is_conservative(self):
        request = RequestEnvelope("Explain how React state works")
        self.assertEqual(classify_request(request).kind, RequestKind.CONVERSATION)
        research = RequestEnvelope("Research the latest React release")
        self.assertEqual(classify_request(research).kind, RequestKind.RESEARCH)

    def test_tool_loop_and_duplicate_suppression(self):
        replies = iter([
            {"text": "I will check.", "calls": [
                {"id": "1", "name": "lookup", "args": {"q": "x"}}]},
            {"text": "The result is ready.", "calls": [
                {"id": "2", "name": "lookup", "args": {"q": "x"}}]},
            {"text": "Final answer.", "calls": []},
        ])
        executions = []
        runtime = AssistantRuntime(lambda *_: next(replies),
                                   lambda n, a, c: executions.append((n, a)) or "found")
        result = runtime.run(RequestEnvelope("Look this up", RequestContext(origin="test")),
                             declarations=[{"name": "lookup"}], context={})
        self.assertEqual(result.text, "Final answer.")
        self.assertEqual(len(executions), 1)
        self.assertEqual(result.tool_calls, 1)


    def test_cloud_brain_preserves_public_return_contract(self):
        from maya.cloud import Brain

        class FakeTools:
            def declarations(self, _ctx):
                return [{"name": "lookup"}]
            def execute(self, name, args, context):
                return "cloud-result"

        brain = Brain(FakeTools(), lambda _message: None)
        replies = iter([
            {"text": "Checking.", "calls": [{"id": "c1", "name": "lookup", "args": {"q": "x"}}]},
            {"text": "Here is the answer.", "calls": []},
        ])
        brain._ask = lambda *_args: next(replies)
        with patch("maya.cloud.build_system_prompt", return_value="test-system"):
            answer, turns = brain.run([], "Look this up", ctx={"origin": "telegram"})
        self.assertEqual(answer, "Here is the answer.")
        self.assertEqual(turns[-1]["role"], "model")
        self.assertTrue(any(t.get("role") == "tool" for t in turns))

    def test_authorization_hook_blocks_tool_before_execution(self):
        replies = iter([
            {"text": "", "calls": [{"id": "1", "name": "delete_file", "args": {"path": "x"}}]},
            {"text": "The action was blocked.", "calls": []},
        ])
        executed = []
        runtime = AssistantRuntime(lambda *_: next(replies),
                                   lambda *args: executed.append(args) or "done",
                                   authorize=lambda *_: (False, "approval required"))
        result = runtime.run(RequestEnvelope("Delete a file"), declarations=[{"name": "delete_file"}])
        self.assertEqual(executed, [])
        self.assertEqual(result.tool_errors, 1)
        tool_turn = next(t for t in result.turns if t.get("role") == "tool")
        self.assertIn("approval required", tool_turn["results"][0]["result"])

    def test_round_limit_forces_final_without_tools(self):
        offered = []
        def ask(_system, _turns, declarations):
            offered.append(declarations)
            return {"text": "Working", "calls": [{"id": "1", "name": "x", "args": {}}]}
        runtime = AssistantRuntime(ask, lambda *_: "ok", limits=RuntimeLimits(max_rounds=1))
        result = runtime.run(RequestEnvelope("Do a task"), declarations=[{"name": "x"}])
        self.assertEqual(result.status, "completed")
        self.assertEqual(offered[-1], None)
        self.assertEqual(result.tool_calls, 1)


if __name__ == "__main__":
    unittest.main()
