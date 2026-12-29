"""A player's view of an online room. The invite is the room code."""

from lan import Stream, encode
from lan_client import Session
from online import connect, hello, valid_code, valid_token
from room import valid_name


class OnlineSession(Session):
    def __init__(self, sock, invite="", host=None, port=None, insecure=False):
        super().__init__(sock, invite)
        self.online = True
        self.token = ""
        self.code = invite
        self.host = host
        self.port = port
        self.insecure = insecure

    def update(self, packet):
        if packet.get("type") == "welcome":
            code, token, seat = packet.get("code"), packet.get("token"), packet.get("seat")
            name = packet.get("name")
            if (not valid_code(code) or not valid_token(token) or type(seat) is not int
                    or not 0 <= seat < 6 or not valid_name(name)):
                raise ValueError("Invalid welcome from dealer.")
            self.code = self.invite = code
            self.token = token
            self.seat = seat
            return
        super().update(packet)
        if self.hand is not None:
            self.hand.online = True
            self.hand.table_name = self.table

    def receive(self):
        try:
            super().receive()
        except (OSError, ConnectionError):
            self.resume()

    def resume(self):
        if not self.token:
            raise ConnectionError("Table closed.")
        try:
            self.sock.close()
        except OSError:
            pass
        self.sock = connect(self.host, self.port, insecure=self.insecure)
        self.stream = Stream()
        self.sock.sendall(encode(hello("resume", token=self.token)))
        super().receive()
        if self.seq is None:
            raise ConnectionError("Table closed.")
