"""Recipient-relative Hold'em snapshots. Only the host needs an engine.Hand."""

import re
from types import SimpleNamespace

from cards import DECK, evaluate
from engine import Hand, Moves
from room import valid_name


def _require(condition):
    if not condition:
        raise ValueError("Invalid LAN hand")


def _name(value):
    _require(valid_name(value))
    return value


def snapshot(hand, seat):
    """Copy only public state, plus this seat's own cards and legal moves."""
    n = len(hand.players)
    _require(type(seat) is int and 0 <= seat < n)
    order = [(seat + i) % n for i in range(n)]
    revealed = hand.revealed
    players = []
    for i in order:
        p = hand.players[i]
        visible = i == seat or (revealed and not p.folded)
        players.append({
            "seat": i, "name": _name(p.name), "stack": p.stack, "folded": p.folded,
            "bet": p.bet, "paid": p.paid, "action": p.action,
            "hole": list(p.hole) if visible else ["??"] * len(p.hole),
        })
    actor = hand.actor
    moves = None
    if actor == seat:
        m = hand.moves()
        moves = {"call": m.call, "minimum": m.minimum, "maximum": m.maximum}
    return {
        "players": players, "actor": None if actor is None else order.index(actor),
        "button": order.index(hand.button), "sb": order.index(hand.sb), "bb": order.index(hand.bb),
        "blind": hand.blind, "current": hand.current, "pot": hand.pot, "moves": moves,
        "street": hand.street, "board": list(hand.board), "revealed": revealed, "done": hand.done,
        "payouts": [hand.payouts[i] for i in order],
        # Keep repeated minimum raises from growing a frame beyond the wire limit.
        "log": hand.log[-1024:], "results": list(hand.results),
    }


class _Table(SimpleNamespace):
    lan = True
    streets = Hand.streets

    def moves(self):
        if self._moves is None:
            raise ValueError("Not your turn")
        return self._moves


def _number(value, maximum=2**31 - 1):
    _require(type(value) is int and 0 <= value <= maximum)
    return value


def _flag(value):
    _require(type(value) is bool)
    return value


def _text(value):
    # The engine emits printable ASCII and the middle dot as a separator.
    _require(isinstance(value, str) and re.fullmatch(r"[ -~·]{0,256}", value))
    return value


def _array(value, low, high):
    _require(isinstance(value, list) and low <= len(value) <= high)
    return value


def _moves(data, hero):
    _require(isinstance(data, dict))
    call = _number(data["call"], hero.stack)
    maximum = _number(data["maximum"])
    _require(maximum == hero.stack + hero.bet)
    minimum = data["minimum"]
    if minimum is not None:
        _require(_number(minimum, maximum) > hero.bet + call)
    return Moves(call, minimum, maximum)


def restore(data):
    """Validate untrusted JSON before exposing any of it to the terminal."""
    try:
        return _restore(data)
    except KeyError:
        raise ValueError("Incomplete LAN hand") from None


def _restore(data):
    _require(isinstance(data, dict))
    rows = _array(data["players"], 2, 6)
    n = len(rows)
    done = _flag(data["done"])
    revealed = _flag(data["revealed"])
    street = _number(data["street"], len(Hand.streets) - 1)
    size = (0, 3, 4, 5)[street]
    board = list(_array(data["board"], size, size))
    cards = board.copy()
    players = []
    for i, row in enumerate(rows):
        _require(isinstance(row, dict))
        p = SimpleNamespace(
            seat=_number(row["seat"], n - 1), name=_name(row["name"]),
            stack=_number(row["stack"]), folded=_flag(row["folded"]),
            paid=_number(row["paid"]), bet=_number(row["bet"]), action=_text(row["action"]),
            hole=list(_array(row["hole"], 0, 2)),
        )
        _require(p.bet <= p.paid)
        if i:
            _require(p.seat == (players[0].seat + i) % n)
        if not p.hole:
            _require(p.folded and not p.stack and not p.paid)
        elif i == 0 or (revealed and not p.folded):
            _require(len(p.hole) == 2)
            cards.extend(p.hole)
        else:
            _require(p.hole == ["??", "??"])
        players.append(p)
    _require(all(isinstance(c, str) and c in DECK for c in cards))
    _require(len(cards) == len(set(cards)))
    _require(sum(bool(p.hole) for p in players) >= 2)

    blind = _number(data["blind"])
    current = _number(data["current"])
    _require(blind and all(p.bet <= current for p in players))
    sb, bb = _number(data["sb"], n - 1), _number(data["bb"], n - 1)
    _require(sb != bb and players[bb].hole)

    live = [i for i, p in enumerate(players) if not p.folded]
    active = sum(players[i].stack > 0 for i in live)
    actor = data["actor"]
    if actor is not None:
        p = players[_number(actor, n - 1)]
        _require(not done and len(live) > 1 and not p.folded and p.stack)
    runout = actor is None and active <= 1
    _require(live and revealed == (len(live) > 1 and (done or runout)))
    _require((actor == 0) == (data["moves"] is not None))
    pot = _number(data["pot"])
    _require(pot == sum(p.paid for p in players))
    payouts = [_number(a) for a in _array(data["payouts"], n, n)]
    _require(sum(payouts) == (pot if done else 0))
    results = [_text(s) for s in _array(data["results"], 0, n)]
    _require(bool(results) == done)

    # Showdown ranks can be reconstructed from public cards alone.
    scores = {}
    if done and revealed:
        _require(street == 3)
        scores = {i: evaluate(players[i].hole + board) for i in live}
    return _Table(
        players=players, host=players[0].seat == 0, actor=actor,
        button=_number(data["button"], n - 1), sb=sb, bb=bb, blind=blind,
        current=current, pot=pot, board=board, street=street,
        done=done, revealed=revealed, scores=scores, payouts=payouts, results=results,
        log=[_text(s) for s in _array(data["log"], 0, 65536)],
        _moves=_moves(data["moves"], players[0]) if actor == 0 else None,
    )
