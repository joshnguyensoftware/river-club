# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users
Friends the owner sends the link to. They open the page to get the game installed
and to join a table, on Windows, Linux or macOS.

## Product Purpose
River Club is no-limit Texas Hold'em that runs in a terminal, solo against
computer players, with 2–6 people on one local network, or online with a room
code. The release page exists to get a friend from the link to a running game.

## Positioning
A pixel-art poker table inside the terminal, installed with one download or one line, with no real
money and no accounts.

## Operating Context
On Windows the visitor runs the downloaded installer or pastes a PowerShell
line; on Linux or macOS they paste a command into a terminal. They start the game and
for LAN play joins with an invite from the host, and for online play joins
with a room code. Installed copies update themselves from this site.

## Capabilities and Constraints
- One static page, `site/index.html`, built by `build_release.py`, which stamps
  `__BASE_URL__` and `__VERSION__` and copies `preview.png` and `site/fonts/`.
- The page's text and install steps stay, apart from the online play notes.
- Windows 10 or 11 (64-bit; the installer brings its own Python), or Linux or
  macOS with Python 3.10+. A window at least 76×21.
- LAN traffic on TCP port 47321 is not encrypted.
- Online traffic uses TLS to the public dealer. No accounts.

## Brand Commitments
The name River Club and the game's own pixel cards, player portraits and colors.

## Evidence on Hand
`preview.png` (a real screenshot), `card_art.py`, `portraits.py`, `felt.py` and
`view.py` (the game's card pips, faces and palette). No testimonials, user counts
or download numbers exist; do not invent them.
