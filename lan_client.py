"""A player's view of a remote room. Input is always tied to a table revision."""

import shutil

import console
from engine import BLIND_GROWTHS
from lan import Stream, encode
from lan_state import restore
from lobby import lobby_frame
from room import valid_chat, valid_name, valid_table


class Session:
    def __init__(self, sock, invite):
        self.sock = sock
        self.invite = invite
        self.stream = Stream()
        self.hand = None
        self.seq = None
        self.notice = ""
        self.table = ""
        self.chat = []
        self.chat_rev = 0
        self.chatting = False
        self.chat_draft = ""
        self.blind, self.growth = 10, "double"

    def update(self, packet):
        if packet.get("type") == "error":
            error = packet.get("message")
            if not isinstance(error, str) or not error.isascii() or not error.isprintable():
                raise ValueError("Invalid response from dealer.")
            if self.seq is None:
                raise ValueError(error[:70])
            self.notice = error[:70]
            return
        names = packet.get("names")
        numbers = ("seat", "seq", "number", "wins", "level", "stack", "blind")
        if (packet.get("type") != "state" or not isinstance(names, list)
                or not 1 <= len(names) <= 6 or not all(map(valid_name, names))
                or any(type(packet.get(k)) is not int or not 0 <= packet[k] < 2**31 for k in numbers)
                or packet.get("growth") not in BLIND_GROWTHS
                or packet["blind"] < 2 or packet["blind"] % 2
                or packet["seat"] >= len(names) or type(packet.get("over")) is not bool
                or not isinstance(packet.get("offline"), list)
                or any(type(i) is not int or not 0 < i < len(names) for i in packet["offline"])
                or "hand" not in packet or not valid_table(packet.get("table"))
                or type(packet.get("chat_rev")) is not int or not 0 <= packet["chat_rev"] < 2**31
                or not isinstance(packet.get("chat"), list) or len(packet["chat"]) > 40
                or any(not isinstance(item, dict) or not valid_name(item.get("name"))
                       or not valid_chat(item.get("text")) for item in packet["chat"])):
            raise ValueError("Invalid table state.")
        self.names, self.seat = names, packet["seat"]
        self.table, self.chat, self.chat_rev = packet["table"], packet["chat"], packet["chat_rev"]
        self.seq, self.number, self.wins = packet["seq"], packet["number"], packet["wins"]
        self.stack, self.level = packet["stack"], packet["level"]
        self.blind, self.growth = packet["blind"], packet["growth"]
        self.hand = None
        if packet["hand"] is None:
            self.celebrated_hand = None
        else:
            h = restore(packet["hand"])
            if (len(h.players) != len(names) or h.players[0].seat != self.seat
                    or any(p.name != names[p.seat] for p in h.players)
                    or packet["over"] != (h.done and sum(p.stack > 0 for p in h.players) == 1)):
                raise ValueError("Inconsistent table state.")
            h.over, h.offline = packet["over"], set(packet["offline"])
            self.hand, self.players = h, h.players
        self.notice = ""

    def receive(self):
        for packet in self.stream.receive(self.sock):
            self.update(packet)

    def send(self, kind, **fields):
        self.sock.sendall(encode(dict(type=kind, seq=self.seq, **fields)))

    def draw(self, term):
        if self.hand is not None:
            term.table(self, self.notice)
        else:
            size = term.view_size(self)
            term.present(self, lobby_frame(size, term.color, term.detail, self.names, self.seat,
                                           self.invite, self.stack, self.level, self.notice, not term.live,
                                           self.table, self.chat, self.blind, self.growth,
                                           online=getattr(self, "online", False)), self.notice)
        if not term.live:
            print("> ", end="", flush=True)

    def key(self, term):
        """Refresh even while another player is deciding or someone joins."""
        while True:
            incoming, typed = console.wait(self.sock, 0.25)
            if incoming:
                self.receive()
                self.draw(term)
            elif typed:
                return term.key() if term.live else console.read_line().strip()
            elif term.live and term.size != shutil.get_terminal_size():
                self.draw(term)
