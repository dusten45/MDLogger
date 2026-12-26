"""Optional HTTPS theme catalog. Never merge legacy combinations or ETags."""

from __future__ import annotations

import json
import os
import sys
import threading
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

from .decks import bundled_catalog, read_cached_catalog, save_decks, validated_catalog
from .local_reset import data_root_lock
from .paths import (
    DECKS_PATH,
    DECKS_REMOTE_URL,
    DECKS_SYNC_STATE_PATH,
    ensure_data_dir,
    secure_data_file,
)

# 시작이 네트워크에 오래 묶이지 않게 하는 요청 타임아웃(초).
_TIMEOUT = 4
# 일부 GitHub 엔드포인트는 User-Agent 누락 요청을 거부하므로 명시한다.
_USER_AGENT = "mdlogger-decks-sync"

# 초기화 중에는 진행 중인 동기화가 이전 덱 캐시를 다시 쓰지 못하게 세대를 올린다.
_BACKGROUND_SYNC_LOCK = threading.Lock()
_BACKGROUND_SYNC_GENERATION = 0


def _require_https(url: str) -> None:
    """원격 덱 목록과 리디렉션 대상은 유효한 HTTPS URL이어야 한다."""
    parsed = urlsplit(url)
    if parsed.scheme.lower() != "https" or not parsed.hostname:
        raise ValueError("decks URL must use HTTPS")


def _fetch_remote(url: str, etag: str | None) -> tuple[list[str] | None, str | None]:
    """조건부 GET. ``304`` -> ``(None, etag)``, ``200`` -> ``(list[str], 새 etag)``.

    네트워크/HTTP/JSON 오류는 호출자(``sync_decks``)가 처리하도록 그대로 raise 한다.
    원격이 JSON 배열이 아니면 ``ValueError`` 를 낸다.
    """
    import urllib.error
    import urllib.request

    _require_https(url)
    headers = {"User-Agent": _USER_AGENT}
    if etag:
        headers["If-None-Match"] = etag
    req = urllib.request.Request(url, headers=headers)
    try:
        # 최초 URL과 리디렉션 결과를 모두 HTTPS로 검사한다.
        with urllib.request.urlopen(req, timeout=_TIMEOUT) as resp:  # nosec B310
            _require_https(resp.geturl())
            new_etag = resp.headers.get("ETag")
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 304:  # Not Modified: 로컬이 이미 최신
            return None, etag
        raise
    if not isinstance(data, list):
        raise ValueError("remote decks.json is not a JSON array")
    return data, new_etag


def _load_state(state_path: Path) -> dict:
    try:
        state = json.loads(state_path.read_text(encoding="utf-8"))
        return state if isinstance(state, dict) else {}
    except (OSError, json.JSONDecodeError, ValueError):
        return {}


def _save_state(state_path: Path, etag: str | None) -> None:
    state = {
        "etag": etag,
        "last_checked": datetime.now().isoformat(timespec="seconds"),
    }
    ensure_data_dir()
    text = json.dumps(state, ensure_ascii=False, indent=2) + "\n"
    tmp = state_path.with_suffix(state_path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    secure_data_file(tmp)
    os.replace(tmp, state_path)


def sync_decks(
    url: str = DECKS_REMOTE_URL,
    decks_path: Path = DECKS_PATH,
    state_path: Path = DECKS_SYNC_STATE_PATH,
    *,
    generation: int | None = None,
) -> None:
    """원격을 확인해 필요 시 검증한 단일 테마 캐시를 교체한다.

    best-effort: 어떤 예외도 밖으로 내보내지 않는다(로컬 보존, 앱 안정성 우선).
    """
    if not url:
        return
    try:
        with data_root_lock(decks_path.parent):
            ensure_data_dir()
            etag = _load_state(state_path).get("etag")
            # A 304 cannot repair a missing or invalid local theme list.
            if not isinstance(etag, str) or read_cached_catalog(decks_path) is None:
                etag = None

        remote, new_etag = _fetch_remote(url, etag)
        if remote is None:  # 304 Not Modified
            return

        with _BACKGROUND_SYNC_LOCK, data_root_lock(decks_path.parent):
            if generation is not None and generation != _BACKGROUND_SYNC_GENERATION:
                return
            local = read_cached_catalog(decks_path)
            merged = validated_catalog(remote, local or bundled_catalog() or [])
            if merged != local:
                save_decks(merged, decks_path)
            _save_state(state_path, new_etag)
    except Exception as e:  # noqa: BLE001 - 동기화는 best-effort, 절대 앱을 막지 않음
        print(f"[decks-sync] 동기화 건너뜀: {e}", file=sys.stderr)


def invalidate_background_sync() -> None:
    """진행 중인 동기화가 초기화 뒤 캐시를 다시 쓰지 못하게 한다."""
    global _BACKGROUND_SYNC_GENERATION
    with _BACKGROUND_SYNC_LOCK:
        _BACKGROUND_SYNC_GENERATION += 1


def start_background_sync() -> None:
    """동기화를 데몬 스레드로 시작한다(비차단). 실패해도 앱에 영향이 없다."""
    if not DECKS_REMOTE_URL:
        return
    with _BACKGROUND_SYNC_LOCK:
        generation = _BACKGROUND_SYNC_GENERATION
    threading.Thread(
        target=sync_decks,
        kwargs={"generation": generation},
        name="decks-sync",
        daemon=True,
    ).start()
