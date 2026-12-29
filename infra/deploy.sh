#!/bin/sh
# Copy the online dealer onto the Lightsail box and restart it.
set -eu

host=${1:-}
if [ -z "$host" ]; then
  echo "Usage: infra/deploy.sh ubuntu@STATIC_IP" >&2
  exit 1
fi

root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
files="online_server.py online.py room.py engine.py cards.py bots.py lan.py lan_state.py version.py"

ssh "$host" "sudo mkdir -p /opt/river-club && sudo chown ubuntu:ubuntu /opt/river-club"
# shellcheck disable=SC2086
scp $(for name in $files; do printf '%s/%s ' "$root" "$name"; done) "$host:/opt/river-club/"
ssh "$host" "sudo chown -R riverclub:riverclub /opt/river-club && sudo systemctl enable --now river-club && sudo systemctl restart river-club && sudo systemctl --no-pager --full status river-club"
