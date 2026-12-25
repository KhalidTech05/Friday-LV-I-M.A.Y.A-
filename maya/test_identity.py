import unittest
from maya.identity import ASSISTANT_NAME, PROJECT_NAME, assistant_name, identity_prompt

class IdentityTests(unittest.TestCase):
    def test_canonical_name_is_maya(self):
        self.assertEqual(ASSISTANT_NAME, "MAYA")
        self.assertEqual(assistant_name("MAYA"), "MAYA")

    def test_project_folder_name_is_preserved(self):
        self.assertEqual(PROJECT_NAME, "Maya")

    def test_personality_is_feminine_and_general_purpose(self):
        prompt = identity_prompt().lower()
        self.assertIn("feminine persona", prompt)
        self.assertIn("every legitimate user request", prompt)
        self.assertIn("emotional support", prompt)

    def test_agents_are_internal_capabilities(self):
        prompt = identity_prompt().lower()
        self.assertIn("internal capabilities", prompt)
        self.assertIn("specialist agents are internal capabilities", prompt)

if __name__ == "__main__":
    unittest.main()
