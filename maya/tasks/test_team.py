"""Deterministic tests for bounded multi-agent collaboration."""
import json
import tempfile
import threading
import unittest
from pathlib import Path

from maya.tasks.engine import TaskEngine
from maya.tasks.team import TeamRunner, _json_object


class FakeTools:
    def __init__(self, task, *_args, **_kwargs):
        self.workdir = Path(tempfile.mkdtemp())
    def declarations(self):
        return []
    def execute(self, name, args):
        raise AssertionError("no tools expected in this test")


class TeamRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.root = root
        self.profiles = Path(__file__).resolve().parents[2] / "agents"
        self.replies = []
        self.lock = threading.Lock()

        def ask(system, turns, declarations):
            low = system.lower()
            if "internal task planner" in low:
                return {"text": json.dumps({"tasks": [
                    {"agent": "general", "task": "Prepare implementation outline"},
                    {"agent": "researcher", "task": "Check technical constraints"}]}) , "calls": []}
            if "independent reviewer" in low:
                return {"text": "Reviewed synthesis: both specialist findings are combined.", "calls": []}
            role = "general" if "general assistant" in low else "researcher"
            with self.lock:
                self.replies.append(role)
            return {"text": f"{role} findings", "calls": []}

        self.engine = TaskEngine(root / "tasks", root / "reports", [self.profiles],
                                 ask_fn=ask, tools_factory=FakeTools,
                                 autostart=False, log=lambda *_: None)

    def tearDown(self):
        self.engine.shutdown()
        self.temp.cleanup()

    def test_team_profile_is_available(self):
        self.assertIn("team", self.engine.agents())
        self.assertEqual(self.engine.agents()["team"].mode, "team")

    def test_team_runs_two_workers_and_synthesises(self):
        task = self.engine.start("Build a robust assistant architecture", agent="team")
        flags = {"cancel": False, "finish": False, "halt": False}
        TeamRunner(self.engine, task["id"], flags, self.engine._ask,
                   self.engine.agents()["team"]).run()
        finished = self.engine.get(task["id"])
        self.assertEqual(finished["status"], "done")
        self.assertIn("Reviewed synthesis", finished["result"])
        self.assertEqual(set(self.replies), {"general", "researcher"})
        self.assertEqual(len(finished["team"]["results"]), 2)
        self.assertGreaterEqual(finished["used"]["rounds"], 4)
        self.assertGreaterEqual(finished["used"]["seconds"], 0)


    def test_agent_memory_tool_uses_isolated_policy(self):
        from unittest.mock import patch
        from maya.tasks.tools import TaskTools
        captured = {}
        def search(query, policy, limit=8):
            captured["scopes"] = policy.readable_scopes
            return "scoped-memory"
        tools = TaskTools(self.root / "agent-work", ["recall_memory"],
                          log=lambda *_: None, agent_name="researcher")
        with patch("memory.memory_manager.search_memory_for", side_effect=search):
            self.assertEqual(tools.execute("recall_memory", {"query": "project"}), "scoped-memory")
        self.assertEqual(captured["scopes"], frozenset({"shared", "agent:researcher"}))

    def test_task_engine_routes_team_profile_to_team_runner(self):
        task = self.engine.start("Run a small collaborative task", agent="team")
        flags = {"cancel": False, "finish": False, "halt": False}
        self.engine._flags[task["id"]] = flags
        try:
            self.engine._run(task["id"])
        finally:
            self.engine._flags.pop(task["id"], None)
        self.assertEqual(self.engine.get(task["id"])["status"], "done")

    def test_planner_json_extraction(self):
        self.assertEqual(_json_object('```json\n{"tasks": []}\n```'), {"tasks": []})
        with self.assertRaises(ValueError):
            _json_object("not json")

    def test_team_plan_rejects_unknown_profiles(self):
        task = self.engine.start("test", agent="team")
        runner = TeamRunner(self.engine, task["id"],
                            {"cancel": False, "finish": False, "halt": False},
                            self.engine._ask, self.engine.agents()["team"])
        profiles = self.engine.agents()
        runner.ask = lambda *_: {"text": '{"tasks":[{"agent":"missing","task":"x"}]}', "calls": []}
        with self.assertRaises(ValueError):
            runner._plan(task, profiles)


if __name__ == "__main__":
    unittest.main()
