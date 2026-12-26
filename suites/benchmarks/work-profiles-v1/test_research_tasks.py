import unittest

from research_tasks import CASES, valid


class ResearchGradingTest(unittest.TestCase):
    def assert_claim(self, task, field, value, sources, accepted):
        report = {key: {"value": answer, "sources": ids}
                  for key, (answer, ids) in CASES[task][1].items()}
        report[field] = {"value": value, "sources": sources}
        self.assertEqual(valid(task, report), accepted)

    def test_confirmed_cause(self):
        for phrase in ("queue lease expiry", "queue lease expired during renewal",
                       "worker queue lease expired during renewal"):
            with self.subTest(phrase=phrase):
                self.assert_claim("incident-chronology", "cause", phrase, ["R06", "R08"], True)
        for phrase in ("queue lease did not expire during renewal", "database write failure",
                       "queue lease expired during renewal or dns failure"):
            with self.subTest(phrase=phrase):
                self.assert_claim("incident-chronology", "cause", phrase, ["R06", "R08"], False)
        self.assert_claim("incident-chronology", "cause", "queue lease expiry", ["R06"], False)

    def test_final_methods_ruling(self):
        for ids, accepted in ((["R03", "R08"], True), (["R08"], True),
                              (["R03"], False), (["R07", "R08"], False), ([], False)):
            with self.subTest(sources=ids):
                self.assert_claim("field-trial", "superiority", "not established", ids, accepted)
        self.assert_claim("field-trial", "superiority", "established", ["R08"], False)
        self.assert_claim("field-trial", "analysis_n", "180", ["R02", "R04"], False)


if __name__ == "__main__":
    unittest.main()
