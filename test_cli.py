import random
import subprocess
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

from cli import Game, raise_target
from view import View, width


def play(commands, *options):
    return subprocess.run(
        [sys.executable, str(Path(__file__).parent.resolve()), "--seed", "3", "--bots", "1", *options],
        input=commands, capture_output=True, text=True, check=True, timeout=5,
    ).stdout


class CliTests(unittest.TestCase):
    def test_plain_mode_validation_and_history(self):
        text = play("?\n\n\nr 11\nr abc\na\nn\nf\nh\n\nq\n")
        self.assertTrue(text.isascii())
        self.assertNotIn("\033", text)
        self.assertIn("Quick guide", text)
        self.assertIn("Check unavailable", text)
        self.assertIn("Enter a total from 20 to 1000", text)
        self.assertIn("Use a number", text)
        self.assertIn("All-in for 995 more?", text)
        self.assertIn("You - Fold", text)
        self.assertIn("Hands completed: 1", text)

    def test_auto_runout_and_rematch(self):
        text = play("c\n\nq\n", "--stack", "10")
        self.assertIn("SHOWDOWN", text)
        self.assertIn("New tournament", text)
        self.assertEqual(text.count("PREFLOP"), 2)
        self.assertIn("Hands completed: 0", text)

    def test_raise_sizes_include_the_call(self):
        game = Game(SimpleNamespace(bots=1, stack=100, level=0), random.Random(2))
        game.deal()
        self.assertEqual(raise_target(game.hand, "min"), 20)
        self.assertEqual(raise_target(game.hand, "half"), 20)
        self.assertEqual(raise_target(game.hand, "pot"), 30)
        game.hand.act("raise", 75)
        self.assertEqual(raise_target(game.hand, "pot"), 100)

    def test_six_seat_layout_and_hidden_cards(self):
        game = Game(SimpleNamespace(bots=5, stack=1000, level=8), random.Random(42))
        game.deal()
        hand = game.hand
        for _ in range(3):
            hand.act("call")
        for color in (True, False):
            view = View(80, 24, color)
            text = view.table(hand, 1, 0)
            self.assertEqual(text.count("░░ ░░"), 5)
            self.assertLess(len(text.splitlines()), 24)
            self.assertLessEqual(max(map(width, text.splitlines())), 78)
            for p in game.players[1:]:
                for card in p.hole:
                    self.assertNotIn(view.face(card), text)

    def test_custom_blinds_are_used_when_dealing(self):
        game = Game(SimpleNamespace(bots=1, stack=1000, level=4, blind=20, growth="linear"), random.Random(2))
        game.deal()
        self.assertEqual(game.hand.blind, 20)
        game.number = 4
        game.deal()
        self.assertEqual(game.hand.blind, 40)
        text = play("f\nq\n", "--blind", "50", "--level", "0")
        self.assertIn("Blinds 25/50", text)

    def test_one_tournament_with_every_bot(self):
        game = Game(SimpleNamespace(bots=5, stack=250, level=3), random.Random(3))
        for _ in range(100):
            game.deal()
            h = game.hand
            while not h.done:
                if h.actor is None:
                    h.advance()
                elif h.actor == 0:
                    h.act("call")
                else:
                    game.bot_turn()
            self.assertEqual(sum(p.stack for p in game.players), 1500)
            if game.over:
                break
        self.assertTrue(game.over)
