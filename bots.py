"""Seat personalities and betting decisions using only the acting player's cards."""

from math import log2
from random import Random

from cards import DECK, evaluate


# Extra strength needed to continue, value-bet frequency, bluff frequency.
_STYLES = {
    1: (0.00, 0.72, 0.06),   # balanced
    2: (0.04, 0.85, 0.03),   # tight, aggressive
    3: (-0.05, 0.40, 0.02),  # loose, passive
    4: (-0.03, 0.90, 0.15),  # loose, aggressive
    5: (0.02, 0.58, 0.12),   # slow plays and bluffs
}


def _starting_strength(hole):
    """Approximate heads-up strength for ranking starting hands."""
    low, high = sorted("23456789TJQKA".index(card[0]) for card in hole)
    if low == high:
        return 0.50 + 0.029 * high
    suited = hole[0][1] == hole[1][1]
    connected = high - low <= 2
    return 0.28 + 0.020 * high + 0.012 * low + 0.035 * suited + 0.02 * connected


def _equity(hole, board, opponents, rng):
    """Estimate the expected share of the pot, including split pots."""
    known = set(hole + board)
    unseen = [card for card in DECK if card not in known]
    missing = 5 - len(board)
    river_score = evaluate(hole + board) if not missing else None
    trials = 128
    share = 0.0
    for _ in range(trials):
        draw = rng.sample(unseen, missing + 2 * opponents)
        community = board + draw[:missing]
        ours = river_score or evaluate(hole + community)
        winners = 1
        for i in range(missing, len(draw), 2):
            theirs = evaluate(draw[i:i + 2] + community)
            if theirs > ours:
                break
            if theirs == ours:
                winners += 1
        else:
            share += 1 / winners
    return share / trials


def choose(*, hole: list[str], board: list[str], opponents: int, pot: int,
           call: int, current: int, minimum: int | None, maximum: int,
           blind: int, style: int, rng: Random) -> tuple[str, int]:
    """Return fold, call (also check), or raise with a total street bet."""
    if not opponents or (not call and minimum is None):
        return "call", 0

    tightness, aggression, bluff = _STYLES[style]
    price = call / (pot + call) if call else 0.0
    if not board:
        # Starting hands need to beat a stronger range after each re-raise.
        pressure = min(5, log2(max(1, current / blind)))
        continue_at = 0.49 + 0.012 * opponents + 0.035 * pressure + tightness
        continue_at += 0.35 * (price - 0.33)
        if hole[0][0] == hole[1][0] and current <= 3 * blind:
            continue_at -= 0.10  # See cheap flops with small pairs.
        raise_at = 0.57 + 0.01 * opponents + 0.028 * pressure + tightness / 2
        strength = _starting_strength(hole)
    else:
        if len(board) == 5 and evaluate(board) == (8, 14):
            return "call", 0  # The board guarantees a chop.
        strength = _equity(hole, board, opponents, rng)
        # Bettors tend to be stronger than the random hands sampled above.
        continue_at = price + (0.13 + tightness) * min(1, 3 * price)
        raise_at = 0.25 + 0.8 / (opponents + 1) + tightness
        if call:
            raise_at += 0.08

    if minimum is not None:
        if strength >= raise_at:
            raise_now = strength >= 0.80 or rng.random() < aggression
        else:
            # Avoid bluffing into a crowd or over a large bet.
            raise_now = opponents <= 2 and price < 0.25 and rng.random() < bluff / opponents
        if raise_now:
            increment = round((pot + call) * rng.uniform(0.45, 0.90))
            return "raise", min(maximum, max(minimum, current + increment))

    if call and strength < continue_at:
        return "fold", 0
    return "call", 0
