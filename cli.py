"""River Club: play a freezeout tournament from a terminal."""

import argparse
from contextlib import ExitStack
import os
import random
import secrets
import shutil
import sys
import time
from textwrap import wrap

import bots
import chat
import console
from engine import BLIND_GROWTHS, STARTING_BLINDS, Hand, Player, blind_at, positions
from felt import GOLD, INK, style
from keys import action_for, help_text, load as load_keys, use
from lan import PORT, Dealer, connect, encode
from lan_client import Session
from menu import LEVELS, load_detail, load_solo_chat, menu_frame, open_blinds, open_menu
from online import connect as connect_online, hello, server_address, valid_code
from online_client import OnlineSession
from room import Room, valid_chat, valid_name, valid_table
from update import maybe_update
from version import APP_VERSION, ONLINE_HOST
from view import View, all_in_win


NAMES = ("You", "Nova", "Otis", "Juno", "Ash", "Pip")



class Terminal:
    def __init__(self, args):
        self.live = (not args.plain and sys.stdin.isatty()
                     and sys.stdout.isatty() and (args.color or os.environ.get("TERM") != "dumb")
                     and sys.stdout.encoding.lower().replace("-", "") == "utf8"
                     and console.supports_table())
        self.color = args.color if args.color is not None else "NO_COLOR" not in os.environ
        self.detail = args.graphics or (load_detail() if self.live else "high")
        use(load_keys())
        self.legacy = self.live and console.legacy_console()
        self.animate = self.live and not args.fast
        self.size = None
        self.rankings = False

    def __enter__(self):
        if self.live:
            self.keyboard = console.Keyboard()
            print("\033[?1049h\033[?25l", end="", flush=True)
            self.keyboard.single_keys()
        return self

    def __exit__(self, *exc):
        if self.live:
            print("\033[0m\033[?25h\033[?1049l", end="", flush=True)
            self.keyboard.close()

    def draw(self, text):
        if self.live:
            # Repaint in one synchronized update, including after a resize.
            if self.legacy:
                text = text.translate(console.PLAIN_GLYPHS)
            frame = text.replace("\n", "\033[K\r\n")
            print("\033[?2026h\033[H" + frame + "\033[K\r\n\033[J\033[?2026l", end="", flush=True)
        else:
            print("\n" + text.replace("·", "-"), flush=True)

    def view_size(self, game):
        """Table size. Chat takes a strip of the same screen, so the table shrinks to fit."""
        self.size = shutil.get_terminal_size()
        if getattr(game, "chatting", False) and self.live:
            _, cols, rows, _, _ = chat.layout(*self.size)
            return cols, rows
        return self.size

    def present(self, game, frame, notice=""):
        if getattr(game, "chatting", False) and self.live:
            frame = chat.attach(frame, *self.size, self.color, game.chat,
                                getattr(game, "chat_draft", ""), notice)
        self.draw(frame)

    def table(self, game, notice="", *, dealing=False):
        cols, rows = self.view_size(game)
        view = View(cols, rows, self.color, not self.live, self.detail)
        hand = game.hand
        if hand is not None and hasattr(game, "chat"):
            hand.chat = game.chat if getattr(game, "chat_enabled", True) else None
            hand.table_name = getattr(game, "table", "")
        if hand.done and getattr(game, "celebrated_hand", None) != game.number:
            game.celebrated_hand = game.number
            if (self.animate and self.detail != "low" and view.full and not self.rankings
                    and not getattr(game, "chatting", False) and all_in_win(hand)):
                self.fireworks(game, view)
                if shutil.get_terminal_size() != self.size:
                    cols, rows = self.view_size(game)
                    view = View(cols, rows, self.color, not self.live, self.detail)
        self.present(game, view.table(hand, game.number, game.wins, notice, dealing=dealing,
                                      rankings=self.rankings), notice)

    def fireworks(self, game, view):
        """Leave pending keys and LAN updates for the normal input loop."""
        for frame in range(31):
            self.draw(view.table(game.hand, game.number, game.wins, fireworks=frame))
            if shutil.get_terminal_size() != self.size:
                break
            if getattr(game.hand, "lan", False):
                if any(console.wait(game.sock, 0.05)):
                    break
            elif self.keyboard.ready(0.05):
                break

    def text_key(self):
        return self.keyboard.read_text()

    def show_menu(self, game, settings, detail, notice, *, chat_enabled=None):
        self.size = shutil.get_terminal_size()
        self.draw(menu_frame(self.size, self.color, game, settings, detail, notice,
                             chat_enabled=chat_enabled))

    def prompt(self, text):
        if text and self.color and self.live:
            return style(GOLD, INK, True) + "  " + text + "\033[0m"
        return text

    def line(self, prompt, *, lower=True):
        if self.live:
            self.keyboard.whole_lines()
            print("\033[?25h", end="", flush=True)
        try:
            text = input(self.prompt(prompt)).strip()
            return text.lower() if lower else text
        finally:
            if self.live:
                self.keyboard.single_keys()
                print("\033[?25l", end="", flush=True)

    def key(self, prompt="", *, watch_size=False, lower=True):
        if not self.live:
            return self.line(prompt or "> ", lower=lower)
        print(self.prompt(prompt), end="", flush=True)
        if watch_size:
            while not self.keyboard.ready(0.25):
                if self.size != shutil.get_terminal_size():
                    return "resize"
        else:
            self.keyboard.ready(None)
        return self.keyboard.read()

    def pages(self, game, text):
        if not self.live:
            self.draw(text)
            self.key("[Enter] Back ")
            return
        title, body = text.split("\n\n", 1)
        cols, rows = shutil.get_terminal_size()
        view = View(cols, rows, self.color, detail=self.detail)
        width = max(8, min(cols - 8, 72))
        height = max(1, min(rows - 8, 40))
        lines = [part for line in body.splitlines() for part in wrap(line, width) or [""]]
        while lines:
            page, lines = lines[:height], lines[height:]
            footer = "[Enter] More   [Q] Back" if lines else "[Enter] Back"
            if view.full:
                self.draw(view.table(game.hand, game.number, game.wins, dialog=(title, page, footer)))
            else:
                self.draw("\n".join([title, *page, footer]))
            if self.key() in ("q", "escape"):
                break


def raise_target(hand, value):
    moves = hand.moves()
    if moves.minimum is None:
        raise ValueError("You can't raise here.")
    if value == "min":
        return moves.minimum
    if value in ("half", "pot"):
        pot = hand.pot + moves.call
        amount = pot if value == "pot" else (pot + 1) // 2
        return min(moves.maximum, max(moves.minimum, hand.current + amount))
    if not value.isascii() or not value.isdigit() or len(value) > 10:
        raise ValueError("Use a number, min, half or pot.")
    return int(value)


def action_input(term, hand, key, value):
    """Translate the same controls into a local action or a LAN request."""
    moves = hand.moves()
    chosen = action_for(key)
    if chosen == "fold" or key == "fold":
        return "fold", 0
    if chosen == "call" or key in ("call", "check", ""):
        if moves.call and key in ("", "check"):
            raise ValueError(f"Check unavailable. Call {moves.call} instead.")
        return "call", 0
    if chosen == "allin" or key in ("all-in", "allin"):
        if moves.minimum is None and moves.call != hand.players[0].stack:
            raise ValueError("All-in unavailable. Choose a listed move.")
        target = moves.maximum
    elif chosen == "raise" or key in ("raise", "bet"):
        if moves.minimum is None:
            raise ValueError("You can't raise here.")
        label = "Raise" if hand.current else "Bet"
        if not value:
            value = term.line(f"{label} to {moves.minimum}-{moves.maximum} "
                              "(min/half/pot, blank cancels): ")
        if not value:
            return None
        target = raise_target(hand, value.strip())
    else:
        raise ValueError("Unknown key. Press ? for help.")
    if target == moves.maximum:
        if term.key(f"All-in for {hand.players[0].stack} more? [y/N] ") not in ("y", "yes"):
            return None
    return ("call", 0) if moves.minimum is None else ("raise", target)


PEEK_KEY = "v"
# A terminal reports a held key as auto-repeat presses, not a key-up event.
# Allow time for the first repeat, then close soon after the repeats stop.
HOLD_SECONDS = 0.85
RELEASE_SECONDS = 0.04


def shortcut(term, game, key):
    chosen = action_for(key)
    if chosen == "quit" or key == "quit":
        return False
    if term.live and (chosen in ("menu", "settings") or key == "escape"):
        return open_menu(term, game, settings=chosen == "settings")
    if chosen == "help" or key == "help":
        term.pages(game, help_text())
        return True
    if chosen == "history" or key == "history":
        term.pages(game, f"HAND #{game.number}  /  Action log\n\n" + "\n".join(game.hand.log))
        return True
    return None


def watch_release(term, active):
    watch = getattr(term.keyboard, "release_watch", None)
    if watch:
        watch(active)


def peek_rankings(term, game):
    """Keep the hand chart up while V is held. Return a leftover key, False to quit, or None."""
    if game.hand is None:
        return None
    if not term.live:
        term.rankings = True
        term.table(game)
        term.rankings = False
        term.key("[Enter] Back ")
        return None
    term.rankings = True
    watch_release(term, True)
    redraw = True
    try:
        last = time.monotonic()
        repeating = False
        while True:
            if redraw:
                term.table(game)
                redraw = False
            hold = RELEASE_SECONDS if repeating else HOLD_SECONDS
            timeout = hold - (time.monotonic() - last)
            if timeout <= 1e-6:
                return None
            if term.size != shutil.get_terminal_size():
                redraw = True
                continue
            if not term.keyboard.ready(min(0.05, timeout)):
                continue
            key = term.keyboard.read()
            if key == console.KEY_UP:
                return None
            if key == PEEK_KEY:
                repeating = True
                last = time.monotonic()
                continue
            handled = shortcut(term, game, key)
            if handled is False:
                return False
            if handled:
                last = time.monotonic()
                redraw = True
                continue
            return key
    finally:
        watch_release(term, False)
        term.rankings = False


def pause_table(term, game, seconds, *, dealing=False):
    """Redraw during a pause so V can still open the hand chart."""
    if not term.live:
        term.table(game, dealing=dealing)
        if term.animate:
            time.sleep(seconds)
        return True
    deadline = time.monotonic() + seconds
    while True:
        term.table(game, dealing=dealing)
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return True
        if not term.keyboard.ready(min(0.05, remaining)):
            continue
        key = term.keyboard.read()
        if key == PEEK_KEY:
            result = peek_rankings(term, game)
            if result is False:
                return False
            continue
        handled = shortcut(term, game, key)
        if handled is False:
            return False


def player_turn(term, game):
    hand = game.hand
    notice = ""
    while True:
        term.table(game, notice)
        raw, _, value = term.key(watch_size=True, lower=False).partition(" ")
        key = raw.lower()
        if key == "resize":
            continue
        notice = ""
        if key == PEEK_KEY:
            leftover = peek_rankings(term, game)
            if leftover is False:
                return False
            if not leftover:
                continue
            key, _, value = leftover.partition(" ")
        if action_for(key) == "chat":
            if game.chat_enabled:
                game.notice = ""
                open_chat(term, game, value)
                notice = game.notice
            else:
                notice = "Solo chat is off. Enable it in Settings."
            continue
        handled = shortcut(term, game, key)
        if handled is False:
            return False
        if handled:
            continue
        if hand.done:
            if key in ("", "n", "next"):
                return True
            notice = "Press Enter to continue or Q to quit."
            continue
        try:
            action = action_input(term, hand, key, value)
            if not action:
                continue
            hand.act(*action)
        except ValueError as error:
            notice = str(error)
            continue
        return True


class Game:
    def __init__(self, args, rng):
        self.players = [Player(name, args.stack) for name in NAMES[:args.bots + 1]]
        self.rng = rng
        self.interval = args.level
        self.blind = getattr(args, "blind", 10)
        self.growth = getattr(args, "growth", "double")
        self.wins = self.number = 0
        self.hand = None
        self.chat_enabled = load_solo_chat()
        self.banter = chat.SoloChat(getattr(args, "seed", None))
        self.chat = self.banter.messages
        self.notice = ""

    @property
    def over(self):
        return not self.players[0].stack or not any(p.stack for p in self.players[1:])

    def deal(self):
        seats = positions(self.players, self.hand)
        blind = blind_at(self.blind, self.number, self.interval, self.growth)
        self.number += 1
        names = [p.name for p in self.players[1:] if p.stack]
        self.hand = Hand(self.players, seats, blind, self.rng)
        self.hand.chat = self.chat if self.chat_enabled else None
        self.banter.start_hand(names, first=self.number == 1, enabled=self.chat_enabled)

    def bot_turn(self):
        hand = self.hand
        i = hand.actor
        moves = hand.moves()
        move = bots.choose(
            hole=hand.players[i].hole, board=hand.board, opponents=len(hand.live) - 1,
            pot=hand.pot, call=moves.call, current=hand.current, minimum=moves.minimum,
            maximum=moves.maximum, blind=hand.blind, style=i, rng=self.rng,
        )
        hand.act(*move)
        if self.chat_enabled:
            topic = move[0]
            if not self.players[i].stack:
                topic = "all_in"
            elif topic == "call" and not moves.call:
                topic = "check"
            self.banter.react(self.players[i].name, topic)

    def play(self, term):
        self.deal()
        hand = self.hand
        while not hand.done:
            if hand.actor == 0:
                if not player_turn(term, self):
                    return False
                continue
            if term.animate and term.detail != "low" and not self.players[0].folded:
                if not pause_table(term, self, 0.16 if term.detail == "medium" else 0.32):
                    return False
                if term.detail == "high" and hand.actor is None and len(hand.live) > 1 and len(hand.board) < 5:
                    if not pause_table(term, self, 0.20, dealing=True):
                        return False
            if hand.actor is None:
                hand.advance()
            else:
                self.bot_turn()
        self.wins += bool(hand.payouts[0])
        if self.chat_enabled:
            for player, payout in zip(self.players[1:], hand.payouts[1:]):
                if payout:
                    self.banter.react(player.name, "win")
        return player_turn(term, self)


def ask(term, title, lines, prompt):
    if term.live:
        body = "\n".join([title, "", *lines, "", "Blank cancels."])
        term.draw(body)
    return term.line(prompt, lower=False)


def send_chat(term, game, value):
    text = value.strip()
    if not text:
        return
    if not valid_chat(text):
        game.notice = "Chat can use 1-80 plain characters."
        return
    if isinstance(game, Game):
        game.banter.reply(text)
    else:
        game.send("chat", text=text)


def open_chat(term, game, value=""):
    """Type in a panel beside the table. The table stays on screen."""
    if value or not term.live:
        if not value:
            value = term.line("Chat message: ", lower=False)
        send_chat(term, game, value)
        return
    game.chatting = True
    game.chat_draft = ""
    try:
        while True:
            if isinstance(game, Game):
                term.table(game, game.notice)
                typed = term.keyboard.ready(0.25)
            else:
                game.draw(term)
                incoming, typed = console.wait(game.sock, 0.25)
                if incoming:
                    game.receive()
                    continue
            if term.size != shutil.get_terminal_size():
                continue
            if not typed:
                continue
            key = term.text_key()
            if key == "escape":
                return
            if key == "enter":
                send_chat(term, game, game.chat_draft)
                game.chat_draft = ""
                continue
            if key == "backspace":
                game.chat_draft = game.chat_draft[:-1]
            elif len(key) == 1 and len(game.chat_draft) < 80:
                game.chat_draft += key
    finally:
        game.chatting = False
        game.chat_draft = ""


def lan_peek(term, game):
    """LAN version of the hand chart. Network updates keep arriving."""
    if not term.live:
        term.rankings = True
        game.draw(term)
        term.rankings = False
        term.key("[Enter] Back ")
        return None
    term.rankings = True
    watch_release(term, True)
    redraw = True
    try:
        last = time.monotonic()
        repeating = False
        while True:
            if redraw:
                game.draw(term)
                redraw = False
            hold = RELEASE_SECONDS if repeating else HOLD_SECONDS
            remaining = hold - (time.monotonic() - last)
            if remaining <= 1e-6:
                return None
            incoming, typed = console.wait(game.sock, min(0.05, remaining))
            if incoming:
                game.receive()
                redraw = True
            if typed:
                key = term.key().lower()
                if key == console.KEY_UP:
                    return None
                if key == PEEK_KEY:
                    repeating = True
                    last = time.monotonic()
                else:
                    handled = shortcut(term, game, key)
                    if handled is False:
                        return False
                    if not handled:
                        return key
                    last = time.monotonic()
                    redraw = True
    finally:
        watch_release(term, False)
        term.rankings = False


def lan_table(term, game):
    while game.seq is None:
        game.receive()
    game.draw(term)
    while True:
        raw, _, value = game.key(term).partition(" ")
        key = raw.lower()
        game.notice = ""
        if key == PEEK_KEY and game.hand is not None:
            leftover = lan_peek(term, game)
            if leftover is False:
                return
            if not leftover:
                continue
            key, _, value = leftover.partition(" ")
        if action_for(key) == "quit" or key == "quit":
            return
        if action_for(key) == "chat" or key == "chat":
            open_chat(term, game, value)
            game.draw(term)
            continue
        h = game.hand
        if h is None:
            if key == "escape":
                return
            if not game.seat and key in ("", "start"):
                game.send("start")
                continue
            game.notice = "Waiting for the host." if game.seat else "Press Enter to start."
        else:
            handled = shortcut(term, game, key)
            if handled is False:
                return
            if not handled:
                if h.done and h.host and key in ("", "n", "next"):
                    game.send("lobby" if h.over else "next")
                    continue
                if h.actor != 0:
                    game.notice = "Waiting for the host." if h.done else "Wait for your turn."
                else:
                    try:
                        action = action_input(term, h, key, value)
                        if action:
                            game.send("act", move=action[0], total=action[1])
                            continue
                    except ValueError as exc:
                        game.notice = str(exc)
        game.draw(term)


def online_session(sock, args, message):
    sock.sendall(encode(message))
    session = OnlineSession(sock, host=args.online_host, port=args.online_port,
                            insecure=args.online_insecure)
    deadline = time.monotonic() + 5
    while session.seq is None and time.monotonic() < deadline:
        session.receive()
    if not session.token or session.seq is None:
        raise ValueError(session.notice or "Could not enter the online table.")
    return session


def multiplayer(term, args, mode):
    name = args.name
    table = args.table
    invite = args.join
    online = mode in ("host-online", "join-online")
    if mode in ("host", "host-online") and not table and term.live:
        table = ask(
            term, "HOST AN ONLINE TABLE" if online else "HOST A LAN TABLE",
            ["Step 1 of 2: table name.",
             "This is the table name. It is not your player name.",
             "1-16 letters, digits, spaces, _ or -."],
            "Table name: ")
        if not table:
            return
    if not name and term.live:
        step = "Step 2 of 2: your player name." if mode in ("host", "host-online") else "Your player name."
        name = ask(
            term, "PLAYER NAME",
            [step, "This is the name other players see at the table.",
             "It is not the table name.",
             "1-10 letters, digits, _ or -."],
            "Player name: ")
        if not name:
            return
    if name and not valid_name(name):
        raise ValueError("Use 1-10 letters, digits, _ or - for your player name.")
    if table and not valid_table(table):
        raise ValueError("Use 1-16 letters, digits, spaces, _ or - for the table name.")
    if mode in ("host", "host-online") and term.live and not getattr(args, "quick", False):
        chosen = open_blinds(term, getattr(args, "blind", 10), args.level, getattr(args, "growth", "double"))
        if not chosen:
            return
        args.blind, args.level, args.growth = chosen
    with ExitStack() as stack:
        if mode == "host":
            room = Room(name or "Host", stack=args.stack, level=args.level, table=table or "River Club",
                        blind=getattr(args, "blind", 10), growth=getattr(args, "growth", "double"))
            dealer = stack.enter_context(Dealer(room, args.bind, args.port))
            sock, invite = dealer.client, dealer.invite
            lan_table(term, Session(sock, invite))
            return
        if mode == "join":
            if not invite:
                invite = ask(
                    term, "JOIN A LAN TABLE",
                    ["Paste the invite from the host.", "Example: 192.168.1.20:47321/123456"],
                    "Host invite: ")
                if not invite:
                    return
            sock = stack.enter_context(connect(invite, name or f"Guest{secrets.randbelow(10000)}"))
            lan_table(term, Session(sock, invite))
            return
        host, port = server_address(args.online_host, args.online_port)
        args.online_host, args.online_port = host, port
        sock = stack.enter_context(connect_online(host, port, insecure=args.online_insecure))
        player = name or f"Guest{secrets.randbelow(10000)}"
        if mode == "host-online":
            session = online_session(sock, args, hello(
                "create", name=player, table=table or "River Club", stack=args.stack,
                level=args.level, blind=getattr(args, "blind", 10),
                growth=getattr(args, "growth", "double")))
        else:
            code = (args.join_online or "").strip().upper()
            if not code:
                code = ask(
                    term, "JOIN AN ONLINE TABLE",
                    ["Enter the room code from the host.", "Example: K7M2PQ"],
                    "Room code: ")
                if not code:
                    return
                code = code.strip().upper()
            if not valid_code(code):
                raise ValueError("Use the 6-character room code from the host.")
            session = online_session(sock, args, hello("join", name=player, code=code))
        lan_table(term, session)


def play(term, args, game):
    direct = ("host" if getattr(args, "host", False) else
              "join" if getattr(args, "join", None) else
              "host-online" if getattr(args, "host_online", False) else
              "join-online" if getattr(args, "join_online", None) else None)
    if direct:
        try:
            multiplayer(term, args, direct)
        except (OSError, ValueError) as exc:
            kind = "Online" if "online" in direct else "LAN"
            raise SystemExit(f"{kind}: {exc}") from None
        return False
    if term.live and not args.quick:
        while True:
            choice = open_menu(term, game)
            if not choice:
                return False
            if choice is True:
                if game.hand is None:
                    chosen = open_blinds(term, game.blind, game.interval, game.growth)
                    if not chosen:
                        continue
                    args.blind, args.level, args.growth = chosen
                    game.blind, game.interval, game.growth = args.blind, args.level, args.growth
                break
            try:
                multiplayer(term, args, choice)
            except (OSError, ValueError) as exc:
                kind = "ONLINE" if "online" in str(choice) else "LAN"
                term.draw(f"RIVER CLUB  /  {kind}\n\n{exc}")
                term.key("[Enter] Back to menu ")
    return True


def main():
    if sys.version_info < (3, 10):
        raise SystemExit("River Club needs Python 3.10 or newer.")
    maybe_update()
    parser = argparse.ArgumentParser(description="River Club | Solo, LAN, and online no-limit Texas Hold'em")
    parser.add_argument("--version", action="version", version=f"River Club {APP_VERSION}")
    parser.add_argument("--no-update", action="store_true", help="skip the launch update check")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--host", action="store_true", help="open a LAN lobby")
    mode.add_argument("--join", metavar="IP:PORT/CODE", help="join a LAN lobby by invite")
    mode.add_argument("--host-online", action="store_true", help="open an online lobby")
    mode.add_argument("--join-online", metavar="CODE", help="join an online lobby by room code")
    parser.add_argument("--online-host", help="online dealer hostname")
    parser.add_argument("--online-port", type=int, help="online dealer port")
    parser.add_argument("--online-insecure", action="store_true",
                        help="skip TLS certificate checks; localhost testing only")
    parser.add_argument("--name", help="player name (1-10 letters, digits, _ or -)")
    parser.add_argument("--table", help="LAN table name, separate from the host player name")
    parser.add_argument("--bind", metavar="IP", help="host on this local IPv4 interface")
    parser.add_argument("--port", type=int, default=PORT, help=f"host TCP port (default {PORT}, 0 = automatic)")
    parser.add_argument("--bots", type=int, choices=range(1, 6), default=5, help="opponents (default 5)")
    parser.add_argument("--stack", type=int, default=1000, help="starting chips per seat (default 1000)")
    parser.add_argument("--blind", type=int, default=10, choices=STARTING_BLINDS,
                        help="starting big blind (default 10, so 5/10)")
    parser.add_argument("--level", type=int, default=8, help="hands between blind increases (0 = fixed)")
    parser.add_argument("--growth", choices=BLIND_GROWTHS, default="double",
                        help="how blinds increase: double or linear (default double)")
    parser.add_argument("--seed", type=int, help="repeat a solo game with the same moves")
    parser.add_argument("--fast", action="store_true", help="skip pauses between actions")
    parser.add_argument("--quick", action="store_true", help="skip the opening menu")
    parser.add_argument("--graphics", choices=LEVELS, help="override saved graphics for this session")
    parser.add_argument("--plain", action="store_true", help="ASCII, line commands, no screen clearing")
    parser.add_argument("--color", action=argparse.BooleanOptionalAction,
                        help="enable or disable the true-color table (default: automatic)")
    args = parser.parse_args()
    if not 10 <= args.stack <= 1_000_000 or not 0 <= args.level < 2**31:
        parser.error("--stack must be 10..1000000 and --level must be 0..2147483647")
    if not 0 <= args.port <= 65535:
        parser.error("--port must be 0..65535")
    if args.online_port is not None and not 1 <= args.online_port <= 65535:
        parser.error("--online-port must be 1..65535")
    if args.online_insecure:
        dealer = (args.online_host or ONLINE_HOST).strip()
        if dealer not in ("127.0.0.1", "localhost", "::1"):
            parser.error("--online-insecure is only allowed with a localhost dealer")
    rng = random.Random(args.seed)
    game = Game(args, rng)
    try:
        with Terminal(args) as term:
            if not play(term, args, game):
                return
            while game.play(term):
                if game.over:
                    chat_enabled = game.chat_enabled
                    game = Game(args, rng)
                    game.chat_enabled = chat_enabled
    except (EOFError, KeyboardInterrupt):
        pass
    if game.hand is None:
        return
    completed = game.number - int(game.hand is not None and not game.hand.done)
    print(f"\nRiver Club | Hands completed: {completed} | Pots won: {game.wins}")
