"""Load approved single themes and the versioned catalog cache."""

from __future__ import annotations

import importlib.resources
import json
import os
from functools import cache
from pathlib import Path

from .deck_selection import SPECIAL, catalog_overlaps, normalize_catalog
from .i18n import (
    DeckTranslation,
    bundled_deck_translations,
    deck_display_name,
    deck_search_terms,
    resolve_deck_input,
)
from .paths import DECKS_PATH, DECKS_REMOTE_URL, secure_data_file

OTHER = "기타"
PRIVATE = "비공개"

# 번들 카탈로그를 읽을 수 없을 때 사용할 최소 목록.
DEFAULT_DECKS = list(SPECIAL)

# 배포 빌드에 번들된 기본 덱 목록(하드닝 N-4). 사용자 decks.json이 없을 때
# 첫 실행 시드로 사용해 목록이 ["기타"] 하나로 남지 않게 한다.
_BUNDLED_CATALOG_RESOURCE = ("mdlogger", "data", "decks.json")
_active_themes: tuple[str, ...] = ()

__all__ = [
    "DEFAULT_DECKS",
    "DeckTranslation",
    "OTHER",
    "PRIVATE",
    "active_themes",
    "bundled_catalog",
    "bundled_deck_translations",
    "deck_display_name",
    "deck_search_terms",
    "load_decks",
    "resolve_deck_input",
    "save_decks",
]


def save_decks(decks: list[str], path: Path = DECKS_PATH) -> None:
    """덱 목록을 원자적으로 쓴다(임시 파일 → ``os.replace``).

    백그라운드 동기화가 파일을 쓰는 동안 메인 스레드가 부분 파일을 읽지 않도록
    같은 디렉터리 내 원자적 교체를 사용한다.
    """
    text = json.dumps(decks, ensure_ascii=False, indent=2) + "\n"
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    secure_data_file(tmp)
    os.replace(tmp, path)


@cache
def _bundled() -> tuple[str, ...] | None:
    """번들된 기본 덱 목록을 읽는다. 없거나 손상됐으면 None."""
    try:
        ref = importlib.resources.files(_BUNDLED_CATALOG_RESOURCE[0])
        for part in _BUNDLED_CATALOG_RESOURCE[1:]:
            ref = ref.joinpath(part)
        data = json.loads(ref.read_text(encoding="utf-8"))
        return tuple(validated_catalog(data, DEFAULT_DECKS))
    except (OSError, json.JSONDecodeError, TypeError, ValueError, ModuleNotFoundError):
        return None


def bundled_catalog() -> list[str] | None:
    values = _bundled()
    return list(values) if values else None


def active_themes() -> tuple[str, ...]:
    """Use the same keys as the picker without rereading the file for each label."""
    return _active_themes or _bundled() or SPECIAL


def validated_catalog(data: object, required: list[str]) -> list[str]:
    if (
        not isinstance(data, list)
        or len(data) > 500
        or PRIVATE not in data
        or not all(
            isinstance(name, str)
            and name
            and len(name) <= 200
            and " ".join(name.split()) == name
            for name in data
        )
    ):
        raise ValueError("Invalid theme catalog")
    result = normalize_catalog(data)
    if (
        len(result) > 500
        or not set(required).issubset(result)
        or catalog_overlaps(result)
    ):
        raise ValueError("Theme removal or overlapping key requires review")
    return result


def read_cached_catalog(path: Path) -> list[str] | None:
    """Return None if the cached data cannot be reused with its ETag."""
    try:
        return validated_catalog(
            json.loads(path.read_text(encoding="utf-8")),
            bundled_catalog() or list(DEFAULT_DECKS),
        )
    except (ValueError, OSError):
        return None


def load_decks(path: Path = DECKS_PATH) -> list[str]:
    global _active_themes
    keys = read_cached_catalog(path) if DECKS_REMOTE_URL else None
    if path == DECKS_PATH:
        _active_themes = tuple(keys or ())
    return keys or bundled_catalog() or list(DEFAULT_DECKS)
