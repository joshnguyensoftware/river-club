import unittest
from itertools import combinations
from random import Random

from cards import DECK, best_five, describe, evaluate


def score(hand):
    return evaluate(hand.split())


class CardTests(unittest.TestCase):
    def test_deck(self):
        self.assertIsInstance(DECK, tuple)
        self.assertCountEqual(DECK, [r + s for r in "23456789TJQKA" for s in "cdhs"])

    def test_scores_and_descriptions(self):
        cases = [
            ("As Kd Jc 8s 6h 3c 2d", (0, 14, 13, 11, 8, 6), "Ace high"),
            ("As Ad Kc Qs 7h 4d", (1, 14, 13, 12, 7), "Pair of aces"),
            ("Kh Ks 6c 6d As", (2, 13, 6, 14), "Two pair, kings and sixes"),
            ("5s 5h 5d 8c 9c As 2s", (3, 5, 14, 9), "Three of a kind, fives"),
            ("9s Td Qc Jh Kc", (4, 13), "Straight, king high"),
            ("2s 4s Qs Ks 6s 9s As", (5, 14, 13, 12, 9, 6), "Flush, ace high"),
            ("6s 6c 6h Ad Ah", (6, 6, 14), "Full house, sixes over aces"),
            ("9s 9c 9h 9d Ac", (7, 9, 14), "Four of a kind, nines"),
            ("Ac 2c 3c 4c 5c 6d", (8, 5), "Straight flush, five high"),
            ("Td Jd Qd Kd Ad 9d", (8, 14), "Royal flush"),
        ]
        for hand, expected, label in cases:
            with self.subTest(hand=hand):
                self.assertEqual(score(hand), expected)
                self.assertEqual(describe(expected), label)

    def test_straights(self):
        self.assertEqual(score("As 5c 4h 3d 2s Kd 8h"), (4, 5))
        self.assertEqual(score("As 5c 4h 3d 2s 6d 6h"), (4, 6))
        self.assertEqual(score("2s 3c 4h 5d 6s 7d 8h"), (4, 8))
        self.assertEqual(score("Ks As 2c 3d 4h")[0], 0)
        # A straight and a flush need not make a straight flush.
        self.assertEqual(score("Ah Kh 9h 8h 7h 6s 5s"), (5, 14, 13, 9, 8, 7))
        self.assertEqual(score("Ah Kh 9h 8h 7h 6h 5h"), (8, 9))

    def test_multiple_sets_and_pairs(self):
        self.assertEqual(score("7h 7s 7d 8h 8d 8s Ac"), (6, 8, 7))
        self.assertEqual(score("7h 7s 7d 8h 8d As Ac"), (6, 7, 14))
        self.assertEqual(score("7h 7s 8h 8d As Ac 2c"), (2, 14, 8, 7))
        self.assertEqual(score("7h 7s 8h 8d Ks Kc Ac"), (2, 13, 8, 14))
        self.assertEqual(score("7h 7s 7d 7c 8d 8s Ac"), (7, 7, 14))

    def test_tiebreakers(self):
        for winner, loser in [
            ("Ad Ac Kd Qc 8s", "Ad Ac Kd Qc 7s"),
            ("Ad Ac Kd Qc 8s", "Ad Ac Kd Js Ts"),
            ("Ad Ac 2d 2c 8s", "Kd Kc Qd Qc As"),
            ("Ad Ac 2d 2c 8s", "Ad Ac 2d 2c 7s"),
            ("Td Tc Th 4c 3s", "9d 9c 9h As Ks"),
            ("Ah Jh 9h 8h 4h", "As Js 9s 8s 3s"),
            ("4d 4c 4h 2s 2d", "3d 3c 3h As Ad"),
            ("4d 4c 4h 3s 3d", "4d 4c 4h 2s 2d"),
            ("4d 4c 4h 4s Ad", "4d 4c 4h 4s Kd"),
        ]:
            with self.subTest(winner=winner, loser=loser):
                self.assertGreater(score(winner), score(loser))

    def test_split_pot(self):
        board = "Ah Ad Kc Qs Th"
        self.assertEqual(score(board + " 2c 3d"), score(board + " 8h 9d"))
        self.assertEqual(score("As Kc Qs Td 8d"), score("Ac Kd Qh Ts 8c"))

    def test_matches_best_five_card_subset(self):
        rng = Random(42)
        for size in (6, 7):
            for _ in range(250):
                hand = rng.sample(DECK, size)
                expected = max(map(evaluate, combinations(hand, 5)))
                self.assertEqual(evaluate(hand), expected, hand)

    def test_best_five_picks_the_scoring_cards(self):
        score, five = best_five("As Kd Jc 8s 6h 3c 2d".split())
        self.assertEqual(score, evaluate("As Kd Jc 8s 6h 3c 2d".split()))
        self.assertEqual(five, ["As", "Kd", "Jc", "8s", "6h"])
        score, five = best_five("Ah Kh 9h 8h 7h 6s 5s".split())
        self.assertEqual(describe(score), "Flush, ace high")
        self.assertEqual(five, ["Ah", "Kh", "9h", "8h", "7h"])
        with self.assertRaises(ValueError):
            best_five(["As", "Kd"])

    def test_invalid_hands(self):
        for hand in ["As Kd Qh Jc", "As Kd Qh Jc Ts 9d 8h 7c", "As As Kd Qh Jc",
                     "As Kd Qh Jc 10s", "As Kd Qh Jc Tx"]:
            with self.subTest(hand=hand), self.assertRaises(ValueError):
                score(hand)


if __name__ == "__main__":
    unittest.main()
