"""Play and Settings tabs. The preview never touches the tournament's deck."""

import shutil

from card_art import draw_card
from console import state_dir
from engine import BLIND_GROWTHS, BLIND_INTERVALS, STARTING_BLINDS, blinds_label, increase_label
from felt import Canvas, GOLD, INK, MINT, MUTED, PANEL, TEXT
from keys import DEFAULTS, LABELS, label, load as load_keys, save as save_keys, use, valid_key
from portraits import portrait
from view import card_size, centered_frame


LEVELS = ("low", "medium", "high")
DESCRIPTIONS = {
    "low": "Outline cards, text seats and no animation",
    "medium": "Classic cards, flat felt and quick turns",
    "high": "Pixel cards, shaded felt and animated deals",
}
LOGO = (
    "█▀▀▄   █  █   █  █▀▀▀  █▀▀▄      ▄▀▀▀  █     █   █  █▀▀▄",
    "█▄▄▀   █   █ █   █▀▀   █▄▄▀      █     █     █   █  █▀▀▄",
    "█  ▀▄  █    █    █▄▄▄  █  ▀▄     ▀▄▄▄  █▄▄▄  ▀▄▄▄▀  █▄▄▀",
)


def preference_path():
    return state_dir() / "graphics"


def load_detail():
    try:
        value = preference_path().read_text(encoding="ascii").strip()
    except (OSError, UnicodeError):
        return "high"
    return value if value in LEVELS else "high"


def save_detail(value):
    path = preference_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value + "\n", encoding="ascii")


def load_solo_chat():
    try:
        return (state_dir() / "solo_chat").read_text(encoding="ascii").strip() != "off"
    except (OSError, UnicodeError):
        return True


def save_solo_chat(enabled):
    path = state_dir() / "solo_chat"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("on\n" if enabled else "off\n", encoding="ascii")


def preview(c, top, bottom, detail):
    cw, ch = card_size(c.w, c.h)
    gap = 2 if c.w >= 100 else 1
    left = (c.w - 5 * cw - 4 * gap) // 2
    mid = (top + bottom) // 2
    c.table(top, bottom, 3, detail)
    for i, card in enumerate(("Tc", "Jh", "Qs", "Kd", "As")):
        x = left + i * (cw + gap)
        y = mid - ch // 2 + (abs(2 - i) - 1 if bottom - top >= ch + 4 else 0)
        draw_card(c, x, y, card, cw, ch, detail=detail)
    if c.color and detail != "low":
        portrait(c, left // 2 - 4, mid - 2, 1)
        portrait(c, c.w - left // 2 - 4, mid - 2, 2)


def menu_frame(size, color, game, settings, detail, notice="", *, chat_enabled=None):
    columns, rows = size
    if chat_enabled is None:
        chat_enabled = getattr(game, "chat_enabled", None)
    chat_button = f"[T] Solo chat: {'On' if chat_enabled else 'Off'}" if chat_enabled is not None else ""
    resume = game.hand is not None
    action = "Resume table" if resume else "Play solo"
    if resume:
        summary = f"Hand #{game.number}   ·   Your stack {game.players[0].stack:,}   ·   Pot {game.hand.pot:,}"
    else:
        opening = blinds_label(getattr(game, "blind", 10))
        summary = f"No-limit Hold'em   ·   {len(game.players)} seats   ·   {game.players[0].stack:,} chips   ·   Blinds {opening}"
    if columns < 76 or rows < 21:
        if settings == "keys":
            lines = ["SETTINGS / Keys"]
            lines += [f"{LABELS[action]}: {label(action)}" for action in DEFAULTS]
            lines += ["[Enter] Done   [Esc] Cancel"]
            return "\n".join(lines)
        if settings:
            chat_line = chat_button + "\n" if chat_button else ""
            return (f"SETTINGS / Graphics: {detail.title()}\n[1] Low  [2] Medium  [3] High\n"
                    f"{chat_line}[K] Key bindings\nFull table needs 76 × 21\n[Enter] Apply   [Esc] Cancel")
        lan = "" if resume else "[H] Host LAN   [J] Join LAN\n[O] Host online   [I] Join online\n"
        return (f"RIVER CLUB\n{summary}\n{notice or 'Graphics: ' + detail.title()}\n"
                f"[Enter] {action}\n{lan}[S] Settings   [Q] Quit")

    w, h = min(126, columns - 2), min(38, rows - 1)
    c = Canvas(w, h, color)
    c.fill(0, 0, w, 1, PANEL)
    c.write(2, 0, "♠  RIVER CLUB", GOLD, bold=True)
    for i, tab in enumerate(("Play", "Settings")):
        active = bool(settings) if i else not settings
        text = f"› {tab} ‹" if active else tab
        c.write(w // 2 - 15 + 15 * i, 0, text.center(15), INK if active else MUTED,
                MINT if active else PANEL, active)
    c.write(w - 16, 0, "[Tab] Switch", MUTED)
    top = 6 if h < 28 else 8
    bottom = h - top - 1
    if settings != "keys":
        preview(c, top, bottom, detail)

    if settings == "keys":
        c.center(2, "K E Y   B I N D I N G S", GOLD, bold=True)
        actions = list(DEFAULTS)
        columns_n = 2 if w >= 90 else 1
        for i, action in enumerate(actions):
            col, row = i % columns_n, i // columns_n
            text = f"[{(i + 1) % 10}] {LABELS[action]:<14} [{label(action)}]"
            c.write(8 + col * (w // 2), 5 + row, text, TEXT, bold=True)
        c.center(h - 3, "Press 1-9 or 0, then the new key.  [D] Defaults", MUTED)
        button = "[Enter] Save keys"
        footer = "[Esc] Cancel"
        y = h - 3 if h < 28 else h - 4
        c.write((w - 32) // 2, y, button.center(32), INK, MINT, True)
        c.center(h - 1, notice or footer, GOLD if notice else MUTED)
        return centered_frame(c.render(), columns, rows, w, h)
    if settings:
        c.center(top - 4, "G R A P H I C S   D E T A I L", GOLD, bold=True)
        for i, level in enumerate(LEVELS):
            active = detail == level
            text = f"[{i + 1}] {level.title()}"
            if active:
                text = "◆ " + text
            c.write(w // 2 - 25 + 17 * i, top - 2, text.center(16), INK if active else TEXT,
                    MINT if active else PANEL, active)
        c.center(bottom + 2, DESCRIPTIONS[detail], TEXT)
        button = "[Enter] Apply settings"
        footer = "[← / →] Preview     [1–3] Select     [K] Keys     [Esc] Cancel"
    else:
        for j, line in enumerate(LOGO):
            c.center(top - 4 + j, line, GOLD, bold=True)
        c.center(bottom + 2, summary, TEXT)
        button = "[Enter] " + action
        footer = (f"[O] Host online   [I] Join online   [S] Settings   [Q] Quit"
                  if not resume else f"[S] Settings   ·   Graphics: {detail.title()}      [Q] Quit")
    y = h - 3 if h < 28 else h - 4
    buttons = [(button, 32, MINT)]
    if settings and chat_button:
        buttons.append((chat_button, 22, GOLD))
    if not settings and not resume:
        buttons = [(button, 22, MINT), ("[H] Host LAN", 20, GOLD), ("[J] Join LAN", 20, 0x8CCBFF)]
    x = (w - sum(size for _, size, _ in buttons) - 2 * (len(buttons) - 1)) // 2
    for text, size, bg in buttons:
        if h >= 28 and color:
            c.write(x, y - 1, "▄" * size, bg)
            c.write(x, y + 1, "▀" * size, bg)
        c.write(x, y, text.center(size), INK, bg, True)
        x += size + 2
    c.center(h - 1, notice or footer, GOLD if notice else MUTED)
    return centered_frame(c.render(), columns, rows, w, h)


def open_menu(term, game, settings=False):
    """Return True to start/resume, a multiplayer mode, or False to quit."""
    direct = settings and game.hand is not None
    pending = term.detail
    pending_chat = getattr(game, "chat_enabled", None)
    pending_keys = load_keys()
    notice = ""
    choosing = None
    while True:
        if settings == "keys":
            use(pending_keys)
        term.show_menu(game, settings, pending, notice, chat_enabled=pending_chat)
        key = term.key(watch_size=True)
        if key == "resize":
            continue
        notice = ""
        if settings == "keys":
            if choosing:
                if key == "escape":
                    choosing = None
                elif valid_key(key) and (key == pending_keys[choosing] or key not in pending_keys.values()):
                    pending_keys[choosing] = key
                    choosing = None
                elif valid_key(key):
                    notice = "That key is already used."
                else:
                    notice = "Use a single letter, digit, or symbol."
                continue
            actions = list(DEFAULTS)
            if len(key) == 1 and key in "1234567890":
                choosing = actions[9 if key == "0" else int(key) - 1]
                notice = f"Press the new key for {LABELS[choosing]}."
            elif key == "d":
                pending_keys = dict(DEFAULTS)
            elif key == "":
                try:
                    save_keys(pending_keys)
                except OSError:
                    notice = "Keys applied for this session only. Could not save preferences."
                    use(pending_keys)
                settings = True
            elif key in ("escape", "q"):
                pending_keys = load_keys()
                use(pending_keys)
                settings = True
            continue
        if settings:
            if key == "t" and pending_chat is not None:
                pending_chat = not pending_chat
            elif key == "k":
                settings = "keys"
                pending_keys = load_keys()
            elif key in ("left", "up", "right", "down"):
                delta = -1 if key in ("left", "up") else 1
                pending = LEVELS[(LEVELS.index(pending) + delta) % len(LEVELS)]
            elif key in ("1", "2", "3"):
                pending = LEVELS[int(key) - 1]
            elif key == "":
                term.detail = pending
                if pending_chat is not None:
                    game.chat_enabled = pending_chat
                try:
                    save_detail(pending)
                    if pending_chat is not None:
                        save_solo_chat(pending_chat)
                except OSError:
                    notice = "Applied for this session only. Could not save preferences."
                if game.hand is not None and not notice:
                    return True
                settings = False
            elif key in ("escape", "tab", "p", "q"):
                if direct and key == "escape":
                    return True
                pending = term.detail
                pending_chat = getattr(game, "chat_enabled", None)
                settings = False
                direct = False
        elif game.hand is None and key in ("h", "j", "o", "i"):
            return {"h": "host", "j": "join", "o": "host-online", "i": "join-online"}[key]
        elif key in ("tab", "s", "right", "left", "up", "down"):
            settings = True
        elif key in ("", "p") or (key in ("escape", "m") and game.hand is not None):
            return True
        elif key == "q":
            return False


def blinds_frame(size, color, blind, interval, growth, notice=""):
    """Choose starting blinds and whether they rise during the tournament."""
    columns, rows = size
    opening = blinds_label(blind)
    rising = "Yes" if interval else "No"
    every = f"{interval} hands" if interval else "—"
    amount = "—" if not interval else ("Double" if growth == "double" else f"Add {opening}")
    summary = f"Blinds {opening}   ·   {increase_label(blind, interval, growth)}"
    if columns < 76 or rows < 21:
        starts = "  ".join(f"[{i}] {blinds_label(value)}" for i, value in enumerate(STARTING_BLINDS, 1))
        return "\n".join([
            "BLINDS",
            summary,
            starts,
            f"[I] Increase over time: {rising}",
            f"[←/→] Every: {every}",
            f"[B] Increase by: {amount}",
            notice or "[Enter] Start   [Esc] Back",
        ])

    w, h = min(126, columns - 2), min(38, rows - 1)
    c = Canvas(w, h, color)
    c.fill(0, 0, w, 1, PANEL)
    c.write(2, 0, "♠  RIVER CLUB", GOLD, bold=True)
    c.center(2, "B L I N D S", GOLD, bold=True)
    c.center(4, summary, TEXT)
    c.center(6, "Starting blinds", MUTED)
    for i, value in enumerate(STARTING_BLINDS):
        active = blind == value
        text = f"[{i + 1}] {blinds_label(value)}"
        if active:
            text = "◆ " + text
        c.write(w // 2 - 36 + 18 * i, 8, text.center(16), INK if active else TEXT,
                MINT if active else PANEL, active)
    c.center(11, f"[I] Increase over time: {rising}", TEXT, bold=True)
    c.center(13, f"[← / →] Every: {every}", TEXT if interval else MUTED, bold=bool(interval))
    c.center(15, f"[B] Increase by: {amount}", TEXT if interval else MUTED, bold=bool(interval))
    y = h - 3 if h < 28 else h - 4
    button = "[Enter] Start"
    if h >= 28 and color:
        c.write((w - 32) // 2, y - 1, "▄" * 32, MINT)
        c.write((w - 32) // 2, y + 1, "▀" * 32, MINT)
    c.write((w - 32) // 2, y, button.center(32), INK, MINT, True)
    c.center(h - 1, notice or "[1–4] Starting blinds   [Esc] Back", GOLD if notice else MUTED)
    return centered_frame(c.render(), columns, rows, w, h)


def open_blinds(term, blind=10, interval=8, growth="double"):
    """Return (blind, interval, growth), or None if the player goes back."""
    notice = ""
    choices = BLIND_INTERVALS if interval in BLIND_INTERVALS or not interval else tuple(
        sorted(set(BLIND_INTERVALS + (interval,))))
    while True:
        size = shutil.get_terminal_size()
        term.size = size
        term.draw(blinds_frame(size, getattr(term, "color", True), blind, interval, growth, notice))
        key = term.key(watch_size=True)
        if key == "resize":
            continue
        notice = ""
        if key in ("escape", "q"):
            return None
        if key == "":
            return blind, interval, growth
        if key in "1234" and len(key) == 1:
            blind = STARTING_BLINDS[int(key) - 1]
        elif key == "i":
            interval = 0 if interval else 8
            if interval and interval not in choices:
                choices = tuple(sorted(set(choices + (interval,))))
        elif interval and key in ("left", "up", "right", "down"):
            delta = -1 if key in ("left", "up") else 1
            interval = choices[(choices.index(interval) + delta) % len(choices)]
        elif interval and key == "b":
            growth = BLIND_GROWTHS[1 - BLIND_GROWTHS.index(growth)]
        elif key not in ("unknown",):
            notice = "Use 1-4, I, arrows, B, Enter, or Esc."
