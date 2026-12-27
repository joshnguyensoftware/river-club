"""Exercise the actual TCP dealer and client, using only ephemeral loopback ports."""

import random
import socket
import unittest
from contextlib import ExitStack

from lan import Dealer, Stream, connect, encode, parse_invite
from lan_client import Session
from room import Room
from view import View


class NetworkTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        room = Room("Host", stack=100, level=1, rng=random.Random(19))
        self.dealer = self.stack.enter_context(Dealer(room, "127.0.0.1", 0))
        self.host = Session(self.dealer.client, self.dealer.invite)
        self.host.receive()
        self.clients = [self.host]

    def join(self, name, invite=None):
        invite = invite or self.dealer.invite
        client = Session(self.stack.enter_context(connect(invite, name)), invite)
        client.receive()
        for previous in self.clients:
            previous.receive()
            self.assertEqual(previous.seq, client.seq)
        self.clients.append(client)
        return client

    def command(self, client, kind, **fields):
        old = client.seq
        client.send(kind, **fields)
        for c in self.clients:
            c.receive()
            self.assertGreater(c.seq, old)
            self.assertFalse(c.notice)
        self.assertEqual(len({c.seq for c in self.clients}), 1)

    def test_invite_rejections_do_not_disturb_lobby(self):
        ip, port, code = parse_invite(self.dealer.invite)
        wrong = f"{ip}:{port}/{(int(code) + 1) % 1000000:06d}"
        with self.assertRaisesRegex(ValueError, "code"):
            self.join("Guest", wrong)
        with self.assertRaisesRegex(ValueError, "taken"):
            self.join("HOST")
        for invalid in ["example.com:4321/123456", "127.0.0.1:0/123456", "127.0.0.1:42/no"]:
            with self.assertRaises(ValueError):
                parse_invite(invalid)
        self.join("Guest")
        self.command(self.host, "start")
        with self.assertRaisesRegex(ValueError, "already started"):
            self.join("Late")

    def test_private_cards_turn_validation_and_fold(self):
        guest = self.join("Alice")
        guest.send("start")
        guest.receive()
        self.assertIn("host", guest.notice)
        self.command(self.host, "start")
        for c in self.clients:
            self.assertEqual(c.hand.players[1].hole, ["??", "??"])
            self.assertNotIn("??", c.hand.players[0].hole)
        guest.send("act", move="raise", total=100)
        guest.receive()
        self.assertIn("turn", guest.notice)
        old = guest.seq
        self.command(self.host, "act", move="raise", total=40)
        self.assertEqual(guest.hand.moves().call, 30)
        guest.sock.sendall(encode({"type": "act", "seq": old, "move": "fold"}))
        guest.receive()
        self.assertIn("changed", guest.notice)
        self.command(guest, "act", move="fold")
        self.assertFalse(self.host.hand.revealed)
        self.assertEqual(self.host.hand.players[1].hole, ["??", "??"])
        self.command(self.host, "next")
        self.assertEqual(guest.hand.actor, 0)

    def test_leave_in_lobby_and_during_play(self):
        early = self.join("Early")
        last = self.join("Last")
        early.sock.close()
        self.clients.remove(early)
        for c in self.clients:
            c.receive()
            self.assertEqual(c.names, ["Host", "Last"])
        self.assertEqual(last.seat, 1)
        self.command(self.host, "start")
        self.command(self.host, "act", move="call")
        last.sock.close()
        self.host.receive()
        self.assertEqual(self.host.hand.offline, {1})
        self.assertNotEqual(self.host.hand.actor, 1)
        self.assertTrue(any("computer" in line for line in self.host.hand.log))

    def test_six_players_through_elimination_and_rematch(self):
        for i in range(1, 6):
            self.join(f"Player_{i:03}")
        self.command(self.host, "start")
        for _ in range(400):
            h = self.host.hand
            for client in self.clients:
                self.assertEqual(h.board, client.hand.board)
                self.assertEqual(h.pot, client.hand.pot)
                self.assertEqual(h.done, client.hand.done)
                self.assertEqual(client.hand.players[0].seat, client.seat)
                self.assertEqual(sum(p.stack for p in client.players) + (0 if h.done else h.pot), 600)
            if h.over:
                break
            if h.done:
                for client in self.clients:
                    View(80, 24).table(client.hand, client.number, client.wins)
                self.command(self.host, "next")
            else:
                self.assertEqual(self.clients[h.actor].hand.actor, 0)
                self.command(self.clients[h.actor], "act", move="call")
        self.assertTrue(self.host.hand.over)
        self.command(self.host, "lobby")
        self.assertTrue(all(c.hand is None for c in self.clients))
        self.command(self.host, "start")
        self.assertEqual(self.host.number, 1)

    def test_host_shutdown_releases_clients_and_port(self):
        with Dealer(Room("A"), "127.0.0.1", 0) as dealer:
            guest = self.stack.enter_context(connect(dealer.invite, "B"))
            self.assertEqual(Stream().receive(guest)[0]["seat"], 1)
        self.assertFalse(dealer.thread.is_alive())
        self.assertEqual(guest.recv(1), b"")
        with Dealer(Room("New"), "127.0.0.1", dealer.port):
            pass

    def test_partial_and_coalesced_records(self):
        a, b = socket.socketpair()
        with a, b:
            stream = Stream(32)
            a.sendall(b'{"type":"fo')
            self.assertEqual(stream.receive(b), [])
            a.sendall(b'ld"}\n{"type":"call"}\n')
            self.assertEqual(stream.receive(b), [{"type": "fold"}, {"type": "call"}])
            a.sendall(b"x" * 33)
            self.assertEqual(stream.receive(b), [])
            with self.assertRaises(ValueError):
                stream.receive(b)
