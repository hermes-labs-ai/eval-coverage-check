import unittest

from examples.skill_contrast import CASES, SKILL, evaluate


class SkillContrast(unittest.TestCase):
    def test_omitted_case_and_wrong_answer_differ(self):
        results = {"clean": (0, "PASS", False, ()), "retry": (1, "FAIL", False, ("H2",))}
        missing = evaluate("demo", results)
        self.assertEqual(missing["status"], "incomplete")
        self.assertEqual(missing["planned_cases"], 3)
        results["missing_colon"] = results["clean"]
        wrong = evaluate("demo", results)
        self.assertEqual(wrong["status"], "complete")
        self.assertEqual(wrong["states"]["fail"], 1)
        results["missing_colon"] = (1, "ERROR", True, ())
        correct = evaluate("demo", results)
        self.assertEqual(correct["states"]["pass"], 3)
        self.assertEqual(correct["score_without_error_cases"], 3)

    def test_only_one_colon_changes(self):
        self.assertEqual(CASES["missing_colon"].replace("name ", "name: ", 1), SKILL)
        self.assertEqual(len(SKILL) - len(CASES["missing_colon"]), 1)
