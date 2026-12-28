import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import build_release
import console


class FakeKeys:
    """Stand in for msvcrt with a fixed sequence of typed characters."""

    def __init__(self, text):
        self.pending = list(text)

    def kbhit(self):
        return bool(self.pending)

    def getwch(self):
        return self.pending.pop(0)


class WindowsKeyTests(unittest.TestCase):
    def read(self, text):
        keys = FakeKeys(text)
        with patch.object(console, "msvcrt", keys, create=True), \
                patch.object(console, "enable_ansi", return_value=None):
            result = console.WindowsKeyboard().read()
        self.assertEqual(keys.pending, [], text)
        return result

    def test_keys_match_the_names_the_game_uses(self):
        for typed, expected in (
            ("c", "c"), ("F", "f"), ("?", "?"), ("7", "7"), ("\r", ""), (" ", ""), ("\t", "tab"),
            ("\x1b", "escape"), ("\xe0H", "up"), ("\xe0P", "down"), ("\xe0M", "right"),
            ("\xe0K", "left"), ("\x00K", "left"), ("\x00\x0f", "tab"),
            # Function keys and Home must not turn into an action.
            ("\x00;", "unknown"), ("\xe0G", "unknown"),
            ("\x1b[A", "up"), ("\x1bOD", "left"), ("\x1b[1;5C", "right"), ("é", "unknown"),
        ):
            self.assertEqual(self.read(typed), expected, repr(typed))

    def test_chat_typing_keeps_case_and_spaces(self):
        keys = FakeKeys("Hi there\r\x08")
        with patch.object(console, "msvcrt", keys, create=True), \
                patch.object(console, "enable_ansi", return_value=None):
            keyboard = console.WindowsKeyboard()
            typed = [keyboard.read_text() for _ in range(len("Hi there") + 2)]
        self.assertEqual(typed, list("Hi there") + ["enter", "backspace"])

    def test_interrupt_and_end_of_input(self):
        with self.assertRaises(KeyboardInterrupt):
            self.read("\x03")
        with self.assertRaises(EOFError):
            self.read("\x1a")


class ReleaseEventTests(unittest.TestCase):
    def test_kitty_key_events(self):
        self.assertEqual(console.PosixKeyboard._csi_key(b"118"), "v")
        self.assertEqual(console.PosixKeyboard._csi_key(b"118;1:2"), "v")
        self.assertEqual(console.PosixKeyboard._csi_key(b"118;1:3"), console.KEY_UP)
        self.assertEqual(console.PosixKeyboard._csi_key(b"102;1:1"), "f")


class OldConsoleFontTests(unittest.TestCase):
    def test_every_symbol_the_game_draws_has_a_glyph(self):
        # The symbols Consolas, the old Windows console font, is known to have.
        available = set("·×–—…‹›←→∙─│┌┐└┘▀▄█▌▐░●♠♣♥♦")
        root = Path(build_release.ROOT)
        source = "".join((root / name).read_text(encoding="utf-8")
                         for name in build_release.MODULES if name != "console.py")
        drawn = {ch for ch in source if not ch.isascii()}
        self.assertEqual({ch.translate(console.PLAIN_GLYPHS) for ch in drawn} - available, set())


class StateFolderTests(unittest.TestCase):
    def test_windows_saves_under_local_app_data(self):
        with patch.object(console, "WINDOWS", True), \
                patch.dict(os.environ, {"LOCALAPPDATA": "local"}, clear=True):
            self.assertEqual(console.state_dir(), Path("local") / "river-club")

    def test_explicit_state_folder_wins(self):
        with patch.object(console, "WINDOWS", True), \
                patch.dict(os.environ, {"LOCALAPPDATA": "local", "XDG_STATE_HOME": "state"}):
            self.assertEqual(console.state_dir(), Path("state") / "river-club")


class ReleasePageTests(unittest.TestCase):
    def test_page_and_installers_point_at_the_release(self):
        with tempfile.TemporaryDirectory() as tmp:
            publish = Path(tmp)
            build_release.write_page(publish, "https://example.test", "9.9.9")
            for name in ("index.html", "get.sh", "get.ps1", "River-Club-Setup.cmd"):
                data = (publish / name).read_bytes()
                self.assertIn(b"https://example.test", data, name)
                self.assertNotIn(b"__", data.replace(b"__main__", b""), name)
            self.assertTrue((publish / "river-club.ico").read_bytes().startswith(b"\0\0\1\0"))
            # Windows PowerShell 5 and cmd.exe misread other encodings and line endings.
            (publish / "get.ps1").read_bytes().decode("ascii")
            setup = (publish / "River-Club-Setup.cmd").read_bytes()
            setup.decode("ascii")
            self.assertEqual(setup.count(b"\r\n"), setup.count(b"\n"))
