import random
import unittest

from engine import Hand, Player, blind_at, increase_label, positions


def deal(*stacks):
    players = [Player(str(i), stack) for i, stack in enumerate(stacks)]
    return Hand(players, positions(players), 10, random.Random(42))


def runout(hand):
    while not hand.done:
        hand.advance()


class BlindScheduleTests(unittest.TestCase):
    def test_default_doubling_matches_the_old_ladder(self):
        self.assertEqual([blind_at(10, n, 8) for n in (0, 7, 8, 16)], [10, 10, 20, 40])
        self.assertEqual(blind_at(10, 3, 0), 10)
        self.assertEqual(increase_label(10, 8), "Double every 8 hands")
        self.assertEqual(increase_label(10, 0), "Fixed blinds")

    def test_custom_start_and_linear_growth(self):
        self.assertEqual(blind_at(20, 0, 4, "linear"), 20)
        self.assertEqual(blind_at(20, 4, 4, "linear"), 40)
        self.assertEqual(blind_at(50, 8, 8, "double"), 100)
        self.assertEqual(increase_label(20, 4, "linear"), "Up 10/20 every 4 hands")
        with self.assertRaises(ValueError):
            blind_at(15, 0, 8)


class BettingTests(unittest.TestCase):
    def test_heads_up_order_and_free_big_blind_option(self):
        h = deal(100, 100)
        self.assertEqual((h.button, h.sb, h.bb, h.actor), (0, 0, 1, 0))
        h.act("call")
        self.assertEqual(h.actor, 1)
        self.assertEqual(h.moves().call, 0)
        h.act("call")
        for size in [3, 4, 5]:
            h.advance()
            self.assertEqual(len(h.board), size)
            self.assertEqual(h.actor, 1)
            h.act("call")
            self.assertEqual(h.actor, 0)
            h.act("call")
        h.advance()
        self.assertEqual(positions(h.players, h), (1, 1, 0))
        self.assertEqual(len(h.deck), 40)

    def test_raise_to_and_illegal_actions(self):
        h = deal(100, 100, 100, 100)
        self.assertEqual(h.actor, 3)
        for total in [15, 101, 10, -5, 25.5]:
            with self.assertRaises(ValueError):
                h.act("raise", total)
        with self.assertRaises(ValueError):
            h.advance()
        self.assertEqual(h.pot, 15)
        h.act("raise", 30)
        self.assertEqual(h.moves().minimum, 50)
        h.act("call")
        self.assertEqual(h.moves().call, 25)
        h.act("raise", 55)
        self.assertEqual(h.moves().minimum, 80)
        self.assertEqual(h.pot, 125)

    def test_short_all_in_does_not_reopen(self):
        h = deal(100, 100, 34)
        h.act("raise", 30)
        h.act("call")
        self.assertEqual(h.moves().minimum, 34)
        h.act("raise", 34)
        self.assertEqual(h.moves().call, 4)
        self.assertIsNone(h.moves().minimum)
        with self.assertRaises(ValueError):
            h.act("raise", 60)
        h.act("call")
        self.assertIsNone(h.moves().minimum)

    def test_cumulative_short_all_ins_reopen(self):
        h = deal(100, 38, 50, 100)
        h.act("raise", 30)
        h.act("call")
        h.act("raise", 38)
        h.act("raise", 50)
        self.assertEqual(h.moves().minimum, 70)

    def test_short_big_blind_multiway_and_heads_up(self):
        h = deal(100, 100, 7)
        self.assertEqual(h.moves().call, 10)
        h.act("fold")
        self.assertEqual(h.moves().call, 2)
        self.assertIsNone(h.moves().minimum)
        h.act("call")
        self.assertTrue(h.revealed)
        runout(h)
        self.assertEqual(h.pot, 14)
        h = deal(100, 3)
        self.assertIsNone(h.actor)
        runout(h)
        self.assertEqual(h.pot, 6)

    def test_fold_returns_uncalled_bet_and_keeps_cards_private(self):
        h = deal(100, 100)
        h.act("raise", 100)
        h.act("fold")
        h.advance()
        self.assertFalse(h.revealed)
        self.assertEqual(h.payouts, [20, 0])
        self.assertEqual([p.stack for p in h.players], [110, 90])
        self.assertEqual(h.board, [])

    def test_dead_blind_and_heads_up_transition(self):
        h = deal(100, 100, 100, 100, 100)
        h.players[2].stack = 0
        seats = positions(h.players, h)
        self.assertEqual(seats, (1, 2, 3))
        following = Hand(h.players, seats, 10, random.Random(1))
        self.assertEqual(following.pot, 10)
        self.assertEqual(following.actor, 4)
        following.players[0].stack = following.players[4].stack = 0
        self.assertEqual(positions(following.players, following), (3, 3, 1))


class PayoutTests(unittest.TestCase):
    def test_separate_main_and_side_pot_winners(self):
        h = deal(20, 50, 100, 100)
        h.act("raise", 100)
        for _ in range(3):
            h.act("call")
        for _ in range(3):
            h.advance()
        h.board = "2c 4d 6s 8h Tc".split()
        for p, rank in zip(h.players, "AKQJ"):
            p.hole = [rank + "c", rank + "d"]
        h.advance()
        self.assertEqual(h.payouts, [80, 90, 100, 0])
        self.assertEqual(len(h.results), 3)

    def test_folded_chips_and_odd_chip_left_of_button(self):
        h = deal(100, 100, 100)
        h.act("raise", 100)
        h.act("fold")
        h.act("call")
        for _ in range(3):
            h.advance()
        h.board = "Th Jh Qh Kh Ah".split()
        h.players[0].hole = ["2c", "3c"]
        h.players[2].hole = ["4s", "5s"]
        h.advance()
        self.assertEqual(h.payouts, [102, 0, 103])

    def test_randomized_tournaments_conserve_chips_and_terminate(self):
        rng = random.Random(200)
        for seats in range(2, 7):
            for _ in range(20):
                players = [Player(str(i), rng.randint(1, 500)) for i in range(seats)]
                chips = sum(p.stack for p in players)
                h = None
                for n in range(100):
                    h = Hand(players, positions(players, h), 10 << (n // 4), rng)
                    for _ in range(100):
                        if h.done:
                            break
                        self.assertEqual(sum(p.stack for p in players) + h.pot, chips)
                        self.assertTrue(all(p.stack >= 0 for p in players))
                        if h.actor is None:
                            h.advance()
                            continue
                        m = h.moves()
                        if m.minimum and rng.random() < 0.3:
                            h.act("raise", rng.randint(m.minimum, m.maximum))
                        else:
                            h.act("fold" if m.call and rng.random() < 0.35 else "call")
                    self.assertTrue(h.done)
                    self.assertEqual(sum(p.stack for p in players), chips)
                    if max(p.stack for p in players) == chips:
                        break
                self.assertEqual(max(p.stack for p in players), chips)
