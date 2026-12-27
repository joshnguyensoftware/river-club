#!/bin/sh
# River Club installer:  curl -fsSL https://joshnguyensoftware.github.io/river-club/get.sh | sh
# Installs for the current user. No root, no pip, no extra packages.
set -eu

# Everything lives in main(), so a download cut off halfway runs nothing.
main() {
    base="https://joshnguyensoftware.github.io/river-club"
    fail() { echo "River Club: $*" >&2; exit 1; }

    case "$(uname -s)" in
        Linux|Darwin) ;;
        *) fail "this installer supports Linux and macOS." ;;
    esac
    command -v python3 >/dev/null 2>&1 ||
        fail "Python 3.10 or newer is required. Install it from https://www.python.org/downloads/ and run this again."
    python3 -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)' ||
        fail "Python 3.10 or newer is required. Found $(python3 --version 2>&1). Install a newer one from https://www.python.org/downloads/"

    bindir="${XDG_BIN_HOME:-$HOME/.local/bin}"
    mkdir -p "$bindir"
    target="$bindir/river-club"

    # Download with Python, the same way the game's updater will later.
    python3 - "$base" "$target" <<'PY' || fail "install failed. Nothing was changed."
import hashlib, json, os, sys, tempfile, urllib.request

base, target = sys.argv[1], sys.argv[2]


def fetch(name):
    with urllib.request.urlopen(f"{base}/{name}", timeout=30) as response:
        return response.read(2_000_001)


try:
    manifest = json.loads(fetch("latest.json"))
    payload = fetch("river-club")
except Exception as error:
    hint = ""
    if "CERTIFICATE_VERIFY_FAILED" in str(error):
        hint = "\nOn a Mac, run 'Install Certificates.command' from your Python folder in Applications."
    sys.exit(f"Could not download River Club: {error}{hint}")
if hashlib.sha256(payload).hexdigest() != manifest.get("sha256"):
    sys.exit("The download did not match its checksum. Try again in a few minutes.")
fd, temporary = tempfile.mkstemp(prefix=".river-club-", dir=os.path.dirname(target))
with os.fdopen(fd, "wb") as handle:
    handle.write(payload)
os.chmod(temporary, 0o755)
os.replace(temporary, target)
print(f"Installed River Club {manifest.get('version')} to {target}")
PY

    if [ "$(uname -s)" = "Linux" ]; then
        apps="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
        mkdir -p "$apps"
        cat > "$apps/river-club.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=River Club
Comment=Texas Hold'em in your terminal
Exec="$target"
Terminal=true
Categories=Game;CardGame;
EOF
        echo "Added River Club to your app launcher."
    fi

    case ":$PATH:" in
        *":$bindir:"*) echo "Play now:  river-club" ;;
        *) echo "Play now:  $target" ;;
    esac
}

main "$@"
