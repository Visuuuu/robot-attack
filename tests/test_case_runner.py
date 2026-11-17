import unittest

from run_cases import run_one, run_all, test_random_seeds


class TestCaseRunner(unittest.TestCase):

    def test_case_a(self):
        result = run_one("A")
        self.assertTrue(result["success"])
        self.assertEqual(result["moves"], 20)

    def test_case_b(self):
        result = run_one("B")
        self.assertTrue(result["success"])

    def test_case_c_fixed_seed(self):
        result = run_one("C", seed=17)
        self.assertTrue(result["success"])

    def test_case_d_restricted(self):
        result = run_one("D")
        self.assertTrue(result["success"])
        self.assertEqual(result["status"], "RESTRICTED_PASS")
        self.assertIn("note", result)

    def test_all_four(self):
        results = run_all()
        self.assertEqual([r["case"] for r in results], ["A", "B", "C", "D"])

    def test_random_trial_failures_are_recorded(self):
        results = test_random_seeds(10)
        self.assertEqual(len(results), 10)
        self.assertTrue(all("status" in item for item in results))
        self.assertTrue(any(not item["success"] for item in results))


if __name__ == "__main__":
    unittest.main()
