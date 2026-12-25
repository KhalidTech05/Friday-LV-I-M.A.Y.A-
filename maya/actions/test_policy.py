import unittest
from maya.actions.policy import ActionPolicy, ActionRule, ActionDispatcher, Risk, TrustedActionContext

class PolicyTests(unittest.TestCase):
    def test_unknown_action_denied(self):
        d=ActionPolicy().evaluate("delete", TrustedActionContext())
        self.assertFalse(d.allowed)
    def test_permission_required(self):
        p=ActionPolicy([ActionRule("read_file", "files:read")])
        self.assertFalse(p.evaluate("read_file", TrustedActionContext()).allowed)
        self.assertTrue(p.evaluate("read_file", TrustedActionContext(frozenset({"files:read"}))).allowed)
    def test_model_cannot_self_approve(self):
        p=ActionPolicy([ActionRule("send", "messages:send", Risk.EXTERNAL, True)])
        d=p.evaluate("send", TrustedActionContext(frozenset({"messages:send"})))
        self.assertFalse(d.allowed); self.assertTrue(d.approval_required)
    def test_dispatch_uses_trusted_approval(self):
        p=ActionPolicy([ActionRule("send", "messages:send", Risk.EXTERNAL, True)])
        d=ActionDispatcher(p, {"send": lambda a: a["text"]}, approval=lambda n,a: True)
        self.assertEqual(d.execute("send", {"text":"hi"}, TrustedActionContext(frozenset({"messages:send"}))), "hi")
    def test_denied_action_never_runs(self):
        called=[]; p=ActionPolicy([ActionRule("wipe", "system:admin", Risk.IRREVERSIBLE, True)])
        d=ActionDispatcher(p, {"wipe": lambda a: called.append(1)}, approval=lambda *_: True)
        with self.assertRaises(PermissionError): d.execute("wipe", {}, TrustedActionContext())
        self.assertEqual(called, [])

if __name__ == "__main__": unittest.main()
