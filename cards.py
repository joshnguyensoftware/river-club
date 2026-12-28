"""Best-five Texas Hold'em scores. Higher tuples win; suits never break ties."""

from itertools import combinations

_RANKS = "23456789TJQKA"
_SUITS = "cdhs"
_CARD_INFO = {
    rank + suit: (value, suit_index)
    for value, rank in enumerate(_RANKS, 2)
    for suit_index, suit in enumerate(_SUITS)
}
DECK = tuple(_CARD_INFO)

_NAMES = (
    "", "", "two", "three", "four", "five", "six", "seven", "eight",
    "nine", "ten", "jack", "queen", "king", "ace",
)
_PLURALS = tuple(name + ("es" if name == "six" else "s") for name in _NAMES)


def _straight_high(ranks: list[int]) -> int:
    """Return the best straight high card, given distinct descending ranks."""
    for i in range(len(ranks) - 4):
        if ranks[i] - ranks[i + 4] == 4:
            return ranks[i]
    if ranks[0] == 14 and ranks[-4:] == [5, 4, 3, 2]:
        return 5
    return 0


def evaluate(cards: list[str] | tuple[str, ...]) -> tuple[int, ...]:
    """Score 5–7 distinct cards as (category, tiebreakers...), with aces at 14."""
    if not 5 <= len(cards) <= 7 or len(set(cards)) != len(cards):
        raise ValueError("Expected 5 to 7 distinct cards")

    counts = [0] * 15
    suits = [[], [], [], []]
    for card in cards:
        try:
            rank, suit = _CARD_INFO[card]
        except KeyError:
            raise ValueError(f"Invalid card: {card!r}") from None
        counts[rank] += 1
        suits[suit].append(rank)

    # At most one suit can have five cards in a seven-card hand.
    flush = max(suits, key=len)
    if len(flush) >= 5:
        flush.sort(reverse=True)
        high = _straight_high(flush)
        if high:
            return (8, high)

    ranks = []
    trips = []
    pairs = []
    quad = 0
    for rank in range(14, 1, -1):
        count = counts[rank]
        if count:
            ranks.append(rank)
            if count == 4:
                quad = rank
            elif count == 3:
                trips.append(rank)
            elif count == 2:
                pairs.append(rank)

    if quad:
        return (7, quad, next(r for r in ranks if r != quad))
    if len(trips) == 2:
        return (6, trips[0], trips[1])
    if trips and pairs:
        return (6, trips[0], pairs[0])
    if len(flush) >= 5:
        return (5, *flush[:5])
    high = _straight_high(ranks)
    if high:
        return (4, high)
    if trips:
        kickers = [r for r in ranks if r != trips[0]]
        return (3, trips[0], *kickers[:2])
    if len(pairs) >= 2:
        first, second = pairs[:2]
        kicker = next(r for r in ranks if r != first and r != second)
        return (2, first, second, kicker)
    if pairs:
        kickers = [r for r in ranks if r != pairs[0]]
        return (1, pairs[0], *kickers[:3])
    return (0, *ranks[:5])


def best_five(cards: list[str] | tuple[str, ...]) -> tuple[tuple[int, ...], list[str]]:
    """Return the score and the five cards that make it, strongest first."""
    if len(cards) < 5:
        raise ValueError("Need at least five cards")
    five = list(max(combinations(cards, 5), key=evaluate))
    five.sort(key=lambda card: (-_CARD_INFO[card][0], card[1]))
    return evaluate(five), five


def describe(score: tuple[int, ...]) -> str:
    """Give a short hand name for an evaluate() result."""
    category, rank = score[:2]
    name = _NAMES[rank]
    plural = _PLURALS[rank]
    if category == 8:
        return "Royal flush" if rank == 14 else f"Straight flush, {name} high"
    if category == 7:
        return f"Four of a kind, {plural}"
    if category == 6:
        return f"Full house, {plural} over {_PLURALS[score[2]]}"
    if category == 5:
        return f"Flush, {name} high"
    if category == 4:
        return f"Straight, {name} high"
    if category == 3:
        return f"Three of a kind, {plural}"
    if category == 2:
        return f"Two pair, {plural} and {_PLURALS[score[2]]}"
    if category == 1:
        return f"Pair of {plural}"
    return f"{name.capitalize()} high"
