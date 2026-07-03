import unittest

from scripts.doctor import CheckResult, check_python_version, summarize_results


class DoctorTest(unittest.TestCase):
    def test_python_version_check_returns_structured_result(self):
        result = check_python_version((3, 13))

        self.assertIsInstance(result, CheckResult)
        self.assertEqual(result.name, "python")
        self.assertTrue(result.ok)

    def test_summary_fails_when_required_check_fails(self):
        results = [
            CheckResult("required", False, "missing", required=True),
            CheckResult("optional", False, "missing", required=False),
        ]

        self.assertEqual(summarize_results(results), 1)


if __name__ == "__main__":
    unittest.main()
