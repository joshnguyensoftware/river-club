import random
import subprocess
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import console
from cli import RELEASE_SECONDS, Game, Terminal, peek_rankings, raise_target
from view import View, width


def play(commands, *options):
    return subprocess.run(
        [sys.executable, str(Path(__file__).parent.resolve()), "--seed", "3", "--bots", "1", *options],
        input=commands, capture_output=True, text=True, check=True, timeout=5,
    ).stdout


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def monotonic(self):
        return self.now


class FakeRepeatKeyboard:
    def __init__(self, clock, presses):
        self.clock = clock
        self.presses = list(presses)
        self.key = None

    def ready(self, timeout):
        deadline = self.clock.now + timeout
        if self.presses and self.presses[0][0] <= deadline:
            at, self.key = self.presses.pop(0)
            self.clock.now = max(self.clock.now, at)
            return True
        self.clock.now = deadline
        return False

    def read(self):
        return self.key


class FakeReleaseKeyboard:
    def __init__(self):
        self.keys = iter(("v", console.KEY_UP))
        self.watching = []

    def ready(self, timeout):
        return True

    def read(self):
        return next(self.keys)

    def release_watch(self, active):
        self.watching.append(active)


class CliTests(unittest.TestCase):
    def test_fireworks_stop_for_input_and_do_not_replay_on_redraw(self):
        game = Game(SimpleNamespace(stack=50, level=0, bots=1), random.Random(34))
        game.deal()
        game.hand.act("raise", 50)
        game.hand.act("call")
        while not game.hand.done:
            game.hand.advance()
        term = Terminal.__new__(Terminal)
        term.live = term.animate = True
        term.rankings = term.color = False
        term.detail = "high"
        term.keyboard = FakeRepeatKeyboard(FakeClock(), [(0.08, "q")])
        frames = []
        term.draw = frames.append
        with patch("cli.shutil.get_terminal_size", return_value=(80, 24)):
            term.table(game)
            term.table(game)
        self.assertEqual(len(frames), 4)
        self.assertIn("ALL-IN WIN  +50", frames[0])
        self.assertNotEqual(frames[0], frames[1])
        self.assertNotIn("ALL-IN WIN", frames[2])
        self.assertEqual(frames[2], frames[3])
        self.assertTrue(all(game.hand.results[0] in frame for frame in frames))


    def test_plain_mode_validation_and_history(self):
        text = play("?\n\n\nv\n\nr 11\nr abc\na\nn\nf\nh\n\nq\n")
        self.assertTrue(text.isascii())
        self.assertNotIn("\033", text)
        self.assertIn("Quick guide", text)
        self.assertIn("POKER HAND RANKINGS", text)
        self.assertIn("Royal flush", text)
        self.assertIn("High card", text)
        self.assertIn("Hold to show the hand rankings chart", text)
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

    def test_holding_v_closes_soon_after_key_repeat_stops(self):
        clock = FakeClock()
        keyboard = FakeRepeatKeyboard(clock, [(0.30, "v"), (0.33, "v")])
        term = SimpleNamespace(live=True, rankings=False, size=(80, 24),
                               keyboard=keyboard, table=lambda game: None)
        game = SimpleNamespace(hand=object())
        with patch("cli.time.monotonic", clock.monotonic), \
                patch("cli.shutil.get_terminal_size", return_value=(80, 24)):
            result = peek_rankings(term, game)
        self.assertIsNone(result)
        self.assertFalse(term.rankings)
        # The last repeat is at 0.33; the old 0.85-second gap held it open until 1.18.
        self.assertLess(clock.now - 0.33, RELEASE_SECONDS + 0.01)

    def test_holding_v_closes_on_key_release_event(self):
        draws = []
        keyboard = FakeReleaseKeyboard()
        term = SimpleNamespace(live=True, rankings=False, size=(80, 24),
                               keyboard=keyboard,
                               table=lambda game: draws.append(True))
        game = SimpleNamespace(hand=object())
        with patch("cli.shutil.get_terminal_size", return_value=(80, 24)):
            result = peek_rankings(term, game)
        self.assertIsNone(result)
        self.assertFalse(term.rankings)
        self.assertEqual(keyboard.watching, [True, False])
        self.assertEqual(len(draws), 1)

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
