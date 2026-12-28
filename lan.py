"""Direct IPv4 table invites and newline-delimited JSON for trusted LANs."""

import ipaddress
import json
import secrets
import select
import socket
import threading
import time

from lan_state import snapshot
from room import valid_name
from version import APP_VERSION


PORT = 47321
VERSION = 3
LOCAL = tuple(map(ipaddress.ip_network, (
    "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "169.254.0.0/16", "127.0.0.0/8",
)))


def local(address):
    ip = ipaddress.IPv4Address(address)
    return any(ip in network for network in LOCAL)


def lan_address():
    """Find a local interface, without contacting other machines or the internet."""
    addresses = []
    try:
        import fcntl
        import struct
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            for _, name in socket.if_nameindex():
                try:
                    interface = struct.pack("256s", name.encode()[:15])
                    info = fcntl.ioctl(sock.fileno(), 0x8915, interface)  # Linux SIOCGIFADDR
                    addresses.append((not name.startswith(("en", "eth", "wl")), socket.inet_ntoa(info[20:24])))
                except OSError:
                    continue
    except (ImportError, OSError):
        pass
    if not addresses:
        # Windows and macOS: ask which local address the default route uses.
        # Connecting a UDP socket sends nothing. 192.0.2.1 is a documentation address.
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
                sock.connect(("192.0.2.1", 9))
                ip = sock.getsockname()[0]
            if local(ip) and not ip.startswith("127."):
                return ip
        except OSError:
            pass
    if not addresses:
        try:
            addresses = [(False, ip) for ip in socket.gethostbyname_ex(socket.gethostname())[2]]
        except OSError:
            pass
    for _, ip in sorted(addresses):
        if local(ip) and not ip.startswith("127."):
            return ip
    raise ValueError("No LAN address found. Connect to Wi-Fi or specify --bind with your local IPv4.")


def parse_invite(text):
    try:
        endpoint, code = text.strip().split("/")
        address, port = endpoint.split(":")
        if (local(address) and port.isascii() and port.isdigit() and 1 <= int(port) <= 65535
                and len(code) == 6 and code.isascii() and code.isdigit()):
            return address, int(port), code
    except ValueError:
        pass
    raise ValueError("Use the full LAN invite, for example 192.168.1.20:47321/123456.")


def encode(message):
    return json.dumps(message, separators=(",", ":"), allow_nan=False).encode("ascii") + b"\n"


class Stream:
    """Keep partial TCP records across reads. Never deserialize Python objects."""
    def __init__(self, limit=524288):
        self.data = bytearray()
        self.limit = limit

    def receive(self, sock):
        block = sock.recv(min(65536, self.limit))
        if not block:
            raise ConnectionError("Table closed.")
        self.data.extend(block)
        frames = self.data.split(b"\n")
        self.data = frames.pop()
        if len(self.data) > self.limit or any(len(f) > self.limit for f in frames):
            raise ValueError("Message too long.")
        try:
            messages = [json.loads(f.decode("ascii")) for f in frames]
        except (ValueError, RecursionError):
            raise ValueError("Unreadable table message.") from None
        if not all(isinstance(m, dict) for m in messages):
            raise ValueError("Invalid table message.")
        return messages


def configure(sock):
    sock.settimeout(2)
    sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
    if all(hasattr(socket, opt) for opt in ("TCP_KEEPIDLE", "TCP_KEEPINTVL", "TCP_KEEPCNT")):
        sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPIDLE, 20)
        sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPINTVL, 5)
        sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPCNT, 3)


def connect(invite, name):
    address, port, code = parse_invite(invite)
    if not valid_name(name):
        raise ValueError("Use 1-10 letters, digits, _ or - for your name.")
    sock = socket.create_connection((address, port), timeout=5)
    try:
        configure(sock)
        sock.sendall(encode({"type": "join", "version": VERSION, "app": APP_VERSION,
                             "name": name, "code": code}))
        return sock
    except OSError:
        sock.close()
        raise


class Dealer:
    """One event loop owns the room. The host's private socket is never on TCP."""
    def __init__(self, room, bind=None, port=PORT):
        self.room = room
        self.address = bind or lan_address()
        if not local(self.address):
            raise ValueError("Host on a private LAN IPv4 address.")
        self.port = port
        self.code = f"{secrets.randbelow(1000000):06}"
        self.peers = {}
        self.streams = {}
        self.pending = {}
        self.stop = threading.Event()

    def __enter__(self):
        self.listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            # On Windows SO_REUSEADDR would let another program take over the port.
            reuse = getattr(socket, "SO_EXCLUSIVEADDRUSE", socket.SO_REUSEADDR)
            self.listener.setsockopt(socket.SOL_SOCKET, reuse, 1)
            self.listener.bind((self.address, self.port))
            self.listener.listen(8)
            self.listener.setblocking(False)
            self.port = self.listener.getsockname()[1]
            self.invite = f"{self.address}:{self.port}/{self.code}"
            self.client, self.host = socket.socketpair()
        except OSError:
            self.listener.close()
            raise
        self.host.settimeout(2)
        self.client.settimeout(2)
        self.peers[self.host] = self.room.names[0]
        self.streams[self.host] = Stream(2048)
        self.thread = threading.Thread(target=self._serve, name="river-club-dealer")
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.stop.set()
        self.client.close()
        self.thread.join()

    def _drop(self, sock):
        name = self.peers.pop(sock, None)
        self.streams.pop(sock, None)
        self.pending.pop(sock, None)
        sock.close()
        if sock is self.host:
            self.stop.set()
        elif name:
            self.room.leave(self.room.names.index(name))

    def _broadcast(self):
        r = self.room
        for sock, name in list(self.peers.items()):
            i = r.names.index(name)
            state = dict(type="state", seq=r.seq, names=r.names, seat=i, number=r.number,
                         wins=r.wins[i], stack=r.stack, level=r.level, over=r.over,
                         blind=r.blind, growth=r.growth,
                         offline=sorted(r.offline), hand=snapshot(r.hand, i) if r.hand else None,
                         table=r.table, chat=list(r.chat), chat_rev=r.chat_rev)
            try:
                sock.sendall(encode(state))
            except OSError:
                self._drop(sock)
                # An abandoned seat may have acted. Refresh the whole table.
                if not self.stop.is_set():
                    self._broadcast()
                return

    def _message(self, sock, message):
        if sock in self.pending:
            if (message.get("type") != "join" or message.get("version") != VERSION
                    or message.get("app") != APP_VERSION):
                raise ValueError("Update River Club, then join again.")
            if message.get("code") != self.code:
                raise ValueError("Incorrect invite code.")
            name = message.get("name")
            self.room.join(name)
            self.peers[sock] = name
            del self.pending[sock]
        else:
            seat = self.room.names.index(self.peers[sock])
            self.room.command(seat, message)

    def _accept(self):
        try:
            sock, (address, _) = self.listener.accept()
        except (BlockingIOError, ConnectionAbortedError):
            return
        if not local(address) or len(self.pending) >= 8:
            sock.close()
            return
        try:
            configure(sock)
        except OSError:
            sock.close()
            return
        self.streams[sock] = Stream(2048)
        self.pending[sock] = time.monotonic() + 6

    def _serve(self):
        try:
            self._broadcast()
            while not self.stop.is_set():
                previous = self.room.seq, self.room.chat_rev
                ready, _, _ = select.select([self.listener, *self.streams], [], [], 0.5)
                for sock in ready:
                    if sock is self.listener:
                        self._accept()
                        continue
                    try:
                        for msg in self.streams[sock].receive(sock):
                            try:
                                self._message(sock, msg)
                            except ValueError as exc:
                                sock.sendall(encode({"type": "error", "message": str(exc)}))
                                if sock in self.pending:
                                    self._drop(sock)
                                break
                    except (OSError, ValueError):
                        self._drop(sock)
                for sock, deadline in list(self.pending.items()):
                    if time.monotonic() >= deadline:
                        self._drop(sock)
                if not self.stop.is_set() and (self.room.seq, self.room.chat_rev) != previous:
                    self._broadcast()
        finally:
            for sock in self.streams:
                sock.close()
            self.listener.close()
