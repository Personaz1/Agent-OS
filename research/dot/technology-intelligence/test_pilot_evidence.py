from itertools import product
import unittest

from pilot_evidence import compare

S = {"P": "accepted", "F": "rejected", "B": "blocked", "U": "unverified"}


def rows(labels):
    return [{"task_id": str(i), "outcome": S[x]} for i, x in enumerate(labels)]


def score(a, b):
    return compare(rows(a), rows(b), map(str, range(len(a))))


class EvidenceTest(unittest.TestCase):
    def test_twelve_pairs_all_completions(self):
        a, b = "PPPPUUUUFFBB", "PPPUPFFFPFBB"
        result = score(a, b)
        values = []
        for bits in product((0, 1), repeat=(a + b).count("U")):
            it = iter(bits)
            counts = [sum(next(it) if x == "U" else x == "P" for x in labels)
                      for labels in (a, b)]
            values.append(counts[1] - counts[0])
        self.assertEqual(len(values), 32)
        self.assertEqual(result["possible_paired_minus_single_counts"],
                         [min(values), max(values)])
        self.assertEqual([min(values), max(values)], [-3, 2])
        self.assertEqual(result["strict_paired_minus_single"], 1)
        self.assertEqual(result["single"]["possible_correct_counts"], [4, 8])
        self.assertEqual(result["paired"]["possible_correct_counts"], [5, 6])

    def test_all_known(self):
        self.assertEqual(score("FP", "PP")["possible_paired_minus_single_counts"], [1, 1])

    def test_both_unknown(self):
        self.assertEqual(score("U", "U")["possible_paired_minus_single_counts"], [-1, 1])

    def test_blocks_are_not_unknown(self):
        self.assertEqual(score("B", "B")["possible_paired_minus_single_counts"], [0, 0])

    def test_panel_validation(self):
        for args in [(rows("P"), rows(""), ["0"]), ([], [], []),
                     (rows("P") * 2, rows("P"), ["0"]),
                     (rows("P"), rows("P"), ["other"])]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                compare(*args)
