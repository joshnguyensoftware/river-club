# River Club

No-limit Texas Hold'em in the terminal, solo, with 2–6 players on a LAN, or
online with a room code. Runs on Windows, Linux and macOS. Python standard
library only. No accounts, extra packages, or real money. The game can
check a published release for updates when it starts. LAN play stays on your
local network. Online play uses the public dealer over TLS.

```sh
cd ~/Programs/poker
./poker
```

You can also run `python3 ~/Programs/poker` from any directory.

## Install and updates

Players install River Club once. After that, starting the game checks the
published release. If a newer version is available, River Club downloads it,
checks the checksum, replaces the installed copy, and continues.

The download page is GitHub Pages from the public `river-club` repository on
[joshnguyensoftware](https://github.com/joshnguyensoftware), following
[DEPLOY.md](DEPLOY.md).

To release a change, raise `APP_VERSION` in `version.py`, run the tests, build,
refresh `public/` as described in DEPLOY.md, and push. GitHub Pages serves
`https://joshnguyensoftware.github.io/river-club`. Anyone who can push to that
repository can change the program players run, so protect the account.

Copies installed from 1.2.0 still check `https://river-club.apps.grok.bot`.
Keep that Grok Build app publishing the same `public/` files until those
copies have updated to 1.2.1, which then checks GitHub Pages.

Players on Linux or macOS with Python 3.10 or newer install with the command
shown on the download page:

```sh
curl -fsSL https://joshnguyensoftware.github.io/river-club/get.sh | sh
river-club
```

`./install.sh` puts the program in `~/.local/bin/river-club`. Live play needs
a UTF-8 terminal. If the update check cannot reach the release page, the
installed version still starts. `--no-update` skips the check. `--version`
prints the installed version.

LAN and online players must be on the same release. A mismatched copy is told
to update and join again.

## Windows

Windows 10 and 11 (64-bit) players download `River-Club-Setup.cmd` from the
page, or paste this into PowerShell:

```powershell
irm https://joshnguyensoftware.github.io/river-club/get.ps1 | iex
```

It installs to `%LOCALAPPDATA%\Programs\RiverClub` without administrator
rights, with its own copy of Python from python.org, adds Start menu and
desktop shortcuts, and can be removed from Settings > Installed apps. Saved
settings live in `%LOCALAPPDATA%\river-club`. Windows, Linux and macOS players
can share a LAN table.

The installer pins the Python version and checksums in `site/get.ps1`. The
game updates itself, but that private Python only changes when those pins do
and the player runs the installer again.

![River Club at a six-seat table](preview.png)

In solo play you start on the dealer button against five computer opponents with 1,000 chips each.
When you start a solo game or host a LAN table, choose the starting blinds
(5/10, 10/20, 25/50 or 50/100), whether they increase, how often, and whether
each increase doubles the blinds or adds the opening amount. The default is
5/10, doubling every eight hands. Take all the chips to win.
There are no rebuys. Enter starts another tournament after a win or elimination.
Quitting ends the session.

Your seat is at the bottom. Play moves clockwise. The banner above the table
says whose turn it is, and `YOUR CHIPS` shows your stack. Gold marks a winner,
and the chips beside each seat show the bet on the current street. Use `H`
for the hand log and side-pot awards.

## Play with friends on a LAN

Run the same version of River Club on each machine, on the same trusted
Wi-Fi or wired network.

1. One player presses `H` (**Host LAN**) on the Play tab. First enter the
   **table name**, which is the LAN table name. Then enter your **player name**.
   Those are different: the table name is the room, and the player name is you.
   Share the full invite in the center of the lobby, including the six-digit code.
2. Everyone else presses `J` (**Join LAN**), enters their own player name and
   pastes the invite. Player names can contain 1–10 letters (A–Z), digits, `_` or `-`.
   The table name can contain 1–16 letters, digits, spaces, `_` or `-`.
3. The host presses `Enter` once everyone has joined. Empty seats stay empty.
   Each player sits at the bottom of their own screen. Only the current player
   can bet. The host presses `Enter` after each result to deal again.

You can also launch a lobby directly. Replace the example invite with the
one on the host's screen:

```sh
./poker --host --table "Friday Game" --name Kiwi --stack 1000 --blind 10 --level 8 --growth double
./poker --join 192.168.1.20:47321/123456 --name Hana
```

Press `T` in the lobby or at the table to open chat beside the table. The
table stays on screen while you type. `Enter` sends, and `Esc` closes the
panel. Everyone at that table sees the message. Chat does not use a turn
and does not change whose turn it is.

The host deals and validates all actions. The deck and other players' hidden
cards are never sent to your client. The host process knows the full deal;
the connection is **not encrypted**. Use a trusted local network. The invite
code is for joining the right table, not protection against network snooping.
`--seed` and `--bots` are solo-only.

Guests who bust can watch. Guests who leave during play are replaced by a
computer for that tournament; they can't reclaim the seat mid-game. When one
stack remains, the host presses `Enter` to reopen the lobby for a rematch.
Quitting as host closes the room. Menus do not pause other players.

**Connection trouble?** The host listens on one local IPv4 address, TCP
port 47321 by default. With multiple adapters, use `--bind 192.168.1.20`
with the host's actual LAN IP. Use `--port 0` to choose a free port.
Check that the local firewall accepts that port from the LAN and that Wi-Fi
client isolation is off. No router port forwarding is needed. To try two
terminals on one machine, host with `--bind 127.0.0.1`.

## Play online

Online tables use the public dealer. The connection is encrypted. You still
do not need an account.

1. Press `O` (**Host online**) on the Play tab. Enter a table name, then your
   player name. Share the six-character room code in the lobby.
2. Everyone else presses `I` (**Join online**), enters a player name and the
   room code.
3. The host presses `Enter` once everyone has joined. Play is the same as LAN.

```sh
./poker --host-online --table "Friday Game" --name Kiwi
./poker --join-online K7M2PQ --name Hana
```

If a player drops, River Club tries to reclaim the seat for a short time.
If the host stays away, the table closes.

The public dealer hostname is stamped into the published game. For a local
dealer, use `--online-host 127.0.0.1 --online-port 47443 --online-insecure`.

## Solo chat

Press `T` on your turn or after a hand. Type up to 80 printable ASCII
characters, press `Enter` to send, and press `Esc` to return to play.
In plain mode, type `chat Nice hand!` at the prompt.

Bots reply with predefined lines and sometimes comment on their plays.
Chat stays on your machine and has no effect on the deal or betting.
The last 40 messages stay available until the tournament ends.

Solo chat starts on. In Settings, press `T` to toggle it and `Enter` to
save. This preference applies only to solo games.

[See solo chat beside the table](docs/solo-chat.png)

## Menu and graphics

Press `Enter` on the Play tab to start. Use `Tab` or `S` to open Settings.
Preview a graphics level with the arrow keys or press `1`, `2`, or `3`:

| Level | Cards and table | Animation |
| --- | --- | --- |
| `1` Low | Outlined cards, text seats, no felt shading | None |
| `2` Medium | Classic faces, portraits, flat felt | Short turns |
| `3` High (default) | Pixel art, portraits, shaded felt and rail | Full turns and card deals |

Press `Enter` to apply or `Esc` to cancel. Changes preserve your current hand.
The game remembers your choice in `$XDG_STATE_HOME/river-club/graphics`
(normally `~/.local/state/river-club/graphics`). Plain mode and piped input
skip the menu. `--fast` skips pauses at every detail level.

On Settings, press `K` to change action keys. Press `1`–`9` or `0` to choose
an action, then press the new key. `D` restores the defaults. Enter saves the
keys in `$XDG_STATE_HOME/river-club/keys`. Each action needs its own key.

## Controls

Press a single key when it's your turn:

| Key | Action |
| --- | --- |
| `C` | Check or call the amount shown, including an all-in call |
| `Enter` | Check for free, or continue after a hand |
| `F` | Fold and skip to the result |
| `R` | Bet or raise **to** a total for this round. Type a number, `min`, `half`, or `pot`, then Enter. Blank cancels. |
| `A` | Go all-in; confirm with `Y` |
| `H` | Review the current hand, including best five cards at showdown |
| `V` | Hold to show the full hand rankings chart |
| `M` or `Esc` | Open the menu (pauses solo play only) |
| `S` | Open settings directly |
| `T` | Open chat beside the table. `Enter` sends, `Esc` closes |
| `?` | See the rules and hand rankings |
| `Q` | Quit |

These are the default keys. Settings can bind a different key to each action.

If you've posted 5 and raise to 30, you add 25. `half` and `pot` size the
raise after calling, limited to the legal range. Pot odds are the percentage
of the eligible pot you'd need to win to break even on a call, ignoring
future betting. They're not a prediction of your chances.

## Variations

```sh
./poker --bots 1 --stack 250 --level 4   # Quick heads-up match
./poker --bots 5 --level 0 --fast        # Six seats, fixed blinds, no pauses
./poker --blind 20 --level 4 --growth linear   # 10/20, then 20/40, 30/60, …
./poker --quick --graphics medium        # Skip the menu; override graphics for this run
./poker --plain --seed 42                # Repeatable game with line input
./poker --help
```

Use a UTF-8 terminal at least 76×21 for the felt table. Resize during your
turn to scale the cards. At 118×38 and up you get the biggest cards with
large pixel ranks. Use `--color` to force true color in an interactive
terminal; `--no-color` or `NO_COLOR=1` disables colors. `--plain` uses ASCII and waits for Enter
after each command; `r 30` works on one line. This mode is automatic
when piping input or output. `T` means ten; `c d h s` are clubs, diamonds,
hearts and spades.

The bots use only their own cards and public information. After the flop they
sample possible unseen hands and board cards. Each seat has its own betting
style. A seed repeats the deal sequence given the same actions and Python version.

Run the regression suite from this directory with `python3 -m unittest`.
