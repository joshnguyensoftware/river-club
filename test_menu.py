import os
import random
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from cli import Game, play
from menu import LEVELS, blinds_frame, load_detail, menu_frame, open_blinds, open_menu, preference_path
from menu import LEVELS, LOGO, load_detail, load_solo_chat, menu_frame, open_menu, preference_path
from view import View, width


class MenuTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state = patch.dict(os.environ, XDG_STATE_HOME=tmp.name)
        state.start()
        self.addCleanup(state.stop)
        self.game = Game(SimpleNamespace(bots=5, stack=1000, level=8), random.Random(11))
        self.term = Mock(detail="high")

    def test_solo_start_applies_blind_selection_to_first_hand(self):
        args = SimpleNamespace(host=False, join=None, quick=False)
        self.term.live = True
        self.term.key.side_effect = ["", "2", "right", "b", ""]
        self.assertTrue(play(self.term, args, self.game))
        self.game.deal()
        self.assertEqual((self.game.hand.blind, self.game.interval, self.game.growth), (20, 12, "linear"))

    def test_preview_cancel_and_quit_do_not_save_or_deal(self):
        self.term.key.side_effect = ["tab", "1", "resize", "escape", "q"]
        self.assertFalse(open_menu(self.term, self.game))
        self.assertEqual(self.term.detail, "high")
        self.assertFalse(preference_path().exists())
        self.assertIsNone(self.game.hand)

    def test_host_and_join_are_only_on_the_opening_menu(self):
        for key, mode in (("h", "host"), ("j", "join"), ("o", "host-online"), ("i", "join-online")):
            self.term.key.side_effect = [key]
            self.assertEqual(open_menu(self.term, self.game), mode)
        self.assertIsNone(self.game.hand)
        self.game.deal()
        self.term.key.side_effect = ["j", "h", "o", "i", ""]
        self.assertIs(open_menu(self.term, self.game), True)

    def test_apply_and_reload(self):
        self.assertEqual(load_detail(), "high")
        self.term.key.side_effect = ["s", "left", "", ""]
        self.assertTrue(open_menu(self.term, self.game))
        self.assertEqual(self.term.detail, "medium")
        self.assertEqual(load_detail(), "medium")
        preference_path().write_text("corrupt")
        self.assertEqual(load_detail(), "high")

    def test_mid_hand_switch_preserves_cards_action_and_rng(self):
        self.game.deal()
        h = self.game.hand
        before = (h.actor, h.pot, h.players[0].hole[:], h.deck[:], self.game.rng.getstate())
        self.term.key.side_effect = ["2", "escape"]
        self.assertTrue(open_menu(self.term, self.game, settings=True))
        self.assertEqual(self.term.detail, "high")
        self.term.key.side_effect = ["1", ""]
        self.assertTrue(open_menu(self.term, self.game, settings=True))
        self.assertEqual(load_detail(), "low")
        self.assertIs(self.game.hand, h)
        self.assertEqual(before, (h.actor, h.pot, h.players[0].hole, h.deck, self.game.rng.getstate()))

    def test_solo_chat_can_be_previewed_cancelled_and_saved(self):
        self.assertTrue(self.game.chat_enabled)
        for size in ((60, 18), (76, 21), (128, 40)):
            self.assertIn("[T] Solo chat: On", menu_frame(size, False, self.game, True, "high"))
            frame = menu_frame(size, False, self.game, True, "high", chat_enabled=False)
            self.assertIn("[T] Solo chat: Off", frame)

        self.term.key.side_effect = ["s", "t", "escape", ""]
        self.assertTrue(open_menu(self.term, self.game))
        self.assertFalse(self.term.show_menu.call_args_list[-2].kwargs["chat_enabled"])
        self.assertTrue(self.game.chat_enabled)
        self.assertTrue(load_solo_chat())

        self.game.deal()
        self.term.key.side_effect = ["t", ""]
        self.assertTrue(open_menu(self.term, self.game, settings=True))
        self.assertFalse(self.game.chat_enabled)
        restarted = Game(SimpleNamespace(bots=1, stack=1000, level=8), random.Random(11))
        self.assertFalse(restarted.chat_enabled)
        self.term.key.side_effect = ["s", "t", "", ""]
        self.assertTrue(open_menu(self.term, restarted))
        self.assertTrue(load_solo_chat())

    def test_lan_settings_leave_solo_chat_alone(self):
        self.game.deal()
        session = SimpleNamespace(hand=self.game.hand, players=self.game.players, number=1)
        self.assertNotIn("Solo chat", menu_frame((80, 24), False, session, True, "high"))
        self.term.key.side_effect = ["t", ""]
        with patch("menu.save_solo_chat") as save:
            self.assertTrue(open_menu(self.term, session, settings=True))
            save.assert_not_called()

    def test_unwritable_state_keeps_session_playable(self):
        self.term.key.side_effect = ["tab", "right", "t", "", ""]
        with patch("menu.save_detail", side_effect=PermissionError):
            self.assertTrue(open_menu(self.term, self.game))
        self.assertIn("session only", self.term.show_menu.call_args.args[-1])
        self.assertEqual(self.term.detail, "low")
        self.assertFalse(self.game.chat_enabled)
        self.assertTrue(load_solo_chat())

    def test_title_letters_share_the_same_height(self):
        self.assertEqual({len(line) for line in LOGO}, {56})
        # The V sits between I and E. Its point must reach the same baseline
        # as the neighbouring full-height letters.
        v_rows = [line[10:15] for line in LOGO]
        self.assertEqual(v_rows, ["█   █", " █ █ ", "  █  "])
        self.assertEqual(LOGO[2][7], "█")
        self.assertEqual(LOGO[2][17], "█")
        frame = menu_frame((110, 32), False, self.game, False, "high")
        for line in LOGO:
            self.assertIn(line, frame)

    def test_blinds_setup_can_change_start_increase_and_growth(self):
        self.term.draw = Mock()
        self.term.color = False
        self.term.key.side_effect = ["2", "i", "i", "right", "b", ""]
        self.assertEqual(open_blinds(self.term, 10, 8, "double"), (20, 12, "linear"))
        self.term.key.side_effect = ["escape"]
        self.assertIsNone(open_blinds(self.term))
        for size in ((60, 18), (76, 21), (110, 32)):
            frame = blinds_frame(size, False, 50, 4, "linear")
            self.assertIn("25/50", frame)
            self.assertIn("Up 25/50 every 4 hands", frame)
            self.assertLessEqual(max(map(width, frame.splitlines())), size[0])

    def test_both_tabs_fit_and_presets_change_the_table(self):
        for size in [(60, 18), (76, 21), (80, 24), (110, 32), (128, 40), (160, 48)]:
            opening = menu_frame(size, False, self.game, False, "high")
            self.assertIn("[H] Host LAN", opening)
            self.assertIn("[J] Join LAN", opening)
            self.assertIn("[O] Host online", opening)
            self.assertIn("[I] Join online", opening)
            self.assertLess(len(opening.splitlines()), size[1])
            if size[0] >= 76:
                self.assertLessEqual(max(map(width, opening.splitlines())), size[0])
        self.game.deal()
        for size in [(60, 18), (76, 21), (80, 24), (110, 32), (128, 40), (160, 48)]:
            for settings in (False, True):
                for detail in LEVELS:
                    for color in (False, True):
                        frame = menu_frame(size, color, self.game, settings, detail)
                        self.assertLess(len(frame.splitlines()), size[1])
                        self.assertLessEqual(max(map(width, frame.splitlines())), size[0])
                        if not color:
                            self.assertNotIn("\033", frame)
        frames = {View(128, 40, detail=d).table(self.game.hand, 1, 0) for d in LEVELS}
        self.assertEqual(len(frames), 3)
        for frame in frames:
            self.assertIn("[M] Menu", frame)
            self.assertIn("[Q] Quit", frame)
