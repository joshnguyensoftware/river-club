"""Replace an installed River Club zipapp with a newer published release."""

import hashlib
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path
from urllib.parse import urljoin, urlparse

from version import APP_VERSION, UPDATE_URL

MAX_DOWNLOAD = 2_000_000
TIMEOUT = 3


def parse_version(text):
    if not isinstance(text, str):
        raise ValueError("Invalid version.")
    parts = text.split(".")
    if len(parts) != 3 or any(not part.isdigit() or (part != "0" and part.startswith("0")) for part in parts):
        raise ValueError("Invalid version.")
    return tuple(int(part) for part in parts)


def program_path():
    """Return the running zipapp, or None when launched from the source folder."""
    argument = sys.argv[0]
    path = Path(argument)
    if not path.is_file():
        found = shutil.which(argument)
        if not found:
            return None
        path = Path(found)
    path = path.resolve()
    if path.is_file() and zipfile.is_zipfile(path):
        return path
    return None


def update_url():
    return os.environ.get("RIVER_CLUB_UPDATE_URL") or UPDATE_URL


def allowed(url):
    """Updates are code, so require HTTPS. Plain HTTP is only for this machine."""
    parsed = urlparse(url)
    if not parsed.netloc:
        return False
    return parsed.scheme == "https" or (
        parsed.scheme == "http" and parsed.hostname in ("127.0.0.1", "localhost", "::1"))


class _Redirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, new_url):
        if not allowed(new_url):
            raise ValueError("Insecure update redirect.")
        return super().redirect_request(request, fp, code, message, headers, new_url)


def _read(url, limit, seconds):
    """Download at most `limit` bytes, giving up after `seconds` in total."""
    if not allowed(url):
        raise ValueError("Update URL must be https.")
    request = urllib.request.Request(url, headers={"User-Agent": f"RiverClub/{APP_VERSION}"})
    opener = urllib.request.build_opener(_Redirects)
    deadline = time.monotonic() + seconds
    data = bytearray()
    with opener.open(request, timeout=TIMEOUT) as response:
        while block := response.read1(65536):
            data += block
            if len(data) > limit:
                raise ValueError("Update download is too large.")
            if time.monotonic() > deadline:
                raise TimeoutError("Update download is too slow.")
        # read1 reports a dropped connection as a normal end of data.
        if response.length:
            raise OSError("Update download was cut off.")
    return bytes(data)


def latest_release(base):
    manifest = json.loads(_read(base, 4096, 5).decode("ascii"))
    if not isinstance(manifest, dict):
        raise ValueError("Invalid update manifest.")
    version = manifest.get("version")
    digest = manifest.get("sha256")
    name = manifest.get("file")
    parse_version(version)
    if (name != "river-club" or not isinstance(digest, str) or len(digest) != 64
            or any(ch not in "0123456789abcdef" for ch in digest)):
        raise ValueError("Invalid update manifest.")
    return version, digest, urljoin(base, name)


def replace(source, target):
    """Swap the new program in. Windows can briefly lock a file that was just used."""
    for attempt in range(10):
        try:
            os.replace(source, target)
            return
        except PermissionError:
            if attempt == 9:
                raise
            time.sleep(0.3)


def install_release(target, payload, digest):
    if hashlib.sha256(payload).hexdigest() != digest:
        raise ValueError("Update checksum did not match.")
    if not payload.startswith(b"#!") or b"PK" not in payload[:64]:
        raise ValueError("Update is not a River Club program.")
    fd, temporary = tempfile.mkstemp(prefix=".river-club-", dir=target.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temporary, 0o755)
        replace(temporary, target)
    except BaseException:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def restart(target, argv):
    os.environ["RIVER_CLUB_UPDATED"] = "1"
    command = [sys.executable, str(target), *argv]
    if os.name == "nt":
        # Windows has no exec. Wait for the new copy, and leave Ctrl-C to it.
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        raise SystemExit(subprocess.call(command))
    os.execv(sys.executable, command)


def maybe_update(argv=None):
    """Update the installed program and restart. Stay on this version if anything fails."""
    argv = sys.argv[1:] if argv is None else argv
    # The marker only stops a loop in the restarted process. Don't pass it further.
    just_updated = os.environ.pop("RIVER_CLUB_UPDATED", None)
    if just_updated or "--no-update" in argv or os.environ.get("RIVER_CLUB_NO_UPDATE"):
        return
    target = program_path()
    base = update_url()
    if target is None or not base:
        return
    newer = None
    try:
        version, digest, file_url = latest_release(base)
        if parse_version(version) <= parse_version(APP_VERSION):
            return
        newer = version
        print(f"Updating River Club {APP_VERSION} to {version}...", flush=True)
        install_release(target, _read(file_url, MAX_DOWNLOAD, 60), digest)
    except KeyboardInterrupt:
        raise SystemExit(130) from None
    except Exception as error:
        # Being offline is normal and stays quiet. A known newer version does not.
        if newer:
            print(f"Update failed: {error}\nStill running {APP_VERSION}.", flush=True)
            time.sleep(3)
        return
    restart(target, argv)
