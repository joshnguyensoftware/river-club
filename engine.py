"""No-limit Hold'em. All amounts are integral tournament chips."""

from dataclasses import dataclass, field
from itertools import combinations
from random import Random

from cards import DECK, describe, evaluate

STARTING_BLINDS = (10, 20, 50, 100)
BLIND_INTERVALS = (4, 8, 12, 16)
BLIND_GROWTHS = ("double", "linear")


def blinds_label(big):
    return f"{big // 2}/{big}"


def increase_label(big, interval, growth="double"):
    if not interval:
        return "Fixed blinds"
    every = "every hand" if interval == 1 else f"every {interval} hands"
    if growth == "linear":
        return f"Up {blinds_label(big)} {every}"
    return "Double every hand" if interval == 1 else f"Double {every}"


def blind_at(start, hands_played, interval, growth="double"):
    """Big blind for this hand. `start` is the opening big blind."""
    if type(start) is not int or start < 2 or start % 2:
        raise ValueError("Big blind must be an even number of at least 2")
    if growth not in BLIND_GROWTHS:
        raise ValueError("Blind growth must be double or linear")
    level = hands_played // interval if interval else 0
    if growth == "linear":
        return start * (level + 1)
    return start << min(level, 20)


@dataclass
class Player:
    name: str
    stack: int
    hole: list[str] = field(default_factory=list)
    folded: bool = False
    bet: int = 0        # this street
    paid: int = 0       # this hand
    action: str = ""


@dataclass(frozen=True)
class Moves:
    call: int
    minimum: int | None  # raise-to total, or None when raising is closed
    maximum: int


def clockwise(seats, after):
    return sorted(seats, key=lambda i: (i <= after, i))


def positions(players, previous=None):
    """Return button, small blind, big blind. Never skip a live big blind."""
    seats = [i for i, p in enumerate(players) if p.stack]
    if len(seats) < 2:
        raise ValueError("At least two players need chips")
    if previous is None:
        if len(seats) == 2:
            return seats[0], seats[0], seats[1]
        return tuple(seats[:3])
    order = clockwise(seats, previous.bb)
    if len(order) == 2:
        return order[1], order[1], order[0]
    # Dead button rule: a busted big blind leaves the small blind empty.
    return previous.sb, previous.bb, order[0]


class Hand:
    streets = ("Preflop", "Flop", "Turn", "River")

    def __init__(self, players: list[Player], seats, blind: int, rng: Random):
        self.players = players
        self.button, self.sb, self.bb = seats
        self.blind = blind
        self.deck = list(DECK)
        rng.shuffle(self.deck)
        self.board = []
        self.log = []
        self.street = 0
        self.done = False
        self.scores = {}
        self.results = []
        self.payouts = [0] * len(players)
        for p in players:
            p.folded = not p.stack
            p.bet = p.paid = 0
            p.hole = []
            p.action = ""
        order = clockwise(self.live, self.button)
        for _ in range(2):
            for i in order:
                players[i].hole.append(self.deck.pop())
        if players[self.sb].stack:
            self._post(self.sb, blind // 2)
        self._post(self.bb, blind)
        self.current = self.last_raise = blind
        self.acted = {}
        self.cursor = self.bb

    @property
    def live(self):
        return [i for i, p in enumerate(self.players) if not p.folded]

    @property
    def active(self):
        return [i for i in self.live if self.players[i].stack]

    @property
    def pot(self):
        return sum(p.paid for p in self.players)

    @property
    def actor(self):
        if self.done or len(self.live) == 1:
            return None
        active = self.active
        if len(active) == 1:
            # No betting into a dry side pot, even against a short big blind.
            i = active[0]
            return i if self.players[i].bet < max(self.players[j].bet for j in self.live) else None
        for i in clockwise(active, self.cursor):
            if i not in self.acted or self.players[i].bet < self.current:
                return i
        return None

    @property
    def revealed(self):
        return bool(self.scores) or (
            not self.done and len(self.live) > 1 and len(self.active) <= 1 and self.actor is None
        )

    def _pay(self, p, amount):
        p.bet += amount
        p.paid += amount
        p.stack -= amount

    def _post(self, i, amount):
        p = self.players[i]
        self._pay(p, min(amount, p.stack))
        p.action = f"Post {p.bet}"
        self.log.append(f"{p.name} · post {p.bet}")

    def moves(self):
        i = self.actor
        if i is None:
            raise ValueError("Betting is complete")
        p = self.players[i]
        maximum = p.stack + p.bet
        target = self.current
        if len(self.active) == 1:
            target = max(self.players[j].bet for j in self.live)
        call = min(p.stack, target - p.bet)
        minimum = None
        # Several short all-ins can cumulatively reopen the betting.
        reopened = not self.acted.get(i) or target - self.acted[i] >= self.last_raise
        if len(self.active) > 1 and maximum > target and reopened:
            minimum = min(maximum, target + self.last_raise)
        return Moves(call, minimum, maximum)

    def act(self, move, total=0):
        """Apply one move. 'call' checks for free; 'raise' includes opening bets."""
        options = self.moves()
        i = self.actor
        p = self.players[i]
        if move == "fold":
            p.folded = True
            p.action = "Fold"
        elif move == "call":
            self._pay(p, options.call)
            p.action = f"Call {options.call}" if options.call else "Check"
        elif move == "raise":
            if options.minimum is None:
                raise ValueError("Betting is not open for a raise")
            if type(total) is not int or not options.minimum <= total <= options.maximum:
                raise ValueError(f"Enter a total from {options.minimum} to {options.maximum}")
            p.action = f"Raise to {total}" if self.current else f"Bet {total}"
            self._pay(p, total - p.bet)
            self.last_raise = max(self.last_raise, total - self.current)
            self.current = total
        else:
            raise ValueError("Unknown move")
        if not p.stack:
            p.action += " all-in"
        self.log.append(f"{p.name} · {p.action}")
        self.acted[i] = p.bet
        self.cursor = i

    def _refund(self):
        # No other player matched the portion above the second largest bet.
        first, second = sorted(self.players, key=lambda p: p.bet, reverse=True)[:2]
        amount = first.bet - second.bet
        if amount:
            self._pay(first, -amount)
            self.log.append(f"{first.name} · {amount} uncalled, returned")

    def advance(self):
        """At a closed betting round, deal the next street or pay the winners."""
        if self.done or self.actor is not None:
            raise ValueError("Cannot advance now")
        self._refund()
        if len(self.live) == 1 or self.street == 3:
            self._finish()
            return
        self.street += 1
        self.deck.pop()  # burn
        for _ in range(3 if self.street == 1 else 1):
            self.board.append(self.deck.pop())
        self.log.append(f"{self.streets[self.street]} · {' '.join(self.board)}")
        self.current = 0
        self.last_raise = self.blind
        self.acted.clear()
        self.cursor = self.button
        for p in self.players:
            p.bet = 0
            if not p.folded:
                p.action = ""

    def _finish(self):
        self.done = True
        if len(self.live) == 1:
            i = self.live[0]
            self.payouts[i] = self.pot
            verb = "win" if self.players[i].name == "You" else "wins"
            self.results.append(f"{self.players[i].name} {verb} {self.pot} uncontested")
        else:
            self.scores = {i: evaluate(self.players[i].hole + self.board) for i in self.live}
            for i, score in self.scores.items():
                p = self.players[i]
                five = max(combinations(p.hole + self.board, 5), key=evaluate)
                self.log.append(f"{p.name} · {' '.join(p.hole)} · {describe(score)} · {' '.join(five)}")
            # Folded chips count toward each layer but can't win any of them.
            base = 0
            for n, cap in enumerate(sorted({self.players[i].paid for i in self.live})):
                amount = sum(max(0, min(p.paid, cap) - base) for p in self.players)
                base = cap
                eligible = [i for i in self.live if self.players[i].paid >= cap]
                best = max(self.scores[i] for i in eligible)
                winners = clockwise([i for i in eligible if self.scores[i] == best], self.button)
                share, odd = divmod(amount, len(winners))
                for j, i in enumerate(winners):
                    self.payouts[i] += share + (j < odd)
                names = " + ".join(self.players[i].name for i in winners)
                label = f"Side {n} · " if n else ""
                verb = "win" if names == "You" else "wins"
                if len(winners) > 1:
                    verb = "split"
                self.results.append(f"{label}{names} {verb} {amount} · {describe(best)}")
        assert sum(self.payouts) == self.pot
        for p, award in zip(self.players, self.payouts):
            p.stack += award
        self.log.extend(self.results)
