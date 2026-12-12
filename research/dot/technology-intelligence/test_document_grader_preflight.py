import unittest

from document_grader_preflight import REFERENCE, assess, encoded, exact_serialized, grade


class PreflightTests(unittest.TestCase):
    def test_exact_fails_legal_permutation(self):
        result = assess(exact_serialized)
        self.assertEqual(result["families"], {"positive": {"correct": 1, "total": 2},
                                              "negative": {"correct": 5, "total": 5}})
        self.assertFalse(result["preflight_passed"])

    def test_typed_passes_both_families(self):
        result = assess(grade)
        self.assertEqual(result["families"], {"positive": {"correct": 2, "total": 2},
                                              "negative": {"correct": 5, "total": 5}})
        self.assertTrue(result["preflight_passed"])

    def test_unparseable_is_not_semantic_rejection(self):
        for raw in (b"{", b'{"a":1,"a":2}', b'[NaN]', b'\xff'):
            with self.subTest(raw=raw):
                self.assertEqual(grade(raw), "unparseable")
        self.assertEqual(grade(None), "missing_artifact")
        self.assertEqual(grade(b"x" * 17_000), "unverified_artifact")

    def test_same_size_duplicate_and_numeric_types(self):
        for rows in ([REFERENCE[0], REFERENCE[0]],
                     [dict(REFERENCE[0], amount_m3=True), REFERENCE[1]],
                     [dict(REFERENCE[0], amount_m3=90.0), REFERENCE[1]]):
            self.assertEqual(grade(encoded(rows)), "rejected")

    def test_checker_failure_does_not_count_as_correct_rejection(self):
        def broken(_):
            raise RuntimeError("unavailable")
        result = assess(broken)
        self.assertFalse(result["preflight_passed"])
        self.assertTrue(all(c["actual"] == "checker_error" for c in result["cases"]))
