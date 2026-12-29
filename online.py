"""Online table invites, TLS sockets, and room codes."""

import re
import secrets
import socket
import ssl

from lan import configure
from version import APP_VERSION
import version as version_info

ONLINE_HOST = getattr(version_info, "ONLINE_HOST", "")
ONLINE_PORT = getattr(version_info, "ONLINE_PORT", 443)


VERSION = 1
CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
CODE_LENGTH = 6
TOKEN_BYTES = 16


def valid_code(code):
    return isinstance(code, str) and re.fullmatch(
        rf"[{CODE_ALPHABET}]{{{CODE_LENGTH}}}", code) is not None


def valid_token(token):
    return isinstance(token, str) and re.fullmatch(r"[A-Za-z0-9_-]{16,64}", token) is not None


def new_code():
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))


def new_token():
    return secrets.token_urlsafe(TOKEN_BYTES)


def server_address(host=None, port=None):
    host = (host or ONLINE_HOST or "").strip()
    port = ONLINE_PORT if port is None else port
    if not host:
        raise ValueError("Online play is not configured in this build. Use --online-host.")
    if not isinstance(port, int) or not 1 <= port <= 65535:
        raise ValueError("Online port must be 1..65535.")
    return host, port


def wrap_client(sock, host, insecure=False):
    context = ssl.create_default_context()
    if insecure:
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
    tls = context.wrap_socket(sock, server_hostname=host)
    configure(tls)
    return tls


def connect(host=None, port=None, insecure=False):
    host, port = server_address(host, port)
    raw = socket.create_connection((host, port), timeout=8)
    try:
        return wrap_client(raw, host, insecure=insecure)
    except OSError:
        raw.close()
        raise


def hello(kind, **fields):
    return dict(type=kind, version=VERSION, app=APP_VERSION, **fields)
