"""관리자 기록 조회 앱의 메모리 세션과 비동기 API 클라이언트."""

from __future__ import annotations

import base64
import binascii
import json
import os
import re
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal
from urllib.parse import urlsplit
from uuid import UUID, uuid4

from PySide6.QtCore import QByteArray, QObject, QTimer, QUrl, Signal
from PySide6.QtNetwork import (
    QNetworkAccessManager,
    QNetworkProxy,
    QNetworkReply,
    QNetworkRequest,
)

PAGE_SIZE = 100
MAX_PAGE_OFFSET = 10_000
MAX_DATE_MONTHS = 6
_TIMEOUT_MS = 15_000
_MAX_BODY = 2 * 1024 * 1024
_NETWORK_ERROR = "서버에 연결하지 못했습니다. 연결 상태를 확인하고 다시 시도하세요."
_RESPONSE_ERROR = "서버 응답 형식이 올바르지 않습니다."
_ACCESS_ERROR = "관리자 권한이 없거나 세션이 만료되었습니다. 다시 로그인하세요."
_ROW_FIELDS = frozenset(
    "observation_id played_at_local timezone_offset_minutes server_received_at "
    "result turn_order my_deck opponent_deck turns end_reason play_context_id "
    "standing_kind rank_tier_before rank_tier_after rank_division_before "
    "rank_division_after rating_before rating_after event_points_before "
    "event_points_after event_id event_stage_id environment_version_id "
    "deck_catalog_version_id client_version payload_version source_kind".split()
)
_SUMMARY_FIELDS = frozenset(
    "total contributors wins losses unknown_results first_games second_games "
    "missing_turn_order missing_my_deck missing_opponent_deck missing_context "
    "missing_environment missing_timezone withdrawn max_contributor_games".split()
)
_MATCHUP_FIELDS = frozenset(
    "grouping my_deck opponent_deck turn_order games wins losses contributors "
    "max_contributor_games".split()
)

type _Stage = Literal["signed_out", "enroll", "verify", "ready"]
type _Response = dict[str, Any]
type _Handler = Callable[[_Response], None]


class AdminRecordsConfigurationError(ValueError):
    """명시적인 기록 조회 프로젝트 설정이 없거나 안전하지 않다."""


def _jwt_payload(token: str) -> _Response:
    # 여기서 읽는 클레임은 UI와 로컬 만료 타이머용이다. 권한은 RPC에서 검사한다.
    if (
        len(token) > 8192
        or re.fullmatch(r"[\w-]+\.[\w-]+\.[\w-]+", token, re.ASCII) is None
    ):
        raise ValueError
    data = token.split(".")[1]
    payload = json.loads(base64.urlsafe_b64decode(data + "=" * (-len(data) % 4)))
    if not isinstance(payload, dict):
        raise ValueError
    return payload


@dataclass(frozen=True, slots=True)
class AdminRecordsConfig:
    base_url: str
    publishable_key: str
    environment: str

    def __post_init__(self) -> None:
        try:
            url = urlsplit(self.base_url)
            port = url.port
        except ValueError:
            raise AdminRecordsConfigurationError(
                "Supabase 프로젝트 URL을 확인하세요."
            ) from None
        if self.environment not in {"local", "test", "production"}:
            raise AdminRecordsConfigurationError(
                "연결 환경을 local, test, production 중 하나로 지정하세요."
            )
        if (
            not re.fullmatch(r"[\x21-\x7e]+", self.base_url)
            or any(char in self.base_url for char in "\\?#")
            or url.username is not None
            or url.path not in {"", "/"}
            or not url.hostname
            or not re.fullmatch(r"[A-Za-z0-9.-]+|::1", url.hostname)
            or port == 0
            or (
                self.environment == "local"
                and (
                    url.scheme not in {"https", "http"}
                    or url.hostname not in {"127.0.0.1", "::1"}
                )
            )
            or (self.environment != "local" and url.scheme != "https")
        ):
            raise AdminRecordsConfigurationError(
                "프로젝트 원본 URL만 사용하세요. HTTP는 로컬 루프백에서만 허용됩니다."
            )
        try:
            valid_key = (
                re.fullmatch(r"sb_publishable_[A-Za-z0-9_-]+", self.publishable_key)
                is not None
                or _jwt_payload(self.publishable_key).get("role") == "anon"
            )
        except (ValueError, binascii.Error):
            valid_key = False
        if not valid_key:
            raise AdminRecordsConfigurationError(
                "Supabase publishable 키 또는 기존 공개 anon 키만 사용할 수 있습니다."
            )

    @classmethod
    def from_environment(cls) -> AdminRecordsConfig:
        """실행 환경에 없는 조회 앱 전용 설정은 현재 디렉터리의 .env에서 읽는다."""
        names = (
            "MDLOGGER_RECORDS_ADMIN_URL",
            "MDLOGGER_RECORDS_ADMIN_PUBLISHABLE_KEY",
            "MDLOGGER_RECORDS_ADMIN_ENV",
        )
        missing = {name for name in names if name not in os.environ}
        local: dict[str, str] = {}
        if missing:
            try:
                lines = (
                    (Path.cwd() / ".env").read_text(encoding="utf-8-sig").splitlines()
                )
            except (OSError, UnicodeError):
                lines = []
            for line in lines:
                key, separator, value = (
                    line.strip().removeprefix("export ").partition("=")
                )
                key = key.strip()
                if separator and key in missing:
                    value = value.strip()
                    if len(value) >= 2 and value[0] in "\"'" and value[0] == value[-1]:
                        value = value[1:-1]
                    local[key] = value
        url, key, environment = (
            os.environ.get(name, local.get(name, "")).strip() for name in names
        )
        return cls(url, key, environment)


def _uuid_text(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError
    return str(UUID(value))


def _project_fields(value: object, fields: frozenset[str]) -> _Response:
    if not isinstance(value, dict):
        raise ValueError
    result = {key: value[key] for key in fields if key in value}
    if any(type(item) not in (str, int, type(None)) for item in result.values()):
        raise ValueError
    return result


class AdminRecordsClient(QObject):
    """세션 클레임이나 앱 설정을 서버 권한의 근거로 사용하지 않는다."""

    changed = Signal()
    failed = Signal(str)
    enrollment_ready = Signal(str, str)
    results_ready = Signal(dict)

    def __init__(self, config: AdminRecordsConfig) -> None:
        super().__init__()
        self.base_url = config.base_url.rstrip("/")
        self.environment = config.environment
        self.stage: _Stage = "signed_out"
        self.busy = False
        self._key = config.publishable_key
        self._token: str | None = None
        self._expires = 0
        self._factor: str | None = None
        self._reply: QNetworkReply | None = None
        self._network = QNetworkAccessManager(self)
        if self.environment == "local":
            self._network.setProxy(QNetworkProxy(QNetworkProxy.ProxyType.NoProxy))
        self._expiry = QTimer(self)
        self._expiry.setSingleShot(True)
        self._expiry.timeout.connect(self._check_expiry)

    def sign_in(self, email: str, password: str) -> None:
        if self.busy or self.stage != "signed_out":
            return
        if not email.strip() or not password:
            self.failed.emit("이메일과 비밀번호를 입력하세요.")
            return
        self._start()
        self._request(
            "/auth/v1/token?grant_type=password",
            {"email": email.strip(), "password": password},
            self._check_account,
            "로그인하지 못했습니다. 이메일, 비밀번호 또는 프로젝트를 확인하세요.",
            clear_on_error=True,
        )

    def _check_account(self, data: _Response) -> None:
        self._accept_token(data)
        self._request(
            "/rest/v1/rpc/admin_records_check_access",
            {},
            self._load_factors,
            "관리자 권한을 확인하지 못했습니다. 서버 설정을 확인하세요.",
            clear_on_error=True,
        )

    def _load_factors(self, data: _Response) -> None:
        if data.get("allowed") is not True:
            self._reject(_ACCESS_ERROR, clear=True)
            return
        self._request(
            "/auth/v1/user",
            None,
            self._select_factor,
            "추가 인증 수단을 확인하지 못했습니다.",
            clear_on_error=True,
        )

    def _select_factor(self, data: _Response) -> None:
        factors = data.get("factors", [])
        if not isinstance(factors, list):
            raise ValueError
        for factor in factors:
            if not isinstance(factor, dict):
                raise ValueError
            if (
                factor.get("factor_type") == "totp"
                and factor.get("status") == "verified"
            ):
                self._factor = _uuid_text(factor.get("id"))
                self._settle("verify")
                return
        self._settle("enroll")

    def enroll(self) -> None:
        if self.busy or self.stage != "enroll" or not self._session_valid():
            return
        self._start()
        self._request(
            "/auth/v1/factors",
            {
                "factor_type": "totp",
                "issuer": "MDLogger 관리자",
                # Supabase reserves names even for incomplete enrollments.
                "friendly_name": f"MDLogger {uuid4().hex}",
            },
            self._enrolled,
            "인증 앱을 등록하지 못했습니다. 프로젝트의 추가 인증 설정을 확인하세요.",
        )

    def _enrolled(self, data: _Response) -> None:
        totp = data.get("totp")
        if not isinstance(totp, dict):
            raise ValueError
        secret = totp.get("secret")
        if not isinstance(secret, str) or not re.fullmatch(r"[A-Z2-7]{16,128}", secret):
            raise ValueError
        qr_code = totp.get("qr_code")
        self._factor = _uuid_text(data.get("id"))
        self._settle("verify")
        if self.stage == "verify":
            self.enrollment_ready.emit(
                secret, qr_code if isinstance(qr_code, str) else ""
            )

    def verify(self, code: str) -> None:
        if self.busy or self.stage != "verify" or not self._session_valid():
            return
        if not re.fullmatch(r"[0-9]{6}", code) or not self._factor:
            self.failed.emit("인증 앱에 표시된 숫자 6자리를 입력하세요.")
            return
        path = f"/auth/v1/factors/{self._factor}"
        self._start()
        self._request(
            path + "/challenge",
            {},
            lambda data: self._request(
                path + "/verify",
                {"challenge_id": _uuid_text(data.get("id")), "code": code},
                self._verified,
                "인증 코드가 맞지 않거나 만료되었습니다. 새 코드로 다시 시도하세요.",
                clear_on_invalid_response=True,
            ),
            "추가 인증 요청을 시작하지 못했습니다.",
        )

    def _verified(self, data: _Response) -> None:
        self._accept_token(data, require_aal2=True)
        self._factor = None
        self._settle("ready")

    def query(
        self, filters: Mapping[str, Any], offset: int, newest_first: bool
    ) -> None:
        if self.busy or self.stage != "ready" or not self._session_valid():
            return
        self._start()
        self._request(
            "/rest/v1/rpc/admin_list_duel_observations",
            {
                "filters": dict(filters),
                "page_offset": offset,
                "page_size": PAGE_SIZE,
                "newest_first": newest_first,
            },
            self._queried,
            "기록을 조회하지 못했습니다. 조회 기간이나 필터를 줄여 다시 시도하세요.",
        )

    def _queried(self, data: _Response) -> None:
        rows, matchups = data.get("rows"), data.get("matchups")
        has_more = data.get("has_more")
        summary = _project_fields(data.get("summary"), _SUMMARY_FIELDS)
        if (
            not isinstance(rows, list)
            or len(rows) > PAGE_SIZE
            or not isinstance(matchups, list)
            or len(matchups) > 300
            or not isinstance(has_more, bool)
            or not _SUMMARY_FIELDS.issubset(summary)
            or any(type(count) is not int or count < 0 for count in summary.values())
        ):
            raise ValueError
        result = {
            "rows": [_project_fields(row, _ROW_FIELDS) for row in rows],
            "summary": summary,
            "matchups": [_project_fields(row, _MATCHUP_FIELDS) for row in matchups],
            "has_more": has_more,
            "request_id": _uuid_text(data.get("request_id")),
        }
        self._settle()
        if self.stage == "ready":
            self.results_ready.emit(result)

    def cancel(self) -> None:
        if not self.busy:
            return
        if self.stage == "ready":
            self._abort()
            self._settle()
        else:
            self.sign_out()

    def sign_out(self) -> None:
        token = self._token
        self._clear()
        if token is not None:
            # 로컬 데이터는 응답을 기다리지 않고 지운다. 서버 세션 폐기는 별도 요청이다.
            reply = self._send("/auth/v1/logout?scope=local", {}, token)
            reply.finished.connect(reply.deleteLater)

    def _accept_token(self, data: _Response, *, require_aal2: bool = False) -> None:
        token = data.get("access_token")
        if not isinstance(token, str):
            raise ValueError
        claims = _jwt_payload(token)
        expires = claims.get("exp")
        if (
            claims.get("role") != "authenticated"
            or type(expires) is not int
            or expires <= time.time()
            or (require_aal2 and claims.get("aal") != "aal2")
        ):
            raise ValueError
        self._token = token
        self._expires = expires
        self._check_expiry()

    def _session_valid(self) -> bool:
        if self._token and self._expires > time.time():
            return True
        self._reject(_ACCESS_ERROR, clear=True)
        return False

    def _check_expiry(self) -> None:
        if self._session_valid():
            remaining = int((self._expires - time.time()) * 1000)
            self._expiry.start(max(1, min(remaining, 2_147_483_647)))

    def _start(self) -> None:
        self.busy = True
        self.changed.emit()

    def _settle(self, stage: _Stage | None = None) -> None:
        if stage is not None:
            self.stage = stage
        self.busy = False
        self.changed.emit()

    def _abort(self) -> None:
        if (reply := self._reply) is not None:
            self._reply = None
            reply.abort()

    def _clear(self) -> None:
        self._token = None
        self._expires = 0
        self._factor = None
        self._expiry.stop()
        self._abort()
        self._settle("signed_out")

    def _reject(self, message: str, *, clear: bool = False) -> None:
        if clear:
            self._clear()
        else:
            self._settle()
        self.failed.emit(message)

    def _send(
        self, path: str, body: _Response | None, token: str | None
    ) -> QNetworkReply:
        request = QNetworkRequest(QUrl(self.base_url + path))
        request.setAttribute(
            QNetworkRequest.Attribute.RedirectPolicyAttribute,
            QNetworkRequest.RedirectPolicy.ManualRedirectPolicy,
        )
        for attribute in (
            QNetworkRequest.Attribute.CookieLoadControlAttribute,
            QNetworkRequest.Attribute.CookieSaveControlAttribute,
            QNetworkRequest.Attribute.AuthenticationReuseAttribute,
        ):
            request.setAttribute(attribute, QNetworkRequest.LoadControl.Manual)
        request.setRawHeader(b"apikey", self._key.encode("ascii"))
        request.setRawHeader(b"Accept", b"application/json")
        request.setRawHeader(b"Cache-Control", b"no-store")
        if token is not None:
            request.setRawHeader(b"Authorization", b"Bearer " + token.encode("ascii"))
        if body is None:
            reply = self._network.get(request)
        else:
            request.setHeader(
                QNetworkRequest.KnownHeaders.ContentTypeHeader, "application/json"
            )
            reply = self._network.post(
                request, QByteArray(json.dumps(body).encode("utf-8"))
            )
        reply.setReadBufferSize(_MAX_BODY + 1)
        timer = QTimer(reply)
        timer.setSingleShot(True)
        timer.timeout.connect(reply.abort)
        timer.start(_TIMEOUT_MS)
        reply.finished.connect(timer.stop)
        return reply

    def _request(
        self,
        path: str,
        body: _Response | None,
        handler: _Handler,
        error_message: str,
        *,
        clear_on_error: bool = False,
        clear_on_invalid_response: bool = False,
    ) -> None:
        reply = self._send(path, body, self._token)
        self._reply = reply

        def finished() -> None:
            reply.deleteLater()
            if self._reply is not reply:
                return
            self._reply = None
            if self._token is not None and not self._session_valid():
                return
            status = reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute)
            try:
                if status in (401, 403):
                    self._reject(
                        _ACCESS_ERROR if self._token else error_message, clear=True
                    )
                elif status == 429:
                    self._reject(
                        "요청이 너무 많습니다. 잠시 후 다시 시도하세요.",
                        clear=clear_on_error,
                    )
                elif status is None or reply.error() in (
                    QNetworkReply.NetworkError.OperationCanceledError,
                    QNetworkReply.NetworkError.TimeoutError,
                ):
                    self._reject(_NETWORK_ERROR, clear=clear_on_error)
                elif (
                    not isinstance(status, int)
                    or not 200 <= status < 300
                    or reply.error() != QNetworkReply.NetworkError.NoError
                ):
                    self._reject(error_message, clear=clear_on_error)
                else:
                    if reply.bytesAvailable() > _MAX_BODY:
                        raise ValueError
                    data = json.loads(bytes(reply.readAll().data()))
                    if not isinstance(data, dict):
                        raise ValueError
                    handler(data)
            except (ValueError, binascii.Error, RecursionError):
                self._reject(
                    _RESPONSE_ERROR, clear=clear_on_error or clear_on_invalid_response
                )

        def prevent_large_response() -> None:
            if self._reply is reply and reply.bytesAvailable() > _MAX_BODY:
                self._reply = None
                reply.abort()
                self._reject(
                    _RESPONSE_ERROR, clear=clear_on_error or clear_on_invalid_response
                )

        reply.readyRead.connect(prevent_large_response)
        reply.finished.connect(finished)
