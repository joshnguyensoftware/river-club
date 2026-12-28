import random
import re
import unittest
from unittest.mock import patch

import chat
import keys
from cli import NAMES
from card_art import draw_card
from cards import DECK
from engine import Hand, Player, positions
from felt import Canvas
from view import RANKING_CHART, View, width


def deal(stacks):
    players = [Player(name, stack) for name, stack in zip(NAMES, stacks)]
    return Hand(players, positions(players), 10, random.Random(42))


class LayoutTests(unittest.TestCase):
    def test_chat_spacing_prioritizes_the_gap_below_the_cards(self):
        hand = deal([1000] * 6)
        hand.chat = [{"name": "Nova", "text": "Good luck!"}]
        for cols, rows in ((80, 24), (101, 36), (128, 40)):
            with self.subTest(size=(cols, rows)):
                lines = View(cols, rows, False).table(hand, 1, 0, "Try again").splitlines()
                message = next(i for i, line in enumerate(lines) if "Nova: Good luck!" in line)
                self.assertFalse(lines[message - 1].strip())
                if rows >= 36:
                    self.assertFalse(lines[message + 1].strip())
                self.assertIn("Try again", lines[message + (2 if rows >= 36 else 1)])

    def test_local_chat_shortcut_and_preview_follow_settings(self):
        hand = deal([1000] * 6)
        for view in (View(76, 21, False), View(72, 20, False), View(80, 24, plain=True)):
            with self.subTest(columns=view.columns), patch.dict(keys.CURRENT, chat="x"):
                hand.chat = []
                frame = view.table(hand, 1, 0)
                self.assertIn("[X] Chat", frame)
                self.assertIn("[V] Hand rankings", frame)
                hand.chat.append({"name": "Nova", "text": "Good luck!"})
                frame = view.table(hand, 1, 0, "Try again")
                self.assertIn("Nova: Good luck!", frame)
                self.assertIn("Try again", frame)
                hand.chat = None
                self.assertNotIn("Chat", view.table(hand, 1, 0))

    def test_chat_leaves_room_for_results_and_controls(self):
        hand = deal([1000] * 6)
        while hand.actor is not None:
            hand.act("fold")
        hand.advance()
        hand.chat = [{"name": "You", "text": "a" * 80}, {"name": "Nova", "text": "Well played!"}]
        self.check_table(hand)
        for size in ((76, 21), (80, 24), (128, 40)):
            _, cols, rows, _, _ = chat.layout(*size)
            frame = View(cols, rows, False).table(hand, 1, 0)
            shown = chat.attach(frame, *size, False, hand.chat, "Thanks")
            self.assertIn(hand.results[0], shown)
            self.assertIn("[Enter] Next hand", shown)
            self.assertIn("Nova: Well played!", shown)
            self.assertLess(len(shown.splitlines()), size[1])
            self.assertLessEqual(max(map(width, shown.splitlines())), size[0])

    def test_resizing_changes_card_size_without_changing_the_deal(self):
        hand = deal([1000] * 6)
        hero = hand.players[0].hole[:]
        small = View(80, 24, False).table(hand, 1, 0)
        big = View(128, 40, False).table(hand, 1, 0)
        self.assertEqual(small.count("╭╌╌╌╌╌╮"), 5)
        self.assertEqual(big.count("╭╌╌╌╌╌╌╌╌╌╌╌╮"), 5)
        self.assertEqual(hand.players[0].hole, hero)
        self.assertEqual(hand.board, [])

    def test_faces_stay_inside_cards_and_keep_their_indices(self):
        for w, h in ((7, 4), (7, 5), (9, 6), (11, 7), (13, 9)):
            for card in DECK:
                c = Canvas(w + 2, h + 2, True)
                draw_card(c, 1, 1, card, w, h)
                rows = ["".join(cell[0] for cell in row) for row in c.cells]
                self.assertFalse((rows[0] + rows[-1]).strip())
                self.assertTrue(all(row[0] == row[-1] == " " for row in rows))
                face = View(80, 24).face(card).replace("T", "10")
                self.assertIn(face, rows[2])

    def test_deal_transition_only_turns_over_the_next_street(self):
        hand = deal([1000, 1000])
        view = View(80, 24, False)
        for backs in [3, 1, 1]:
            while hand.actor is not None:
                hand.act("call")
            frame = view.table(hand, 1, 0, dealing=True)
            self.assertEqual(frame.count("· ♠ ·"), backs)
            hand.advance()

    def check_table(self, hand, notice=""):
        for cols, rows in ((76, 21), (80, 24), (100, 30), (128, 40), (160, 48)):
            for color, plain in ((True, False), (False, False), (True, True)):
                with self.subTest(size=(cols, rows), color=color, plain=plain,
                                  bots=len(hand.players) - 1, street=hand.street,
                                  actor=hand.actor, done=hand.done):
                    text = View(cols, rows, color, plain).table(hand, 27, 8, notice)
                    lines = text.splitlines()
                    self.assertLess(len(lines), rows)
                    for line in lines:
                        self.assertLessEqual(width(line), cols, line)
                    if not color or plain:
                        self.assertNotIn("\x1b", text)
                    if plain:
                        self.assertTrue(text.isascii())
                    visible = re.sub(r"\x1b\[[0-9;]*m", "", text)
                    for player in hand.players[1:]:
                        self.assertIn(player.name.casefold(), visible.casefold())
                    if hand.actor == 0 or hand.done:
                        self.assertIn("[Q] Quit", visible)

    def test_hold_overlay_shows_full_ranking_chart_and_fits(self):
        hand = deal([1000] * 6)
        while hand.actor != 0:
            hand.act("call")
        hand.act("call")
        while hand.actor is not None:
            hand.act("call")
        hand.advance()
        for cols, rows in ((60, 18), (76, 21), (80, 24), (128, 40)):
            for color, plain in ((True, False), (False, False), (True, True)):
                text = View(cols, rows, color, plain).table(hand, 1, 0, rankings=True)
                lines = text.splitlines()
                self.assertLess(len(lines), rows)
                for line in lines:
                    self.assertLessEqual(width(line), cols, line)
                visible = re.sub(r"\x1b\[[0-9;]*m", "", text)
                self.assertIn("POKER HAND RANKINGS", visible)
                self.assertNotIn("BEST FIVE", visible)
                if cols >= 76 and rows >= 21 and not plain:
                    self.assertIn("RIVER CLUB", visible)
                cursor = 0
                for name, _, odds in RANKING_CHART:
                    cursor = visible.index(name, cursor) + len(name)
                    self.assertIn(odds, visible)
                if plain:
                    self.assertTrue(text.isascii())

    def test_streets_and_showdown(self):
        for bots in (1, 3, 5):
            hand = deal([1000] * (bots + 1))
            while not hand.done:
                while hand.actor is not None:
                    self.check_table(hand)
                    hand.act("call")
                hand.advance()
            self.check_table(hand)

    def test_folded_seats_and_uncontested_win(self):
        for bots in (1, 3, 5):
            hand = deal([1000] * (bots + 1))
            while hand.actor != 0:
                hand.act("call")
            hand.act("raise", 30)
            while hand.actor is not None:
                hand.act("fold")
                self.check_table(hand)
            hand.advance()
            self.check_table(hand)

    def test_large_all_in_runout_and_side_pots(self):
        for bots in (1, 3, 5):
            hand = deal([1_000_000, 1_000_000, 800_000, 600_000, 400_000, 200_000][:bots + 1])
            while hand.actor != 0:
                hand.act("call")
            self.check_table(hand, "Enter a total from 20 to 1000000")
            hand.act("raise", hand.moves().maximum)
            while hand.actor is not None:
                hand.act("call")
            while not hand.done:
                self.check_table(hand)
                hand.advance()
            self.check_table(hand)
