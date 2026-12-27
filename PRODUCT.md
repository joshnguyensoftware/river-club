# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users
Friends the owner sends the link to. They open the page to get the game installed
and to join a table, on Linux or macOS with a terminal.

## Product Purpose
River Club is no-limit Texas Hold'em that runs in a terminal, solo against
computer players or with 2–6 people on one local network. The release page exists
to get a friend from the link to a running game.

## Positioning
A pixel-art poker table inside the terminal, installed with one line, with no real
money and no accounts.

## Operating Context
The visitor copies the install command into a terminal, runs `river-club`, and
for LAN play joins with an invite from the host. Installed copies update
themselves from this site.

## Capabilities and Constraints
- One static page, `site/index.html`, built by `build_release.py`, which stamps
  `__BASE_URL__` and `__VERSION__` and copies `preview.png`.
- The page's text and install steps stay.
- Linux and macOS only, Python 3.10+, UTF-8 terminal at least 76×21.
- LAN traffic on TCP port 47321 is not encrypted.

## Brand Commitments
The name River Club and the game's own pixel cards, player portraits and colors.

## Evidence on Hand
`preview.png` (a real screenshot), `card_art.py`, `portraits.py`, `felt.py` and
`view.py` (the game's card pips, faces and palette). No testimonials, user counts
or download numbers exist; do not invent them.
