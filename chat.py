"""A chat panel that stays on the same screen as the poker table."""

import random
import re
from textwrap import wrap

from bot_lines import LINES
from felt import Canvas, CORAL, GOLD, MUTED, PANEL, TEXT

ESCAPE = re.compile(r"\x1b\[[0-9;]*m")
# The full table needs 76 columns. A side panel needs that, a gap, and the panel.
PANEL_WIDTH = 26
# Keep at least 100 columns for the table, so a 128-column window still
# draws the full seats and cards beside the panel.
SIDE_COLUMNS = 100 + 1 + PANEL_WIDTH


class SoloChat:
    """Local chat with its own randomness so talking never changes the deal."""

    def __init__(self, seed=None):
        self.rng = random.Random(seed)
        self.messages = []
        self.remaining = {}

    def post(self, name, text):
        self.messages.append({"name": name, "text": text})
        del self.messages[:-40]

    def say(self, name, topic):
        # Cycle through a shuffled set before repeating a line on this topic.
        if not self.remaining.get(topic):
            lines = list(LINES[topic])
            self.rng.shuffle(lines)
            self.remaining[topic] = lines
        self.post(name, self.remaining[topic].pop())

    def start_hand(self, names, first, enabled):
        self.seats = names
        self.comments = 0
        if enabled and (first or self.rng.random() < 0.25):
            self.say(self.rng.choice(names), "greeting" if first else "table")
            self.comments += 1

    def reply(self, text):
        self.post("You", text)
        self.say(self.rng.choice(self.seats), "reply")

    def react(self, name, topic):
        # Limit unsolicited chatter even when a hand has many raises.
        chance = {"all_in": 0.8, "raise": 0.35, "win": 0.5}.get(topic, 0.12)
        if self.comments < 2 and self.rng.random() < chance:
            self.say(name, topic)
            self.comments += 1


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


def wrap_draft(draft, width):
    """Wrap the typed message, keeping the cursor at the end."""
    room = max(1, width - 2)
    text = draft + "▌"
    lines = []
    while True:
        if len(text) <= room:
            lines.append(text)
            break
        cut = text.rfind(" ", 0, room + 1)
        if cut > 0:
            lines.append(text[:cut])
            text = text[cut + 1:]
        else:
            lines.append(text[:room])
            text = text[room:]
    return [("> " if not i else "  ") + line for i, line in enumerate(lines)]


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
    draft_lines = wrap_draft(draft, inner)
    max_draft = max(1, height - 2 - int(bool(notice)))
    if len(draft_lines) > max_draft:
        draft_lines = draft_lines[-max_draft:]
        draft_lines[0] = "> " + draft_lines[0][2:]
    draft_y = height - 1 - len(draft_lines)
    notice_y = draft_y - 1 if notice else None
    room = max(0, (notice_y if notice else draft_y) - 1)
    if room:
        for index, line in enumerate(lines[-room:]):
            canvas.write(2, 1 + index, line[:inner], TEXT)
    if notice:
        canvas.write(2, notice_y, notice[:inner], CORAL, bold=True)
    for index, line in enumerate(draft_lines):
        canvas.write(2, draft_y + index, line[:inner], TEXT, bold=True)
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
