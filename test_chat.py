import os
import random
import tempfile
import unittest
from unittest.mock import Mock, patch

import chat
from keys import DEFAULTS, action_for, load, save, use
from lan import Dealer, connect
from lan_client import Session
from menu import menu_frame, open_menu
from room import Room
from view import View, width
from cli import Game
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
