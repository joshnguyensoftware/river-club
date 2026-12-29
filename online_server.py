#!/usr/bin/env python3
"""Authoritative online dealer. Rooms live in memory on one process."""

import argparse
import select
import socket
import ssl
import time
from collections import defaultdict, deque

from engine import BLIND_GROWTHS, STARTING_BLINDS
from lan import Stream, configure, encode
from lan_state import snapshot
from online import VERSION, new_code, new_token, valid_code, valid_token
from room import Room, valid_name, valid_table
from version import APP_VERSION


PENDING_SECONDS = 8
AWAY_SECONDS = 45
IDLE_SECONDS = 1800
MAX_ROOMS = 40
MAX_PENDING = 32
JOIN_WINDOW = 60
JOIN_LIMIT = 12


class Table:
    def __init__(self, room, code):
        self.room = room
        self.code = code
        self.tokens = {}
        self.away = {}
        self.touched = time.monotonic()


class OnlineDealer:
    def __init__(self, bind="127.0.0.1", port=47443, cert=None, key=None, plain=False,
                 away_seconds=AWAY_SECONDS, idle_seconds=IDLE_SECONDS):
        if not plain and (not cert or not key):
            raise ValueError("TLS needs --cert and --key, or use --plain on localhost.")
        if plain and bind not in ("127.0.0.1", "::1", "localhost"):
            raise ValueError("--plain is only allowed on localhost.")
        self.bind = bind
        self.port = port
        self.plain = plain
        self.away_seconds = away_seconds
        self.idle_seconds = idle_seconds
        self.context = None
        self.listener = None
        if not plain:
            self.context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            self.context.minimum_version = ssl.TLSVersion.TLSv1_2
            self.context.load_cert_chain(cert, key)
        self.rooms = {}
        self.tokens = {}
        self.peers = {}
        self.streams = {}
        self.pending = {}
        self.away_of = {}
        self.joins = defaultdict(deque)
        self.stop = False

    def __enter__(self):
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            listener.bind((self.bind, self.port))
            listener.listen(16)
            listener.setblocking(False)
            self.port = listener.getsockname()[1]
        except OSError:
            listener.close()
            raise
        self.listener = listener
        return self

    def __exit__(self, *exc):
        self.close()

    def close(self):
        self.stop = True
        for sock in list(self.streams):
            self._close_sock(sock)
        listener = self.listener
        self.listener = None
        if listener:
            listener.close()

    def serve_forever(self):
        try:
            while not self.stop:
                self.poll(0.5)
        except (OSError, ValueError):
            if not self.stop:
                raise

    def poll(self, timeout=0.5):
        if self.stop or self.listener is None:
            return
        self._expire()
        socks = [self.listener, *self.streams]
        ready, _, _ = select.select(socks, [], [], timeout)
        pending_ssl = [sock for sock in self.streams if getattr(sock, "pending", lambda: 0)()]
        for sock in list(dict.fromkeys([*ready, *pending_ssl])):
            if sock is self.listener:
                self._accept()
                continue
            if sock not in self.streams:
                continue
            try:
                for message in self.streams[sock].receive(sock):
                    try:
                        self._message(sock, message)
                    except ValueError as exc:
                        self._send(sock, {"type": "error", "message": str(exc)})
                        if sock in self.pending:
                            self._drop(sock, gone=True)
                        break
            except (OSError, ValueError, ssl.SSLError):
                self._drop(sock)

    def _accept(self):
        try:
            raw, (address, _) = self.listener.accept()
        except (BlockingIOError, ConnectionAbortedError):
            return
        if len(self.pending) >= MAX_PENDING:
            raw.close()
            return
        sock = raw
        try:
            raw.settimeout(5)
            if not self.plain:
                sock = self.context.wrap_socket(raw, server_side=True)
            configure(sock)
        except OSError:
            self._close_sock(sock)
            if sock is not raw:
                self._close_sock(raw)
            return
        self.streams[sock] = Stream(2048)
        self.pending[sock] = (time.monotonic() + PENDING_SECONDS, address)

    def _allow_join(self, address):
        now = time.monotonic()
        stamps = self.joins[address]
        while stamps and now - stamps[0] > JOIN_WINDOW:
            stamps.popleft()
        if len(stamps) >= JOIN_LIMIT:
            return False
        stamps.append(now)
        return True

    def _message(self, sock, message):
        if sock in self.pending:
            self._hello(sock, message)
            return
        code, name = self.peers[sock]
        table = self.rooms.get(code)
        if table is None or name not in table.room.names:
            raise ValueError("Table closed.")
        table.room.command(table.room.names.index(name), message)
        table.touched = time.monotonic()
        self._forget_missing(table)
        self._broadcast(table)

    def _hello(self, sock, message):
        _, address = self.pending[sock]
        if not self._allow_join(address):
            raise ValueError("Too many join attempts. Wait a minute.")
        if message.get("version") != VERSION or message.get("app") != APP_VERSION:
            raise ValueError("Update River Club, then join again.")
        kind = message.get("type")
        if kind == "create":
            table, seat, token = self._create(message)
        elif kind == "join":
            table, seat, token = self._join(message)
        elif kind == "resume":
            table, seat, token = self._resume(message)
        else:
            raise ValueError("Create, join, or resume a table.")
        del self.pending[sock]
        name = table.room.names[seat]
        self.peers[sock] = (table.code, name)
        table.away.pop(name, None)
        self.away_of.pop((table.code, name), None)
        table.touched = time.monotonic()
        self._send(sock, {"type": "welcome", "code": table.code, "token": token,
                          "seat": seat, "name": name})
        self._broadcast(table)

    def _create(self, message):
        if len(self.rooms) >= MAX_ROOMS:
            raise ValueError("The server is full. Try again later.")
        name, table_name = message.get("name"), message.get("table") or "River Club"
        stack, level = message.get("stack", 1000), message.get("level", 8)
        blind, growth = message.get("blind", 10), message.get("growth", "double")
        if not valid_name(name):
            raise ValueError("Use 1-10 letters, digits, _ or - for your name.")
        if not valid_table(table_name):
            raise ValueError("Use 1-16 letters, digits, spaces, _ or - for the table name.")
        if type(stack) is not int or not 10 <= stack <= 1_000_000:
            raise ValueError("Stack must be 10..1000000.")
        if type(level) is not int or not 0 <= level < 2**31:
            raise ValueError("Level must be 0..2147483647.")
        if blind not in STARTING_BLINDS or growth not in BLIND_GROWTHS:
            raise ValueError("Choose a listed blind and growth.")
        code = new_code()
        while code in self.rooms:
            code = new_code()
        room = Room(name, stack=stack, level=level, table=table_name, blind=blind, growth=growth)
        table = Table(room, code)
        token = new_token()
        table.tokens[name] = token
        self.rooms[code] = table
        self.tokens[token] = (code, name)
        return table, 0, token

    def _join(self, message):
        code, name = message.get("code"), message.get("name")
        if not valid_code(code) or code not in self.rooms:
            raise ValueError("No table with that code.")
        table = self.rooms[code]
        seat = table.room.join(name)
        token = new_token()
        table.tokens[name] = token
        self.tokens[token] = (code, name)
        return table, seat, token

    def _resume(self, message):
        token = message.get("token")
        if not valid_token(token) or token not in self.tokens:
            raise ValueError("That seat can no longer be reclaimed.")
        code, name = self.tokens[token]
        table = self.rooms.get(code)
        if table is None or table.tokens.get(name) != token or name not in table.room.names:
            raise ValueError("That seat can no longer be reclaimed.")
        seat = table.room.names.index(name)
        for peer, location in list(self.peers.items()):
            if location == (code, name):
                self._drop(peer, gone=True)
        return table, seat, token

    def _forget_missing(self, table):
        alive = set(table.room.names)
        for name in list(table.tokens):
            if name not in alive:
                self.tokens.pop(table.tokens.pop(name), None)
                table.away.pop(name, None)
                self.away_of.pop((table.code, name), None)

    def _broadcast(self, table):
        room = table.room
        for sock, (code, name) in list(self.peers.items()):
            if code != table.code or name not in room.names:
                continue
            seat = room.names.index(name)
            state = dict(type="state", seq=room.seq, names=room.names, seat=seat, number=room.number,
                         wins=room.wins[seat], stack=room.stack, level=room.level, over=room.over,
                         blind=room.blind, growth=room.growth,
                         offline=sorted(room.offline), hand=snapshot(room.hand, seat) if room.hand else None,
                         table=room.table, chat=list(room.chat), chat_rev=room.chat_rev)
            try:
                sock.sendall(encode(state))
            except OSError:
                self._drop(sock)

    def _send(self, sock, message):
        sock.sendall(encode(message))

    def _drop(self, sock, gone=False):
        pending = self.pending.pop(sock, None)
        location = self.peers.pop(sock, None)
        self.streams.pop(sock, None)
        self._close_sock(sock)
        if pending or location is None or gone:
            return
        code, name = location
        table = self.rooms.get(code)
        if table is None:
            return
        deadline = time.monotonic() + self.away_seconds
        table.away[name] = deadline
        self.away_of[(code, name)] = deadline

    def _expire(self):
        now = time.monotonic()
        for sock, (deadline, _) in list(self.pending.items()):
            if now >= deadline:
                self._drop(sock, gone=True)
        for (code, name), deadline in list(self.away_of.items()):
            if now < deadline:
                continue
            self.away_of.pop((code, name), None)
            table = self.rooms.get(code)
            if table is None or name not in table.room.names:
                continue
            table.away.pop(name, None)
            seat = table.room.names.index(name)
            if seat == 0:
                self._close_room(code)
            elif seat not in table.room.offline:
                table.room.leave(seat)
                token = table.tokens.pop(name, None)
                self.tokens.pop(token, None)
                self._broadcast(table)
        for code, table in list(self.rooms.items()):
            if table.room.hand is None and now - table.touched > self.idle_seconds:
                self._close_room(code)

    def _close_room(self, code):
        table = self.rooms.pop(code, None)
        if table is None:
            return
        for token in list(table.tokens.values()):
            self.tokens.pop(token, None)
        for sock, location in list(self.peers.items()):
            if location[0] == code:
                self._send_close(sock)
                self._drop(sock, gone=True)

    def _send_close(self, sock):
        try:
            self._send(sock, {"type": "error", "message": "Table closed."})
        except OSError:
            pass

    def _close_sock(self, sock):
        try:
            sock.close()
        except OSError:
            pass


def main():
    parser = argparse.ArgumentParser(description="River Club online dealer")
    parser.add_argument("--bind", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=47443)
    parser.add_argument("--cert", help="TLS certificate chain")
    parser.add_argument("--key", help="TLS private key")
    parser.add_argument("--plain", action="store_true", help="localhost-only plaintext for tests")
    args = parser.parse_args()
    with OnlineDealer(args.bind, args.port, args.cert, args.key, args.plain) as dealer:
        print(f"River Club online dealer on {dealer.bind}:{dealer.port}", flush=True)
        dealer.serve_forever()


if __name__ == "__main__":
    main()
