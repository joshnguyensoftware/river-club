"""Single-cell Unicode playing cards for the felt canvas."""

_SUITS = {"c": "♣", "d": "♦", "h": "♥", "s": "♠"}

# Each block cell is roughly twice as tall as it is wide. Quadrants let
# the curves, clefts and stems survive even on the shorter faces.
_SMALL = {
    "c": ("▄▖█▗▄", "▀▘█▝▀"),
    "d": (" ▟█▙ ", " ▜█▛ "),
    "h": ("▟█▄█▙", " ▀█▀ "),
    "s": (" ▄█▄ ", "▀▘█▝▀"),
}
_MEDIUM = {
    "c": (" ▐█▌ ", "▟▙█▟▙", "▀▘█▝▀"),
    "d": (" ▗█▖ ", "▐███▌", " ▝█▘ "),
    "h": ("▟█▄█▙", "▜███▛", " ▝█▘ "),
    "s": (" ▗█▖ ", "▟███▙", "▀▘█▝▀"),
}
# Half-block lettering for card ranks big enough to read across the table.
_RANKS = {
    "2":  (" ▄▄▄ ", "▀   █", " ▄▄▀ ", "█▄▄▄▄"),
    "3":  ("▄▄▄▄ ", "  ▄▄▀", "    █", "▀▄▄▄▀"),
    "4":  ("   ▄ ", " ▄▀█ ", "█▄▄█▄", "   █ "),
    "5":  ("▄▄▄▄▄", "█▄▄▄ ", "    █", "▀▄▄▄▀"),
    "6":  (" ▄▄▄ ", "█▄▄▄ ", "█   █", "▀▄▄▄▀"),
    "7":  ("▄▄▄▄▄", "   ▄▀", "  █  ", " █   "),
    "8":  (" ▄▄▄ ", "█▄▄▄█", "█   █", "▀▄▄▄▀"),
    "9":  (" ▄▄▄ ", "█   █", " ▀▀▀█", " ▄▄▀ "),
    "10": ("▄ ▄▄▄", "█ █ █", "█ █ █", "█ ▀▀▀"),
    "J":  (" ▄▄▄▄", "   █ ", "   █ ", "▀▄▄▀ "),
    "Q":  (" ▄▄▄ ", "█   █", "█ ▄ █", " ▀▀▀▄"),
    "K":  ("▄   ▄", "█ ▄▀ ", "█▀▄  ", "█  ▀▄"),
    "A":  (" ▄▄▄ ", "█   █", "█▀▀▀█", "█   █"),
}


def _pip(suit, h):
    if h >= 7:
        return _MEDIUM[suit]
    if h == 6:
        return _SMALL[suit]
    if h == 5:
        return (_SUITS[suit],)
    return ()


def _outline(canvas, x, y, w, h, ink, dashed):
    bar, side = ("╌", "╎") if dashed else ("─", "│")
    edge = bar * (w - 2)
    canvas.write(x, y, "╭" + edge + "╮", ink)
    for row in range(1, h - 1):
        canvas.write(x, y + row, side + " " * (w - 2) + side, ink)
    canvas.write(x, y + h - 1, "╰" + edge + "╯", ink)


def draw_back(canvas, x, y, w, h):
    """Patterned back, only used while the dealer turns over the board."""
    canvas.fill(x, y, w, h, 0x233A65)
    _outline(canvas, x, y, w, h, 0xBFD6F4, dashed=False)
    for row in range(1, h - 1):
        canvas.write(x + 1, y + row, ("·∙" * w)[row % 2:row % 2 + w - 2], 0x6585B1)
    canvas.write(x + w // 2 - 1, y + h // 2, " ♠ ", 0xFFE0A3)


def draw_card(canvas, x, y, card, w, h, *, dim=False, detail="high"):
    """Draw a face such as 'Th', or an empty slot for None, in at least 7×4."""
    if w < 7 or h < 4:
        raise ValueError("Cards need at least 7 columns and 4 rows")
    if card is None:
        if detail != "low":
            _outline(canvas, x, y, w, h, 0x457D6D, dashed=True)
        else:
            canvas.write(x + w // 2, y + h // 2, "·", 0x9CB2C4)
        return

    rank, suit = card
    rank = "10" if rank == "T" else rank
    symbol = _SUITS[suit]
    if detail == "low":
        ink = 0x9CB2C4 if dim else 0xFF8990 if suit in "dh" else 0xEFF7FF
        _outline(canvas, x, y, w, h, ink, dashed=False)
        canvas.write(x, y + h // 2, "│" + (rank + symbol).center(w - 2) + "│", ink, bold=True)
        return
    if dim:
        paper, edge, navy, ruby = 0x91A9A0, 0x819B91, 0x253F47, 0x702D40
    else:
        paper, edge, navy, ruby = 0xFFFCF1, 0xF3ECD9, 0x132743, 0xBE1841
    ink = ruby if suit in "dh" else navy

    if canvas.color:
        # Leave the missing quarter of each corner transparent to the felt.
        for row, left, right, tint in ((0, "▟", "▙", paper), (h - 1, "▜", "▛", edge)):
            canvas.write(x, y + row, left, tint)
            canvas.write(x + 1, y + row, " " * (w - 2), ink, tint)
            canvas.write(x + w - 1, y + row, right, tint)
        for row in range(1, h - 1):
            canvas.write(x, y + row, " " * w, ink, paper)
    else:
        _outline(canvas, x, y, w, h, ink, dashed=False)

    canvas.write(x + 1, y + 1, rank + symbol, ink, bold=not dim)
    canvas.write(x + w - 2 - len(rank), y + h - 2, symbol + rank, ink, bold=not dim)
    if detail == "medium":
        if h >= 5:
            canvas.write(x + w // 2, y + h // 2, symbol, ink, bold=not dim)
        return
    if w >= 13 and h >= 9:
        for row, line in enumerate(_RANKS[rank]):
            canvas.write(x + 1, y + 2 + row, line, ink)
        for row, line in enumerate(_MEDIUM[suit]):
            canvas.write(x + 7, y + 3 + row, line, ink)
        return
    pip = _pip(suit, h)
    top = y + (h - len(pip)) // 2
    for row, line in enumerate(pip):
        canvas.write(x + (w - len(line)) // 2, top + row, line, ink, bold=len(pip) == 1 and not dim)
