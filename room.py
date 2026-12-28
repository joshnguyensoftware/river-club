"""Authoritative LAN tournament. Only the dealer thread mutates this state."""

import random
import re

import bots
from engine import Hand, Player, blind_at, positions


def valid_name(name):
    return isinstance(name, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,10}", name) is not None


def valid_table(name):
    return isinstance(name, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 _-]{0,15}", name) is not None


def valid_chat(text):
    return (isinstance(text, str) and text.isascii() and text.isprintable()
            and 1 <= len(text) <= 80 and text == text.strip())


class Room:
    def __init__(self, host, stack=1000, level=8, rng=None, table="River Club",
                 blind=10, growth="double"):
        if not valid_table(table):
            raise ValueError("Use 1-16 letters, digits, spaces, _ or - for the table name.")
        self.table = table
        self.stack = stack
        self.level = level
        self.blind = blind
        self.growth = growth
        # Never use the solo replay seed to deal a network game.
        self.rng = rng or random.SystemRandom()
        self.seq = self.number = self.chat_rev = 0
        self.hand = None
        self.names = []
        self.offline = set()
        self.wins = []
        self.chat = []
        self.join(host)

    def add_chat(self, seat, text):
        if not valid_chat(text):
            raise ValueError("Chat can use 1-80 plain characters.")
        self.chat.append({"name": self.names[seat], "text": text})
        del self.chat[:-40]
        self.chat_rev += 1

    @property
    def over(self):
        return bool(self.hand and self.hand.done and sum(p.stack > 0 for p in self.hand.players) == 1)

    def join(self, name):
        if self.hand is not None:
            raise ValueError("Tournament already started. Join at the next lobby.")
        if len(self.names) >= 6:
            raise ValueError("This table is full.")
        if not valid_name(name):
            raise ValueError("Use 1-10 letters, digits, _ or - for your name.")
        if name.lower() in (n.lower() for n in self.names):
            raise ValueError("Name already taken. Choose another.")
        self.names.append(name)
        self.wins.append(0)
        self.seq += 1
        return len(self.names) - 1

    def leave(self, seat):
        if not 0 < seat < len(self.names):
            raise ValueError("Only guests can leave a running room.")
        if self.hand is None:
            self.names.pop(seat)
            self.wins.pop(seat)
        else:
            self.offline.add(seat)
            self.hand.log.append(f"{self.names[seat]} left · computer takes over")
            if not self.hand.done:
                self._settle()
        self.seq += 1

    def _deal(self):
        players = (self.hand.players if self.hand else
                   [Player(name, self.stack) for name in self.names])
        self.hand = Hand(players, positions(players, self.hand),
                         blind_at(self.blind, self.number, self.level, self.growth), self.rng)
        self.number += 1

    def _settle(self):
        """Finish closed streets and play abandoned seats until human input is due."""
        h = self.hand
        while not h.done:
            i = h.actor
            if i is None:
                h.advance()
            elif i in self.offline:
                m = h.moves()
                h.act(*bots.choose(
                    hole=h.players[i].hole, board=h.board, opponents=len(h.live) - 1,
                    pot=h.pot, call=m.call, current=h.current, minimum=m.minimum,
                    maximum=m.maximum, blind=h.blind, style=i, rng=self.rng,
                ))
            else:
                return
        for i, payout in enumerate(h.payouts):
            self.wins[i] += bool(payout)

    def command(self, seat, message):
        if not 0 <= seat < len(self.names) or seat in self.offline:
            raise ValueError("Not seated.")
        kind = message.get("type")
        if kind == "chat":
            # Chat stays available in the lobby and during a hand, and it does
            # not advance the action sequence a player is about to answer.
            self.add_chat(seat, message.get("text"))
            return
        if kind == "start":
            if seat or self.hand:
                raise ValueError("Only the host can start from the lobby.")
            if len(self.names) < 2:
                raise ValueError("Waiting for at least one guest.")
            self._deal()
        elif self.hand is None:
            raise ValueError("Waiting for the host to start.")
        elif type(message.get("seq")) is not int or message["seq"] != self.seq:
            raise ValueError("Table changed. Choose your action again.")
        elif kind == "lobby":
            if seat or not self.over:
                raise ValueError("Only the host can reopen a finished tournament.")
            self.names = [n for i, n in enumerate(self.names) if i not in self.offline]
            self.offline.clear()
            self.wins = [0] * len(self.names)
            self.number = 0
            self.hand = None
        elif kind == "next":
            if seat or not self.hand.done or self.over:
                raise ValueError("Only the host can continue after a hand.")
            self._deal()
        elif kind == "act":
            if self.hand.actor != seat:
                raise ValueError("Wait for your turn.")
            move, total = message.get("move"), message.get("total", 0)
            if type(total) is not int or (move != "raise" and total != 0):
                raise ValueError("Invalid bet amount.")
            self.hand.act(move, total)
        else:
            raise ValueError("Unknown table command.")
        if self.hand:
            self._settle()
        self.seq += 1
