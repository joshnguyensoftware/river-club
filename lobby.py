"""The LAN waiting room. The host always occupies the first seat."""

from engine import blinds_label, increase_label
from felt import Canvas, GOLD, INK, MINT, MUTED, PANEL, TEXT
from keys import label
from portraits import ACCENTS, portrait
from view import centered_frame


def _role(i, seat):
    role = "HOST" if i == 0 else "GUEST"
    return role + ("  YOU" if i == seat else "")


def _compact(cols, rows, names, seat, invite, stack, blinds, action, notice, table, chat, opening="5/10",
             online=False):
    def pair(left, right="", gap="   "):
        if not right:
            return left
        return left + (gap if len(left + gap + right) <= cols else "\n") + right

    title = f"TABLE {table}"
    fallback = "RIVER CLUB / ONLINE" if online else "RIVER CLUB / LAN"
    lines = [title[:cols] if len(title) <= cols else fallback,
             pair("Invite:", invite, " "),
             pair(f"{stack:,} chips  Blinds {opening}", blinds)]
    players = []
    for i, name in enumerate(names):
        tags = (" HOST" if i == 0 else "") + (" YOU" if i == seat else "")
        players.append(name + tags)
    if len(names) < 6:
        players.append(f"Open seats: {6 - len(names)}")
    for i in range(0, len(players), 2):
        lines.append(pair(*players[i:i + 2]))
    if notice:
        lines.append(notice[:cols])
    for item in chat[-2:]:
        line = f"{item['name']}: {item['text']}"[:cols]
        if len(lines) + 2 < rows:
            lines.append(line)
    chat_key = f"[{label('chat')}] Chat   [Q] Leave"
    lines.append(pair(action, chat_key if len(action) + 3 + len(chat_key) <= cols or cols >= 28 else "[Q] Leave"))
    return "\n".join(lines)


def _seat(c, x, y, w, i, names, seat, detail):
    occupied = i < len(names)
    edge = MINT if i == seat else GOLD if i == 0 else 0x476071
    bg = 0x123F3F if i == seat else PANEL if occupied else INK
    c.box(x, y, w, 6, edge, bg)
    c.write(x + 2, y, f" {i + 1:02} ", edge, bold=True)
    if not occupied:
        c.center(y + 2, "─  +  ─", edge, x=x, w=w)
        c.center(y + 3, "Open seat", MUTED, x=x, w=w)
        return

    if c.color and detail != "low":
        portrait(c, x + 1, y + 1, i)
        x += 9
        w -= 9
    c.center(y + 2, names[i], ACCENTS[i], bold=True, x=x, w=w)
    c.center(y + 3, _role(i, seat), edge if i == seat or i == 0 else MUTED,
             bold=True, x=x, w=w)


def lobby_frame(size, color, detail, names, seat, invite, stack, level, notice="", plain=False,
                table="River Club", chat=(), blind=10, growth="double", online=False) -> str:
    """Draw six seat plates around a copyable invitation on the felt."""
    cols, rows = size
    ready = seat == 0 and len(names) >= 2
    if seat:
        action = "Waiting for host to start"
    elif ready:
        action = "[Enter] Start tournament"
    else:
        action = "Waiting for a second player"
    opening = blinds_label(blind)
    blinds = increase_label(blind, level, growth)
    notice = "".join(ch if " " <= ch <= "~" else "?" for ch in notice)
    w, h = min(126, cols - 2), min(32, rows - 1)
    if plain or cols < 76 or rows < 21 or len(invite) + 6 > w:
        return _compact(cols, rows, names, seat, invite, stack, blinds, action, notice, table, chat, opening,
                        online)

    c = Canvas(w, h, color)
    c.fill(0, 0, w, 1, PANEL)
    c.write(2, 0, "♠  RIVER CLUB", GOLD, bold=True)
    c.center(0, f"  › {table[:16]} ‹  "[:22], INK, MINT, True)
    c.write(w - 15, 0, f"{len(names)}/6 players", TEXT, bold=True)

    # The smallest frame leaves three rows between the two six-row rails.
    pad = min(3, (h - 20) // 3)
    top, bottom = 2 + pad, h - 9 - pad
    summary = f"{stack:,} chips   ·   Blinds {opening}   ·   {blinds}"
    title = "No-limit Hold'em   ·   "
    if w >= len(summary) + len(title):
        summary = title + summary
    c.center(top // 2, summary[:w], TEXT)
    c.table(top + 3, bottom + 2, 2, detail)
    plate = min(30, (w - 8) // 3)
    gap = (w - 3 * plate) // 4
    for i in range(6):
        x = (w - plate) // 2 + (i % 3 - 1) * (plate + gap)
        _seat(c, x, top if i < 3 else bottom, plate, i, names, seat, detail)

    # Paint the whole address in one style so ANSI codes never split it.
    mid = (top + 6 + bottom) // 2
    ticket = max(38, len(invite) + 6)
    c.box((w - ticket) // 2, mid - 1, ticket, 3, GOLD, INK)
    c.center(mid - 1, "  ♦  Invite  ♦  ", GOLD, INK, True)
    c.center(mid, invite, MINT, INK, True)
    if bottom - mid >= 3:
        share = " Share this code with friends online " if online else " Share with players on your LAN "
        if chat:
            last = chat[-1]
            share = f" {last['name']}: {last['text']} "[:w - 4]
        c.center(mid + 2, share, TEXT, 0x0B3836)

    y = h - 2 - int(pad >= 2)
    if ready and color and pad >= 2:
        c.center(y - 1, "▄" * 32, MINT)
        c.center(y + 1, "▀" * 32, MINT)
    if notice:
        c.center(bottom + 6, notice[:w - 2], GOLD, bold=True)
    c.center(y, action.center(32), INK if ready else MINT, MINT if ready else PANEL, True)
    c.center(h - 1, f"[{label('chat')}] Chat    [Q] Leave", MUTED)
    return centered_frame(c.render(), cols, rows, w, h)
