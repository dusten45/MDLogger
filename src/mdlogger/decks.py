"""상대 덱 후보 목록 로드.

사용자 데이터 디렉터리의 decks.json에서 읽는다. 파일이 없으면 패키지의
data/decks.json으로 초기화한다. 반환 목록에는 항상 "기타"가 포함된다.
"""

from __future__ import annotations

import importlib.resources
import json
import os
from pathlib import Path

from .i18n import (
    DeckTranslation,
    bundled_deck_translations,
    deck_display_name,
    deck_search_terms,
    resolve_deck_input,
)
from .paths import DECKS_PATH, secure_data_file

OTHER = "기타"
PRIVATE = "비공개"

# 번들 카탈로그를 읽을 수 없을 때 사용할 최소 목록.
DEFAULT_DECKS = [OTHER]

# 배포 빌드에 번들된 기본 덱 목록(하드닝 N-4). 사용자 decks.json이 없을 때
# 첫 실행 시드로 사용해 목록이 ["기타"] 하나로 남지 않게 한다.
_BUNDLED_CATALOG_RESOURCE = ("mdlogger", "data", "decks.json")

__all__ = [
    "DEFAULT_DECKS",
    "DeckTranslation",
    "OTHER",
    "PRIVATE",
    "bundled_catalog",
    "bundled_deck_translations",
    "deck_display_name",
    "deck_search_terms",
    "load_decks",
    "resolve_deck_input",
    "save_decks",
]


def _dedup(items: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for x in items:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out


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


def bundled_catalog() -> list[str] | None:
    """번들된 기본 덱 목록을 읽는다. 없거나 손상됐으면 None."""
    try:
        ref = importlib.resources.files(_BUNDLED_CATALOG_RESOURCE[0])
        for part in _BUNDLED_CATALOG_RESOURCE[1:]:
            ref = ref.joinpath(part)
        data = json.loads(ref.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, TypeError, ValueError, ModuleNotFoundError):
        return None
    return [str(item).strip() for item in data if str(item).strip()]


def load_decks(path: Path = DECKS_PATH) -> list[str]:
    """덱 후보 목록 반환. 파일이 없으면 번들 카탈로그 → 시드로 쓰고 반환."""
    if not path.exists():
        catalog = bundled_catalog()
        items = list(catalog) if catalog is not None else list(DEFAULT_DECKS)
        if OTHER not in items:
            items.append(OTHER)
        items = _dedup(items)
        save_decks(items, path)
        return items
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        decks = [str(d).strip() for d in data if str(d).strip()]
    except (json.JSONDecodeError, OSError, TypeError, ValueError):
        decks = [OTHER]
    if OTHER not in decks:
        decks.append(OTHER)
    return _dedup(decks)
