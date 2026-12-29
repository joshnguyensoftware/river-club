#!/bin/bash
set -eu

# 512 MB is enough for the dealer, but apt and Certbot need swap.
if [ ! -f /swapfile ]; then
  fallocate -l 1G /swapfile
  chmod 600 /swapfile
  mkswap /swapfile
  swapon /swapfile
  echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y python3 certbot

id riverclub >/dev/null 2>&1 || useradd --system --home /opt/river-club --shell /usr/sbin/nologin riverclub
mkdir -p /opt/river-club /etc/river-club
chown riverclub:riverclub /opt/river-club

cat >/etc/systemd/system/river-club.service <<'EOF'
[Unit]
Description=River Club online dealer
After=network.target

[Service]
Type=simple
User=riverclub
Group=riverclub
WorkingDirectory=/opt/river-club
Environment=PYTHONUNBUFFERED=1
ExecStart=/usr/bin/python3 /opt/river-club/online_server.py --bind 0.0.0.0 --port 443 --cert /etc/river-club/fullchain.pem --key /etc/river-club/privkey.pem
Restart=on-failure
RestartSec=2
AmbientCapabilities=CAP_NET_BIND_SERVICE
NoNewPrivileges=true

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
