"""The places where Windows and POSIX terminals differ: keys, screen modes and folders."""

import os
import queue
import select
import sys
import threading
import time
from pathlib import Path

WINDOWS = os.name == "nt"
KEY_UP = "key-up"

if WINDOWS:
    import ctypes
    import msvcrt
    from ctypes import wintypes
else:
    import termios
    import tty

ARROWS = {b"A": "up", b"B": "down", b"C": "right", b"D": "left", b"Z": "tab"}
# msvcrt reports special keys as a prefix (\x00 or \xe0) and then one of these.
SCAN_CODES = {"H": "up", "P": "down", "M": "right", "K": "left", "\x0f": "tab"}
# The old Windows console has no font fallback, and its Consolas lacks these shapes.
PLAIN_GLYPHS = str.maketrans("╭╮╯╰╌╎▖▗▘▝▙▛▜▟◆◉✶•✦", "┌┐┘└─│▄▄▀▀████♦●×∙♦")


def state_dir():
    """Where settings are saved."""
    root = os.environ.get("XDG_STATE_HOME")
    if not root and WINDOWS:
        root = os.environ.get("LOCALAPPDATA")
    return Path(root or Path.home() / ".local" / "state") / "river-club"


class PosixKeyboard:
    """One key at a time, without echo, while the table is up."""

    def __init__(self):
        self.fd = sys.stdin.fileno()
        self.saved = termios.tcgetattr(self.fd)

    def single_keys(self):
        tty.setcbreak(self.fd, termios.TCSANOW)

    def whole_lines(self):
        termios.tcsetattr(self.fd, termios.TCSANOW, self.saved)

    def close(self):
        termios.tcsetattr(self.fd, termios.TCSAFLUSH, self.saved)

    def ready(self, timeout):
        return bool(select.select([self.fd], [], [], timeout)[0])

    def read(self):
        data = os.read(self.fd, 1)
        if data in (b"", b"\x04"):
            raise EOFError
        if data == b"\t":
            return "tab"
        if data == b"\x1b":
            if not self.ready(0.03):
                return "escape"
            # Consume just this sequence. Never interpret an arrow's A/C as a bet.
            if os.read(self.fd, 1) not in (b"[", b"O"):
                return "unknown"
            params = bytearray()
            while self.ready(0.02):
                ch = os.read(self.fd, 1)
                if not ch:
                    return "unknown"
                params.extend(ch)
                if b"@" <= ch <= b"~":
                    if ch == b"u":
                        return self._csi_key(bytes(params[:-1]))
                    return ARROWS.get(ch, "unknown")
            return "unknown"
        return data.decode("ascii", "replace").strip().lower()

    def release_watch(self, active):
        """Ask enhanced terminals for key-up events while V is held."""
        os.write(sys.stdout.fileno(), b"\x1b[>10u" if active else b"\x1b[<u")

    @staticmethod
    def _csi_key(params):
        fields = params.decode("ascii", "ignore").split(";")
        try:
            code = int(fields[0].split(":")[0])
            event = int(fields[1].split(":")[1]) if len(fields) > 1 and ":" in fields[1] else 1
        except ValueError:
            return "unknown"
        if event == 3:
            return KEY_UP if code in (ord("v"), ord("V")) else "unknown"
        if code == 27:
            return "escape"
        if code in (9, 13, 32, 127):
            return {9: "tab", 127: "backspace"}.get(code, "")
        return chr(code).lower() if 32 < code < 127 else "unknown"

    def read_text(self):
        """One chat keystroke. Letters keep their case, and Space stays a space."""
        data = os.read(self.fd, 1)
        if data in (b"", b"\x04"):
            raise EOFError
        if data in (b"\r", b"\n"):
            return "enter"
        if data in (b"\x7f", b"\x08"):
            return "backspace"
        if data == b"\t":
            return "tab"
        if data == b"\x1b":
            if not self.ready(0.03):
                return "escape"
            if os.read(self.fd, 1) not in (b"[", b"O"):
                return "unknown"
            while self.ready(0.02):
                ch = os.read(self.fd, 1)
                if not ch or b"@" <= ch <= b"~":
                    return ARROWS.get(ch, "unknown")
            return "unknown"
        char = data.decode("ascii", "replace")
        return char if char.isascii() and char.isprintable() else "unknown"


class WindowsKeyboard:
    """The console already delivers single keys to msvcrt, so there is no mode to set."""

    def __init__(self):
        self.restore = enable_ansi()

    def single_keys(self):
        pass

    def whole_lines(self):
        pass

    def close(self):
        while msvcrt.kbhit():
            msvcrt.getwch()
        if self.restore:
            self.restore()

    def ready(self, timeout):
        deadline = None if timeout is None else time.monotonic() + timeout
        while not msvcrt.kbhit():
            if deadline is not None and time.monotonic() >= deadline:
                return False
            time.sleep(0.02)
        return True

    def read(self):
        ch = msvcrt.getwch()
        if ch in ("\x00", "\xe0"):
            return SCAN_CODES.get(msvcrt.getwch(), "unknown")
        if ch == "\x03":
            raise KeyboardInterrupt
        if ch in ("\x04", "\x1a"):
            raise EOFError
        if ch == "\t":
            return "tab"
        if ch == "\x1b":
            # Some terminals (SSH, emulators) send arrows as escape sequences.
            if not self.ready(0.03):
                return "escape"
            if msvcrt.getwch() not in ("[", "O"):
                return "unknown"
            while self.ready(0.02):
                ch = msvcrt.getwch()
                if "@" <= ch <= "~":
                    return ARROWS.get(ch.encode("ascii"), "unknown")
            return "unknown"
        return ch.strip().lower() if ch.isascii() else "unknown"

    def release_watch(self, active):
        pass

    def read_text(self):
        """One chat keystroke. Letters keep their case, and Space stays a space."""
        ch = msvcrt.getwch()
        if ch in ("\x00", "\xe0"):
            return SCAN_CODES.get(msvcrt.getwch(), "unknown")
        if ch == "\x03":
            raise KeyboardInterrupt
        if ch in ("\x04", "\x1a"):
            raise EOFError
        if ch in ("\r", "\n"):
            return "enter"
        if ch == "\x08":
            return "backspace"
        if ch == "\t":
            return "tab"
        if ch == "\x1b":
            if not self.ready(0.03):
                return "escape"
            if msvcrt.getwch() not in ("[", "O"):
                return "unknown"
            while self.ready(0.02):
                ch = msvcrt.getwch()
                if "@" <= ch <= "~":
                    return ARROWS.get(ch.encode("ascii"), "unknown")
            return "unknown"
        return ch if ch.isascii() and ch.isprintable() else "unknown"


Keyboard = WindowsKeyboard if WINDOWS else PosixKeyboard


def enable_ansi():
    """Let the Windows console draw colors and move the cursor.

    Returns a function that restores the old mode, or None if this console cannot.
    """
    kernel32 = ctypes.WinDLL("kernel32")
    kernel32.GetStdHandle.restype = wintypes.HANDLE
    kernel32.GetConsoleMode.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD))
    kernel32.SetConsoleMode.argtypes = (wintypes.HANDLE, wintypes.DWORD)
    handle = kernel32.GetStdHandle(-11)  # standard output
    mode = wintypes.DWORD()
    # 0x1: process output. 0x4: understand ANSI sequences.
    if not kernel32.GetConsoleMode(handle, ctypes.byref(mode)) or not kernel32.SetConsoleMode(
            handle, mode.value | 0x0005):
        return None
    old = mode.value
    return lambda: kernel32.SetConsoleMode(handle, old)


def legacy_console():
    """Is this the old console window (Windows 10's default), not Windows Terminal?"""
    if not WINDOWS:
        return False
    kernel32, user32 = ctypes.WinDLL("kernel32"), ctypes.WinDLL("user32")
    kernel32.GetConsoleWindow.restype = wintypes.HWND
    user32.GetClassNameW.argtypes = (wintypes.HWND, wintypes.LPWSTR, ctypes.c_int)
    name = ctypes.create_unicode_buffer(64)
    user32.GetClassNameW(kernel32.GetConsoleWindow(), name, len(name))
    # Windows Terminal gives programs a hidden "PseudoConsoleWindow" instead.
    return name.value == "ConsoleWindowClass"


def supports_table():
    """Can this terminal draw the live table?"""
    if not WINDOWS:
        return True
    restore = enable_ansi()
    if restore:
        restore()
    return restore is not None


_lines = None


def _read_lines():
    for line in sys.stdin:
        _lines.put(line)
    _lines.put("")


def wait(sock, timeout):
    """Wait for a table message or typing. Return (socket_ready, input_ready)."""
    if not WINDOWS:
        ready = select.select([sock, sys.stdin], [], [], timeout)[0]
        return sock in ready, sys.stdin in ready
    # Windows select() only takes sockets, so poll the keyboard beside it.
    global _lines
    if not sys.stdin.isatty() and _lines is None:
        _lines = queue.Queue()
        threading.Thread(target=_read_lines, daemon=True).start()
    deadline = time.monotonic() + timeout
    while True:
        sock_ready = bool(select.select([sock], [], [], 0.02)[0])
        typed = not _lines.empty() if _lines else msvcrt.kbhit()
        if sock_ready or typed or time.monotonic() >= deadline:
            return sock_ready, typed


def read_line():
    """A full line in plain mode, after wait() reported input."""
    if _lines is None:
        return input()
    line = _lines.get()
    if not line:
        raise EOFError
    return line.rstrip("\r\n")
