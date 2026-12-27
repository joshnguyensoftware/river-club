#!/bin/sh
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
