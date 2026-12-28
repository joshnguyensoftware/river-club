import shutil
import os
import random
import re
import tempfile
import unittest
from unittest.mock import Mock, patch

import chat
from felt import MINT, PANEL, TEXT, style
from keys import DEFAULTS, action_for, load, save, use
from lan import Dealer, connect
from lan_client import Session
from menu import menu_frame, open_menu
from bot_lines import LINES
from room import Room, valid_chat
from view import View, width
from cli import Game, player_turn
from types import SimpleNamespace


class ChatTests(unittest.TestCase):
    def test_table_name_is_separate_from_the_host_player(self):
        room = Room("Kiwi", table="Friday Game")
        self.assertEqual(room.table, "Friday Game")
        self.assertEqual(room.names, ["Kiwi"])
        with self.assertRaises(ValueError):
            Room("Kiwi", table="Friday Game!")

    def test_chat_reaches_the_other_player_without_changing_the_turn(self):
        room = Room("Host", table="Friday Game", rng=random.Random(2))
        with Dealer(room, "127.0.0.1", 0) as dealer:
            host = Session(dealer.client, dealer.invite)
            host.receive()
            guest_sock = connect(dealer.invite, "Guest")
            self.addCleanup(guest_sock.close)
            guest = Session(guest_sock, dealer.invite)
            guest.receive()
            host.receive()
            self.assertEqual(host.table, "Friday Game")
            self.assertEqual(guest.names[0], "Host")
            host.send("start")
            host.receive()
            guest.receive()
            seq = guest.seq
            actor = guest.hand.actor
            guest.send("chat", text="Nice hand")
            guest.receive()
            host.receive()
            self.assertEqual(host.chat[-1], {"name": "Guest", "text": "Nice hand"})
            self.assertEqual(guest.seq, seq)
            self.assertEqual(guest.hand.actor, actor)
            host.hand.chat = host.chat
            host.hand.table_name = host.table
            frame = View(100, 32, False).table(host.hand, host.number, host.wins)
            self.assertIn("Friday Game", frame)
            self.assertIn("Guest: Nice hand", frame)
            self.assertIn("YOUR CHIPS", frame)
            self.assertIn("TURN", frame)
            for size in ((80, 24), (128, 40)):
                host.chatting = True
                host.chat_draft = "Nice one"
                place, cols, rows, _, _ = chat.layout(*size)
                shown = chat.attach(
                    View(cols, rows, False).table(host.hand, host.number, host.wins),
                    *size, False, host.chat, host.chat_draft)
                lines = shown.splitlines()
                self.assertLess(len(lines), size[1])
                self.assertLessEqual(max(map(width, lines)), size[0])
                self.assertIn("YOUR CHIPS", shown)
                self.assertIn("Guest: Nice hand", shown)
                self.assertIn("Nice one", shown)
                self.assertIn("CHAT", shown)
                if size[0] >= 127:
                    self.assertEqual(place, "side")
                    row = next(line for line in lines if "CHAT" in line)
                    self.assertIn("YOUR CHIPS", shown)
                    self.assertGreater(row.index("CHAT"), 40)

    def test_custom_keys_save_and_change_the_action(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state = patch.dict(os.environ, XDG_STATE_HOME=tmp.name)
        state.start()
        self.addCleanup(state.stop)
        self.addCleanup(use, dict(DEFAULTS))
        binds = dict(DEFAULTS, fold="z")
        save(binds)
        self.assertEqual(load()["fold"], "z")
        self.assertEqual(action_for("z"), "fold")
        self.assertIsNone(action_for("f"))
        game = Game(SimpleNamespace(bots=1, stack=1000, level=8), random.Random(3))
        game.deal()
        while game.hand.actor != 0:
            game.hand.act("call")
        frame = View(100, 32, False).table(game.hand, 1, 0)
        self.assertIn("[Z] Fold", frame)

    def test_key_settings_fit_and_can_be_saved(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state = patch.dict(os.environ, XDG_STATE_HOME=tmp.name)
        state.start()
        self.addCleanup(state.stop)
        self.addCleanup(use, dict(DEFAULTS))
        game = Game(SimpleNamespace(bots=5, stack=1000, level=8), random.Random(1))
        for size in ((60, 18), (76, 21), (100, 32), (128, 40)):
            frame = menu_frame(size, False, game, "keys", "high")
            self.assertLess(len(frame.splitlines()), size[1])
            self.assertLessEqual(max(map(width, frame.splitlines())), size[0])
            self.assertIn("Fold", frame)
        term = Mock(detail="high")
        term.key.side_effect = ["s", "k", "1", "z", "", "", "q"]
        self.assertFalse(open_menu(term, game))
        self.assertEqual(load()["fold"], "z")


class ChatPanelTests(unittest.TestCase):
    def test_long_draft_wraps_and_stays_white(self):
        draft = "abcdefghijklmnopqrstuvwxyz0123456789"
        frame = chat.panel(26, 9, True, [], draft)
        lines = frame.splitlines()
        visible = [re.sub(r"\x1b\[[0-9;]*m", "", line) for line in lines]
        self.assertEqual(len(lines), 9)
        self.assertLessEqual(max(map(width, lines)), 26)
        self.assertTrue(any("> abcdefghijklmnopqrst" in line for line in visible))
        self.assertTrue(any("uvwxyz0123456789▌" in line for line in visible))
        draft_row = next(line for line in lines if "> abcdefghijklmnopqrst" in line)
        self.assertIn(style(TEXT, PANEL, True), draft_row)
        self.assertNotIn(style(MINT, PANEL, True), draft_row)

    def test_wrapped_draft_does_not_overwrite_messages_or_notice(self):
        frame = chat.panel(
            26, 9, False, [{"name": "Nova", "text": "Good luck!"}], "x" * 60, "Notice")
        lines = frame.splitlines()
        message_y = next(i for i, line in enumerate(lines) if "Nova: Good luck!" in line)
        notice_y = next(i for i, line in enumerate(lines) if "Notice" in line)
        draft_y = next(i for i, line in enumerate(lines) if "> x" in line)
        self.assertLess(message_y, notice_y)
        self.assertLess(notice_y, draft_y)
        self.assertIn("Enter send  Esc close", lines[-1])


class SoloChatTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(use, dict(DEFAULTS))
        use(dict(DEFAULTS))
        args = SimpleNamespace(bots=1, stack=1000, level=8, seed=3)
        self.game = Game(args, random.Random(args.seed))
        self.game.chat_enabled = True
        self.game.deal()

    def test_lines_are_distinct_valid_and_rotate_before_repeating(self):
        lines = [line for group in LINES.values() for line in group]
        self.assertGreaterEqual(len(lines), 300)
        self.assertEqual(len(lines), len(set(lines)))
        self.assertTrue(all(valid_chat(line) for line in lines))
        banter = self.game.banter
        replies = set()
        for _ in LINES["reply"]:
            banter.reply("Hello")
            replies.add(banter.messages[-1]["text"])
        self.assertEqual(replies, set(LINES["reply"]))
        self.assertEqual(len(banter.messages), 40)

    def test_live_chat_preserves_turn_and_discards_unsent_draft(self):
        game = self.game
        self.assertIn(game.chat[0]["text"], LINES["greeting"])
        hand = game.hand
        before = (hand.actor, hand.pot, hand.log[:], game.rng.getstate())
        use(dict(DEFAULTS, chat="z"))
        term = Mock(live=True, size=shutil.get_terminal_size())
        term.key.side_effect = ["z", "q"]
        term.text_key.side_effect = [*"Hi X", "backspace", "!", "enter", "q", "escape"]
        self.assertFalse(player_turn(term, game))
        self.assertEqual(game.chat[1], {"name": "You", "text": "Hi !"})
        self.assertEqual(game.chat[2]["name"], "Nova")
        self.assertIn(game.chat[2]["text"], LINES["reply"])
        self.assertEqual(len(game.chat), 3)
        self.assertFalse(game.chatting)
        self.assertEqual(game.chat_draft, "")
        self.assertEqual(before, (hand.actor, hand.pot, hand.log, game.rng.getstate()))

    def test_plain_chat_after_hand_and_validation(self):
        game = self.game
        term = Mock(live=False, animate=False)
        term.key.side_effect = ["fold", "chat " + "x" * 81, "chat Good Game", "q"]
        self.assertFalse(game.play(term))
        self.assertTrue(game.hand.done)
        term.table.assert_any_call(game, "Chat can use 1-80 plain characters.")
        self.assertEqual(game.chat[-2], {"name": "You", "text": "Good Game"})
        self.assertEqual(sum(m["name"] == "You" for m in game.chat), 1)

    def test_bot_reacts_to_public_move_and_limits_chatter(self):
        game = self.game
        game.hand.act("call")
        with patch("bots.choose", return_value=("call", 0)), patch.object(game.banter.rng, "random", return_value=0):
            game.bot_turn()
            self.assertIn(game.chat[-1]["text"], LINES["check"])
            game.banter.react("Nova", "raise")
        self.assertEqual(len(game.chat), 2)

    def test_disabled_chat_suppresses_messages_and_replies(self):
        game = self.game
        game.chat_enabled = False
        before = game.chat[:]
        term = Mock(live=False, animate=False)
        term.key.side_effect = ["chat Hi", "fold", "q"]
        self.assertFalse(game.play(term))
        self.assertIsNone(game.hand.chat)
        self.assertEqual(game.chat, before)
