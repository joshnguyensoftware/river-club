"""Responsive Hold'em table, with a line-oriented fallback for pipes."""

import re
from textwrap import wrap

from card_art import draw_back, draw_card
from cards import best_five, describe, evaluate
from felt import Canvas, CORAL, GOLD, INK, MINT, MUTED, PANEL, TEXT
from keys import label
from portraits import ACCENTS, portrait


ESCAPE = re.compile(r"\x1b\[[0-9;]*m")
SUITS = dict(zip("cdhs", "♣♦♥♠"))


def width(text):
    return len(ESCAPE.sub("", text))


def role(hand, i):
    parts = []
    if i == hand.button:
        parts.append("D")
    if i == hand.sb:
        parts.append("SB")
    if i == hand.bb:
        parts.append("BB")
    return "/".join(parts)


def hero_hand(hand):
    hole = hand.players[0].hole
    if not hole:
        return "Watching the table"
    if hand.board:
        return describe(evaluate(hole + hand.board))
    if hole[0][0] == hole[1][0]:
        return "Pocket pair"
    return "Suited" if hole[0][1] == hole[1][1] else "Offsuit"


def street(hand):
    if hand.done:
        return "SHOWDOWN" if hand.scores else "HAND OVER"
    return hand.streets[hand.street].upper()


def finish(hand):
    if not hand.done:
        return ""
    hero = hand.players[0]
    if getattr(hand, "lan", False):
        if getattr(hand, "over", False):
            winner = next(p for p in hand.players if p.stack)
            return f"Champion: {winner.name}"
        return "Spectating" if not hero.stack else ""
    if not hero.stack:
        place = 1 + sum(p.stack > 0 or p.paid > hero.paid for p in hand.players[1:])
        return f"Out of chips · Finished #{place}"
    if not any(p.stack for p in hand.players[1:]):
        return "Table cleared! You won the tournament"
    return ""


def choices(hand):
    if hand.done:
        if getattr(hand, "lan", False):
            if not hand.host:
                return []
            return [("[Enter] Back to lobby" if getattr(hand, "over", False) else "[Enter] Next hand", MINT)]
        return [("[Enter] New tournament" if finish(hand) else "[Enter] Next hand", MINT)]
    if hand.actor != 0:
        return []
    m = hand.moves()
    call = f"Call {m.call}" if m.call else "Check"
    if m.call == hand.players[0].stack:
        call += " (all-in)"
    buttons = [(f"[{label('fold')}] Fold", 0x33495F), (f"[{label('call')}] " + call, MINT)]
    if m.minimum is not None:
        if m.minimum != m.maximum:
            buttons.append((f"[{label('raise')}] Raise" if hand.current else f"[{label('raise')}] Bet", GOLD))
        buttons.append((f"[{label('allin')}] All-in to {m.maximum}", CORAL))
    return buttons


def odds(hand):
    if hand.actor != 0:
        return ""
    call = hand.moves().call
    if not call:
        return "Free to check"
    limit = hand.players[0].paid + call
    eligible = sum(min(p.paid, limit) for p in hand.players)
    return f"Pot odds {call / (eligible + call):.0%}"


def ranking_cards(hand):
    """Best five cards for the hero, or the cards available so far."""
    hero = hand.players[0]
    if not hero.hole:
        return [], "Out of chips"
    cards = list(hero.hole) + list(hand.board)
    if len(cards) >= 5:
        score, five = best_five(cards)
        ranking = "Folded this hand" if hero.folded else describe(score)
        return five, ranking
    ranking = "Folded this hand" if hero.folded else hero_hand(hand)
    return cards, ranking


def help_keys():
    return f"[V] Hand   [{label('history')}] Hand log   [{label('help')}] Help   [{label('quit')}] Quit"


def menu_keys(hand=None, *, plain=False, short=False):
    keys = []
    if getattr(hand, "lan", False) or getattr(hand, "chat", None) is not None:
        keys.append(f"[{label('chat')}] Chat")
    if not plain:
        keys.append(f"[{label('menu')}] Menu")
    if short:
        return " ".join([*keys, f"[{label('history')}] Log", f"[{label('quit')}] Quit"])
    return "   ".join([*keys, help_keys()])


def hero_stack(hand):
    return f"{hand.players[0].stack:,}"


def turn_text(hand):
    if hand.done:
        return "HAND OVER"
    if hand.actor is None:
        return "DEALING"
    if hand.actor == 0:
        return "YOUR TURN"
    return f"{hand.players[hand.actor].name.upper()}'S TURN"


def waiting(hand):
    if hand.done:
        return "Waiting for host"
    if hand.actor is None:
        return "Dealing…"
    return turn_text(hand)


def card_size(w, h):
    sizes = ((116, 37, 13, 9), (100, 31, 11, 7), (88, 31, 9, 7),
             (88, 26, 9, 6), (74, 26, 7, 6), (88, 22, 9, 5),
             (74, 22, 7, 5), (74, 20, 7, 4))
    return next((cw, ch) for cols, rows, cw, ch in sizes if w >= cols and h >= rows)


def centered_frame(frame, columns, rows, w, h):
    margin = " " * ((columns - 2 - w) // 2)
    return "\n" * ((rows - 1 - h) // 2) + margin + frame.replace("\n", "\n" + margin)


class View:
    def __init__(self, columns, rows, color=True, plain=False, detail="high"):
        self.columns, self.rows = columns, rows
        self.color = color and not plain
        self.plain = plain
        self.detail = detail
        self.full = not plain and columns >= 76 and rows >= 21

    def face(self, card):
        return card if self.plain else card[0] + SUITS[card[1]]

    def table(self, hand, number, wins, notice="", *, dealing=False, dialog=None, rankings=False):
        if not self.full:
            return self.compact(hand, number, wins, notice, rankings=rankings)
        w, h = min(156, self.columns - 2), min(48, self.rows - 1)
        table = Table(w, h, self.color, hand, self.detail)
        frame = table.draw(number, wins, notice, dealing, dialog, rankings)
        return centered_frame(frame, self.columns, self.rows, w, h)

    def compact(self, hand, number, wins, notice, rankings=False):
        def cards(items):
            return " ".join(map(self.face, items))

        lan = getattr(hand, "lan", False)
        title = getattr(hand, "table_name", "") or ("RIVER CLUB / LAN" if lan else "RIVER CLUB")
        lines = [f"{title}   #{number}   Blinds {hand.blind // 2}/{hand.blind}",
                 f"{turn_text(hand)}   YOUR CHIPS {hero_stack(hand)}",
                 f"{street(hand)}   POT {hand.pot}   Board {cards(hand.board) or '-'}"]
        for i, p in enumerate(hand.players[1:], 1):
            if not p.hole:
                continue
            hidden = "-- --" if self.plain else "░░ ░░"
            hole = cards(p.hole) if hand.revealed and not p.folded else hidden
            action = describe(hand.scores[i]) if i in hand.scores else p.action
            bet = f" ({p.bet} in)" if p.bet and not hand.done else ""
            bot = " (bot)" if lan and p.seat in getattr(hand, "offline", ()) else ""
            lines.append(f"{p.name}{bot} {role(hand, i)} {p.stack}  {hole}  {action}{bet}")
        hero = hand.players[0]
        who = f"YOU ({hero.name})" if lan else "YOU"
        lines.append(f"{who}  {role(hand, 0)}  Stack {hero.stack}  Bet {hero.bet if not hand.done else 0}")
        state = "Folded" if hero.folded and hero.hole else hero_hand(hand)
        lines.append(f"{cards(hero.hole)}   {state}   {odds(hand)}")
        if hand.done:
            lines += [f"This hand {hand.payouts[0] - hero.paid:+}  Pots won {wins}", *hand.results, finish(hand)]
        moves = "   ".join(text for text, _ in choices(hand))
        if rankings:
            five, ranking = ranking_cards(hand)
            shown = cards(five) if five else "-"
            lines.append(f"BEST FIVE   {shown}   {ranking}")
        footer = [notice, moves or (waiting(hand) if lan else ""),
                  menu_keys(hand, plain=self.plain)]
        # When chat opens below the table, leave room for the controls.
        if not self.plain and len(lines) + len(footer) >= self.rows:
            header = "   ".join(lines[:2])
            if len(header) <= self.columns:
                lines[:2] = [header]
        room = 2 if self.plain else self.rows - 1 - sum(map(bool, lines + footer))
        if room > 0:
            for item in (getattr(hand, "chat", None) or ())[-min(room, 2):]:
                message = f"{item['name']}: {item['text']}"
                if self.plain:
                    lines.extend(wrap(message, max(1, self.columns)))
                else:
                    lines.append(message[:self.columns])
        lines.extend(footer)
        out = "\n".join(filter(None, lines))
        return out.replace("·", "-") if self.plain else out


class Table:
    def __init__(self, w, h, color, hand, detail="high"):
        self.c = Canvas(w, h, color)
        self.hand = hand
        self.detail = detail
        self.w, self.h = w, h
        # Reserve the action bar and the hero's hand first. Fit the largest
        # five-card board that still leaves room for the seats on either rail.
        self.button_h = 3 if h >= 28 else 1
        self.buttons_y = h - self.button_h - 1 - int(h >= 32)
        self.news_y = self.buttons_y - 1
        self.cw, self.ch = card_size(w, h)
        self.hero_w = max(9, self.cw)
        self.gap = 2 if w >= 108 else 1
        self.board_w = 5 * self.cw + 4 * self.gap
        self.seat_w = min(26, (w - self.board_w) // 2 - 1)
        self.seat_h = 6 if h >= 28 and self.seat_w >= 22 else 4
        self.top = 2 if h >= 29 else 1
        earliest = self.top + self.seat_h + 2
        # Keep the board, the hero's bet and both hole cards clear of chat.
        # Spend the first spare row above the message and the next below it.
        has_chat = getattr(hand, "chat", None) is not None
        first_free = earliest + 2 * self.ch + 1
        padding = self.news_y - 1 - first_free if has_chat else 0
        if h >= 34 and (not has_chat or padding >= 3):
            self.news_y -= 1
        self.chat_y = self.news_y - 1 - int(padding >= 2)
        self.hero_y = self.chat_y - self.ch - int(padding >= 1)
        latest = self.hero_y - self.ch - 1
        self.board_y = (earliest + latest) // 2

    def draw(self, number, wins, notice, dealing=False, dialog=None, rankings=False):
        c, hand = self.c, self.hand
        c.table(self.top + self.seat_h // 2, self.hero_y + self.ch // 2, self.seat_w // 3, self.detail)
        c.write(2, 0, "♠  RIVER CLUB", GOLD, bold=True)
        table_name = getattr(hand, "table_name", "")
        subtitle = table_name if table_name else ("LAN  /  HOLD'EM" if getattr(hand, "lan", False) else "NO-LIMIT HOLD'EM")
        if 18 + len(subtitle) < self.w - 28:
            c.write(18, 0, subtitle[: self.w - 46], MUTED)
        chips = f"YOUR CHIPS  {hero_stack(hand)}"
        turn = turn_text(hand)
        info = f"HAND  #{number:02}    BLINDS  {hand.blind // 2}/{hand.blind}"
        if self.w >= 110:
            info += f"    POTS WON  {wins}"
        chips_x = self.w - len(info) - len(chips) - 5
        if chips_x > 36:
            c.write(chips_x, 0, chips, GOLD, bold=True)
        c.write(self.w - len(info) - 2, 0, info, TEXT)
        if self.top >= 2:
            yours = hand.actor == 0 and not hand.done
            c.center(1, f"  {turn}  ", INK if yours else MINT, MINT if yours else PANEL, True)
        self.opponents()
        self.board(dealing)
        self.hero()
        self.controls(notice)
        if dialog:
            self.dialog(*dialog)
        elif rankings:
            self.rankings()
        return c.render()

    def dialog(self, title, lines, footer):
        c = self.c
        w, h = min(76, self.w - 2), len(lines) + 6
        x, y = (self.w - w) // 2, (self.h - h) // 2
        c.box(x, y, w, h, GOLD, PANEL)
        c.write(x + 2, y + 1, title, GOLD, bold=True)
        for j, text in enumerate(lines):
            c.write(x + 2, y + 3 + j, text, TEXT)
        c.center(y + h - 2, footer, MINT, bold=True)

    def rankings(self):
        c, hand = self.c, self.hand
        five, ranking = ranking_cards(hand)
        cw, ch, gap = 7, 4, 1
        count = max(1, len(five))
        inner = count * cw + (count - 1) * gap
        w, h = min(self.w - 2, max(36, inner + 6)), ch + 6
        x, y = (self.w - w) // 2, (self.h - h) // 2
        c.box(x, y, w, h, GOLD, PANEL)
        c.write(x + 2, y + 1, "BEST FIVE", GOLD, bold=True)
        left = x + (w - inner) // 2
        if five:
            for i, card in enumerate(five):
                draw_card(c, left + i * (cw + gap), y + 2, card, cw, ch, detail=self.detail)
        else:
            c.center(y + 3, "No cards yet", MUTED)
        c.center(y + h - 3, ranking[: w - 4], TEXT, bold=True)
        c.center(y + h - 2, "Hold V", MUTED)

    def board(self, dealing):
        c, hand = self.c, self.hand
        y = self.board_y
        label = f"  {street(hand)}   ·   ◉  POT  {hand.pot:,}  "
        c.center(y - 1 - int(y > self.top + self.seat_h + 3), label, GOLD, 0x0B3836, True)
        x = (self.w - self.board_w) // 2
        for i in range(5):
            card = hand.board[i] if i < len(hand.board) else None
            if dealing and not card and i < max(3, len(hand.board) + 1):
                draw_back(c, x, y, self.cw, self.ch)
            else:
                draw_card(c, x, y, card, self.cw, self.ch, detail=self.detail)
            x += self.cw + self.gap

    def opponents(self):
        seats = [i for i, p in enumerate(self.hand.players) if i and p.hole]
        # Seat order runs clockwise from the player at six o'clock.
        if len(seats) >= 3:
            side_y = self.board_y + (self.ch - self.seat_h) // 2
            inset = min(3, (self.w - self.board_w) // 2 - self.seat_w - 1)
            self.seat(seats[0], inset, side_y)
            self.seat(seats[-1], self.w - self.seat_w - inset, side_y)
            seats = seats[1:-1]
        spread = min(self.w // len(seats), max(self.seat_w + 2, self.w * 2 // 7))
        if len(seats) == 2:
            spread = max(spread, self.w // 3)
        left = (self.w - self.seat_w - (len(seats) - 1) * spread) // 2
        for j, i in enumerate(seats):
            self.seat(i, left + j * spread, self.top)

    def seat(self, i, x, y):
        c, hand = self.c, self.hand
        p = hand.players[i]
        turn = hand.actor == i
        winner = hand.payouts[i] > 0
        seat = getattr(p, "seat", i)
        offline = seat in getattr(hand, "offline", ())
        accent = MUTED if p.folded else ACCENTS[seat]
        edge = MINT if turn else GOLD if winner else 0x476071
        back = 0x123F3F if turn else 0x413224 if winner else PANEL
        w, h = self.seat_w, self.seat_h
        framed = h == 6
        if framed:
            c.box(x, y, w, h, edge, back)
        else:
            c.fill(x, y, w, h, back)
        if i and p.bet and not hand.done:
            c.center(y + h, f" ◉ {p.bet:,} ", GOLD, 0x103D3C, True, x=x, w=w)
        x += int(framed)
        y += int(framed)
        w -= 2 * int(framed)
        pos = role(hand, i)
        if c.color and self.detail != "low" and w - 9 >= len(p.name) + len(pos) + 1:
            portrait(c, x, y, seat, dim=p.folded)
            x += 9
            w -= 9
        else:
            x += 1
            w -= 2
        c.write(x, y, p.name, accent, bold=True)
        if pos:
            if len(pos) + len(p.name) >= w:
                pos = "D"  # heads-up button also posts the small blind
            pad = int(w > len(pos) + len(p.name) + 1)
            c.write(x + w - len(pos) - pad, y, pos, INK, GOLD if "D" in pos else MUTED, True)
        amount = f"{p.stack:,}"
        money = amount if len(amount) <= w else str(p.stack)
        c.write(x, y + 1, money, GOLD if not i else (MUTED if p.folded else TEXT), bold=True)
        if not i:
            tag = "YOUR CHIPS" if w >= 10 else "CHIPS"
            c.write(x, y + 2, tag, GOLD, bold=True)
        elif not p.folded:
            if hand.revealed:
                for n, card in enumerate(p.hole):
                    rank = "10" if card[0] == "T" else card[0]
                    ink = 0xBD1743 if card[1] in "dh" else INK
                    c.write(x + n * 4, y + 2, (rank + SUITS[card[1]]).center(3), ink, TEXT, True)
            else:
                c.write(x, y + 2, "░░ ░░", 0xBCDAFF, 0x315886, True)
        if not p.hole:
            status = "Out"
        elif p.folded:
            status = "Folded"
        elif winner:
            status = f"+{hand.payouts[i]}"
        elif hand.done:
            status = "Showdown" if w >= 8 else "Shown"
        elif turn:
            status = "YOUR TURN" if not i else "TO ACT"
            if len(status) > w:
                status = "TURN"
        elif not p.stack:
            status = "All-in"
        else:
            status = p.action.split(" ")[0] or "In hand"
        if offline:
            status = ("BOT " + status)[:w]
        c.write(x, y + 3, status if len(status) <= w else "Won", edge if winner or turn else MUTED,
                bold=turn or winner)

    def hero(self):
        c, hand = self.c, self.hand
        hero = hand.players[0]
        left = (self.w - 2 * self.hero_w - 2) // 2
        y = self.hero_y
        if hero.bet and not hand.done:
            c.center(y - 1, f" ◉ {hero.bet:,} ", GOLD, 0x103D3C, True)
        for i, card in enumerate(hero.hole):
            draw_card(c, left + i * (self.hero_w + 2), y, card, self.hero_w, self.ch,
                      dim=hero.folded, detail=self.detail)
        offset = min(5, left - self.seat_w - 1)
        panel_y = y + (self.ch - self.seat_h) // 2
        self.seat(0, left - offset - self.seat_w, panel_y)
        x = self.w - left + offset
        room = min(left - offset - 1, max(22, self.seat_w))
        title = f"YOUR CHIPS  {hero_stack(hand)}"
        state = hero_hand(hand) if not hero.folded else "Folded this hand"
        if not hero.hole:
            title, state = "SPECTATING", "Out of chips"
        elif hero.folded:
            state = "Folded this hand"
        detail = odds(hand)
        if hand.done:
            detail = f"This hand  {hand.payouts[0] - hero.paid:+,}"
        if self.seat_h == 6:
            c.box(x, panel_y, room, 6, 0x476071, PANEL)
            x += 2
            panel_y += 1
            room -= 4
        else:
            c.fill(x - 1, panel_y, room + 1, 4, PANEL)
        if len(detail) > room:
            detail = detail.replace("This hand  ", "Net ")
        c.write(x, panel_y, title[:room], GOLD, bold=True)
        for j, line in enumerate(wrap(state, room)[:2]):
            c.write(x, panel_y + 1 + j, line, TEXT, bold=True)
        c.write(x, panel_y + 3, detail, MUTED)

    def controls(self, notice):
        c, hand = self.c, self.hand
        chat = getattr(hand, "chat", ())
        if chat:
            last = chat[-1]
            c.center(self.chat_y, f"{last['name']}: {last['text']}"[:self.w], TEXT, bold=True)
        if notice:
            c.center(self.news_y, notice, CORAL, bold=True)
        elif hand.done:
            more = len(hand.results) - 1
            extra = f"   ·   {more} side pot{'s' if more > 1 else ''} [H]" if more else ""
            result = hand.results[0]
            if len(result) + len(extra) > self.w:
                result = result.split(" · ")[0]
            c.center(self.news_y, (result + extra)[:self.w], GOLD, bold=True)
        else:
            c.center(self.news_y, "     /     ".join(hand.log[-2:])[-self.w:], MUTED)
        options = choices(hand)
        if not options:
            c.center(self.buttons_y + self.button_h // 2, waiting(hand), MINT)
        else:
            available = self.w - 2 * (len(options) - 1) - 2
            extra = (available - sum(len(text) for text, _ in options)) // len(options)
            widths = [max(len(text) + 1, min(26, len(text) + extra)) for text, _ in options]
            x = (self.w - sum(widths) - 2 * (len(options) - 1)) // 2
            fold = f"[{label('fold')}]"
            for (text, bg), w in zip(options, widths):
                y = self.buttons_y
                if self.button_h == 3:
                    if c.color:
                        c.write(x, y, "▄" * w, bg)
                        c.write(x, y + 2, "▀" * w, bg)
                    else:
                        c.box(x, y, w, 3, TEXT, INK)
                    y += 1
                c.write(x, y, text.center(w), TEXT if text.startswith(fold) else INK, bg, True)
                x += w + 2
        summary = finish(hand)
        if summary:
            c.write(0, self.h - 1, summary, GOLD, bold=True)
            keys = menu_keys(hand)
            if self.w <= len(summary) + len(keys):
                keys = menu_keys(hand, short=True)
            c.write(max(0, self.w - len(keys)), self.h - 1, keys[-self.w:], MUTED)
        else:
            c.center(self.h - 1, menu_keys(hand), MUTED)
