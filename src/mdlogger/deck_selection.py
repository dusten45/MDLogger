"""Single-theme catalog and canonical, reversible deck names."""

from collections.abc import Iterable, Sequence, Set
from functools import cache

SPECIAL = ("기타", "비공개")


def serialize_deck(keys: Iterable[str]) -> str:
    return " ".join(sorted(set(keys)))


def normalize_catalog(themes: Iterable[str]) -> list[str]:
    keys = {name.strip() for name in themes if name.strip()}
    return [*SPECIAL, *sorted(keys.difference(SPECIAL))]


def catalog_overlaps(themes: Iterable[str]) -> list[tuple[str, str]]:
    keys = set(themes)
    return [
        (name[:i], name)
        for name in sorted(keys)
        for i, char in enumerate(name)
        if char == " " and name[:i] in keys
    ]


def parse_deck(value: str, themes: Sequence[str] | Set[str]) -> tuple[str, ...]:
    """Return only a unique ordered decomposition. Never interpret aliases as keys."""
    if not value:
        return ()
    keys = themes if isinstance(themes, (set, frozenset)) else set(themes)

    @cache
    def visit(start: int, previous: str) -> tuple[tuple[str, ...], ...]:
        matches = []
        end = start
        while end < len(value):
            boundary = value.find(" ", end)
            end = len(value) if boundary < 0 else boundary
            key = value[start:end]
            if key in keys and key > previous:
                tails = ((),) if end == len(value) else visit(end + 1, key)
                for tail in tails:
                    matches.append((key, *tail))
                    if len(matches) == 2:
                        return tuple(matches)
            end += 1
        return tuple(matches)

    results = visit(0, "")
    return results[0] if len(results) == 1 else ()
