"""Saved action keys. Menu navigation stays on Enter, Esc, Tab and the arrows."""

import os
from pathlib import Path

DEFAULTS = {
    "fold": "f",
    "call": "c",
    "raise": "r",
    "allin": "a",
    "chat": "t",
    "history": "h",
    "help": "?",
    "menu": "m",
    "settings": "s",
    "quit": "q",
}
LABELS = {
    "fold": "Fold",
    "call": "Check / call",
    "raise": "Bet / raise",
    "allin": "All-in",
    "chat": "Chat",
    "history": "Hand log",
    "help": "Help",
    "menu": "Menu",
    "settings": "Settings",
    "quit": "Quit",
}
WORDS = {
    "fold": "fold", "call": "call", "check": "call",
    "raise": "raise", "bet": "raise",
    "all-in": "allin", "allin": "allin",
    "history": "history", "help": "help", "quit": "quit", "chat": "chat",
}
RESERVED = {"", "enter", "escape", "tab", "up", "down", "left", "right", "unknown", "resize"}
CURRENT = dict(DEFAULTS)


def preference_path():
    root = os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state"
    return Path(root) / "river-club" / "keys"


def valid_key(key):
    return (isinstance(key, str) and len(key) == 1 and key.isascii() and key.isprintable()
            and key not in RESERVED and not key.isspace())


def normalize(mapping):
    binds = dict(DEFAULTS)
    if not isinstance(mapping, dict):
        return binds
    for action, key in mapping.items():
        if action in DEFAULTS and valid_key(key):
            binds[action] = key.lower()
    if len(set(binds.values())) != len(binds):
        return dict(DEFAULTS)
    return binds


def load():
    try:
        lines = preference_path().read_text(encoding="ascii").splitlines()
    except (OSError, UnicodeError):
        return dict(DEFAULTS)
    parsed = {}
    for line in lines:
        action, _, key = line.partition("=")
        parsed[action.strip()] = key.strip()
    return normalize(parsed)


def save(mapping):
    binds = normalize(mapping)
    path = preference_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(f"{action}={binds[action]}\n" for action in DEFAULTS), encoding="ascii")
    use(binds)
    return binds


def use(mapping):
    CURRENT.clear()
    CURRENT.update(normalize(mapping))
    return CURRENT


def action_for(key):
    if not isinstance(key, str):
        return None
    key = key.lower()
    if key in WORDS:
        return WORDS[key]
    for action, bound in CURRENT.items():
        if key == bound:
            return action
    return None


def label(action):
    key = CURRENT[action]
    return key.upper() if key.isalpha() else key


def help_text():
    rows = [
        ("Enter", "Check for free, or continue after a hand"),
        (label("call"), "Check or call the amount shown, including an all-in call"),
        (label("fold"), "Fold and skip to the result"),
        (label("raise"), "Bet or raise TO a total. Type a number, min, half, or pot."),
        (label("allin"), "Go all-in; confirm with Y"),
        (label("chat"), "Send a LAN chat message"),
        (label("history"), "Review this hand's action"),
        (label("help"), "See the rules and hand rankings"),
        (label("menu") + " or Esc", "Open the menu"),
        (label("settings"), "Open settings"),
        (label("quit"), "Leave the table"),
    ]
    lines = ["RIVER CLUB  /  Quick guide", "",
             "Win every chip at the table. No rebuys, no real money.",
             "Make the best five cards from your two and the five on the board.",
             "Or win the pot by making everyone else fold.", "",
             "D = dealer button   SB = small blind   BB = big blind",
             "Preflop starts left of BB. Later streets start left of D.",
             "Flop: 3 cards  /  Turn: 1 more  /  River: 1 more", ""]
    lines += [f"{key:<12} {text}" for key, text in rows]
    lines += ["", "Strongest first: straight flush > four of a kind > full house",
              "> flush > straight > three of a kind > two pair > pair > high card.",
              "T means ten. Aces can be low in A-2-3-4-5. Ties split the pot.",
              "Pot odds show the break-even win rate for calling with no more bets."]
    return "\n".join(lines)
