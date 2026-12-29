"""Exercise the online dealer over localhost TLS and plaintext."""

import socket
import subprocess
import tempfile
import threading
import time
import unittest
from contextlib import ExitStack
from pathlib import Path

from lan import Stream, encode
from online import VERSION, connect, hello, valid_code
from online_client import OnlineSession
from online_server import OnlineDealer
from version import APP_VERSION


def wait_for(session):
    deadline = time.monotonic() + 2
    while session.seq is None and time.monotonic() < deadline:
        session.receive()
    if session.seq is None:
        raise AssertionError("No table state arrived.")


def wait_until(session, predicate, timeout=2):
    deadline = time.monotonic() + timeout
    last_error = None
    while time.monotonic() < deadline:
        if predicate(session):
            return
        try:
            session.receive()
        except (OSError, ValueError, ConnectionError) as exc:
            last_error = exc
            if predicate(session):
                return
        if predicate(session):
            return
    raise AssertionError(f"Condition not reached: {last_error}")


class OnlineTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.tmp = self.stack.enter_context(tempfile.TemporaryDirectory())
        self.cert = Path(self.tmp) / "cert.pem"
        self.key = Path(self.tmp) / "key.pem"
        subprocess.run(
            ["openssl", "req", "-x509", "-newkey", "rsa:2048", "-keyout", str(self.key),
             "-out", str(self.cert), "-days", "1", "-nodes", "-subj", "/CN=localhost"],
            check=True, capture_output=True,
        )
        self.dealer = self.stack.enter_context(
            OnlineDealer("127.0.0.1", 0, str(self.cert), str(self.key)))
        self.thread = threading.Thread(target=self.dealer.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self._stop)

    def _stop(self):
        self.dealer.close()
        self.thread.join(timeout=2)

    def open(self, message):
        sock = self.stack.enter_context(connect("127.0.0.1", self.dealer.port, insecure=True))
        sock.sendall(encode(message))
        session = OnlineSession(sock, host="127.0.0.1", port=self.dealer.port, insecure=True)
        wait_for(session)
        return session

    def test_create_join_hides_cards_and_plays(self):
        host = self.open(hello("create", name="Host", table="Friday", stack=100, level=0))
        self.assertTrue(valid_code(host.code))
        guest = self.open(hello("join", name="Alice", code=host.code))
        host.receive()
        self.assertEqual(host.names, ["Host", "Alice"])
        host.send("start")
        host.receive()
        guest.receive()
        self.assertEqual(guest.hand.players[1].hole, ["??", "??"])
        self.assertNotIn("??", guest.hand.players[0].hole)
        actor = host if host.hand.actor == 0 else guest
        actor.send("act", move="fold")
        host.receive()
        guest.receive()
        self.assertTrue(host.hand.done)

    def test_wrong_code_and_version_are_rejected(self):
        host = self.open(hello("create", name="Host", table="Friday", stack=100, level=0))
        sock = connect("127.0.0.1", self.dealer.port, insecure=True)
        self.addCleanup(sock.close)
        sock.sendall(encode(hello("join", name="Bob", code="ZZZZZZ")))
        with self.assertRaisesRegex(ValueError, "code"):
            OnlineSession(sock).receive()
        sock = connect("127.0.0.1", self.dealer.port, insecure=True)
        self.addCleanup(sock.close)
        sock.sendall(encode(dict(type="join", version=VERSION, app="0.0.0",
                                 name="Bob", code=host.code)))
        with self.assertRaisesRegex(ValueError, "Update"):
            OnlineSession(sock).receive()

    def test_resume_reclaims_the_same_seat(self):
        host = self.open(hello("create", name="Host", table="Friday", stack=100, level=0))
        guest = self.open(hello("join", name="Alice", code=host.code))
        token = guest.token
        guest.sock.close()
        time.sleep(0.2)
        sock = connect("127.0.0.1", self.dealer.port, insecure=True)
        self.addCleanup(sock.close)
        sock.sendall(encode(hello("join", name="Alice", code=host.code)))
        with self.assertRaisesRegex(ValueError, "taken"):
            OnlineSession(sock).receive()
        resumed = self.open(hello("resume", token=token))
        self.assertEqual(resumed.seat, 1)
        self.assertEqual(resumed.names, ["Host", "Alice"])

    def test_guest_timeout_frees_the_lobby_seat(self):
        self.dealer.away_seconds = 0.3
        host = self.open(hello("create", name="Host", table="Friday", stack=100, level=0))
        guest = self.open(hello("join", name="Alice", code=host.code))
        host.receive()
        guest.sock.close()
        wait_until(host, lambda session: session.names == ["Host"])
        late = self.open(hello("join", name="Alice", code=host.code))
        self.assertEqual(late.seat, 1)

    def test_host_timeout_closes_the_table(self):
        self.dealer.away_seconds = 0.3
        host = self.open(hello("create", name="Host", table="Friday", stack=100, level=0))
        guest = self.open(hello("join", name="Alice", code=host.code))
        host.sock.close()
        wait_until(guest, lambda session: "closed" in session.notice.lower())
        self.assertIn("closed", guest.notice.lower())

    def test_plain_mode_is_localhost_only(self):
        with self.assertRaisesRegex(ValueError, "localhost"):
            OnlineDealer("0.0.0.0", 0, plain=True)

    def test_tls_is_required_without_plain(self):
        with self.assertRaisesRegex(ValueError, "TLS"):
            OnlineDealer("127.0.0.1", 0)


class PlainOnlineTests(unittest.TestCase):
    def test_plaintext_localhost_create(self):
        with OnlineDealer("127.0.0.1", 0, plain=True) as dealer:
            thread = threading.Thread(target=dealer.serve_forever, daemon=True)
            thread.start()
            try:
                sock = socket.create_connection(("127.0.0.1", dealer.port), timeout=2)
                with sock:
                    sock.sendall(encode(hello("create", name="Host", table="Local", stack=50, level=0)))
                    packet = Stream().receive(sock)[0]
                    self.assertEqual(packet["type"], "welcome")
                    self.assertEqual(packet["name"], "Host")
                    self.assertEqual(APP_VERSION, hello("create")["app"])
            finally:
                dealer.close()
                thread.join(timeout=2)
