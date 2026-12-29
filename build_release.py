#!/usr/bin/env python3
"""Build a single-file River Club release. Python 3.10+ on the target is enough."""

import argparse
import hashlib
import json
import os
import shutil
import stat
import tarfile
import tempfile
import zipapp
from pathlib import Path

from update import allowed

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"
MODULES = (
    "__main__.py", "bot_lines.py", "bots.py", "card_art.py", "cards.py", "chat.py", "cli.py", "console.py", "engine.py",
    "felt.py", "keys.py", "lan.py", "lan_client.py", "lan_state.py", "lobby.py", "menu.py",
    "online.py", "online_client.py", "portraits.py", "room.py", "update.py", "version.py", "view.py",
)

RUN = """River Club
==========

Copy this folder to another Linux or macOS machine. The live table needs
Python 3.10 or newer and a UTF-8 terminal. No pip packages and no root.
On Windows, use the installer on the download page instead.

Run it from this folder:

    python3 river-club

Or install it for your user account:

    ./install.sh
    river-club

If the shell says permission denied, run: chmod +x river-club install.sh

After this install, start river-club. If a newer release is published, the
game updates itself and continues.

LAN play: every machine must run this same release. One player hosts, the
others join with the invite shown in the lobby. Allow TCP port 47321 on the
local network. The connection is not encrypted; use a trusted LAN.

Online play: press O to host or I to join with a room code. The game talks
to the public dealer over TLS.
"""

INSTALL = """#!/bin/sh
# Install River Club for the current user. No root, no pip, no extra packages.
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
src="$here/river-club"
if [ ! -f "$src" ]; then
    echo "Place install.sh next to the river-club file." >&2
    exit 1
fi
if ! command -v python3 >/dev/null 2>&1; then
    echo "Python 3.10 or newer is required." >&2
    exit 1
fi
python3 -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)' || {
    echo "Python 3.10 or newer is required. Found: $(python3 --version 2>&1)" >&2
    exit 1
}
if [ -f "$here/SHA256SUMS" ]; then
    if command -v sha256sum >/dev/null 2>&1; then
        (cd "$here" && grep ' river-club$' SHA256SUMS | sha256sum -c -)
    elif command -v shasum >/dev/null 2>&1; then
        (cd "$here" && grep ' river-club$' SHA256SUMS | shasum -a 256 -c -)
    fi
fi
bindir="${XDG_BIN_HOME:-$HOME/.local/bin}"
mkdir -p "$bindir"
cp "$src" "$bindir/river-club"
chmod 755 "$bindir/river-club"
echo "Installed $bindir/river-club"
case ":$PATH:" in
    *":$bindir:"*) echo "Run: river-club" ;;
    *) echo "Add $bindir to PATH, or run: $bindir/river-club" ;;
esac
"""


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stamped_version(update_url, online_host=""):
    text = (ROOT / "version.py").read_text(encoding="utf-8")
    if update_url:
        text = text.replace('UPDATE_URL = ""', f'UPDATE_URL = "{update_url}"')
    if online_host:
        text = text.replace('ONLINE_HOST = ""', f'ONLINE_HOST = "{online_host}"')
    return text


def build(update_url="", online_host=""):
    if update_url:
        if not allowed(update_url) or any(ch in update_url for ch in "\"'`$\\ "):
            raise SystemExit("Use an https update URL.")
        if not update_url.endswith("/latest.json"):
            update_url = update_url.rstrip("/") + "/latest.json"
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir()
    archive = DIST / "river-club"
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp)
        for name in MODULES:
            shutil.copy2(ROOT / name, stage / name)
        (stage / "version.py").write_text(stamped_version(update_url, online_host), encoding="utf-8")
        zipapp.create_archive(stage, archive, interpreter="/usr/bin/env python3", compressed=True)
    archive.chmod(archive.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    run = DIST / "RUN.txt"
    run.write_text(RUN, encoding="utf-8")
    install = DIST / "install.sh"
    install.write_text(INSTALL, encoding="utf-8")
    install.chmod(0o755)

    # install.sh checks this file. It lists the program only, so the same
    # checksum can travel inside the tarball.
    sums = DIST / "SHA256SUMS"
    sums.write_text(f"{digest(archive)}  river-club\n", encoding="ascii")

    bundle = DIST / "river-club.tar.gz"
    with tarfile.open(bundle, "w:gz") as tar:
        for name in ("river-club", "install.sh", "RUN.txt", "SHA256SUMS"):
            tar.add(DIST / name, arcname=f"river-club/{name}")
    sums.write_text(
        f"{digest(archive)}  river-club\n{digest(bundle)}  river-club.tar.gz\n",
        encoding="ascii",
    )
    publish = DIST / "publish"
    publish.mkdir()
    for name in ("river-club", "river-club.tar.gz", "install.sh", "RUN.txt", "SHA256SUMS"):
        shutil.copy2(DIST / name, publish / name)
    manifest = {
        "version": app_version(),
        "file": "river-club",
        "sha256": digest(archive),
    }
    (publish / "latest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="ascii")
    if update_url:
        write_page(publish, update_url.removesuffix("/latest.json"), manifest["version"])
    print(f"Wrote {archive} ({archive.stat().st_size} bytes)")
    print(f"Wrote {bundle} ({bundle.stat().st_size} bytes)")
    print(f"Wrote {publish / 'latest.json'}")
    if update_url:
        print(f"Update URL {update_url}")
    else:
        print("No update URL stamped. Rebuild with --update-url after you publish dist/publish.")
    print(sums.read_text(encoding="ascii"), end="")


def write_page(publish, base, version):
    """Add the download page and the installers."""
    for source, name, newline in (("index.html", "index.html", "\n"), ("get.sh", "get.sh", "\n"),
                                  ("get.ps1", "get.ps1", "\n"),
                                  ("setup.cmd", "River-Club-Setup.cmd", "\r\n")):
        text = (ROOT / "site" / source).read_text(encoding="utf-8")
        text = text.replace("__BASE_URL__", base).replace("__VERSION__", version)
        (publish / name).write_text(text, encoding="utf-8", newline=newline)
    shutil.copy2(ROOT / "site" / "river-club.ico", publish / "river-club.ico")
    shutil.copy2(ROOT / "preview.png", publish / "preview.png")
    shutil.copytree(ROOT / "site" / "fonts", publish / "fonts")


def app_version():
    for line in (ROOT / "version.py").read_text(encoding="utf-8").splitlines():
        if line.startswith("APP_VERSION"):
            return line.split("=", 1)[1].strip().strip('"')
    raise SystemExit("version.py is missing APP_VERSION.")


if __name__ == "__main__":
    os.chdir(ROOT)
    parser = argparse.ArgumentParser(description="Build the River Club release.")
    parser.add_argument("--update-url", default="", help="public folder URL that will contain latest.json")
    parser.add_argument("--online-host", default="", help="public hostname of the online dealer")
    args = parser.parse_args()
    build(args.update_url, args.online_host)
