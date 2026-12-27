"""A chat panel that stays on the same screen as the LAN table."""

import re
from textwrap import wrap

from felt import Canvas, CORAL, GOLD, MINT, MUTED, PANEL, TEXT

ESCAPE = re.compile(r"\x1b\[[0-9;]*m")
# The full table needs 76 columns. A side panel needs that, a gap, and the panel.
PANEL_WIDTH = 26
# Keep at least 100 columns for the table, so a 128-column window still
# draws the full seats and cards beside the panel.
SIDE_COLUMNS = 100 + 1 + PANEL_WIDTH


def visible(text):
    return len(ESCAPE.sub("", text))


def pad(text, width):
    return text + " " * max(0, width - visible(text))


def layout(columns, rows):
    """Where the panel goes. Side by side when the table still fits beside it."""
    if columns >= SIDE_COLUMNS and rows >= 21:
        return "side", columns - PANEL_WIDTH - 1, rows, PANEL_WIDTH, rows - 1
    height = min(9, max(5, rows // 3), max(5, rows - 1))
    return "below", columns, max(1, rows - height), columns, height


def panel(width, height, color, chat, draft, notice=""):
    """Recent messages, then the line being typed."""
    width, height = max(12, width), max(5, height)
    canvas = Canvas(width, height, color)
    canvas.box(0, 0, width, height, GOLD, PANEL)
    canvas.write(2, 0, " CHAT ", GOLD, PANEL, True)
    inner = width - 4
    lines = []
    for item in chat:
        prefix = item["name"] + ": "
        wrapped = wrap(item["text"], max(1, inner - len(prefix))) or [""]
        lines.append(prefix + wrapped[0])
        lines.extend(" " * len(prefix) + part for part in wrapped[1:])
    room = max(0, height - 4)
    for index, line in enumerate(lines[-room:]):
        canvas.write(2, 1 + index, line[:inner], TEXT)
    if notice:
        canvas.write(2, height - 3, notice[:inner], CORAL, bold=True)
    shown = draft[-(inner - 3):] if inner > 3 else ""
    canvas.write(2, height - 2, ("> " + shown + "▌")[:inner], MINT, bold=True)
    hint = " Enter send  Esc close "
    if len(hint) < width - 2:
        canvas.write(2, height - 1, hint, MUTED, PANEL)
    return canvas.render()


def beside(frame, panel_text, left_width):
    left = frame.splitlines()
    right = panel_text.splitlines()
    height = max(len(left), len(right))
    left += [""] * (height - len(left))
    right += [""] * (height - len(right))
    return "\n".join(pad(a, left_width) + " " + pad(b, PANEL_WIDTH) for a, b in zip(left, right))


def below(frame, panel_text):
    return frame.rstrip("\n") + "\n" + panel_text


def attach(frame, columns, rows, color, chat, draft, notice=""):
    place, _, _, panel_w, panel_h = layout(columns, rows)
    drawn = panel(panel_w, panel_h, color, chat, draft, notice)
    if place == "side":
        return beside(frame, drawn, columns - PANEL_WIDTH - 1)
    return below(frame, drawn)
