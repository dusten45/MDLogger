"""Personal statistics on ordered, live games. No Qt, DB or network dependencies."""

from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from math import floor, sqrt
from typing import Literal

from .deck_selection import parse_deck

WINDOWS = (10, 20, 50, 100)
Z = 1.6448536269514722


def wilson(wins: int, games: int) -> tuple[float, float] | None:
    if not 0 <= wins <= games:
        raise ValueError("Invalid sample")
    if not games:
        return None
    p = wins / games
    d = 1 + Z**2 / games
    center = (p + Z**2 / (2 * games)) / d
    half = Z * sqrt(p * (1 - p) / games + Z**2 / (4 * games**2)) / d
    return max(0, center - half), min(1, center + half)


def decimal(numerator: int, denominator: int, *, signed: bool = False) -> str:
    if not denominator:
        return "—"
    # Round once, after subtracting the original fractions.
    tenths = (abs(numerator) * 20 + denominator) // (2 * denominator)
    sign = ("−" if numerator < 0 else "+" if signed else "") if tenths else ""
    return f"{sign}{tenths // 10}.{tenths % 10}"


def interval(wins: int, games: int) -> str:
    bounds = wilson(wins, games)
    if bounds is None:
        return "—"
    return "–".join(f"{floor(x * 1000 + 0.5) / 10:.1f}" for x in bounds) + "%"


@dataclass(slots=True)
class Summary:
    games: int = 0
    wins: int = 0
    first_games: int = 0
    first_wins: int = 0
    second_games: int = 0
    second_wins: int = 0
    turns_sum: int = 0
    turns_count: int = 0

    def add(self, games: int, wins: int, order: str | None) -> None:
        self.games += games
        self.wins += wins
        if order == "first":
            self.first_games += games
            self.first_wins += wins
        elif order == "second":
            self.second_games += games
            self.second_wins += wins

    def sample(self, field: str) -> tuple[int, int]:
        if field == "turns":
            return self.turns_sum, self.turns_count
        if field == "first":
            return self.first_wins, self.first_games
        if field == "second":
            return self.second_wins, self.second_games
        return self.wins, self.games


def difference(a: Summary, b: Summary, field: str) -> str:
    x, n = a.sample(field)
    y, m = b.sample(field)
    scale = 1 if field == "turns" else 100
    return decimal((y * n - x * m) * scale, n * m, signed=True)


def summarize(rows: Iterable) -> Summary:
    summary = Summary()
    for row in rows:
        if row["result"] not in ("win", "lose"):
            continue
        summary.add(1, int(row["result"] == "win"), row["turn_order"])
        turns = row["turns"]
        if isinstance(turns, int) and turns >= 0:
            summary.turns_sum += turns
            summary.turns_count += 1
    return summary


def streaks(outcomes: str) -> tuple[str, int, int, int]:
    previous = ""
    length = longest_win = longest_loss = 0
    for result in outcomes:
        length = length + 1 if result == previous else 1
        previous = result
        if result == "W":
            longest_win = max(longest_win, length)
        else:
            longest_loss = max(longest_loss, length)
    return previous, length, longest_win, longest_loss


def rolling_wins(outcomes: str, window: int) -> list[int]:
    if window <= 0:
        raise ValueError("Invalid window")
    points = []
    wins = 0
    for index, result in enumerate(outcomes):
        wins += result == "W"
        if index >= window:
            wins -= outcomes[index - window] == "W"
        if index + 1 >= window:
            points.append(wins)
    return points


def top_decks(values: Iterable[str]) -> list[tuple[str, int]]:
    counts = Counter(values)
    most = max(counts.values(), default=0)
    return sorted((key, n) for key, n in counts.items() if n == most)


@dataclass(frozen=True, slots=True)
class DeckFilter:
    keys: tuple[str, ...] = ()
    match: Literal["exact", "all", "any"] = "all"

    def accepts(self, keys: frozenset[str]) -> bool:
        if not self.keys:
            return True
        if self.match == "exact":
            return keys == frozenset(self.keys)
        if self.match == "any":
            return not keys.isdisjoint(self.keys)
        return keys.issuperset(self.keys)


class Matchups:
    """Parse each distinct combination once per snapshot, across both sides."""

    def __init__(self, pairs: Sequence, themes: Sequence[str]):
        self._pairs = pairs
        names = {row[field] for row in pairs for field in ("my_deck", "opp_deck")}
        self._keys = {name: frozenset(parse_deck(name, themes)) for name in names}

    def filter(self, mine: DeckFilter, opponent: DeckFilter, order: str | None = None):
        left = defaultdict(Summary)
        right = defaultdict(Summary)
        for pair in self._pairs:
            a, b, turn = pair["my_deck"], pair["opp_deck"], pair["turn_order"]
            if (
                (order and turn != order)
                or not mine.accepts(self._keys[a])
                or not opponent.accepts(self._keys[b])
            ):
                continue
            for summary in (left[a], right[b]):
                summary.add(pair["games"], pair["wins"], turn)

        def ordered(groups):
            return sorted(groups.items(), key=lambda item: (-item[1].games, item[0]))

        return ordered(left), ordered(right)
