"""A small terminal framebuffer, with two vertical pixels per cell for the rail."""

from functools import lru_cache
from math import hypot


INK = 0x09121E
PANEL = 0x132434
TEXT = 0xEFF7FF
MUTED = 0x9CB2C4
GOLD = 0xFFD080
MINT = 0x60F2C1
CORAL = 0xFF8990


def mix(a, b, weight):
    return sum(round((a >> shift & 255) * (1 - weight) + (b >> shift & 255) * weight) << shift
               for shift in (16, 8, 0))


@lru_cache(maxsize=2048)
def style(fg, bg, bold):
    def rgb(c):
        return f"2;{c >> 16};{c >> 8 & 255};{c & 255}"
    return f"\033[0;{'1;' if bold else ''}38;{rgb(fg)};48;{rgb(bg)}m"


class Canvas:
    def __init__(self, width, height, color):
        self.w, self.h, self.color = width, height, color
        self.cells = [[(" ", TEXT, INK, False)] * width for _ in range(height)]

    def write(self, x, y, text, fg=TEXT, bg=None, bold=False):
        row = self.cells[y]
        for col, char in enumerate(text, x):
            back = row[col][2] if bg is None else bg
            row[col] = (char, fg, back, bold)

    def center(self, y, text, fg=TEXT, bg=None, bold=False, *, x=0, w=None):
        w = self.w if w is None else w
        self.write(x + (w - len(text)) // 2, y, text, fg, bg, bold)

    def fill(self, x, y, w, h, bg):
        for row in range(y, y + h):
            self.write(x, row, " " * w, TEXT, bg)

    def box(self, x, y, w, h, edge, bg):
        self.fill(x, y, w, h, bg)
        self.write(x, y, "╭" + "─" * (w - 2) + "╮", edge)
        self.write(x, y + h - 1, "╰" + "─" * (w - 2) + "╯", edge)
        for line in range(y + 1, y + h - 1):
            self.write(x, line, "│", edge)
            self.write(x + w - 1, line, "│", edge)

    def table(self, top, bottom, inset, detail="high"):
        if self.color and detail == "high":
            for i, row in enumerate(_rail(self.w, bottom - top + 1, inset), top):
                self.cells[i] = list(row)
        else:
            edge, bg = (MUTED, INK) if detail == "low" else (GOLD, 0x0D6255)
            self.box(inset, top, self.w - 2 * inset, bottom - top + 1, edge, bg)

    def render(self):
        lines = []
        for row in self.cells:
            if not self.color:
                lines.append("".join(cell[0] for cell in row))
                continue
            parts = []
            current = None
            for char, fg, bg, bold in row:
                if current != (fg, bg, bold):
                    current = fg, bg, bold
                    parts.append(style(*current))
                parts.append(char)
            lines.append("".join(parts) + "\033[0m")
        return "\n".join(lines)


@lru_cache(maxsize=4)
def _rail(width, height, inset):
    """A stadium in square half-cells. Cache the unoccupied felt across frames."""
    radius = height - 0.5
    straight = max(0, width / 2 - inset - radius)
    cloth = [mix(0x0B544E, 0x147D64, i / 16) for i in range(17)]
    trim = (0x263744, 0x415463, 0x172A32, 0xBC9254, 0x08423F)

    def pixel(dx, dy):
        depth = radius - hypot(max(0, dx - straight), dy)
        if depth < 0:
            return INK
        if depth < 4:
            return trim[int(depth * 1.25)]
        light = max(0, 1 - (dx / (width / 2)) ** 2 - (dy / radius) ** 2)
        return cloth[round(16 * light)]

    rows = []
    for y in range(height):
        row = []
        for x in range(width):
            dx = abs(x + 0.5 - width / 2)
            upper = pixel(dx, 2 * y + 0.5 - height)
            lower = pixel(dx, 2 * y + 1.5 - height)
            row.append(("▀", upper, lower, False) if upper != lower else (" ", TEXT, lower, False))
        rows.append(tuple(row))
    return tuple(rows)
