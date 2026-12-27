import random
import unittest

from bots import choose
from cards import DECK


def decide(**changes):
    state = dict(hole=["As", "Ac"], board=[], opponents=3, pot=75,
                 call=30, current=30, minimum=50, maximum=300, blind=10,
                 style=1, rng=random.Random(42))
    state.update(changes)
    return choose(**state)


class BotTests(unittest.TestCase):
    def test_legal_actions_on_every_street(self):
        rng = random.Random(99)
        for style in range(1, 6):
            for street in (0, 3, 4, 5):
                for call, minimum, maximum in (
                    (0, 10, 150), (30, 60, 150), (30, 45, 45), (15, None, 15)
                ):
                    with self.subTest(style=style, street=street, call=call, minimum=minimum):
                        cards = rng.sample(DECK, street + 2)
                        hole, board = cards[:2], cards[2:]
                        action, amount = decide(
                            hole=hole, board=board, opponents=style, style=style,
                            current=30 if call else 0, call=call, minimum=minimum,
                            maximum=maximum, rng=rng,
                        )
                        self.assertEqual(hole + board, cards)
                        if action == "raise":
                            self.assertIsNotNone(minimum)
                            self.assertIsInstance(amount, int)
                            self.assertTrue(minimum <= amount <= maximum)
                        else:
                            self.assertIn(action, ("call", "fold") if call else ("call",))
                            self.assertEqual(amount, 0)

    def test_preflop_selection(self):
        for style in range(1, 6):
            self.assertEqual(decide(style=style)[0], "raise")
            self.assertEqual(decide(style=style, hole=["7h", "2s"]), ("fold", 0))

    def test_raise_to_total_and_short_all_in(self):
        self.assertEqual(decide(minimum=45, maximum=45), ("raise", 45))
        self.assertEqual(decide(minimum=None), ("call", 0))
        self.assertEqual(decide(call=0, minimum=None, hole=["7h", "2s"]), ("call", 0))

    def test_style_changes_marginal_decision(self):
        state = dict(hole=["Kh", "9d"], opponents=3)
        self.assertEqual(decide(style=2, **state), ("fold", 0))
        self.assertEqual(decide(style=3, **state), ("call", 0))

    def test_royal_flush_is_value_bet_but_shared_royal_is_checked(self):
        flop = ["Qh", "Jh", "Th"]
        self.assertEqual(decide(hole=["Ah", "Kh"], board=flop, opponents=5)[0], "raise")
        self.assertEqual(decide(board=flop + ["Ah", "Kh"], current=0, call=0,
                                minimum=10), ("call", 0))

    def test_river_pair_calls_small_bet_but_folds_to_overbet(self):
        state = dict(hole=["4c", "3d"], board=["Ks", "Jc", "9h", "4d", "2s"],
                     opponents=1, minimum=None)
        self.assertEqual(decide(pot=110, current=10, call=10, maximum=10, **state),
                         ("call", 0))
        self.assertEqual(decide(pot=700, current=600, call=600, maximum=600, **state),
                         ("fold", 0))


if __name__ == "__main__":
    unittest.main()
