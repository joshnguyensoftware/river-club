import hashlib
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import unittest
import zipapp
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from build_release import MODULES
from update import allowed, parse_version
from version import APP_VERSION

ROOT = Path(__file__).resolve().parent


def make_zipapp(directory, version):
    stage = directory / f"stage-{version}"
    stage.mkdir()
    for name in MODULES:
        shutil.copy2(ROOT / name, stage / name)
    (stage / "version.py").write_text(
        f'APP_VERSION = "{version}"\nUPDATE_URL = ""\nONLINE_HOST = ""\nONLINE_PORT = 443\n',
        encoding="utf-8")
    archive = directory / f"river-club-{version}"
    zipapp.create_archive(stage, archive, interpreter="/usr/bin/env python3", compressed=True)
    archive.chmod(0o755)
    return archive


class UpdateTests(unittest.TestCase):
    def test_version_order(self):
        self.assertLess(parse_version("1.0.0"), parse_version("1.0.1"))
        self.assertLess(parse_version("1.9.0"), parse_version("1.10.0"))
        with self.assertRaises(ValueError):
            parse_version("1.0")

    def serve(self, folder):
        handler = lambda *args, **kwargs: SimpleHTTPRequestHandler(*args, directory=str(folder), **kwargs)
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.shutdown)
        self.addCleanup(server.server_close)
        return f"http://127.0.0.1:{server.server_address[1]}/latest.json"

    def publish(self, folder, archive, version, digest=None):
        payload = archive.read_bytes()
        (folder / "river-club").write_bytes(payload)
        manifest = {
            "version": version,
            "file": "river-club",
            "sha256": digest or hashlib.sha256(payload).hexdigest(),
        }
        (folder / "latest.json").write_text(json.dumps(manifest), encoding="ascii")

    def run_app(self, program, url):
        env = os.environ.copy()
        env["RIVER_CLUB_UPDATE_URL"] = url
        env.pop("RIVER_CLUB_UPDATED", None)
        env.pop("RIVER_CLUB_NO_UPDATE", None)
        return subprocess.run(
            [sys.executable, str(program), "--version"],
            capture_output=True, text=True, timeout=8, env=env, check=False,
        )

    def test_installed_copy_updates_itself(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            old = make_zipapp(root, "1.0.0")
            new = make_zipapp(root, "1.0.1")
            installed = root / "river-club"
            shutil.copy2(old, installed)
            site = root / "site"
            site.mkdir()
            self.publish(site, new, "1.0.1")
            result = self.run_app(installed, self.serve(site))
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Updating River Club 1.0.0 to 1.0.1", result.stdout)
            self.assertIn("River Club 1.0.1", result.stdout)
            self.assertEqual(installed.read_bytes(), new.read_bytes())

    def test_bad_checksum_keeps_the_installed_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            old = make_zipapp(root, "1.0.0")
            new = make_zipapp(root, "1.0.1")
            installed = root / "river-club"
            shutil.copy2(old, installed)
            before = installed.read_bytes()
            site = root / "site"
            site.mkdir()
            self.publish(site, new, "1.0.1", digest="0" * 64)
            result = self.run_app(installed, self.serve(site))
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("River Club 1.0.0", result.stdout)
            self.assertEqual(installed.read_bytes(), before)

    def test_source_tree_does_not_replace_itself(self):
        with tempfile.TemporaryDirectory() as tmp:
            site = Path(tmp)
            archive = make_zipapp(site, "999.0.0")
            self.publish(site, archive, "999.0.0")
            env = os.environ.copy()
            env["RIVER_CLUB_UPDATE_URL"] = self.serve(site)
            result = subprocess.run(
                [sys.executable, str(ROOT), "--version"],
                capture_output=True, text=True, timeout=8, env=env, check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(f"River Club {APP_VERSION}", result.stdout)
            self.assertNotIn("Updating", result.stdout)

    def test_only_https_or_this_machine(self):
        self.assertTrue(allowed("https://example.com/latest.json"))
        self.assertTrue(allowed("http://127.0.0.1:8000/latest.json"))
        for url in ("http://example.com/latest.json", "file:///etc/passwd", "https://"):
            self.assertFalse(allowed(url), url)

    def test_garbage_server_does_not_crash_the_launch(self):
        listener = socket.create_server(("127.0.0.1", 0))
        self.addCleanup(listener.close)

        def reply():
            connection, _ = listener.accept()
            with connection:
                connection.recv(4096)
                connection.sendall(b"not http at all\r\n\r\n")

        threading.Thread(target=reply, daemon=True).start()
        with tempfile.TemporaryDirectory() as tmp:
            installed = make_zipapp(Path(tmp), "1.0.0")
            result = self.run_app(installed, f"http://127.0.0.1:{listener.getsockname()[1]}/latest.json")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.strip(), "River Club 1.0.0")
            self.assertEqual(result.stderr, "")

    @unittest.skipIf(os.name == "nt", "get.sh is for Linux and macOS")
    def test_web_installer_installs_the_published_program(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            site, home = root / "site", root / "home"
            site.mkdir()
            home.mkdir()
            release = make_zipapp(root, "1.0.1")
            self.publish(site, release, "1.0.1")
            base = self.serve(site).removesuffix("/latest.json")
            script = (ROOT / "site" / "get.sh").read_text(encoding="utf-8").replace("__BASE_URL__", base)
            env = {"HOME": str(home), "PATH": os.environ["PATH"]}
            result = subprocess.run(["sh"], input=script, capture_output=True, text=True,
                                    timeout=20, env=env, check=False)
            self.assertEqual(result.returncode, 0, result.stderr)
            installed = home / ".local" / "bin" / "river-club"
            self.assertEqual(installed.read_bytes(), release.read_bytes())
            self.assertTrue(os.access(installed, os.X_OK))
