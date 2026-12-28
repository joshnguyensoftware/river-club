import json
import random
import unittest

from cli import raise_target
from engine import Hand, Player, positions
from lan_state import restore, snapshot
from view import View, all_in_win


def deal(*stacks):
    names = ("North", "P2", "_Three-456", "West")
    players = [Player(name, stack) for name, stack in zip(names, stacks)]
    return Hand(players, positions(players), 10, random.Random(42))


def client(hand, seat):
    table = restore(json.loads(json.dumps(snapshot(hand, seat))))
    table.over = False
    table.offline = set()
    return table


class SnapshotTests(unittest.TestCase):
    def test_all_in_fireworks_follow_the_winning_seat(self):
        hand = deal(50, 100)
        hand.act("raise", 50)
        hand.act("call")
        self.assertFalse(all_in_win(hand))
        while not hand.done:
            hand.advance()
        winner = hand.payouts.index(100)
        self.assertTrue(all_in_win(client(hand, winner)))
        self.assertFalse(all_in_win(client(hand, 1 - winner)))

    def test_uncalled_shove_still_counts_after_refund(self):
        hand = deal(100, 100)
        hand.act("raise", 100)
        hand.act("fold")
        hand.advance()
        self.assertTrue(all_in_win(client(hand, 0)))

    def test_no_fireworks_for_a_split_or_ordinary_win(self):
        hand = deal(10, 10)
        hand.act("call")
        hand.deck[-8:] = ["Ah", "4d", "Kh", "5d", "Qh", "Jh", "Th", "6d"]
        while not hand.done:
            hand.advance()
        self.assertEqual(hand.payouts, [10, 10])
        self.assertFalse(all_in_win(hand))

        hand = deal(100, 100)
        hand.act("fold")
        hand.advance()
        self.assertFalse(all_in_win(client(hand, 1)))

    def test_private_data_never_sent_even_in_log(self):
        h = deal(100, 100, 100, 100)
        h.act("raise", 30)
        data = snapshot(h, 2)
        self.assertIsNone(data["moves"])
        self.assertNotIn("deck", data)
        self.assertEqual(data["players"][0]["hole"], h.players[2].hole)
        self.assertEqual(data["log"], h.log)
        for row in data["players"][1:]:
            self.assertEqual(row["hole"], ["??", "??"])
            p = h.players[row["seat"]]
            self.assertNotIn(" ".join(p.hole), "\n".join(data["log"]))
            p.hole = [h.deck.pop(), h.deck.pop()]
        # Neither the remaining deck nor any other hole cards affect the message.
        self.assertEqual(data, snapshot(h, 2))
        h.act("call")
        self.assertNotEqual(data["log"], h.log)
        for invalid in (-1, True, 4, None):
            with self.assertRaises(ValueError):
                snapshot(h, invalid)

    def test_rotation_moves_and_rendering(self):
        h = deal(100, 100, 100, 100)
        t = client(h, 3)
        self.assertTrue(t.lan)
        self.assertFalse(t.host)
        self.assertEqual([p.seat for p in t.players], [3, 0, 1, 2])
        self.assertEqual([p.name for p in t.players], ["West", "North", "P2", "_Three-456"])
        self.assertEqual((t.actor, t.button, t.sb, t.bb), (0, 1, 2, 3))
        self.assertEqual(t.moves(), h.moves())
        for value in ("min", "half", "pot"):
            self.assertEqual(raise_target(t, value), raise_target(h, value))
        for view in (View(80, 24, plain=True), View(120, 40)):
            self.assertIn("North", view.table(t, 1, 0))
        for attr in ("act", "advance", "deck"):
            self.assertFalse(hasattr(t, attr))
        host = client(h, 0)
        self.assertTrue(host.host)
        self.assertEqual(host.actor, 3)
        with self.assertRaises(ValueError):
            host.moves()

    def test_closed_raise_and_public_flop(self):
        h = deal(100, 100, 34)
        h.act("raise", 30)
        h.act("call")
        h.act("raise", 34)
        h.act("call")
        t = client(h, 1)
        self.assertEqual(t.moves(), h.moves())
        self.assertIsNone(t.moves().minimum)
        h.act("call")
        h.advance()
        t = client(h, 1)
        self.assertEqual(t.board, h.board)
        self.assertEqual(t.streets[t.street], "Flop")
        self.assertFalse(t.revealed)
        for p in t.players[1:]:
            self.assertEqual(p.hole, ["??", "??"])
            for card in h.players[p.seat].hole:
                self.assertNotIn(card, " ".join(t.log).split())

    def test_folded_hands_stay_private_during_runout_and_showdown(self):
        h = deal(50, 80, 100)
        h.act("raise", 50)
        h.act("fold")
        h.act("call")
        while True:
            t = client(h, 2)
            self.assertTrue(t.revealed)
            self.assertIsNone(t.actor)
            self.assertEqual(t.players[1].hole, h.players[0].hole)
            self.assertEqual(t.players[2].hole, ["??", "??"])
            self.assertEqual(client(h, 1).players[0].hole, h.players[1].hole)
            self.assertNotIn(" ".join(h.players[1].hole), "\n".join(t.log))
            if t.done:
                break
            self.assertEqual(t.scores, {})
            h.advance()
        self.assertEqual(t.scores, {0: h.scores[2], 1: h.scores[0]})
        self.assertEqual(t.payouts, h.payouts[2:] + h.payouts[:2])
        self.assertEqual(t.results, h.results)
        self.assertIn(" ".join(h.players[0].hole), "\n".join(t.log))

    def test_uncontested_hand_and_busted_spectator(self):
        h = deal(0, 100, 100)
        h.act("fold")
        h.advance()
        t = client(h, 0)
        self.assertFalse(t.revealed)
        self.assertEqual([p.hole for p in t.players], [[], ["??", "??"], ["??", "??"]])
        self.assertEqual(client(h, 1).players[2].hole, [])
        for p in h.players[1:]:
            self.assertNotIn(" ".join(p.hole), "\n".join(t.log))

    def test_reject_malformed_or_unsafe_json(self):
        h = deal(100, 100)
        for changes in ({"actor": True}, {"actor": 2}, {"street": -1}, {"board": ["As"]},
                        {"done": 1}, {"pot": -1}, {"log": ["\x1b[2J"]}, {"results": ["\r"]},
                        {"players": [None, None]}, {"payouts": []}, {"moves": None}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                restore({**snapshot(h, 0), **changes})
        for changes in ({"name": "bad\n"}, {"name": "✋"}, {"name": "a" * 11},
                        {"action": "\x9b31m"}, {"seat": 1}, {"stack": 1.0},
                        {"hole": ["As", "As"]}, {"hole": ["??", "??"]}, {"hole": [[]]}):
            data = snapshot(h, 0)
            data["players"][0].update(changes)
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                restore(data)
        for moves in ({}, [], {"call": 5, "minimum": 101, "maximum": 100}):
            with self.assertRaises(ValueError):
                restore({**snapshot(h, 0), "moves": moves})
