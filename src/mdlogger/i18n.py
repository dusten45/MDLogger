"""데스크톱 다국어(i18n) 번역 계층·용어 매핑·덱 표시명/별칭 해석기 (국제화 계획 L1·L2).

- 기준(원문) 언어는 한국어(``ko``)이며, 영어(``en``)·일본어(``ja``) 표시를 지원한다.
- 저장값(enum 코드, ``decks.json``의 한국어 덱 키, 날짜 형식, 내보내기 스키마)은
  언어 설정과 무관하게 절대 변경하지 않는다.
- 번역 누락·지원하지 않는 언어 코드·손상된 설정은 항상 한국어 원문으로 복귀하며,
  빈 문자열이나 내부 키를 화면에 노출하지 않는다.
"""

from __future__ import annotations

import importlib.resources
import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from functools import lru_cache
from typing import Any
from unicodedata import normalize

from PySide6.QtCore import QCoreApplication, QLibraryInfo, QLocale, QTranslator

from .app_settings import UiLanguage

_PLACEHOLDER_RE = re.compile(r"\{([a-zA-Z_][a-zA-Z0-9_]*)\}")
_MODE_MONTH = re.compile(r"([0-9]{2}|20[0-9]{2})\.(0[1-9]|1[0-2])")
_BUILTIN_MODE_LABELS = {
    "랭크": "랭크전",
    "랭크전": "랭크전",
    "레이팅": "레이팅전",
    "레이팅전": "레이팅전",
    "점수전": "점수전",
    "DC컵": "듀얼리스트 컵",
    "듀얼리스트 컵": "듀얼리스트 컵",
    "WCQ": "월드 챔피언십 예선",
    "월드 챔피언십 예선": "월드 챔피언십 예선",
}
_DECK_TRANSLATIONS_RESOURCE = ("mdlogger", "data", "deck_translations.json")
_QM_RESOURCE_DIR = ("mdlogger", "data", "i18n")

_current_language: UiLanguage = UiLanguage.KO
_installed_translators: list[QTranslator] = []


@dataclass(frozen=True, slots=True)
class DeckTranslation:
    """단일 덱의 다국어 표시명 및 검색 별칭."""

    ko: str
    en: str
    ja: str
    aliases: tuple[str, ...] = ()

    def display_name(self, language: UiLanguage) -> str:
        if language is UiLanguage.EN and self.en:
            return self.en
        if language is UiLanguage.JA and self.ja:
            return self.ja
        return self.ko

    def search_terms(self) -> tuple[str, ...]:
        terms: list[str] = []
        for candidate in (self.ko, self.en, self.ja, *self.aliases):
            cleaned = candidate.strip()
            if cleaned and cleaned not in terms:
                terms.append(cleaned)
        return tuple(terms)


# ----- 도메인 열거형 표시 라벨 매핑 (저장 코드는 불변) -----

RESULT_TRANSLATIONS: dict[str, dict[UiLanguage, str]] = {
    "win": {UiLanguage.KO: "승", UiLanguage.EN: "Win", UiLanguage.JA: "勝ち"},
    "lose": {UiLanguage.KO: "패", UiLanguage.EN: "Loss", UiLanguage.JA: "負け"},
}

TURN_ORDER_TRANSLATIONS: dict[str, dict[UiLanguage, str]] = {
    "first": {
        UiLanguage.KO: "선공",
        UiLanguage.EN: "Going First",
        UiLanguage.JA: "先攻",
    },
    "second": {
        UiLanguage.KO: "후공",
        UiLanguage.EN: "Going Second",
        UiLanguage.JA: "後攻",
    },
}

END_REASON_TRANSLATIONS: dict[str, dict[UiLanguage, str]] = {
    "regular": {
        UiLanguage.KO: "정규 결착",
        UiLanguage.EN: "Normal Finish",
        UiLanguage.JA: "通常決着",
    },
    "surrender": {
        UiLanguage.KO: "서렌",
        UiLanguage.EN: "Surrender",
        UiLanguage.JA: "サレンダー",
    },
    "timeout": {
        UiLanguage.KO: "시간 제한",
        UiLanguage.EN: "Time Limit",
        UiLanguage.JA: "時間切れ",
    },
    "disconnect": {
        UiLanguage.KO: "연결 두절",
        UiLanguage.EN: "Disconnect",
        UiLanguage.JA: "切断",
    },
}

STANDING_KIND_TRANSLATIONS: dict[str, dict[UiLanguage, str]] = {
    "rank": {UiLanguage.KO: "랭크", UiLanguage.EN: "Rank", UiLanguage.JA: "ランク"},
    "rating": {
        UiLanguage.KO: "레이팅",
        UiLanguage.EN: "Rating",
        UiLanguage.JA: "レート",
    },
    "event_points": {
        UiLanguage.KO: "점수전",
        UiLanguage.EN: "Point Event",
        UiLanguage.JA: "ポイント戦",
    },
}

RANK_TIER_TRANSLATIONS: dict[str, dict[UiLanguage, str]] = {
    "rookie": {
        UiLanguage.KO: "루키",
        UiLanguage.EN: "Rookie",
        UiLanguage.JA: "ルーキー",
    },
    "bronze": {
        UiLanguage.KO: "브론즈",
        UiLanguage.EN: "Bronze",
        UiLanguage.JA: "ブロンズ",
    },
    "silver": {
        UiLanguage.KO: "실버",
        UiLanguage.EN: "Silver",
        UiLanguage.JA: "シルバー",
    },
    "gold": {
        UiLanguage.KO: "골드",
        UiLanguage.EN: "Gold",
        UiLanguage.JA: "ゴールド",
    },
    "platinum": {
        UiLanguage.KO: "플래티넘",
        UiLanguage.EN: "Platinum",
        UiLanguage.JA: "プラチナ",
    },
    "diamond": {
        UiLanguage.KO: "다이아몬드",
        UiLanguage.EN: "Diamond",
        UiLanguage.JA: "ダイヤモンド",
    },
    "master": {
        UiLanguage.KO: "마스터",
        UiLanguage.EN: "Master",
        UiLanguage.JA: "マスター",
    },
}


# ----- 공통 UI 메시지 카탈로그 (한국어 원문 키 기준) -----

MESSAGE_CATALOG: dict[str, dict[UiLanguage, str]] = {
    "XLSX 셀의 글자 수 제한을 초과했습니다. CSV 또는 휴대용 아카이브로 내보내세요.": {
        UiLanguage.KO: "XLSX 셀의 글자 수 제한을 초과했습니다. CSV 또는 휴대용 아카이브로 내보내세요.",
        UiLanguage.EN: "A value exceeds the XLSX cell character limit. Export as CSV or a portable archive.",
        UiLanguage.JA: "XLSXのセルの文字数制限を超えています。CSVまたはポータブルアーカイブでエクスポートしてください。",
    },
    "게스트 기록 {count}건을 계정으로 가져왔습니다.": {
        UiLanguage.KO: "게스트 기록 {count}건을 계정으로 가져왔습니다.",
        UiLanguage.EN: "Imported {count} guest records into your account.",
        UiLanguage.JA: "ゲストの記録を{count}件アカウントに取り込みました。",
    },
    "게스트 기록 가져오기 완료": {
        UiLanguage.KO: "게스트 기록 가져오기 완료",
        UiLanguage.EN: "Guest Import Complete",
        UiLanguage.JA: "ゲストの記録の取り込みが完了しました",
    },
    "계속하려면 듀얼 데이터 사용 안내를 확인해 주세요.": {
        UiLanguage.KO: "계속하려면 듀얼 데이터 사용 안내를 확인해 주세요.",
        UiLanguage.EN: "Review the duel data notice to continue.",
        UiLanguage.JA: "続けるにはデュエルデータの利用に関するお知らせを確認してください。",
    },
    "충돌 조회 실패": {
        UiLanguage.KO: "충돌 조회 실패",
        UiLanguage.EN: "Could Not Load Conflicts",
        UiLanguage.JA: "競合の読み込みに失敗しました",
    },
    "충돌 정보를 불러오지 못했습니다. 잠시 후 다시 열어 주세요.": {
        UiLanguage.KO: "충돌 정보를 불러오지 못했습니다. 잠시 후 다시 열어 주세요.",
        UiLanguage.EN: "Could not load conflict details. Please reopen this window in a moment.",
        UiLanguage.JA: "競合の詳細を読み込めませんでした。しばらくしてからこの画面を開き直してください。",
    },
    "온라인 계정 설정이 없습니다. 게스트로 계속해 주세요.": {
        UiLanguage.KO: "온라인 계정 설정이 없습니다. 게스트로 계속해 주세요.",
        UiLanguage.EN: "Online accounts are not configured. Please continue as a guest.",
        UiLanguage.JA: "オンラインアカウントが設定されていません。ゲストとして続けてください。",
    },
    "온라인 계정 설정이 없습니다.": {
        UiLanguage.KO: "온라인 계정 설정이 없습니다.",
        UiLanguage.EN: "Online accounts are not configured.",
        UiLanguage.JA: "オンラインアカウントが設定されていません。",
    },
    "회원가입 세션을 확인할 수 없습니다.": {
        UiLanguage.KO: "회원가입 세션을 확인할 수 없습니다.",
        UiLanguage.EN: "Could not verify your sign-up session.",
        UiLanguage.JA: "登録時のセッションを確認できませんでした。",
    },
    "인증 메일을 다시 보냈습니다.": {
        UiLanguage.KO: "인증 메일을 다시 보냈습니다.",
        UiLanguage.EN: "Verification email sent again.",
        UiLanguage.JA: "確認メールを再送信しました。",
    },
    "계정이 존재하면 비밀번호 재설정 메일을 보냈습니다. 메일함을 확인해 주세요.": {
        UiLanguage.KO: "계정이 존재하면 비밀번호 재설정 메일을 보냈습니다. 메일함을 확인해 주세요.",
        UiLanguage.EN: "If an account exists, a password reset email has been sent. Check your inbox.",
        UiLanguage.JA: "アカウントが登録されている場合は、パスワード再設定メールを送信しました。受信トレイを確認してください。",
    },
    "로그아웃되었습니다. 다시 로그인해 주세요.": {
        UiLanguage.KO: "로그아웃되었습니다. 다시 로그인해 주세요.",
        UiLanguage.EN: "You have been logged out. Please log in again.",
        UiLanguage.JA: "ログアウトしました。もう一度ログインしてください。",
    },
    "저장된 등록 프로필 정보가 올바르지 않습니다.": {
        UiLanguage.KO: "저장된 등록 프로필 정보가 올바르지 않습니다.",
        UiLanguage.EN: "The saved account profile is invalid.",
        UiLanguage.JA: "保存されたアカウントのプロフィール情報が正しくありません。",
    },
    "OS 보안 저장소를 사용할 수 없습니다. 설정을 확인한 뒤 다시 로그인해 주세요.": {
        UiLanguage.KO: "OS 보안 저장소를 사용할 수 없습니다. 설정을 확인한 뒤 다시 로그인해 주세요.",
        UiLanguage.EN: "The system credential store is unavailable. Check your settings and log in again.",
        UiLanguage.JA: "OSの認証情報ストアを利用できません。設定を確認してから再度ログインしてください。",
    },
    "자동 로그인 저장 실패": {
        UiLanguage.KO: "자동 로그인 저장 실패",
        UiLanguage.EN: "Could Not Save Automatic Login",
        UiLanguage.JA: "自動ログイン設定の保存に失敗しました",
    },
    "앱 초기화 보류": {
        UiLanguage.KO: "앱 초기화 보류",
        UiLanguage.EN: "App Reset on Hold",
        UiLanguage.JA: "アプリの初期化を保留しました",
    },
    "동기화 작업이 아직 종료되지 않았습니다. 잠시 후 다시 시도해 주세요.": {
        UiLanguage.KO: "동기화 작업이 아직 종료되지 않았습니다. 잠시 후 다시 시도해 주세요.",
        UiLanguage.EN: "Sync is still running. Please try again shortly.",
        UiLanguage.JA: "同期がまだ完了していません。しばらくしてからもう一度お試しください。",
    },
    "앱 데이터 복구 필요": {
        UiLanguage.KO: "앱 데이터 복구 필요",
        UiLanguage.EN: "App Data Recovery Required",
        UiLanguage.JA: "アプリデータの復旧が必要です",
    },
    "로그아웃 실패": {
        UiLanguage.KO: "로그아웃 실패",
        UiLanguage.EN: "Log Out Failed",
        UiLanguage.JA: "ログアウトに失敗しました",
    },
    "재시도": {
        UiLanguage.KO: "재시도",
        UiLanguage.EN: "Retry",
        UiLanguage.JA: "再試行",
    },
    "데이터 내보내기": {
        UiLanguage.KO: "데이터 내보내기",
        UiLanguage.EN: "Export Data",
        UiLanguage.JA: "データのエクスポート",
    },
    "내 데이터 저장": {
        UiLanguage.KO: "내 데이터 저장",
        UiLanguage.EN: "Save My Data",
        UiLanguage.JA: "自分のデータを保存",
    },
    "데이터 내보내기 완료": {
        UiLanguage.KO: "데이터 내보내기 완료",
        UiLanguage.EN: "Data Export Complete",
        UiLanguage.JA: "データのエクスポートが完了しました",
    },
    "모든 기기 로그아웃 실패": {
        UiLanguage.KO: "모든 기기 로그아웃 실패",
        UiLanguage.EN: "Could Not Log Out on All Devices",
        UiLanguage.JA: "すべての端末からのログアウトに失敗しました",
    },
    "모든 기기 로그아웃": {
        UiLanguage.KO: "모든 기기 로그아웃",
        UiLanguage.EN: "Log Out on All Devices",
        UiLanguage.JA: "すべての端末からログアウト",
    },
    "계정 삭제 완료": {
        UiLanguage.KO: "계정 삭제 완료",
        UiLanguage.EN: "Account Deleted",
        UiLanguage.JA: "アカウントの削除が完了しました",
    },
    "서버 계정이 삭제되었습니다. 로컬 데이터는 그대로 유지됩니다.": {
        UiLanguage.KO: "서버 계정이 삭제되었습니다. 로컬 데이터는 그대로 유지됩니다.",
        UiLanguage.EN: "Your account has been deleted from the server. Local data has been kept.",
        UiLanguage.JA: "サーバー上のアカウントを削除しました。端末上のデータはそのまま残っています。",
    },
    "이미 가입된 이메일입니다. 로그인하거나 비밀번호를 재설정해 주세요.": {
        UiLanguage.KO: "이미 가입된 이메일입니다. 로그인하거나 비밀번호를 재설정해 주세요.",
        UiLanguage.EN: "This email address is already registered. Log in or reset your password.",
        UiLanguage.JA: "このメールアドレスは登録済みです。ログインするか、パスワードを再設定してください。",
    },
    "사용할 수 있는 올바른 이메일 주소를 입력해 주세요.": {
        UiLanguage.KO: "사용할 수 있는 올바른 이메일 주소를 입력해 주세요.",
        UiLanguage.EN: "Enter a valid email address you can access.",
        UiLanguage.JA: "受信できる有効なメールアドレスを入力してください。",
    },
    "이 이메일 주소는 현재 가입에 사용할 수 없습니다. 다른 주소를 입력해 주세요.": {
        UiLanguage.KO: "이 이메일 주소는 현재 가입에 사용할 수 없습니다. 다른 주소를 입력해 주세요.",
        UiLanguage.EN: "This email address cannot currently be used to sign up. Try another address.",
        UiLanguage.JA: "現在このメールアドレスでは登録できません。別のメールアドレスをお試しください。",
    },
    "비밀번호가 서버의 보안 기준을 충족하지 않습니다. 더 길고 복잡하게 입력해 주세요.": {
        UiLanguage.KO: "비밀번호가 서버의 보안 기준을 충족하지 않습니다. 더 길고 복잡하게 입력해 주세요.",
        UiLanguage.EN: "Your password does not meet the server requirements. Use a longer, more complex password.",
        UiLanguage.JA: "パスワードがサーバーの安全基準を満たしていません。より長く複雑なパスワードを入力してください。",
    },
    "현재 새 계정을 만들 수 없습니다. 잠시 후 다시 시도해 주세요.": {
        UiLanguage.KO: "현재 새 계정을 만들 수 없습니다. 잠시 후 다시 시도해 주세요.",
        UiLanguage.EN: "Cannot create a new account right now. Please try again shortly.",
        UiLanguage.JA: "現在、新しいアカウントを作成できません。しばらくしてからもう一度お試しください。",
    },
    "입력 내용을 확인해 주세요. 문제가 계속되면 로그인 또는 비밀번호 재설정을 시도해 주세요.": {
        UiLanguage.KO: "입력 내용을 확인해 주세요. 문제가 계속되면 로그인 또는 비밀번호 재설정을 시도해 주세요.",
        UiLanguage.EN: "Check your details. If the problem persists, try logging in or resetting your password.",
        UiLanguage.JA: "入力内容を確認してください。問題が続く場合は、ログインまたはパスワードの再設定をお試しください。",
    },
    "이메일 또는 비밀번호가 올바르지 않습니다.": {
        UiLanguage.KO: "이메일 또는 비밀번호가 올바르지 않습니다.",
        UiLanguage.EN: "Incorrect email address or password.",
        UiLanguage.JA: "メールアドレスまたはパスワードが正しくありません。",
    },
    "세션이 만료되었습니다. 다시 로그인해 주세요.": {
        UiLanguage.KO: "세션이 만료되었습니다. 다시 로그인해 주세요.",
        UiLanguage.EN: "Your session has expired. Please log in again.",
        UiLanguage.JA: "セッションの有効期限が切れました。もう一度ログインしてください。",
    },
    "이메일 인증이 필요합니다. 메일함을 확인해 주세요.": {
        UiLanguage.KO: "이메일 인증이 필요합니다. 메일함을 확인해 주세요.",
        UiLanguage.EN: "Email verification is required. Check your inbox.",
        UiLanguage.JA: "メールアドレスの確認が必要です。受信トレイを確認してください。",
    },
    "요청이 너무 잦아 잠시 제한됐습니다. 잠시 후 다시 시도해 주세요.": {
        UiLanguage.KO: "요청이 너무 잦아 잠시 제한됐습니다. 잠시 후 다시 시도해 주세요.",
        UiLanguage.EN: "Too many requests. Please try again shortly.",
        UiLanguage.JA: "リクエストが多すぎるため一時的に制限されています。しばらくしてからもう一度お試しください。",
    },
    "설정 파일을 읽을 수 없어 기본 설정으로 시작합니다. 원본 파일은 변경하지 않았습니다. 점수 입력 방식을 확인해 주세요.": {
        UiLanguage.KO: "설정 파일을 읽을 수 없어 기본 설정으로 시작합니다. 원본 파일은 변경하지 않았습니다. 점수 입력 방식을 확인해 주세요.",
        UiLanguage.EN: "Could not read the settings file. Default settings are in use. The original file was left unchanged. Check the score input method.",
        UiLanguage.JA: "設定ファイルを読み込めないため、初期設定で起動しました。元のファイルは変更していません。スコアの入力方法を確認してください。",
    },
    "설정 파일이 손상되어 기본 설정으로 시작합니다. 원본 파일은 변경하지 않았습니다. 점수 입력 방식을 확인해 주세요.": {
        UiLanguage.KO: "설정 파일이 손상되어 기본 설정으로 시작합니다. 원본 파일은 변경하지 않았습니다. 점수 입력 방식을 확인해 주세요.",
        UiLanguage.EN: "The settings file is damaged. Default settings are in use. The original file was left unchanged. Check the score input method.",
        UiLanguage.JA: "設定ファイルが破損しているため、初期設定で起動しました。元のファイルは変更していません。スコアの入力方法を確認してください。",
    },
    "지원하지 않는 설정 형식이므로 기본 설정으로 시작합니다. 원본 파일은 변경하지 않았습니다. 점수 입력 방식을 확인해 주세요.": {
        UiLanguage.KO: "지원하지 않는 설정 형식이므로 기본 설정으로 시작합니다. 원본 파일은 변경하지 않았습니다. 점수 입력 방식을 확인해 주세요.",
        UiLanguage.EN: "This settings format is unsupported. Default settings are in use. The original file was left unchanged. Check the score input method.",
        UiLanguage.JA: "未対応の設定形式のため、初期設定で起動しました。元のファイルは変更していません。スコアの入力方法を確認してください。",
    },
    "서버를 확인할 수 없어 충돌 해결을 보류했습니다.": {
        UiLanguage.KO: "서버를 확인할 수 없어 충돌 해결을 보류했습니다.",
        UiLanguage.EN: "Conflict resolution is on hold because the server could not be reached.",
        UiLanguage.JA: "サーバーに接続できないため、競合の解決を保留しました。",
    },
    "프로필을 닫아 충돌 해결을 취소했습니다.": {
        UiLanguage.KO: "프로필을 닫아 충돌 해결을 취소했습니다.",
        UiLanguage.EN: "Conflict resolution was cancelled because the profile was closed.",
        UiLanguage.JA: "プロフィールを閉じたため、競合の解決をキャンセルしました。",
    },
    "세션을 확인할 수 없어 충돌 해결을 보류했습니다.": {
        UiLanguage.KO: "세션을 확인할 수 없어 충돌 해결을 보류했습니다.",
        UiLanguage.EN: "Conflict resolution is on hold because your session could not be verified.",
        UiLanguage.JA: "セッションを確認できないため、競合の解決を保留しました。",
    },
    "다시 로그인한 뒤 충돌을 해결해 주세요.": {
        UiLanguage.KO: "다시 로그인한 뒤 충돌을 해결해 주세요.",
        UiLanguage.EN: "Log in again to resolve the conflict.",
        UiLanguage.JA: "もう一度ログインしてから競合を解決してください。",
    },
    "현재 프로필에서는 온라인 동기화를 사용할 수 없습니다.": {
        UiLanguage.KO: "현재 프로필에서는 온라인 동기화를 사용할 수 없습니다.",
        UiLanguage.EN: "Online sync is unavailable for this profile.",
        UiLanguage.JA: "このプロフィールではオンライン同期を利用できません。",
    },
    "기록을 불러오지 못했습니다. 다시 시도해 주세요.": {
        UiLanguage.KO: "기록을 불러오지 못했습니다. 다시 시도해 주세요.",
        UiLanguage.EN: "Couldn’t load the match. Please try again.",
        UiLanguage.JA: "対戦記録を読み込めませんでした。もう一度お試しください。",
    },
    "기록을 삭제하지 못했습니다. 다시 시도해 주세요.": {
        UiLanguage.KO: "기록을 삭제하지 못했습니다. 다시 시도해 주세요.",
        UiLanguage.EN: "Couldn’t delete the match. Please try again.",
        UiLanguage.JA: "対戦記録を削除できませんでした。もう一度お試しください。",
    },
    "경기 전 상태가 바뀌었습니다. 확인 후 다시 저장하세요.": {
        UiLanguage.KO: "경기 전 상태가 바뀌었습니다. 확인 후 다시 저장하세요.",
        UiLanguage.EN: "The starting value changed. Review it and save again.",
        UiLanguage.JA: "対戦前の値が変わりました。確認してから再度保存してください。",
    },
    "이 모드는 더 이상 기록할 수 없습니다. 모드를 다시 선택하세요.": {
        UiLanguage.KO: "이 모드는 더 이상 기록할 수 없습니다. 모드를 다시 선택하세요.",
        UiLanguage.EN: "This mode is unavailable. Select another mode.",
        UiLanguage.JA: "このモードでは記録できません。モードを選び直してください。",
    },
    "기록을 저장하지 못했습니다. 다시 시도해 주세요.": {
        UiLanguage.KO: "기록을 저장하지 못했습니다. 다시 시도해 주세요.",
        UiLanguage.EN: "Couldn’t save the match. Please try again.",
        UiLanguage.JA: "対戦記録を保存できませんでした。もう一度お試しください。",
    },
    "기록은 저장했지만 마지막 모드를 기억하지 못했습니다.": {
        UiLanguage.KO: "기록은 저장했지만 마지막 모드를 기억하지 못했습니다.",
        UiLanguage.EN: "The match was saved, but the last mode couldn’t be remembered.",
        UiLanguage.JA: "対戦記録は保存しましたが、最後に使用したモードを保存できませんでした。",
    },
    "변경 사항은 저장했습니다. 동기화 상태와 기록 목록을 다시 확인해 주세요.": {
        UiLanguage.KO: "변경 사항은 저장했습니다. 동기화 상태와 기록 목록을 다시 확인해 주세요.",
        UiLanguage.EN: "Your changes were saved. Check the sync status and the match list.",
        UiLanguage.JA: "変更を保存しました。同期状態と記録一覧をもう一度確認してください。",
    },
    "기록이 변경되었습니다. 최신 기록을 확인한 뒤 다시 시도해 주세요.": {
        UiLanguage.KO: "기록이 변경되었습니다. 최신 기록을 확인한 뒤 다시 시도해 주세요.",
        UiLanguage.EN: "This record has changed. Check the latest record and try again.",
        UiLanguage.JA: "記録が変更されました。最新の記録を確認してからもう一度お試しください。",
    },
    "모드 필터": {
        UiLanguage.KO: "모드 필터",
        UiLanguage.EN: "Mode filter",
        UiLanguage.JA: "モードで絞り込む",
    },
    "선공": {
        UiLanguage.KO: "선공",
        UiLanguage.EN: "Going First",
        UiLanguage.JA: "先攻",
    },
    "후공": {
        UiLanguage.KO: "후공",
        UiLanguage.EN: "Going Second",
        UiLanguage.JA: "後攻",
    },
    "시즌 비교": {
        UiLanguage.KO: "시즌 비교",
        UiLanguage.EN: "Compare seasons",
        UiLanguage.JA: "シーズン比較",
    },
    "이벤트": {
        UiLanguage.KO: "이벤트",
        UiLanguage.EN: "Event",
        UiLanguage.JA: "イベント",
    },
    "비교 순서 바꾸기": {
        UiLanguage.KO: "비교 순서 바꾸기",
        UiLanguage.EN: "Swap seasons",
        UiLanguage.JA: "比較順を入れ替え",
    },
    "비교할 다른 회차가 필요합니다.": {
        UiLanguage.KO: "비교할 다른 회차가 필요합니다.",
        UiLanguage.EN: "Select a second season or event to compare.",
        UiLanguage.JA: "比較には別のシーズンまたはイベントが必要です。",
    },
    "지표": {UiLanguage.KO: "지표", UiLanguage.EN: "Metric", UiLanguage.JA: "項目"},
    "최근": {UiLanguage.KO: "최근", UiLanguage.EN: "Recent", UiLanguage.JA: "直近"},
    "차이": {UiLanguage.KO: "차이", UiLanguage.EN: "Difference", UiLanguage.JA: "差"},
    "변화": {UiLanguage.KO: "변화", UiLanguage.EN: "Change", UiLanguage.JA: "変化"},
    "현재 연속 결과": {
        UiLanguage.KO: "현재 연속 결과",
        UiLanguage.EN: "Current streak",
        UiLanguage.JA: "現在の連勝・連敗",
    },
    "최다 연승": {
        UiLanguage.KO: "최다 연승",
        UiLanguage.EN: "Longest win streak",
        UiLanguage.JA: "最多連勝",
    },
    "최다 연패": {
        UiLanguage.KO: "최다 연패",
        UiLanguage.EN: "Longest losing streak",
        UiLanguage.JA: "最多連敗",
    },
    "최다 사용 덱": {
        UiLanguage.KO: "최다 사용 덱",
        UiLanguage.EN: "Most played decks",
        UiLanguage.JA: "最多使用デッキ",
    },
    "최다 상대 덱": {
        UiLanguage.KO: "최다 상대 덱",
        UiLanguage.EN: "Most faced decks",
        UiLanguage.JA: "最多対戦デッキ",
    },
    "전적": {UiLanguage.KO: "전적", UiLanguage.EN: "Record", UiLanguage.JA: "戦績"},
    "정확히 일치": {
        UiLanguage.KO: "정확히 일치",
        UiLanguage.EN: "Exact match",
        UiLanguage.JA: "完全一致",
    },
    "모두 포함(AND)": {
        UiLanguage.KO: "모두 포함(AND)",
        UiLanguage.EN: "All (AND)",
        UiLanguage.JA: "すべて含む（AND）",
    },
    "하나 이상 포함(OR)": {
        UiLanguage.KO: "하나 이상 포함(OR)",
        UiLanguage.EN: "Any (OR)",
        UiLanguage.JA: "いずれかを含む（OR）",
    },
    "테마 포함": {
        UiLanguage.KO: "테마 포함",
        UiLanguage.EN: "Contains themes",
        UiLanguage.JA: "テーマを含む",
    },
    "종합 분석": {
        UiLanguage.KO: "종합 분석",
        UiLanguage.EN: "Overview",
        UiLanguage.JA: "総合分析",
    },
    "덱 분석": {
        UiLanguage.KO: "덱 분석",
        UiLanguage.EN: "Deck analysis",
        UiLanguage.JA: "デッキ分析",
    },
    "시계열": {
        UiLanguage.KO: "시계열",
        UiLanguage.EN: "Progress",
        UiLanguage.JA: "推移",
    },
    "통계를 불러오지 못했습니다.": {
        UiLanguage.KO: "통계를 불러오지 못했습니다.",
        UiLanguage.EN: "Could not load statistics.",
        UiLanguage.JA: "統計を読み込めませんでした。",
    },
    "직전 승": {
        UiLanguage.KO: "직전 승",
        UiLanguage.EN: "Last game won",
        UiLanguage.JA: "直前は勝利",
    },
    "직전 패": {
        UiLanguage.KO: "직전 패",
        UiLanguage.EN: "Last game lost",
        UiLanguage.JA: "直前は敗北",
    },
    "{n}연승": {
        UiLanguage.KO: "{n}연승",
        UiLanguage.EN: "{n} wins in a row",
        UiLanguage.JA: "{n}連勝",
    },
    "{n}연패": {
        UiLanguage.KO: "{n}연패",
        UiLanguage.EN: "{n} losses in a row",
        UiLanguage.JA: "{n}連敗",
    },
    "{n}판": {
        UiLanguage.KO: "{n}판",
        UiLanguage.EN: "{n} games",
        UiLanguage.JA: "{n}戦",
    },
    "{n}판 더 필요합니다.": {
        UiLanguage.KO: "{n}판 더 필요합니다.",
        UiLanguage.EN: "Games still needed: {n}",
        UiLanguage.JA: "あと{n}戦必要です。",
    },
    "{wins}승/{games}판": {
        UiLanguage.KO: "{wins}승/{games}판",
        UiLanguage.EN: "{wins}W/{games} games",
        UiLanguage.JA: "{games}戦{wins}勝",
    },
    "90% 신뢰 구간": {
        UiLanguage.KO: "90% 신뢰 구간",
        UiLanguage.EN: "90% confidence interval",
        UiLanguage.JA: "90%信頼区間",
    },
    "최근 경기": {
        UiLanguage.KO: "최근 경기",
        UiLanguage.EN: "Recent games",
        UiLanguage.JA: "直近の対戦",
    },
    "경기 순번": {
        UiLanguage.KO: "경기 순번",
        UiLanguage.EN: "Game number",
        UiLanguage.JA: "対戦番号",
    },
    "그래프를 준비하고 있습니다…": {
        UiLanguage.KO: "그래프를 준비하고 있습니다…",
        UiLanguage.EN: "Preparing charts…",
        UiLanguage.JA: "グラフを準備しています…",
    },
    "그래프를 불러오지 못했습니다.": {
        UiLanguage.KO: "그래프를 불러오지 못했습니다.",
        UiLanguage.EN: "Could not load charts.",
        UiLanguage.JA: "グラフを読み込めませんでした。",
    },
    "이동 승률": {
        UiLanguage.KO: "이동 승률",
        UiLanguage.EN: "Rolling win rate",
        UiLanguage.JA: "移動勝率",
    },
    "기록이 없습니다.": {
        UiLanguage.KO: "기록이 없습니다.",
        UiLanguage.EN: "No games recorded.",
        UiLanguage.JA: "記録がありません。",
    },
    "최근 10판": {
        UiLanguage.KO: "최근 10판",
        UiLanguage.EN: "Last 10 games",
        UiLanguage.JA: "直近10戦",
    },
    "최신": {UiLanguage.KO: "최신", UiLanguage.EN: "Latest", UiLanguage.JA: "最新"},
    "최근 {n}판 / 선택 {size}판": {
        UiLanguage.KO: "최근 {n}판 / 선택 {size}판",
        UiLanguage.EN: "Last {n} games / {size} selected",
        UiLanguage.JA: "直近{n}戦 / 選択{size}戦",
    },
    "일치 방식": {
        UiLanguage.KO: "일치 방식",
        UiLanguage.EN: "Match type",
        UiLanguage.JA: "一致条件",
    },
    "필터 초기화": {
        UiLanguage.KO: "필터 초기화",
        UiLanguage.EN: "Clear filters",
        UiLanguage.JA: "絞り込みを解除",
    },
    "{deck} 제거": {
        UiLanguage.KO: "{deck} 제거",
        UiLanguage.EN: "Remove {deck}",
        UiLanguage.JA: "{deck}を外す",
    },
    "덱 이름 또는 별칭": {
        UiLanguage.KO: "덱 이름 또는 별칭",
        UiLanguage.EN: "Deck name or alias",
        UiLanguage.JA: "デッキ名または別名",
    },
    "{deck} 추가 후 계속 선택": {
        UiLanguage.KO: "{deck} 추가 후 계속 선택",
        UiLanguage.EN: "Add {deck} and keep choosing",
        UiLanguage.JA: "{deck}を追加して選択を続ける",
    },
    "일치하는 덱이 없습니다.": {
        UiLanguage.KO: "일치하는 덱이 없습니다.",
        UiLanguage.EN: "No matching decks.",
        UiLanguage.JA: "一致するデッキがありません。",
    },
    "내 덱별 성적": {
        UiLanguage.KO: "내 덱별 성적",
        UiLanguage.EN: "My deck results",
        UiLanguage.JA: "自分のデッキ別戦績",
    },
    "조건이 비슷한 경기를 독립적으로 치른다고 가정해 승률을 추정한 범위입니다. 상대나 덱 구성이 바뀌면 실제 승률도 달라질 수 있습니다.": {
        UiLanguage.KO: "조건이 비슷한 경기를 독립적으로 치른다고 가정해 승률을 추정한 범위입니다. 상대나 덱 구성이 바뀌면 실제 승률도 달라질 수 있습니다.",
        UiLanguage.EN: "This range estimates your win rate assuming independent games under similar conditions. Your actual win rate may change with the opponents and decks you face.",
        UiLanguage.JA: "同じような条件で各対戦が独立していると仮定した勝率の推定範囲です。対戦相手やデッキ構成が変わると、実際の勝率も変わることがあります。",
    },
    "경기 시각이 올바르지 않습니다.": {
        UiLanguage.KO: "경기 시각이 올바르지 않습니다.",
        UiLanguage.EN: "Invalid game time.",
        UiLanguage.JA: "対戦日時が正しくありません。",
    },
    "서버 경기 데이터 전환을 기다리고 있습니다.": {
        UiLanguage.KO: "서버 경기 데이터 전환을 기다리고 있습니다.",
        UiLanguage.EN: "Waiting for the server to switch to the new game format.",
        UiLanguage.JA: "サーバーの対戦データ切り替えを待っています。",
    },
    "기존 경기 데이터 전환이 아직 승인되지 않았습니다.": {
        UiLanguage.KO: "기존 경기 데이터 전환이 아직 승인되지 않았습니다.",
        UiLanguage.EN: "The game data transition has not been approved yet.",
        UiLanguage.JA: "既存の対戦データの切り替えはまだ承認されていません。",
    },
    "이전 경기 기록은 가져올 수 없습니다.": {
        UiLanguage.KO: "이전 경기 기록은 가져올 수 없습니다.",
        UiLanguage.EN: "Earlier game records cannot be imported.",
        UiLanguage.JA: "以前の対戦記録はインポートできません。",
    },
    # ----- 공통 / 내비게이션 / 기본 버튼 -----
    "기록": {
        UiLanguage.KO: "기록",
        UiLanguage.EN: "Record",
        UiLanguage.JA: "記録",
    },
    "통계": {
        UiLanguage.KO: "통계",
        UiLanguage.EN: "Stats",
        UiLanguage.JA: "統計",
    },
    "기록 목록": {
        UiLanguage.KO: "기록 목록",
        UiLanguage.EN: "History",
        UiLanguage.JA: "履歴",
    },
    "통계 / 기록": {
        UiLanguage.KO: "통계 / 기록",
        UiLanguage.EN: "Stats / History",
        UiLanguage.JA: "統計 / 履歴",
    },
    "통계 및 기록 목록": {
        UiLanguage.KO: "통계 및 기록 목록",
        UiLanguage.EN: "Statistics & Match History",
        UiLanguage.JA: "統計および対戦履歴",
    },
    "내보내기": {
        UiLanguage.KO: "내보내기",
        UiLanguage.EN: "Export",
        UiLanguage.JA: "エクスポート",
    },
    "설정": {
        UiLanguage.KO: "설정",
        UiLanguage.EN: "Settings",
        UiLanguage.JA: "設定",
    },
    "앱 설정과 계정 및 동기화": {
        UiLanguage.KO: "앱 설정과 계정 및 동기화",
        UiLanguage.EN: "App Settings, Account & Sync",
        UiLanguage.JA: "アプリ設定・アカウントと同期",
    },
    "저장": {
        UiLanguage.KO: "저장",
        UiLanguage.EN: "Save",
        UiLanguage.JA: "保存",
    },
    "취소": {
        UiLanguage.KO: "취소",
        UiLanguage.EN: "Cancel",
        UiLanguage.JA: "キャンセル",
    },
    "삭제": {
        UiLanguage.KO: "삭제",
        UiLanguage.EN: "Delete",
        UiLanguage.JA: "削除",
    },
    "수정": {
        UiLanguage.KO: "수정",
        UiLanguage.EN: "Edit",
        UiLanguage.JA: "編集",
    },
    "닫기": {
        UiLanguage.KO: "닫기",
        UiLanguage.EN: "Close",
        UiLanguage.JA: "閉じる",
    },
    "완료": {
        UiLanguage.KO: "완료",
        UiLanguage.EN: "Done",
        UiLanguage.JA: "完了",
    },
    "전체": {
        UiLanguage.KO: "전체",
        UiLanguage.EN: "All",
        UiLanguage.JA: "すべて",
    },
    "입력": {
        UiLanguage.KO: "입력",
        UiLanguage.EN: "Input",
        UiLanguage.JA: "入力",
    },
    "입력 오류": {
        UiLanguage.KO: "입력 오류",
        UiLanguage.EN: "Input Error",
        UiLanguage.JA: "入力エラー",
    },
    "없음": {
        UiLanguage.KO: "없음",
        UiLanguage.EN: "None",
        UiLanguage.JA: "なし",
    },
    "빈 값": {
        UiLanguage.KO: "빈 값",
        UiLanguage.EN: "Empty",
        UiLanguage.JA: "空の値",
    },
    # ----- 기본 모드 표시명 -----
    "랭크": {
        UiLanguage.KO: "랭크",
        UiLanguage.EN: "Rank",
        UiLanguage.JA: "ランク",
    },
    "레이팅": {
        UiLanguage.KO: "레이팅",
        UiLanguage.EN: "Rating",
        UiLanguage.JA: "レート",
    },
    "점수전": {
        UiLanguage.KO: "점수전",
        UiLanguage.EN: "Point Event",
        UiLanguage.JA: "ポイント戦",
    },
    "DC컵": {
        UiLanguage.KO: "DC컵",
        UiLanguage.EN: "Duelist Cup",
        UiLanguage.JA: "DCカップ",
    },
    "랭크전": {
        UiLanguage.KO: "랭크전",
        UiLanguage.EN: "Ranked",
        UiLanguage.JA: "ランク戦",
    },
    "레이팅전": {
        UiLanguage.KO: "레이팅전",
        UiLanguage.EN: "Rating Duels",
        UiLanguage.JA: "レート戦",
    },
    "듀얼리스트 컵": {
        UiLanguage.KO: "듀얼리스트 컵",
        UiLanguage.EN: "Duelist Cup",
        UiLanguage.JA: "デュエリストカップ",
    },
    "월드 챔피언십 예선": {
        UiLanguage.KO: "월드 챔피언십 예선",
        UiLanguage.EN: "World Championship Qualifiers",
        UiLanguage.JA: "WCS予選",
    },
    "{year} WCQ": {
        UiLanguage.KO: "{year} WCQ",
        UiLanguage.EN: "WCS {year} Qualifiers",
        UiLanguage.JA: "WCS{year}予選",
    },
    "{label} ({year}년 {month}월)": {
        UiLanguage.KO: "{label} ({year}년 {month}월)",
        UiLanguage.EN: "{label} ({month} {year})",
        UiLanguage.JA: "{label} {year}年{month}月",
    },
    # ----- 메인 / 결과 선택 화면 -----
    "이번 듀얼의 결과를 기록하세요": {
        UiLanguage.KO: "이번 듀얼의 결과를 기록하세요",
        UiLanguage.EN: "Record the result of this duel",
        UiLanguage.JA: "今回のデュエル結果を記録してください",
    },
    "이번 듀얼의 결과 선택": {
        UiLanguage.KO: "이번 듀얼의 결과 선택",
        UiLanguage.EN: "Select the result of this duel",
        UiLanguage.JA: "今回のデュエル結果を選択",
    },
    "모드가 없습니다. 모드를 추가하세요.": {
        UiLanguage.KO: "모드가 없습니다. 모드를 추가하세요.",
        UiLanguage.EN: "No modes available. Please add a mode.",
        UiLanguage.JA: "モードがありません。モードを追加してください。",
    },
    "기록할 경기 모드가 없습니다. 모드를 먼저 선택하거나 추가하세요.": {
        UiLanguage.KO: "기록할 경기 모드가 없습니다. 모드를 먼저 선택하거나 추가하세요.",
        UiLanguage.EN: "No match mode to record. Please select or add a mode first.",
        UiLanguage.JA: "記録する対戦モードがありません。先にモードを選択または追加してください。",
    },
    "마지막 기록 취소": {
        UiLanguage.KO: "마지막 기록 취소",
        UiLanguage.EN: "Undo Last Record",
        UiLanguage.JA: "直前の記録を取り消す",
    },
    "방금 저장한 1건을 삭제합니다": {
        UiLanguage.KO: "방금 저장한 1건을 삭제합니다",
        UiLanguage.EN: "Delete the most recently saved record",
        UiLanguage.JA: "直前に保存した1件を削除します",
    },
    "최신 기록(#{game_id})을 삭제하시겠습니까?": {
        UiLanguage.KO: "최신 기록(#{game_id})을 삭제하시겠습니까?",
        UiLanguage.EN: "Delete the latest record (#{game_id})?",
        UiLanguage.JA: "最新の記録(#{game_id})を削除しますか？",
    },
    "오늘 전적 {wins}승 {losses}패": {
        UiLanguage.KO: "오늘 전적 {wins}승 {losses}패",
        UiLanguage.EN: "Today: {wins}W {losses}L",
        UiLanguage.JA: "本日の戦績 {wins}勝 {losses}敗",
    },
    "파일 형식 선택": {
        UiLanguage.KO: "파일 형식 선택",
        UiLanguage.EN: "Select File Format",
        UiLanguage.JA: "ファイル形式の選択",
    },
    "엑셀 파일로 내보내시겠습니까?\n('아니오'를 누르면 CSV로 저장합니다)": {
        UiLanguage.KO: "엑셀 파일로 내보내시겠습니까?\n('아니오'를 누르면 CSV로 저장합니다)",
        UiLanguage.EN: "Export as an Excel file?\n(Select 'No' to save as CSV)",
        UiLanguage.JA: "Excelファイルとしてエクスポートしますか？\n（「いいえ」を選ぶとCSVで保存します）",
    },
    "엑셀로 내보내기": {
        UiLanguage.KO: "엑셀로 내보내기",
        UiLanguage.EN: "Export to Excel",
        UiLanguage.JA: "Excelにエクスポート",
    },
    "Excel 파일 (*.xlsx)": {
        UiLanguage.KO: "Excel 파일 (*.xlsx)",
        UiLanguage.EN: "Excel Files (*.xlsx)",
        UiLanguage.JA: "Excelファイル (*.xlsx)",
    },
    "CSV로 내보내기": {
        UiLanguage.KO: "CSV로 내보내기",
        UiLanguage.EN: "Export to CSV",
        UiLanguage.JA: "CSVにエクスポート",
    },
    "CSV 파일 (*.csv)": {
        UiLanguage.KO: "CSV 파일 (*.csv)",
        UiLanguage.EN: "CSV Files (*.csv)",
        UiLanguage.JA: "CSVファイル (*.csv)",
    },
    "저장되었습니다:\n{path}": {
        UiLanguage.KO: "저장되었습니다:\n{path}",
        UiLanguage.EN: "Saved to:\n{path}",
        UiLanguage.JA: "保存しました:\n{path}",
    },
    "내보내기 실패": {
        UiLanguage.KO: "내보내기 실패",
        UiLanguage.EN: "Export Failed",
        UiLanguage.JA: "エクスポート失敗",
    },
    "파일을 저장하지 못했습니다:\n{exc}": {
        UiLanguage.KO: "파일을 저장하지 못했습니다:\n{exc}",
        UiLanguage.EN: "Failed to save file:\n{exc}",
        UiLanguage.JA: "ファイルを保存できませんでした:\n{exc}",
    },
    # ----- 상세 입력 화면 / 폼 -----
    "결과: {text}": {
        UiLanguage.KO: "결과: {text}",
        UiLanguage.EN: "Result: {text}",
        UiLanguage.JA: "結果: {text}",
    },
    "← 결과 다시 선택": {
        UiLanguage.KO: "← 결과 다시 선택",
        UiLanguage.EN: "← Reselect Result",
        UiLanguage.JA: "← 結果を選び直す",
    },
    "진행 정보": {
        UiLanguage.KO: "진행 정보",
        UiLanguage.EN: "Match Progress",
        UiLanguage.JA: "進行情報",
    },
    "선/후공": {
        UiLanguage.KO: "선/후공",
        UiLanguage.EN: "Turn Order",
        UiLanguage.JA: "先攻/後攻",
    },
    "소요 턴": {
        UiLanguage.KO: "소요 턴",
        UiLanguage.EN: "Turns",
        UiLanguage.JA: "ターン数",
    },
    "소요 턴 감소": {
        UiLanguage.KO: "소요 턴 감소",
        UiLanguage.EN: "Decrease turns",
        UiLanguage.JA: "ターン数を減らす",
    },
    "소요 턴 증가": {
        UiLanguage.KO: "소요 턴 증가",
        UiLanguage.EN: "Increase turns",
        UiLanguage.JA: "ターン数を増やす",
    },
    "덱": {
        UiLanguage.KO: "덱",
        UiLanguage.EN: "Decks",
        UiLanguage.JA: "デッキ",
    },
    "내 덱": {
        UiLanguage.KO: "내 덱",
        UiLanguage.EN: "My Deck",
        UiLanguage.JA: "自分のデッキ",
    },
    "상대 덱": {
        UiLanguage.KO: "상대 덱",
        UiLanguage.EN: "Opponent Deck",
        UiLanguage.JA: "相手のデッキ",
    },
    "타이핑하여 검색 (예: 사안, 드래곤, 기타)": {
        UiLanguage.KO: "타이핑하여 검색 (예: 사안, 드래곤, 기타)",
        UiLanguage.EN: "Type to search (e.g., Snake-Eye, Dragon, Other)",
        UiLanguage.JA: "入力して検索 (例: スネークアイ、ドラゴン、その他)",
    },
    "종료 방식": {
        UiLanguage.KO: "종료 방식",
        UiLanguage.EN: "End Reason",
        UiLanguage.JA: "決着方法",
    },
    "모드 상태": {
        UiLanguage.KO: "모드 상태",
        UiLanguage.EN: "Mode Standing",
        UiLanguage.JA: "モード状態",
    },
    "메모": {
        UiLanguage.KO: "메모",
        UiLanguage.EN: "Note",
        UiLanguage.JA: "メモ",
    },
    "메모 (선택)": {
        UiLanguage.KO: "메모 (선택)",
        UiLanguage.EN: "Note (optional)",
        UiLanguage.JA: "メモ (任意)",
    },
    "경기 전 점수": {
        UiLanguage.KO: "경기 전 점수",
        UiLanguage.EN: "Points Before",
        UiLanguage.JA: "対戦前ポイント",
    },
    "점수 변동폭": {
        UiLanguage.KO: "점수 변동폭",
        UiLanguage.EN: "Point Delta",
        UiLanguage.JA: "ポイント増減",
    },
    "경기 후 점수": {
        UiLanguage.KO: "경기 후 점수",
        UiLanguage.EN: "Points After",
        UiLanguage.JA: "対戦後ポイント",
    },
    "계산값 자동 표시": {
        UiLanguage.KO: "계산값 자동 표시",
        UiLanguage.EN: "Auto-calculated",
        UiLanguage.JA: "計算値を自動表示",
    },
    "점수 입력": {
        UiLanguage.KO: "점수 입력",
        UiLanguage.EN: "Enter points",
        UiLanguage.JA: "ポイントを入力",
    },
    "경기 전": {
        UiLanguage.KO: "경기 전",
        UiLanguage.EN: "Before",
        UiLanguage.JA: "対戦前",
    },
    "경기 후": {
        UiLanguage.KO: "경기 후",
        UiLanguage.EN: "After",
        UiLanguage.JA: "対戦後",
    },
    "빠른 변동": {
        UiLanguage.KO: "빠른 변동",
        UiLanguage.EN: "Quick Change",
        UiLanguage.JA: "クイック変更",
    },
    "변동 없음": {
        UiLanguage.KO: "변동 없음",
        UiLanguage.EN: "No Change",
        UiLanguage.JA: "変動なし",
    },
    "한 단계 승급": {
        UiLanguage.KO: "한 단계 승급",
        UiLanguage.EN: "Promote 1 Step",
        UiLanguage.JA: "1段階昇格",
    },
    "한 단계 강등": {
        UiLanguage.KO: "한 단계 강등",
        UiLanguage.EN: "Demote 1 Step",
        UiLanguage.JA: "1段階降格",
    },
    "경기 전 티어": {
        UiLanguage.KO: "경기 전 티어",
        UiLanguage.EN: "Tier before match",
        UiLanguage.JA: "対戦前ティア",
    },
    "경기 전 단계": {
        UiLanguage.KO: "경기 전 단계",
        UiLanguage.EN: "Division before match",
        UiLanguage.JA: "対戦前ディビジョン",
    },
    "경기 후 티어": {
        UiLanguage.KO: "경기 후 티어",
        UiLanguage.EN: "Tier after match",
        UiLanguage.JA: "対戦後ティア",
    },
    "경기 후 단계": {
        UiLanguage.KO: "경기 후 단계",
        UiLanguage.EN: "Division after match",
        UiLanguage.JA: "対戦後ディビジョン",
    },
    "경기 전 레이팅": {
        UiLanguage.KO: "경기 전 레이팅",
        UiLanguage.EN: "Rating Before",
        UiLanguage.JA: "対戦前レート",
    },
    "레이팅 변동폭": {
        UiLanguage.KO: "레이팅 변동폭",
        UiLanguage.EN: "Rating Delta",
        UiLanguage.JA: "レート増減",
    },
    "경기 후 레이팅": {
        UiLanguage.KO: "경기 후 레이팅",
        UiLanguage.EN: "Rating After",
        UiLanguage.JA: "対戦後レート",
    },
    "현재 레이팅 입력": {
        UiLanguage.KO: "현재 레이팅 입력",
        UiLanguage.EN: "Enter current rating",
        UiLanguage.JA: "現在のレートを入力",
    },
    "변동폭 입력": {
        UiLanguage.KO: "변동폭 입력",
        UiLanguage.EN: "Enter delta",
        UiLanguage.JA: "増減値を入力",
    },
    "레이팅 입력": {
        UiLanguage.KO: "레이팅 입력",
        UiLanguage.EN: "Enter rating",
        UiLanguage.JA: "レートを入力",
    },
    "내 덱 / 상대 덱을 후보에서 정확히 선택하세요": {
        UiLanguage.KO: "내 덱 / 상대 덱을 후보에서 정확히 선택하세요",
        UiLanguage.EN: "Please select valid My Deck and Opponent Deck from the list.",
        UiLanguage.JA: "自分のデッキ / 相手のデッキを候補から正確に選択してください",
    },
    "모드를 선택하세요": {
        UiLanguage.KO: "모드를 선택하세요",
        UiLanguage.EN: "Please select a mode.",
        UiLanguage.JA: "モードを選択してください",
    },
    "경기 전/후 점수를 입력하세요": {
        UiLanguage.KO: "경기 전/후 점수를 입력하세요",
        UiLanguage.EN: "Please enter points before and after the match.",
        UiLanguage.JA: "対戦前後のポイントを入力してください",
    },
    "{field} 입력 범위는 0~9,999,999입니다.": {
        UiLanguage.KO: "{field} 입력 범위는 0~9,999,999입니다.",
        UiLanguage.EN: "Enter a whole number from 0 to 9,999,999 for {field}.",
        UiLanguage.JA: "{field}には0～9,999,999の整数を入力してください。",
    },
    "점수 변동폭을 입력하세요": {
        UiLanguage.KO: "점수 변동폭을 입력하세요",
        UiLanguage.EN: "Please enter the point delta.",
        UiLanguage.JA: "ポイント増減を入力してください",
    },
    "경기 후 점수를 입력하세요": {
        UiLanguage.KO: "경기 후 점수를 입력하세요",
        UiLanguage.EN: "Please enter the points after the match.",
        UiLanguage.JA: "対戦後ポイントを入力してください",
    },
    "랭크를 선택하세요": {
        UiLanguage.KO: "랭크를 선택하세요",
        UiLanguage.EN: "Please select a rank.",
        UiLanguage.JA: "ランクを選択してください",
    },
    "경기 전/후 레이팅을 입력하세요": {
        UiLanguage.KO: "경기 전/후 레이팅을 입력하세요",
        UiLanguage.EN: "Please enter ratings before and after the match.",
        UiLanguage.JA: "対戦前後のレートを入力してください",
    },
    "경기 전 레이팅을 입력하세요": {
        UiLanguage.KO: "경기 전 레이팅을 입력하세요",
        UiLanguage.EN: "Please enter the rating before the match.",
        UiLanguage.JA: "対戦前レートを入力してください",
    },
    "레이팅 변동폭을 입력하세요": {
        UiLanguage.KO: "레이팅 변동폭을 입력하세요",
        UiLanguage.EN: "Please enter the rating delta.",
        UiLanguage.JA: "レート増減を入力してください",
    },
    "경기 후 레이팅을 입력하세요": {
        UiLanguage.KO: "경기 후 레이팅을 입력하세요",
        UiLanguage.EN: "Please enter the rating after the match.",
        UiLanguage.JA: "対戦後レートを入力してください",
    },
    # ----- 기록 수정 다이얼로그 -----
    "기록 수정 (#{record_id})": {
        UiLanguage.KO: "기록 수정 (#{record_id})",
        UiLanguage.EN: "Edit Record (#{record_id})",
        UiLanguage.JA: "記録の編集 (#{record_id})",
    },
    "시각": {
        UiLanguage.KO: "시각",
        UiLanguage.EN: "Time",
        UiLanguage.JA: "時刻",
    },
    "예: 2026-04-12T15:30:00": {
        UiLanguage.KO: "예: 2026-04-12T15:30:00",
        UiLanguage.EN: "e.g. 2026-04-12T15:30:00",
        UiLanguage.JA: "例: 2026-04-12T15:30:00",
    },
    "결과": {
        UiLanguage.KO: "결과",
        UiLanguage.EN: "Result",
        UiLanguage.JA: "結果",
    },
    "모드: {mode_text}": {
        UiLanguage.KO: "모드: {mode_text}",
        UiLanguage.EN: "Mode: {mode_text}",
        UiLanguage.JA: "モード: {mode_text}",
    },
    "시각을 비울 수 없습니다": {
        UiLanguage.KO: "시각을 비울 수 없습니다",
        UiLanguage.EN: "Timestamp cannot be empty.",
        UiLanguage.JA: "時刻を空にすることはできません",
    },
    "시각 형식이 올바르지 않습니다 (예: 2026-04-12T15:30:00)": {
        UiLanguage.KO: "시각 형식이 올바르지 않습니다 (예: 2026-04-12T15:30:00)",
        UiLanguage.EN: "Invalid timestamp format (e.g. 2026-04-12T15:30:00)",
        UiLanguage.JA: "時刻の形式が正しくありません (例: 2026-04-12T15:30:00)",
    },
    "삭제 확인": {
        UiLanguage.KO: "삭제 확인",
        UiLanguage.EN: "Confirm Delete",
        UiLanguage.JA: "削除の確認",
    },
    "기록 #{record_id}을(를) 삭제하시겠습니까?": {
        UiLanguage.KO: "기록 #{record_id}을(를) 삭제하시겠습니까?",
        UiLanguage.EN: "Are you sure you want to delete record #{record_id}?",
        UiLanguage.JA: "記録 #{record_id} を削除しますか？",
    },
    # ----- 통계 및 기록 목록 창 -----
    "보기 범위": {
        UiLanguage.KO: "보기 범위",
        UiLanguage.EN: "Scope",
        UiLanguage.JA: "表示範囲",
    },
    "승": {
        UiLanguage.KO: "승",
        UiLanguage.EN: "Win",
        UiLanguage.JA: "勝ち",
    },
    "패": {
        UiLanguage.KO: "패",
        UiLanguage.EN: "Loss",
        UiLanguage.JA: "負け",
    },
    "승률": {
        UiLanguage.KO: "승률",
        UiLanguage.EN: "Win Rate",
        UiLanguage.JA: "勝率",
    },
    "선공 승률": {
        UiLanguage.KO: "선공 승률",
        UiLanguage.EN: "1st Win Rate",
        UiLanguage.JA: "先攻勝率",
    },
    "후공 승률": {
        UiLanguage.KO: "후공 승률",
        UiLanguage.EN: "2nd Win Rate",
        UiLanguage.JA: "後攻勝率",
    },
    "평균 턴": {
        UiLanguage.KO: "평균 턴",
        UiLanguage.EN: "Avg Turns",
        UiLanguage.JA: "平均ターン",
    },
    "상대 덱별 승률": {
        UiLanguage.KO: "상대 덱별 승률",
        UiLanguage.EN: "Win Rate by Opponent Deck",
        UiLanguage.JA: "相手デッキ別勝率",
    },
    "기록 목록 (더블클릭하여 수정/삭제)": {
        UiLanguage.KO: "기록 목록 (더블클릭하여 수정/삭제)",
        UiLanguage.EN: "Match History (Double-click to edit/delete)",
        UiLanguage.JA: "対戦履歴 (ダブルクリックで編集/削除)",
    },
    "승/패": {
        UiLanguage.KO: "승/패",
        UiLanguage.EN: "Result",
        UiLanguage.JA: "勝敗",
    },
    "선/후": {
        UiLanguage.KO: "선/후",
        UiLanguage.EN: "Turn",
        UiLanguage.JA: "先/後",
    },
    "턴": {
        UiLanguage.KO: "턴",
        UiLanguage.EN: "Turns",
        UiLanguage.JA: "ターン",
    },
    "종료": {
        UiLanguage.KO: "종료",
        UiLanguage.EN: "End",
        UiLanguage.JA: "決着",
    },
    "상태 변화": {
        UiLanguage.KO: "상태 변화",
        UiLanguage.EN: "Standing Change",
        UiLanguage.JA: "状態変化",
    },
    "경기": {
        UiLanguage.KO: "경기",
        UiLanguage.EN: "Games",
        UiLanguage.JA: "対戦数",
    },
    "전체 보기에서는 전/후 상태 변화를 비교할 수 없습니다. 상단에서 모드를 선택하세요.": {
        UiLanguage.KO: "전체 보기에서는 전/후 상태 변화를 비교할 수 없습니다. 상단에서 모드를 선택하세요.",
        UiLanguage.EN: "Standing progression is not available in 'All' view. Select a specific mode above.",
        UiLanguage.JA: "全体表示では状態変化の推移を比較できません。上部でモードを選択してください。",
    },
    "표시할 데이터가 부족합니다": {
        UiLanguage.KO: "표시할 데이터가 부족합니다",
        UiLanguage.EN: "Not enough data to display",
        UiLanguage.JA: "表示するデータが不足しています",
    },
    "경과 경기": {
        UiLanguage.KO: "경과 경기",
        UiLanguage.EN: "Games Played",
        UiLanguage.JA: "経過対戦数",
    },
    "점수": {
        UiLanguage.KO: "점수",
        UiLanguage.EN: "Points",
        UiLanguage.JA: "ポイント",
    },
    "단계": {
        UiLanguage.KO: "단계",
        UiLanguage.EN: "Rank",
        UiLanguage.JA: "ランク",
    },
    "점수 추이": {
        UiLanguage.KO: "점수 추이",
        UiLanguage.EN: "Points Progression",
        UiLanguage.JA: "ポイント推移",
    },
    "랭크 단계 추이": {
        UiLanguage.KO: "랭크 단계 추이",
        UiLanguage.EN: "Rank Progression",
        UiLanguage.JA: "ランク推移",
    },
    "레이팅 추이": {
        UiLanguage.KO: "레이팅 추이",
        UiLanguage.EN: "Rating Progression",
        UiLanguage.JA: "レート推移",
    },
    "{before} 유지": {
        UiLanguage.KO: "{before} 유지",
        UiLanguage.EN: "{before} (Hold)",
        UiLanguage.JA: "{before} 維持",
    },
    # ----- 설정 창 -----
    "화면 및 접근성": {
        UiLanguage.KO: "화면 및 접근성",
        UiLanguage.EN: "Appearance & Accessibility",
        UiLanguage.JA: "外観とアクセシビリティ",
    },
    "성능": {
        UiLanguage.KO: "성능",
        UiLanguage.EN: "Performance",
        UiLanguage.JA: "パフォーマンス",
    },
    "계정 및 데이터": {
        UiLanguage.KO: "계정 및 데이터",
        UiLanguage.EN: "Account & Data",
        UiLanguage.JA: "アカウントとデータ",
    },
    "언어": {
        UiLanguage.KO: "언어",
        UiLanguage.EN: "Language",
        UiLanguage.JA: "言語",
    },
    "화면 표시 언어를 선택합니다. 다음 앱 실행부터 적용됩니다.": {
        UiLanguage.KO: "화면 표시 언어를 선택합니다. 다음 앱 실행부터 적용됩니다.",
        UiLanguage.EN: "Select the display language. Takes effect on the next app launch.",
        UiLanguage.JA: "表示言語を選択します。次回起動時から適用されます。",
    },
    "테마": {
        UiLanguage.KO: "테마",
        UiLanguage.EN: "Theme",
        UiLanguage.JA: "テーマ",
    },
    "시스템 따라가기": {
        UiLanguage.KO: "시스템 따라가기",
        UiLanguage.EN: "System",
        UiLanguage.JA: "システム設定に従う",
    },
    "라이트": {
        UiLanguage.KO: "라이트",
        UiLanguage.EN: "Light",
        UiLanguage.JA: "ライト",
    },
    "다크": {
        UiLanguage.KO: "다크",
        UiLanguage.EN: "Dark",
        UiLanguage.JA: "ダーク",
    },
    "강조색": {
        UiLanguage.KO: "강조색",
        UiLanguage.EN: "Accent Color",
        UiLanguage.JA: "アクセントカラー",
    },
    "블루": {
        UiLanguage.KO: "블루",
        UiLanguage.EN: "Blue",
        UiLanguage.JA: "ブルー",
    },
    "인디고": {
        UiLanguage.KO: "인디고",
        UiLanguage.EN: "Indigo",
        UiLanguage.JA: "インディゴ",
    },
    "틸": {
        UiLanguage.KO: "틸",
        UiLanguage.EN: "Teal",
        UiLanguage.JA: "ティール",
    },
    "마젠타": {
        UiLanguage.KO: "마젠타",
        UiLanguage.EN: "Magenta",
        UiLanguage.JA: "マゼンタ",
    },
    "앰버": {
        UiLanguage.KO: "앰버",
        UiLanguage.EN: "Amber",
        UiLanguage.JA: "アンバー",
    },
    "UI 크기": {
        UiLanguage.KO: "UI 크기",
        UiLanguage.EN: "UI Scale",
        UiLanguage.JA: "UIサイズ",
    },
    "애니메이션 감소": {
        UiLanguage.KO: "애니메이션 감소",
        UiLanguage.EN: "Reduce Motion",
        UiLanguage.JA: "アニメーション削減",
    },
    "저사양 모드": {
        UiLanguage.KO: "저사양 모드",
        UiLanguage.EN: "Low-Spec Mode",
        UiLanguage.JA: "低スペックモード",
    },
    "켜면 승/패 버튼 확대 애니메이션과 차트 안티앨리어싱을 끕니다.": {
        UiLanguage.KO: "켜면 승/패 버튼 확대 애니메이션과 차트 안티앨리어싱을 끕니다.",
        UiLanguage.EN: "Disables Win/Loss button zoom animations and chart anti-aliasing.",
        UiLanguage.JA: "有効にすると勝敗ボタンのアニメーションとチャートのアンチエイリアスを無効にします。",
    },
    "메모 사용": {
        UiLanguage.KO: "메모 사용",
        UiLanguage.EN: "Enable Notes",
        UiLanguage.JA: "メモを使用",
    },
    "끄면 입력과 기록 목록에서 메모를 숨깁니다. 기존 메모는 삭제하지 않습니다.": {
        UiLanguage.KO: "끄면 입력과 기록 목록에서 메모를 숨깁니다. 기존 메모는 삭제하지 않습니다.",
        UiLanguage.EN: "Hides notes in the form and history table. Existing notes are preserved.",
        UiLanguage.JA: "オフにすると入力と履歴一覧でメモを非表示にします。既存のメモは削除されません。",
    },
    "기본 모드": {
        UiLanguage.KO: "기본 모드",
        UiLanguage.EN: "Default Mode",
        UiLanguage.JA: "デフォルトモード",
    },
    "이전 모드 기억": {
        UiLanguage.KO: "이전 모드 기억",
        UiLanguage.EN: "Remember Last Mode",
        UiLanguage.JA: "前回のモードを記憶",
    },
    "점수 입력 방식": {
        UiLanguage.KO: "점수 입력 방식",
        UiLanguage.EN: "Score Input Mode",
        UiLanguage.JA: "スコア入力方式",
    },
    "변동폭만 입력": {
        UiLanguage.KO: "변동폭만 입력",
        UiLanguage.EN: "Delta Only",
        UiLanguage.JA: "増減のみ入力",
    },
    "변화한 점수 직접 입력": {
        UiLanguage.KO: "변화한 점수 직접 입력",
        UiLanguage.EN: "Direct Score",
        UiLanguage.JA: "変化後の値を直接入力",
    },
    "점수전과 레이팅에서 승/패에 따라 변동폭을 자동으로 더하거나 뺍니다.": {
        UiLanguage.KO: "점수전과 레이팅에서 승/패에 따라 변동폭을 자동으로 더하거나 뺍니다.",
        UiLanguage.EN: "Automatically adds or subtracts the delta based on Win/Loss in Point Events and Rating.",
        UiLanguage.JA: "ポイント戦とレートで勝敗に応じて増減値を自動的に加減算します。",
    },
    "기록 내보내기": {
        UiLanguage.KO: "기록 내보내기",
        UiLanguage.EN: "Export Records",
        UiLanguage.JA: "記録をエクスポート",
    },
    "기록 가져오기": {
        UiLanguage.KO: "기록 가져오기",
        UiLanguage.EN: "Import Records",
        UiLanguage.JA: "記録をインポート",
    },
    "앱 간 이동용 아카이브(.mdlogger-export)로 현재 프로필 기록을 내보내거나 가져옵니다. 계정 전체 백업이나 스프레드시트 내보내기와는 별개입니다.": {
        UiLanguage.KO: "앱 간 이동용 아카이브(.mdlogger-export)로 현재 프로필 기록을 내보내거나 가져옵니다. 계정 전체 백업이나 스프레드시트 내보내기와는 별개입니다.",
        UiLanguage.EN: "Export or import current profile records using a portable archive (.mdlogger-export). Separate from full account backup or spreadsheet export.",
        UiLanguage.JA: "ポータブルアーカイブ(.mdlogger-export)で現在のプロファイル記録をエクスポートまたはインポートします。アカウント全体のバックアップや表計算エクスポートとは別です。",
    },
    "설정 업로드": {
        UiLanguage.KO: "설정 업로드",
        UiLanguage.EN: "Upload Settings",
        UiLanguage.JA: "設定をアップロード",
    },
    "설정 다운로드": {
        UiLanguage.KO: "설정 다운로드",
        UiLanguage.EN: "Download Settings",
        UiLanguage.JA: "設定をダウンロード",
    },
    "로그인한 계정으로 취향 설정(테마·강조색·메모·기본 모드·점수 입력 방식)만 수동 동기화합니다. UI 크기·저사양·애니메이션은 이 기기에만 유지됩니다.": {
        UiLanguage.KO: "로그인한 계정으로 취향 설정(테마·강조색·메모·기본 모드·점수 입력 방식)만 수동 동기화합니다. UI 크기·저사양·애니메이션은 이 기기에만 유지됩니다.",
        UiLanguage.EN: "Manually sync preference settings (theme, accent, notes, default mode, score input) with your account. UI scale, low-spec, and motion settings remain on this device.",
        UiLanguage.JA: "ログイン中のアカウントで優先設定（テーマ・アクセント・メモ・デフォルトモード・スコア入力方式）を手動同期します。UIサイズ・低スペック・アニメーションはこの端末にのみ保持されます。",
    },
    "지금 동기화": {
        UiLanguage.KO: "지금 동기화",
        UiLanguage.EN: "Sync Now",
        UiLanguage.JA: "今すぐ同期",
    },
    "실패한 항목을 포함해 지금 동기화": {
        UiLanguage.KO: "실패한 항목을 포함해 지금 동기화",
        UiLanguage.EN: "Sync now including failed items",
        UiLanguage.JA: "失敗した項目を含めて今すぐ同期",
    },
    "동기화 충돌 {count}건 해결": {
        UiLanguage.KO: "동기화 충돌 {count}건 해결",
        UiLanguage.EN: "Resolve {count} Sync Conflict(s)",
        UiLanguage.JA: "同期の競合 {count}件を解決",
    },
    "보존된 동기화 충돌 {count}건 확인 및 해결": {
        UiLanguage.KO: "보존된 동기화 충돌 {count}건 확인 및 해결",
        UiLanguage.EN: "Review and resolve {count} saved sync conflict(s)",
        UiLanguage.JA: "保存された同期の競合 {count}件を確認して解決",
    },
    "다른 계정으로 전환": {
        UiLanguage.KO: "다른 계정으로 전환",
        UiLanguage.EN: "Switch Account",
        UiLanguage.JA: "別のアカウントに切り替え",
    },
    "로그인 또는 회원가입": {
        UiLanguage.KO: "로그인 또는 회원가입",
        UiLanguage.EN: "Log In or Sign Up",
        UiLanguage.JA: "ログインまたは新規登録",
    },
    "로그아웃": {
        UiLanguage.KO: "로그아웃",
        UiLanguage.EN: "Log Out",
        UiLanguage.JA: "ログアウト",
    },
    "모든 기기에서 로그아웃": {
        UiLanguage.KO: "모든 기기에서 로그아웃",
        UiLanguage.EN: "Log Out From All Devices",
        UiLanguage.JA: "すべての端末からログアウト",
    },
    "내 데이터 내보내기": {
        UiLanguage.KO: "내 데이터 내보내기",
        UiLanguage.EN: "Export My Account Data",
        UiLanguage.JA: "自分のデータをエクスポート",
    },
    "계정 삭제": {
        UiLanguage.KO: "계정 삭제",
        UiLanguage.EN: "Delete Account",
        UiLanguage.JA: "アカウント削除",
    },
    "설정 초기화": {
        UiLanguage.KO: "설정 초기화",
        UiLanguage.EN: "Reset Settings",
        UiLanguage.JA: "設定を初期化",
    },
    "앱 설정만 기본값으로 되돌립니다. 경기 기록, 로그인 상태, 로컬 DB는 유지됩니다.": {
        UiLanguage.KO: "앱 설정만 기본값으로 되돌립니다. 경기 기록, 로그인 상태, 로컬 DB는 유지됩니다.",
        UiLanguage.EN: "Resets only app settings to defaults. Match records, login session, and local DB are preserved.",
        UiLanguage.JA: "アプリ設定のみを初期値に戻します。対戦記録、ログイン状態、ローカルDBは保持されます。",
    },
    "앱 초기화": {
        UiLanguage.KO: "앱 초기화",
        UiLanguage.EN: "Reset App",
        UiLanguage.JA: "アプリを初期化",
    },
    "이 컴퓨터의 로컬 경기 기록, 프로필, 캐시, 로그인 정보, 설정을 모두 지우고 처음 실행 상태로 되돌립니다. 서버 계정과 이미 업로드된 기록은 삭제되지 않습니다.": {
        UiLanguage.KO: "이 컴퓨터의 로컬 경기 기록, 프로필, 캐시, 로그인 정보, 설정을 모두 지우고 처음 실행 상태로 되돌립니다. 서버 계정과 이미 업로드된 기록은 삭제되지 않습니다.",
        UiLanguage.EN: "Erases all local match records, profiles, caches, credentials, and settings on this computer. Server accounts and already uploaded records are not deleted.",
        UiLanguage.JA: "このPCのローカル対戦記録、プロファイル、キャッシュ、ログイン情報、設定をすべて消去して初期状態に戻します。サーバー上のアカウントやアップロード済みの記録は削除されません。",
    },
    "업데이트 확인 ({version})": {
        UiLanguage.KO: "업데이트 확인 ({version})",
        UiLanguage.EN: "Check for Updates ({version})",
        UiLanguage.JA: "アップデート確認 ({version})",
    },
    "현재 버전 {version} · 새 설치 파일이 있는지 확인합니다.": {
        UiLanguage.KO: "현재 버전 {version} · 새 설치 파일이 있는지 확인합니다.",
        UiLanguage.EN: "Current version {version} · Check if a new installer is available.",
        UiLanguage.JA: "現在のバージョン {version} · 新しいインストーラーがあるか確認します。",
    },
    "서비스 정보 및 권리 고지": {
        UiLanguage.KO: "서비스 정보 및 권리 고지",
        UiLanguage.EN: "Service Information & Legal Notices",
        UiLanguage.JA: "サービス情報および権利表記",
    },
    "MDLogger는 GPL-3.0-or-later 라이선스로 배포되는 오픈소스 소프트웨어입니다.": {
        UiLanguage.KO: "MDLogger는 GPL-3.0-or-later 라이선스로 배포되는 오픈소스 소프트웨어입니다.",
        UiLanguage.EN: "MDLogger is open-source software distributed under the GPL-3.0-or-later license.",
        UiLanguage.JA: "MDLoggerはGPL-3.0-or-laterライセンスで配布されるオープンソースソフトウェアです。",
    },
    "개인정보 처리방침": {
        UiLanguage.KO: "개인정보 처리방침",
        UiLanguage.EN: "Privacy Policy",
        UiLanguage.JA: "プライバシーポリシー",
    },
    "서비스 이용약관": {
        UiLanguage.KO: "서비스 이용약관",
        UiLanguage.EN: "Terms of Service",
        UiLanguage.JA: "利用規約",
    },
    "오픈소스 라이선스": {
        UiLanguage.KO: "오픈소스 라이선스",
        UiLanguage.EN: "Open Source Licenses",
        UiLanguage.JA: "オープンソースライセンス",
    },
    "MDLogger GitHub 저장소 열기": {
        UiLanguage.KO: "MDLogger GitHub 저장소 열기",
        UiLanguage.EN: "Open MDLogger GitHub Repository",
        UiLanguage.JA: "MDLogger GitHubリポジトリを開く",
    },
    "설정 저장 실패": {
        UiLanguage.KO: "설정 저장 실패",
        UiLanguage.EN: "Failed to Save Settings",
        UiLanguage.JA: "設定の保存に失敗",
    },
    "앱 설정을 기본값으로 되돌릴까요?\n경기 기록과 계정은 유지됩니다.": {
        UiLanguage.KO: "앱 설정을 기본값으로 되돌릴까요?\n경기 기록과 계정은 유지됩니다.",
        UiLanguage.EN: "Reset app settings to default values?\nMatch records and account will be preserved.",
        UiLanguage.JA: "アプリ設定を初期値に戻しますか？\n対戦記録とアカウントは保持されます。",
    },
    "이 컴퓨터에 저장된 로컬 경기 기록, 프로필, 캐시, 로그인 정보, 앱 설정을 모두 삭제하고 처음 실행 상태로 되돌립니다.\n서버 계정과 이미 업로드된 기록은 삭제되지 않습니다.\n\n계속할까요?": {
        UiLanguage.KO: "이 컴퓨터에 저장된 로컬 경기 기록, 프로필, 캐시, 로그인 정보, 앱 설정을 모두 삭제하고 처음 실행 상태로 되돌립니다.\n서버 계정과 이미 업로드된 기록은 삭제되지 않습니다.\n\n계속할까요?",
        UiLanguage.EN: "This will delete all local match records, profiles, caches, login credentials, and app settings on this computer.\nYour server account and already uploaded records will not be deleted.\n\nContinue?",
        UiLanguage.JA: "このPCに保存されたローカル対戦記録、プロファイル、キャッシュ、ログイン情報、アプリ設定をすべて削除して初期状態に戻します。\nサーバー上のアカウントとアップロード済みの記録は削除されません。\n\n続行しますか？",
    },
    "설정 동기화": {
        UiLanguage.KO: "설정 동기화",
        UiLanguage.EN: "Settings Sync",
        UiLanguage.JA: "設定の同期",
    },
    "로그인한 계정에서만 설정을 동기화할 수 있습니다.": {
        UiLanguage.KO: "로그인한 계정에서만 설정을 동기화할 수 있습니다.",
        UiLanguage.EN: "Settings sync is only available when logged in.",
        UiLanguage.JA: "ログイン中のアカウントでのみ設定を同期できます。",
    },
    "설정 업로드 실패": {
        UiLanguage.KO: "설정 업로드 실패",
        UiLanguage.EN: "Settings Upload Failed",
        UiLanguage.JA: "設定のアップロード失敗",
    },
    "취향 설정을 서버에 저장했습니다.": {
        UiLanguage.KO: "취향 설정을 서버에 저장했습니다.",
        UiLanguage.EN: "Preference settings have been uploaded to the server.",
        UiLanguage.JA: "優先設定をサーバーに保存しました。",
    },
    "설정 다운로드 실패": {
        UiLanguage.KO: "설정 다운로드 실패",
        UiLanguage.EN: "Settings Download Failed",
        UiLanguage.JA: "設定のダウンロード失敗",
    },
    "서버에 저장된 설정이 없습니다.": {
        UiLanguage.KO: "서버에 저장된 설정이 없습니다.",
        UiLanguage.EN: "No saved settings found on the server.",
        UiLanguage.JA: "サーバーに保存された設定がありません。",
    },
    "설정 서버에 연결하지 못했습니다. 인터넷 연결을 확인한 뒤 다시 시도해 주세요.": {
        UiLanguage.KO: "설정 서버에 연결하지 못했습니다. 인터넷 연결을 확인한 뒤 다시 시도해 주세요.",
        UiLanguage.EN: "Could not reach the settings server. Check your internet connection and try again.",
        UiLanguage.JA: "設定サーバーに接続できませんでした。インターネット接続を確認してからもう一度お試しください。",
    },
    "설정 서버가 올바른 응답을 보내지 않았습니다. 앱이 최신 버전인지 확인한 뒤 다시 시도해 주세요.": {
        UiLanguage.KO: "설정 서버가 올바른 응답을 보내지 않았습니다. 앱이 최신 버전인지 확인한 뒤 다시 시도해 주세요.",
        UiLanguage.EN: "The settings server returned an unexpected response. Make sure MDLogger is up to date, then try again.",
        UiLanguage.JA: "設定サーバーから予期しない応答が返されました。MDLoggerが最新バージョンであることを確認してからもう一度お試しください。",
    },
    "로그인 상태를 확인할 수 없습니다. 다시 로그인한 뒤 설정을 동기화해 주세요.": {
        UiLanguage.KO: "로그인 상태를 확인할 수 없습니다. 다시 로그인한 뒤 설정을 동기화해 주세요.",
        UiLanguage.EN: "Could not verify your session. Sign in again, then retry syncing your settings.",
        UiLanguage.JA: "ログイン状態を確認できませんでした。もう一度ログインしてから設定を同期してください。",
    },
    "이 계정에는 설정을 동기화할 권한이 없습니다. 사용 중인 계정을 확인해 주세요.": {
        UiLanguage.KO: "이 계정에는 설정을 동기화할 권한이 없습니다. 사용 중인 계정을 확인해 주세요.",
        UiLanguage.EN: "This account does not have permission to sync settings. Check that you are using the right account.",
        UiLanguage.JA: "このアカウントには設定を同期する権限がありません。使用中のアカウントを確認してください。",
    },
    "지금은 설정 서버가 요청을 처리할 수 없습니다. 잠시 후 다시 시도해 주세요.": {
        UiLanguage.KO: "지금은 설정 서버가 요청을 처리할 수 없습니다. 잠시 후 다시 시도해 주세요.",
        UiLanguage.EN: "The settings server can't process your request right now. Try again in a moment.",
        UiLanguage.JA: "現在、設定サーバーはリクエストを処理できません。しばらくしてからもう一度お試しください。",
    },
    "서버가 설정 동기화 요청을 받아들이지 않았습니다. 앱이 최신 버전인지 확인해 주세요.": {
        UiLanguage.KO: "서버가 설정 동기화 요청을 받아들이지 않았습니다. 앱이 최신 버전인지 확인해 주세요.",
        UiLanguage.EN: "The server rejected the settings sync request. Make sure you are using the latest version of MDLogger.",
        UiLanguage.JA: "サーバーに設定の同期が拒否されました。MDLoggerが最新バージョンであることを確認してください。",
    },
    "서버에서 취향 설정을 불러왔습니다.": {
        UiLanguage.KO: "서버에서 취향 설정을 불러왔습니다.",
        UiLanguage.EN: "Preference settings have been downloaded from the server.",
        UiLanguage.JA: "サーバーから優先設定を読み込みました。",
    },
    "내보낼 폴더 선택": {
        UiLanguage.KO: "내보낼 폴더 선택",
        UiLanguage.EN: "Select Export Folder",
        UiLanguage.JA: "エクスポート先フォルダを選択",
    },
    "기존 내보내기 덮어쓰기": {
        UiLanguage.KO: "기존 내보내기 덮어쓰기",
        UiLanguage.EN: "Overwrite Existing Export",
        UiLanguage.JA: "既存のエクスポートを上書き",
    },
    "이미 같은 이름의 내보내기 폴더가 있습니다:\n{target}\n\n덮어쓸까요?": {
        UiLanguage.KO: "이미 같은 이름의 내보내기 폴더가 있습니다:\n{target}\n\n덮어쓸까요?",
        UiLanguage.EN: "An export folder with the same name already exists:\n{target}\n\nOverwrite it?",
        UiLanguage.JA: "同じ名前のエクスポートフォルダが既に存在します:\n{target}\n\n上書きしますか？",
    },
    "기록 {count}건을 내보냈습니다:\n{target}": {
        UiLanguage.KO: "기록 {count}건을 내보냈습니다:\n{target}",
        UiLanguage.EN: "Exported {count} record(s):\n{target}",
        UiLanguage.JA: "記録 {count}件をエクスポートしました:\n{target}",
    },
    "가져올 .mdlogger-export 폴더 선택": {
        UiLanguage.KO: "가져올 .mdlogger-export 폴더 선택",
        UiLanguage.EN: "Select .mdlogger-export Folder to Import",
        UiLanguage.JA: "インポートする .mdlogger-export フォルダを選択",
    },
    "기록 가져오기 실패": {
        UiLanguage.KO: "기록 가져오기 실패",
        UiLanguage.EN: "Import Failed",
        UiLanguage.JA: "記録のインポート失敗",
    },
    "신규 {imported}건을 추가했습니다.\n동일 기록 {unchanged}건은 건너뛰었고, 기존 기록 {preserved}건은 현재 값을 유지했습니다.": {
        UiLanguage.KO: "신규 {imported}건을 추가했습니다.\n동일 기록 {unchanged}건은 건너뛰었고, 기존 기록 {preserved}건은 현재 값을 유지했습니다.",
        UiLanguage.EN: "Added {imported} new record(s).\nSkipped {unchanged} identical record(s) and kept {preserved} existing record(s).",
        UiLanguage.JA: "新規 {imported}件を追加しました。\n同一の記録 {unchanged}件をスキップし、既存の記録 {preserved}件は現在の値を維持しました。",
    },
    # ----- 이식형 기록 가져오기 미리보기 -----
    "이식형 기록 가져오기": {
        UiLanguage.KO: "이식형 기록 가져오기",
        UiLanguage.EN: "Import Portable Archive",
        UiLanguage.JA: "ポータブル記録のインポート",
    },
    "아카이브 검증이 완료되었습니다. 아래 요약에 동의하면 현재 프로필 DB에 반영합니다.": {
        UiLanguage.KO: "아카이브 검증이 완료되었습니다. 아래 요약에 동의하면 현재 프로필 DB에 반영합니다.",
        UiLanguage.EN: "Archive verified. Confirm the summary below to import into the current profile DB.",
        UiLanguage.JA: "アーカイブの検証が完了しました。以下の内容を確認して現在のプロファイルDBに反映します。",
    },
    "신규 {count}건 추가": {
        UiLanguage.KO: "신규 {count}건 추가",
        UiLanguage.EN: "Add {count} new record(s)",
        UiLanguage.JA: "新規 {count}件を追加",
    },
    "동일 {count}건 건너뜀": {
        UiLanguage.KO: "동일 {count}건 건너뜀",
        UiLanguage.EN: "Skip {count} identical record(s)",
        UiLanguage.JA: "同一 {count}件をスキップ",
    },
    "충돌 {count}건 기존 값 유지": {
        UiLanguage.KO: "충돌 {count}건 기존 값 유지",
        UiLanguage.EN: "Keep existing values for {count} conflicting record(s)",
        UiLanguage.JA: "競合 {count}件は既存の値を維持",
    },
    "가져오기": {
        UiLanguage.KO: "가져오기",
        UiLanguage.EN: "Import",
        UiLanguage.JA: "インポート",
    },
    # ----- 계정 / 인증 / 동의 / 충돌 해결 (account_views.py & profile_router.py) -----
    "MDLogger는 Yu-Gi-Oh! MASTER DUEL용 비공식 도구이며 KONAMI와 제휴·승인 관계가 없습니다.\nYu-Gi-Oh! MASTER DUEL is a trademark of Konami Digital Entertainment.": {
        UiLanguage.KO: "MDLogger는 Yu-Gi-Oh! MASTER DUEL용 비공식 도구이며 KONAMI와 제휴·승인 관계가 없습니다.\nYu-Gi-Oh! MASTER DUEL is a trademark of Konami Digital Entertainment.",
        UiLanguage.EN: "MDLogger is an unofficial tool for Yu-Gi-Oh! MASTER DUEL and is not affiliated with or endorsed by KONAMI.\nYu-Gi-Oh! MASTER DUEL is a trademark of Konami Digital Entertainment.",
        UiLanguage.JA: "MDLoggerはYu-Gi-Oh! MASTER DUEL用の非公式ツールであり、KONAMIとの提携・承認関係はありません。\nYu-Gi-Oh! MASTER DUEL is a trademark of Konami Digital Entertainment.",
    },
    "만 14세 이상만 가입할 수 있습니다. 계속 진행하면 이용약관 및 개인정보 처리방침(국외 이전·메모 외 듀얼 기록 분석 포함)을 확인한 것으로 간주됩니다.": {
        UiLanguage.KO: "만 14세 이상만 가입할 수 있습니다. 계속 진행하면 이용약관 및 개인정보 처리방침(국외 이전·메모 외 듀얼 기록 분석 포함)을 확인한 것으로 간주됩니다.",
        UiLanguage.EN: "You must be 14 or older to sign up. By continuing, you acknowledge the Terms of Service and Privacy Policy (including cross-border transfer and non-memo duel analytics).",
        UiLanguage.JA: "14歳以上の方のみ登録できます。続行すると利用規約およびプライバシーポリシー（国外移転・メモを除くデュエル記録分析を含む）を確認したものとみなされます。",
    },
    "비공식 도구 안내": {
        UiLanguage.KO: "비공식 도구 안내",
        UiLanguage.EN: "Unofficial Tool Notice",
        UiLanguage.JA: "非公式ツールのご案内",
    },
    "듀얼 데이터 사용 안내": {
        UiLanguage.KO: "듀얼 데이터 사용 안내",
        UiLanguage.EN: "Duel Data Usage Notice",
        UiLanguage.JA: "デュエルデータ利用のご案内",
    },
    "개인 기록은 내 계정에 동기화되며, 메모를 제외한 듀얼 기록은 비식별 통계·환경 분석에 함께 사용됩니다.": {
        UiLanguage.KO: "개인 기록은 내 계정에 동기화되며, 메모를 제외한 듀얼 기록은 비식별 통계·환경 분석에 함께 사용됩니다.",
        UiLanguage.EN: "Personal records sync to your account, and duel records (excluding notes) are also used for de-identified statistics and metagame analysis.",
        UiLanguage.JA: "個人の記録はアカウントに同期され、メモを除いたデュエル記録は非識別統計・環境分析にも使用されます。",
    },
    "게스트 기록은 이 기기에 저장되며, 메모를 제외한 듀얼 기록은 온라인 연결 시 비식별 통계·환경 분석을 위해 전송됩니다.": {
        UiLanguage.KO: "게스트 기록은 이 기기에 저장되며, 메모를 제외한 듀얼 기록은 온라인 연결 시 비식별 통계·환경 분석을 위해 전송됩니다.",
        UiLanguage.EN: "Guest records are saved on this device, and duel records (excluding notes) are sent for de-identified statistics and metagame analysis when online.",
        UiLanguage.JA: "ゲスト記録はこの端末に保存され、メモを除いたデュエル記録はオンライン接続時に非識別統計・環境分析のため送信されます。",
    },
    "확인하고 계속": {
        UiLanguage.KO: "확인하고 계속",
        UiLanguage.EN: "Acknowledge & Continue",
        UiLanguage.JA: "確認して続行",
    },
    "게스트 기록 처리": {
        UiLanguage.KO: "게스트 기록 처리",
        UiLanguage.EN: "Handle Guest Records",
        UiLanguage.JA: "ゲスト記録の処理",
    },
    "이 기기의 게스트 프로필에 기록 {record_count}건이 있습니다.\n로그인한 계정으로 가져올까요? 게스트 원본 DB는 삭제하지 않습니다.": {
        UiLanguage.KO: "이 기기의 게스트 프로필에 기록 {record_count}건이 있습니다.\n로그인한 계정으로 가져올까요? 게스트 원본 DB는 삭제하지 않습니다.",
        UiLanguage.EN: "There are {record_count} record(s) in the guest profile on this device.\nImport them into your logged-in account? The original guest DB will not be deleted.",
        UiLanguage.JA: "この端末のゲストプロファイルに {record_count}件の記録があります。\nログインしたアカウントにインポートしますか？元のゲストDBは削除されません。",
    },
    "계정으로 가져오기": {
        UiLanguage.KO: "계정으로 가져오기",
        UiLanguage.EN: "Import to Account",
        UiLanguage.JA: "アカウントにインポート",
    },
    "게스트 기록 유지하고 계정만 열기": {
        UiLanguage.KO: "게스트 기록 유지하고 계정만 열기",
        UiLanguage.EN: "Keep Guest Records & Open Account Only",
        UiLanguage.JA: "ゲスト記録を保持してアカウントのみ開く",
    },
    "나중에 결정": {
        UiLanguage.KO: "나중에 결정",
        UiLanguage.EN: "Decide Later",
        UiLanguage.JA: "後で決める",
    },
    "MDLogger 계정": {
        UiLanguage.KO: "MDLogger 계정",
        UiLanguage.EN: "MDLogger Account",
        UiLanguage.JA: "MDLogger アカウント",
    },
    "이메일": {
        UiLanguage.KO: "이메일",
        UiLanguage.EN: "Email",
        UiLanguage.JA: "メールアドレス",
    },
    "비밀번호": {
        UiLanguage.KO: "비밀번호",
        UiLanguage.EN: "Password",
        UiLanguage.JA: "パスワード",
    },
    "비밀번호 입력": {
        UiLanguage.KO: "비밀번호 입력",
        UiLanguage.EN: "Enter password",
        UiLanguage.JA: "パスワードを入力",
    },
    "표시": {
        UiLanguage.KO: "표시",
        UiLanguage.EN: "Show",
        UiLanguage.JA: "表示",
    },
    "숨기기": {
        UiLanguage.KO: "숨기기",
        UiLanguage.EN: "Hide",
        UiLanguage.JA: "隠す",
    },
    "비밀번호 표시": {
        UiLanguage.KO: "비밀번호 표시",
        UiLanguage.EN: "Show password",
        UiLanguage.JA: "パスワードを表示",
    },
    "비밀번호 숨기기": {
        UiLanguage.KO: "비밀번호 숨기기",
        UiLanguage.EN: "Hide password",
        UiLanguage.JA: "パスワードを隠す",
    },
    "로그인": {
        UiLanguage.KO: "로그인",
        UiLanguage.EN: "Log In",
        UiLanguage.JA: "ログイン",
    },
    "회원가입": {
        UiLanguage.KO: "회원가입",
        UiLanguage.EN: "Sign Up",
        UiLanguage.JA: "新規登録",
    },
    "비밀번호 재설정 메일 보내기": {
        UiLanguage.KO: "비밀번호 재설정 메일 보내기",
        UiLanguage.EN: "Send Password Reset Email",
        UiLanguage.JA: "パスワード再設定メールを送信",
    },
    "게스트로 계속": {
        UiLanguage.KO: "게스트로 계속",
        UiLanguage.EN: "Continue as Guest",
        UiLanguage.JA: "ゲストとして続行",
    },
    "약관": {
        UiLanguage.KO: "약관",
        UiLanguage.EN: "Terms",
        UiLanguage.JA: "規約",
    },
    "개인정보": {
        UiLanguage.KO: "개인정보",
        UiLanguage.EN: "Privacy",
        UiLanguage.JA: "プライバシー",
    },
    "라이선스": {
        UiLanguage.KO: "라이선스",
        UiLanguage.EN: "License",
        UiLanguage.JA: "ライセンス",
    },
    "업데이트": {
        UiLanguage.KO: "업데이트",
        UiLanguage.EN: "Update",
        UiLanguage.JA: "アップデート",
    },
    "서비스 이용약관 열기": {
        UiLanguage.KO: "서비스 이용약관 열기",
        UiLanguage.EN: "Open Terms of Service",
        UiLanguage.JA: "利用規約を開く",
    },
    "개인정보 처리방침 열기": {
        UiLanguage.KO: "개인정보 처리방침 열기",
        UiLanguage.EN: "Open Privacy Policy",
        UiLanguage.JA: "プライバシーポリシーを開く",
    },
    "오픈소스 라이선스 고지 열기": {
        UiLanguage.KO: "오픈소스 라이선스 고지 열기",
        UiLanguage.EN: "Open Open Source License Notices",
        UiLanguage.JA: "オープンソースライセンス表記を開く",
    },
    "현재 버전 {version} · 업데이트 확인": {
        UiLanguage.KO: "현재 버전 {version} · 업데이트 확인",
        UiLanguage.EN: "Current version {version} · Check for updates",
        UiLanguage.JA: "現在のバージョン {version} · アップデート確認",
    },
    "이메일 인증 대기": {
        UiLanguage.KO: "이메일 인증 대기",
        UiLanguage.EN: "Awaiting Email Verification",
        UiLanguage.JA: "メール認証待ち",
    },
    "인증 메일 다시 보내기": {
        UiLanguage.KO: "인증 메일 다시 보내기",
        UiLanguage.EN: "Resend Verification Email",
        UiLanguage.JA: "認証メールを再送信",
    },
    "로그인 화면으로 돌아가기": {
        UiLanguage.KO: "로그인 화면으로 돌아가기",
        UiLanguage.EN: "Back to Login",
        UiLanguage.JA: "ログイン画面に戻る",
    },
    "오프라인 상태이거나 서버 설정이 없어 게스트로만 시작할 수 있습니다.": {
        UiLanguage.KO: "오프라인 상태이거나 서버 설정이 없어 게스트로만 시작할 수 있습니다.",
        UiLanguage.EN: "Offline or server not configured. You can only continue as a guest.",
        UiLanguage.JA: "オフラインまたはサーバー設定がないため、ゲストとしてのみ開始できます。",
    },
    "요청을 처리하고 있습니다. 잠시만 기다려 주세요...": {
        UiLanguage.KO: "요청을 처리하고 있습니다. 잠시만 기다려 주세요...",
        UiLanguage.EN: "Processing your request. Please wait...",
        UiLanguage.JA: "リクエストを処理しています。しばらくお待ちください...",
    },
    "인증 메일을 다시 보내고 있습니다. 잠시만 기다려 주세요...": {
        UiLanguage.KO: "인증 메일을 다시 보내고 있습니다. 잠시만 기다려 주세요...",
        UiLanguage.EN: "Resending verification email. Please wait...",
        UiLanguage.JA: "認証メールを再送信しています。しばらくお待ちください...",
    },
    "{email}로 인증 메일을 보냈습니다. 메일의 링크를 확인한 뒤 로그인해 주세요.": {
        UiLanguage.KO: "{email}로 인증 메일을 보냈습니다. 메일의 링크를 확인한 뒤 로그인해 주세요.",
        UiLanguage.EN: "Sent a verification email to {email}. Please click the link in the email and log in.",
        UiLanguage.JA: "{email} に認証メールを送信しました。メール内のリンクを確認してからログインしてください。",
    },
    "이메일과 비밀번호를 입력해 주세요.": {
        UiLanguage.KO: "이메일과 비밀번호를 입력해 주세요.",
        UiLanguage.EN: "Please enter your email and password.",
        UiLanguage.JA: "メールアドレスとパスワードを入力してください。",
    },
    "올바른 이메일 주소를 입력해 주세요.": {
        UiLanguage.KO: "올바른 이메일 주소를 입력해 주세요.",
        UiLanguage.EN: "Please enter a valid email address.",
        UiLanguage.JA: "正しいメールアドレスを入力してください。",
    },
    "비밀번호는 8자 이상으로 입력해 주세요.": {
        UiLanguage.KO: "비밀번호는 8자 이상으로 입력해 주세요.",
        UiLanguage.EN: "Password must be at least 8 characters long.",
        UiLanguage.JA: "パスワードは8文字以上で入力してください。",
    },
    "비밀번호 재설정 메일을 받을 이메일을 입력해 주세요.": {
        UiLanguage.KO: "비밀번호 재설정 메일을 받을 이메일을 입력해 주세요.",
        UiLanguage.EN: "Please enter the email address to receive the password reset link.",
        UiLanguage.JA: "パスワード再設定メールを受け取るメールアドレスを入力してください。",
    },
    # ----- 충돌 해결 다이얼로그 (ConflictDialog) -----
    "대전 시각": {
        UiLanguage.KO: "대전 시각",
        UiLanguage.EN: "Played At",
        UiLanguage.JA: "対戦時刻",
    },
    "시간대 오프셋(분)": {
        UiLanguage.KO: "시간대 오프셋(분)",
        UiLanguage.EN: "Timezone Offset (min)",
        UiLanguage.JA: "タイムゾーンオフセット(分)",
    },
    "승패": {
        UiLanguage.KO: "승패",
        UiLanguage.EN: "Result",
        UiLanguage.JA: "勝敗",
    },
    "선후공": {
        UiLanguage.KO: "선후공",
        UiLanguage.EN: "Turn Order",
        UiLanguage.JA: "先攻/後攻",
    },
    "턴 수": {
        UiLanguage.KO: "턴 수",
        UiLanguage.EN: "Turns",
        UiLanguage.JA: "ターン数",
    },
    "종료 사유": {
        UiLanguage.KO: "종료 사유",
        UiLanguage.EN: "End Reason",
        UiLanguage.JA: "終了理由",
    },
    "경기 문맥": {
        UiLanguage.KO: "경기 문맥",
        UiLanguage.EN: "Match Context",
        UiLanguage.JA: "対戦コンテキスト",
    },
    "상태 종류": {
        UiLanguage.KO: "상태 종류",
        UiLanguage.EN: "Standing Kind",
        UiLanguage.JA: "状態種別",
    },
    "이전 티어": {
        UiLanguage.KO: "이전 티어",
        UiLanguage.EN: "Tier Before",
        UiLanguage.JA: "対戦前ティア",
    },
    "이전 단계": {
        UiLanguage.KO: "이전 단계",
        UiLanguage.EN: "Division Before",
        UiLanguage.JA: "対戦前ディビジョン",
    },
    "이후 티어": {
        UiLanguage.KO: "이후 티어",
        UiLanguage.EN: "Tier After",
        UiLanguage.JA: "対戦後ティア",
    },
    "이후 단계": {
        UiLanguage.KO: "이후 단계",
        UiLanguage.EN: "Division After",
        UiLanguage.JA: "対戦後ディビジョン",
    },
    "이전 레이팅": {
        UiLanguage.KO: "이전 레이팅",
        UiLanguage.EN: "Rating Before",
        UiLanguage.JA: "対戦前レート",
    },
    "이후 레이팅": {
        UiLanguage.KO: "이후 레이팅",
        UiLanguage.EN: "Rating After",
        UiLanguage.JA: "対戦後レート",
    },
    "이전 점수": {
        UiLanguage.KO: "이전 점수",
        UiLanguage.EN: "Points Before",
        UiLanguage.JA: "対戦前ポイント",
    },
    "이후 점수": {
        UiLanguage.KO: "이후 점수",
        UiLanguage.EN: "Points After",
        UiLanguage.JA: "対戦後ポイント",
    },
    "환경 버전": {
        UiLanguage.KO: "환경 버전",
        UiLanguage.EN: "Environment Version",
        UiLanguage.JA: "環境バージョン",
    },
    "클라이언트 버전": {
        UiLanguage.KO: "클라이언트 버전",
        UiLanguage.EN: "Client Version",
        UiLanguage.JA: "クライアントバージョン",
    },
    "삭제 시각": {
        UiLanguage.KO: "삭제 시각",
        UiLanguage.EN: "Deleted At",
        UiLanguage.JA: "削除時刻",
    },
    "동기화 충돌 해결": {
        UiLanguage.KO: "동기화 충돌 해결",
        UiLanguage.EN: "Resolve Sync Conflict",
        UiLanguage.JA: "同期の競合を解決",
    },
    "이 장치의 수정 내용과 서버 기록이 다릅니다.\n적용할 버전을 선택하거나 필드별로 고른 뒤 저장해 주세요.": {
        UiLanguage.KO: "이 장치의 수정 내용과 서버 기록이 다릅니다.\n적용할 버전을 선택하거나 필드별로 고른 뒤 저장해 주세요.",
        UiLanguage.EN: "Local changes on this device differ from the server record.\nChoose which version to apply or select values per field.",
        UiLanguage.JA: "この端末の変更内容とサーバーの記録が異なります。\n適用するバージョンを選択するか、項目ごとに選んで保存してください。",
    },
    "필드": {
        UiLanguage.KO: "필드",
        UiLanguage.EN: "Field",
        UiLanguage.JA: "項目",
    },
    "이 장치": {
        UiLanguage.KO: "이 장치",
        UiLanguage.EN: "This Device",
        UiLanguage.JA: "この端末",
    },
    "서버": {
        UiLanguage.KO: "서버",
        UiLanguage.EN: "Server",
        UiLanguage.JA: "サーバー",
    },
    "적용할 값": {
        UiLanguage.KO: "적용할 값",
        UiLanguage.EN: "Value to Apply",
        UiLanguage.JA: "適用する値",
    },
    "충돌 필드 비교": {
        UiLanguage.KO: "충돌 필드 비교",
        UiLanguage.EN: "Conflict field comparison",
        UiLanguage.JA: "競合項目の比較",
    },
    "최신 비교와 적용할 선택 내용을 확인했습니다": {
        UiLanguage.KO: "최신 비교와 적용할 선택 내용을 확인했습니다",
        UiLanguage.EN: "I have reviewed the latest comparison and selected values",
        UiLanguage.JA: "最新の比較と適用する選択内容を確認しました",
    },
    "서버 버전 사용": {
        UiLanguage.KO: "서버 버전 사용",
        UiLanguage.EN: "Use Server Version",
        UiLanguage.JA: "サーバー版を使用",
    },
    "이 장치 버전 사용": {
        UiLanguage.KO: "이 장치 버전 사용",
        UiLanguage.EN: "Use Device Version",
        UiLanguage.JA: "この端末版を使用",
    },
    "선택 내용 적용": {
        UiLanguage.KO: "선택 내용 적용",
        UiLanguage.EN: "Apply Selected Values",
        UiLanguage.JA: "選択内容を適用",
    },
    "나중에 해결": {
        UiLanguage.KO: "나중에 해결",
        UiLanguage.EN: "Resolve Later",
        UiLanguage.JA: "後で解決",
    },
    "서버에 이 기록이 없습니다. 서버 버전을 사용하면 이 장치의 기록도 삭제됩니다.": {
        UiLanguage.KO: "서버에 이 기록이 없습니다. 서버 버전을 사용하면 이 장치의 기록도 삭제됩니다.",
        UiLanguage.EN: "This record does not exist on the server. Using the server version will also delete it on this device.",
        UiLanguage.JA: "サーバーにこの記録がありません。サーバー版を使用するとこの端末の記録も削除されます。",
    },
    "{field_label}에 적용할 값": {
        UiLanguage.KO: "{field_label}에 적용할 값",
        UiLanguage.EN: "Value to apply for {field_label}",
        UiLanguage.JA: "{field_label}に適用する値",
    },
    "이전 선택: {value}": {
        UiLanguage.KO: "이전 선택: {value}",
        UiLanguage.EN: "Previous choice: {value}",
        UiLanguage.JA: "以前の選択: {value}",
    },
    "초안 버리고 닫기": {
        UiLanguage.KO: "초안 버리고 닫기",
        UiLanguage.EN: "Discard Draft & Close",
        UiLanguage.JA: "下書きを破棄して閉じる",
    },
    "저장된 충돌은 정리되었지만 이전 선택은 보존했습니다. 초안을 버리고 닫거나, 최신 비교를 확인한 뒤 다시 적용해 주세요.": {
        UiLanguage.KO: "저장된 충돌은 정리되었지만 이전 선택은 보존했습니다. 초안을 버리고 닫거나, 최신 비교를 확인한 뒤 다시 적용해 주세요.",
        UiLanguage.EN: "The stored conflict was cleared, but your previous choices were preserved. Discard the draft or review the latest comparison and apply again.",
        UiLanguage.JA: "保存された競合は解消されましたが、以前の選択は保持されています。下書きを破棄して閉じるか、最新の比較を確認して再適用してください。",
    },
    "서버 또는 이 장치의 기록이 변경되었습니다. 이전 선택은 보존했습니다. 초안을 버리고 닫거나, 최신 비교를 확인한 뒤 다시 적용해 주세요.": {
        UiLanguage.KO: "서버 또는 이 장치의 기록이 변경되었습니다. 이전 선택은 보존했습니다. 초안을 버리고 닫거나, 최신 비교를 확인한 뒤 다시 적용해 주세요.",
        UiLanguage.EN: "The server or local record has changed. Your previous choices were preserved. Discard the draft or review the latest comparison and apply again.",
        UiLanguage.JA: "サーバーまたはこの端末の記録が変更されました。以前の選択は保持されています。下書きを破棄して閉じるか、最新の比較を確認して再適用してください。",
    },
    "최신 서버 기록을 확인하고 적용하고 있습니다. 처리가 끝날 때까지 이 창을 닫을 수 없습니다.": {
        UiLanguage.KO: "최신 서버 기록을 확인하고 적용하고 있습니다. 처리가 끝날 때까지 이 창을 닫을 수 없습니다.",
        UiLanguage.EN: "Checking and applying the latest server record. This window cannot be closed until processing completes.",
        UiLanguage.JA: "最新のサーバー記録を確認して適用しています。処理が完了するまでこのウィンドウは閉じられません。",
    },
    "{message}\n선택 내용은 유지됩니다.": {
        UiLanguage.KO: "{message}\n선택 내용은 유지됩니다.",
        UiLanguage.EN: "{message}\nYour selections are preserved.",
        UiLanguage.JA: "{message}\n選択内容は保持されます。",
    },
    "계정 및 동기화": {
        UiLanguage.KO: "계정 및 동기화",
        UiLanguage.EN: "Account & Sync",
        UiLanguage.JA: "アカウントと同期",
    },
    "게임 기록은 항상 현재 프로필의 로컬 DB에 먼저 저장되며, 네트워크가 가능할 때 백그라운드에서 자동 업로드됩니다.": {
        UiLanguage.KO: "게임 기록은 항상 현재 프로필의 로컬 DB에 먼저 저장되며, 네트워크가 가능할 때 백그라운드에서 자동 업로드됩니다.",
        UiLanguage.EN: "Match records are always saved to the current profile's local DB first and uploaded automatically in the background when online.",
        UiLanguage.JA: "対戦記録は常に現在のプロファイルのローカルDBにまず保存され、ネットワーク接続時にバックグラウンドで自動アップロードされます。",
    },
    # ----- 동기화 상태 (SyncStatus.display_text) -----
    "동기화 중 · {count}건 대기": {
        UiLanguage.KO: "동기화 중 · {count}건 대기",
        UiLanguage.EN: "Syncing · {count} pending",
        UiLanguage.JA: "同期中 · {count}件待機",
    },
    "충돌 {count}건 · 확인 필요": {
        UiLanguage.KO: "충돌 {count}건 · 확인 필요",
        UiLanguage.EN: "{count} conflict(s) · Action required",
        UiLanguage.JA: "競合 {count}件 · 確認が必要",
    },
    "동기화 실패 · {count}건 확인 필요": {
        UiLanguage.KO: "동기화 실패 · {count}건 확인 필요",
        UiLanguage.EN: "Sync failed · {count} item(s) need attention",
        UiLanguage.JA: "同期失敗 · {count}件の確認が必要",
    },
    "오프라인 · {count}건 업로드 대기": {
        UiLanguage.KO: "오프라인 · {count}건 업로드 대기",
        UiLanguage.EN: "Offline · {count} pending upload",
        UiLanguage.JA: "オフライン · {count}件アップロード待機",
    },
    "재로그인 필요 · {count}건 업로드 대기": {
        UiLanguage.KO: "재로그인 필요 · {count}건 업로드 대기",
        UiLanguage.EN: "Re-login required · {count} pending upload",
        UiLanguage.JA: "再ログインが必要 · {count}件アップロード待機",
    },
    "{count}건 업로드 대기": {
        UiLanguage.KO: "{count}건 업로드 대기",
        UiLanguage.EN: "{count} pending upload",
        UiLanguage.JA: "{count}件アップロード待機",
    },
    "동기화됨": {
        UiLanguage.KO: "동기화됨",
        UiLanguage.EN: "Synced",
        UiLanguage.JA: "同期済み",
    },
    "로컬 저장": {
        UiLanguage.KO: "로컬 저장",
        UiLanguage.EN: "Saved Locally",
        UiLanguage.JA: "ローカル保存",
    },
    "게스트": {
        UiLanguage.KO: "게스트",
        UiLanguage.EN: "Guest",
        UiLanguage.JA: "ゲスト",
    },
    "게스트 · {sync_text}": {
        UiLanguage.KO: "게스트 · {sync_text}",
        UiLanguage.EN: "Guest · {sync_text}",
        UiLanguage.JA: "ゲスト · {sync_text}",
    },
    "로그인됨": {
        UiLanguage.KO: "로그인됨",
        UiLanguage.EN: "Logged In",
        UiLanguage.JA: "ログイン中",
    },
    "오프라인 · 저장된 로컬 계정 사용 중": {
        UiLanguage.KO: "오프라인 · 저장된 로컬 계정 사용 중",
        UiLanguage.EN: "Offline · Using saved local account",
        UiLanguage.JA: "オフライン · 保存されたローカルアカウントを使用中",
    },
    "재로그인 필요 · 로컬 기록은 유지됨": {
        UiLanguage.KO: "재로그인 필요 · 로컬 기록은 유지됨",
        UiLanguage.EN: "Re-login required · Local records preserved",
        UiLanguage.JA: "再ログインが必要 · ローカル記録は保持",
    },
    "OS 보안 저장소 확인 필요 · 로컬 기록은 유지됨": {
        UiLanguage.KO: "OS 보안 저장소 확인 필요 · 로컬 기록은 유지됨",
        UiLanguage.EN: "Check OS credential store · Local records preserved",
        UiLanguage.JA: "OS資格情報ストアの確認が必要 · ローカル記録は保持",
    },
    "로컬 계정 사용 중": {
        UiLanguage.KO: "로컬 계정 사용 중",
        UiLanguage.EN: "Using local account",
        UiLanguage.JA: "ローカルアカウントを使用中",
    },
    # ----- 업데이트 다이얼로그 (UpdateDialog & UpdateController) -----
    "앱 업데이트": {
        UiLanguage.KO: "앱 업데이트",
        UiLanguage.EN: "App Update",
        UiLanguage.JA: "アプリのアップデート",
    },
    "새 버전({target_version})을 설치할 수 있습니다.": {
        UiLanguage.KO: "새 버전({target_version})을 설치할 수 있습니다.",
        UiLanguage.EN: "A new version ({target_version}) is available to install.",
        UiLanguage.JA: "新しいバージョン({target_version})をインストールできます。",
    },
    "현재 버전 {current_version} → 업데이트 버전 {target_version}\n설치를 시작하면 파일을 검증한 뒤 앱을 닫고 업데이트합니다.": {
        UiLanguage.KO: "현재 버전 {current_version} → 업데이트 버전 {target_version}\n설치를 시작하면 파일을 검증한 뒤 앱을 닫고 업데이트합니다.",
        UiLanguage.EN: "Current {current_version} → New {target_version}\nStarting the install will verify the package, close the app, and update.",
        UiLanguage.JA: "現在のバージョン {current_version} → 更新バージョン {target_version}\nインストールを開始するとファイルを検証した後、アプリを閉じて更新します。",
    },
    "업데이트 다운로드 진행률": {
        UiLanguage.KO: "업데이트 다운로드 진행률",
        UiLanguage.EN: "Update download progress",
        UiLanguage.JA: "アップデートのダウンロード進捗",
    },
    "지금 업데이트": {
        UiLanguage.KO: "지금 업데이트",
        UiLanguage.EN: "Update Now",
        UiLanguage.JA: "今すぐアップデート",
    },
    "나중에": {
        UiLanguage.KO: "나중에",
        UiLanguage.EN: "Later",
        UiLanguage.JA: "後で",
    },
    "업데이트 파일을 내려받고 검증하고 있습니다...": {
        UiLanguage.KO: "업데이트 파일을 내려받고 검증하고 있습니다...",
        UiLanguage.EN: "Downloading and verifying update files...",
        UiLanguage.JA: "アップデートファイルをダウンロードして検証しています...",
    },
    "진행 중인 동기화를 정리하고 설치 프로그램을 시작하고 있습니다...": {
        UiLanguage.KO: "진행 중인 동기화를 정리하고 설치 프로그램을 시작하고 있습니다...",
        UiLanguage.EN: "Finishing active sync and launching the installer...",
        UiLanguage.JA: "進行中の同期を整理してインストーラーを起動しています...",
    },
    "다시 시도": {
        UiLanguage.KO: "다시 시도",
        UiLanguage.EN: "Retry",
        UiLanguage.JA: "再試行",
    },
    "수동 업데이트": {
        UiLanguage.KO: "수동 업데이트",
        UiLanguage.EN: "Manual Update",
        UiLanguage.JA: "手動アップデート",
    },
    "자동 업데이트는 설치된 Windows 앱에서만 지원합니다. 다른 환경에서는 공식 배포 페이지에서 설치 파일을 받아 수동으로 업데이트해 주세요.": {
        UiLanguage.KO: "자동 업데이트는 설치된 Windows 앱에서만 지원합니다. 다른 환경에서는 공식 배포 페이지에서 설치 파일을 받아 수동으로 업데이트해 주세요.",
        UiLanguage.EN: "Automatic updates are available only in the installed Windows app. On other builds, download the latest package from the official release page and update manually.",
        UiLanguage.JA: "自動更新はWindowsのインストール版のみ対応しています。それ以外では公式配布ページから最新版をダウンロードし、手動で更新してください。",
    },
    "업데이트 확인 실패": {
        UiLanguage.KO: "업데이트 확인 실패",
        UiLanguage.EN: "Update Check Failed",
        UiLanguage.JA: "アップデート確認失敗",
    },
    "최신 버전을 사용 중입니다.": {
        UiLanguage.KO: "최신 버전을 사용 중입니다.",
        UiLanguage.EN: "You are using the latest version.",
        UiLanguage.JA: "最新バージョンを使用中です。",
    },
    # ----- 모드 관리 / 관리자 창 (admin_window.py) -----
    "관리자 — 덱·금제 버전": {
        UiLanguage.KO: "관리자 — 덱·금제 버전",
        UiLanguage.EN: "Admin — Decks & Banlist Versions",
        UiLanguage.JA: "管理者 — デッキ・リミットレギュレーション",
    },
    "Gist에서 덱 새로고침": {
        UiLanguage.KO: "Gist에서 덱 새로고침",
        UiLanguage.EN: "Refresh Decks from Gist",
        UiLanguage.JA: "Gistからデッキを更新",
    },
    "새 덱 이름 (Enter로 추가)": {
        UiLanguage.KO: "새 덱 이름 (Enter로 추가)",
        UiLanguage.EN: "New deck name (Enter to add)",
        UiLanguage.JA: "新しいデッキ名 (Enterで追加)",
    },
    "추가": {
        UiLanguage.KO: "추가",
        UiLanguage.EN: "Add",
        UiLanguage.JA: "追加",
    },
    "금제 버전": {
        UiLanguage.KO: "금제 버전",
        UiLanguage.EN: "Banlist Versions",
        UiLanguage.JA: "リミットレギュレーション",
    },
    "이름 (예: 2026.04 금제)": {
        UiLanguage.KO: "이름 (예: 2026.04 금제)",
        UiLanguage.EN: "Name (e.g. 2026.04 Banlist)",
        UiLanguage.JA: "名前 (例: 2026.04 リミット)",
    },
    "신규 등록": {
        UiLanguage.KO: "신규 등록",
        UiLanguage.EN: "Register New",
        UiLanguage.JA: "新規登録",
    },
    "선택 수정": {
        UiLanguage.KO: "선택 수정",
        UiLanguage.EN: "Update Selected",
        UiLanguage.JA: "選択項目を更新",
    },
    "선택 삭제": {
        UiLanguage.KO: "선택 삭제",
        UiLanguage.EN: "Delete Selected",
        UiLanguage.JA: "選択項目を削除",
    },
    "버전": {
        UiLanguage.KO: "버전",
        UiLanguage.EN: "Version",
        UiLanguage.JA: "バージョン",
    },
    "적용 시작일": {
        UiLanguage.KO: "적용 시작일",
        UiLanguage.EN: "Start Date",
        UiLanguage.JA: "適用開始日",
    },
    "경기 모드 관리": {
        UiLanguage.KO: "경기 모드 관리",
        UiLanguage.EN: "Manage Match Modes",
        UiLanguage.JA: "対戦モード管理",
    },
    "표시 이름": {
        UiLanguage.KO: "표시 이름",
        UiLanguage.EN: "Display Name",
        UiLanguage.JA: "表示名",
    },
    "종류": {
        UiLanguage.KO: "종류",
        UiLanguage.EN: "Type",
        UiLanguage.JA: "種別",
    },
    "정렬": {
        UiLanguage.KO: "정렬",
        UiLanguage.EN: "Order",
        UiLanguage.JA: "順序",
    },
    "활성": {
        UiLanguage.KO: "활성",
        UiLanguage.EN: "Active",
        UiLanguage.JA: "有効",
    },
    "시즌": {
        UiLanguage.KO: "시즌",
        UiLanguage.EN: "Season",
        UiLanguage.JA: "シーズン",
    },
    "점수 이벤트": {
        UiLanguage.KO: "점수 이벤트",
        UiLanguage.EN: "Point Event",
        UiLanguage.JA: "ポイントイベント",
    },
    "예: DC컵, 월드 챔피언십 예선": {
        UiLanguage.KO: "예: DC컵, 월드 챔피언십 예선",
        UiLanguage.EN: "e.g. Duelist Cup, WCS Qualifier",
        UiLanguage.JA: "例: DCカップ、WCS予選",
    },
    "예: 2026-04 (선택)": {
        UiLanguage.KO: "예: 2026-04 (선택)",
        UiLanguage.EN: "e.g. 2026-04 (optional)",
        UiLanguage.JA: "例: 2026-04 (任意)",
    },
    "시즌 (선택)": {
        UiLanguage.KO: "시즌 (선택)",
        UiLanguage.EN: "Season (optional)",
        UiLanguage.JA: "シーズン (任意)",
    },
    "기록 화면의 모드 칩에 노출": {
        UiLanguage.KO: "기록 화면의 모드 칩에 노출",
        UiLanguage.EN: "Show in mode chips on the Record screen",
        UiLanguage.JA: "記録画面のモードチップに表示",
    },
    "선택 모드를 수정용으로 불러옴": {
        UiLanguage.KO: "선택 모드를 수정용으로 불러옴",
        UiLanguage.EN: "Load Selected Mode for Editing",
        UiLanguage.JA: "選択したモードを編集用に読み込む",
    },
    # ----- 앱 시작 / 라우터 알림 -----
    "MDLogger 실행 중": {
        UiLanguage.KO: "MDLogger 실행 중",
        UiLanguage.EN: "MDLogger Already Running",
        UiLanguage.JA: "MDLogger 起動中",
    },
    "이미 실행 중이거나 업데이트가 진행 중입니다.": {
        UiLanguage.KO: "이미 실행 중이거나 업데이트가 진행 중입니다.",
        UiLanguage.EN: "MDLogger is already running or an update is in progress.",
        UiLanguage.JA: "MDLoggerはすでに起動しているか、更新中です。",
    },
    "이 데이터 폴더를 사용하는 앱이 이미 실행 중입니다.": {
        UiLanguage.KO: "이 데이터 폴더를 사용하는 앱이 이미 실행 중입니다.",
        UiLanguage.EN: "Another instance using this data folder is already running.",
        UiLanguage.JA: "このデータフォルダーを使っている別のMDLoggerがすでに起動しています。",
    },
    "MDLogger 시작 실패": {
        UiLanguage.KO: "MDLogger 시작 실패",
        UiLanguage.EN: "Could Not Start MDLogger",
        UiLanguage.JA: "MDLoggerを起動できませんでした",
    },
    "MDLogger가 이미 실행 중이거나 업데이트 중인지 확인하지 못했습니다. 다른 MDLogger 창을 닫고 업데이트가 끝난 뒤 다시 시도해 주세요.": {
        UiLanguage.KO: "MDLogger가 이미 실행 중이거나 업데이트 중인지 확인하지 못했습니다. 다른 MDLogger 창을 닫고 업데이트가 끝난 뒤 다시 시도해 주세요.",
        UiLanguage.EN: "MDLogger could not check whether another copy or an update is running. Close any running copies of MDLogger, wait for any update to finish, and try again.",
        UiLanguage.JA: "MDLoggerが起動中か、更新中かを確認できませんでした。起動中のMDLoggerを終了し、更新が終わってからもう一度お試しください。",
    },
    "데이터 폴더를 사용할 수 없습니다. 저장 공간과 폴더 접근 권한을 확인해 주세요.": {
        UiLanguage.KO: "데이터 폴더를 사용할 수 없습니다. 저장 공간과 폴더 접근 권한을 확인해 주세요.",
        UiLanguage.EN: "MDLogger could not access the data folder. Check that you have enough disk space and permission to write to the folder.",
        UiLanguage.JA: "データフォルダーを使用できませんでした。空き容量とフォルダーへの書き込み権限を確認してください。",
    },
    "기본 설정으로 복구": {
        UiLanguage.KO: "기본 설정으로 복구",
        UiLanguage.EN: "Restored Default Settings",
        UiLanguage.JA: "初期設定に復元",
    },
    "이 설치의 앱 데이터를 초기화했습니다.": {
        UiLanguage.KO: "이 설치의 앱 데이터를 초기화했습니다.",
        UiLanguage.EN: "The app's local data on this device has been reset.",
        UiLanguage.JA: "この端末のアプリデータを初期化しました。",
    },
    "이 설치의 앱 데이터를 초기화했습니다. 기본 표시 언어는 앱을 다시 실행하면 적용됩니다.": {
        UiLanguage.KO: "이 설치의 앱 데이터를 초기화했습니다. 기본 표시 언어는 앱을 다시 실행하면 적용됩니다.",
        UiLanguage.EN: "The app's local data on this device has been reset. The display language will return to Korean the next time you start MDLogger.",
        UiLanguage.JA: "この端末のアプリデータを初期化しました。次回の起動時から表示言語は初期設定の韓国語に戻ります。",
    },
    # ----- 추가 데스크톱 UI 문구 (전체 위젯·다이얼로그·컨트롤러 전수 반영) -----
    "전적 입력": {
        UiLanguage.KO: "전적 입력",
        UiLanguage.EN: "Record Match",
        UiLanguage.JA: "戦績入力",
    },
    "게스트 · 로컬 저장": {
        UiLanguage.KO: "게스트 · 로컬 저장",
        UiLanguage.EN: "Guest · Saved Locally",
        UiLanguage.JA: "ゲスト · ローカル保存",
    },
    "오늘 전적  0승 0패": {
        UiLanguage.KO: "오늘 전적  0승 0패",
        UiLanguage.EN: "Today  0W 0L",
        UiLanguage.JA: "本日の戦績  0勝 0敗",
    },
    "기록할 경기 모드 선택": {
        UiLanguage.KO: "기록할 경기 모드 선택",
        UiLanguage.EN: "Select match mode to record",
        UiLanguage.JA: "記録する対戦モードを選択",
    },
    "오늘  {wins}승 {losses}패": {
        UiLanguage.KO: "오늘  {wins}승 {losses}패",
        UiLanguage.EN: "Today  {wins}W {losses}L",
        UiLanguage.JA: "本日  {wins}勝 {losses}敗",
    },
    "  ·  {total}전  승률 {winrate:.0f}%": {
        UiLanguage.KO: "  ·  {total}전  승률 {winrate:.0f}%",
        UiLanguage.EN: "  ·  {total}G  Win Rate {winrate:.0f}%",
        UiLanguage.JA: "  ·  {total}戦  勝率 {winrate:.0f}%",
    },
    "전적 입력 취소": {
        UiLanguage.KO: "전적 입력 취소",
        UiLanguage.EN: "Cancel match entry",
        UiLanguage.JA: "戦績入力をキャンセル",
    },
    "승/패를 선택하세요": {
        UiLanguage.KO: "승/패를 선택하세요",
        UiLanguage.EN: "Select Win or Loss",
        UiLanguage.JA: "勝敗を選択してください",
    },
    "확인": {
        UiLanguage.KO: "확인",
        UiLanguage.EN: "Confirm",
        UiLanguage.JA: "確認",
    },
    "입력값을 확인하세요": {
        UiLanguage.KO: "입력값을 확인하세요",
        UiLanguage.EN: "Please check your input.",
        UiLanguage.JA: "入力内容を確認してください",
    },
    "경기 후 (직접 선택)": {
        UiLanguage.KO: "경기 후 (직접 선택)",
        UiLanguage.EN: "After (Manual Select)",
        UiLanguage.JA: "対戦後 (直接選択)",
    },
    "내 덱 (검색/선택)": {
        UiLanguage.KO: "내 덱 (검색/선택)",
        UiLanguage.EN: "My Deck (Search/Select)",
        UiLanguage.JA: "自分のデッキ (検索/選択)",
    },
    "상대 덱 (검색/선택)": {
        UiLanguage.KO: "상대 덱 (검색/선택)",
        UiLanguage.EN: "Opponent Deck (Search/Select)",
        UiLanguage.JA: "相手のデッキ (検索/選択)",
    },
    "예: 15000": {
        UiLanguage.KO: "예: 15000",
        UiLanguage.EN: "e.g. 15000",
        UiLanguage.JA: "例: 15000",
    },
    "예: 1000 (부호 없이)": {
        UiLanguage.KO: "예: 1000 (부호 없이)",
        UiLanguage.EN: "e.g. 1000 (unsigned)",
        UiLanguage.JA: "例: 1000 (符号なし)",
    },
    "예: 16000": {
        UiLanguage.KO: "예: 16000",
        UiLanguage.EN: "e.g. 16000",
        UiLanguage.JA: "例: 16000",
    },
    "{after}점": {
        UiLanguage.KO: "{after}점",
        UiLanguage.EN: "{after} pts",
        UiLanguage.JA: "{after} pt",
    },
    "예: 1500.0": {
        UiLanguage.KO: "예: 1500.0",
        UiLanguage.EN: "e.g. 1500.0",
        UiLanguage.JA: "例: 1500.0",
    },
    "예: 7.5 (부호 없이)": {
        UiLanguage.KO: "예: 7.5 (부호 없이)",
        UiLanguage.EN: "e.g. 7.5 (unsigned)",
        UiLanguage.JA: "例: 7.5 (符号なし)",
    },
    "예: 1507.5": {
        UiLanguage.KO: "예: 1507.5",
        UiLanguage.EN: "e.g. 1507.5",
        UiLanguage.JA: "例: 1507.5",
    },
    "경기 전 점수는 0 이상의 정수여야 합니다": {
        UiLanguage.KO: "경기 전 점수는 0 이상의 정수여야 합니다",
        UiLanguage.EN: "Points before match must be a non-negative integer.",
        UiLanguage.JA: "対戦前ポイントは0以上の整数である必要があります",
    },
    "경기 후 점수는 0 이상의 정수여야 합니다": {
        UiLanguage.KO: "경기 후 점수는 0 이상의 정수여야 합니다",
        UiLanguage.EN: "Points after match must be a non-negative integer.",
        UiLanguage.JA: "対戦後ポイントは0以上の整数である必要があります",
    },
    "점수 변동폭은 0 이상의 정수여야 합니다": {
        UiLanguage.KO: "점수 변동폭은 0 이상의 정수여야 합니다",
        UiLanguage.EN: "Point delta must be a non-negative integer.",
        UiLanguage.JA: "ポイント増減は0以上の整数である必要があります",
    },
    "계산된 경기 후 점수가 0보다 작습니다": {
        UiLanguage.KO: "계산된 경기 후 점수가 0보다 작습니다",
        UiLanguage.EN: "Calculated points after match cannot be negative.",
        UiLanguage.JA: "計算された対戦後ポイントが0未満です",
    },
    "경기 전 레이팅은 숫자여야 합니다": {
        UiLanguage.KO: "경기 전 레이팅은 숫자여야 합니다",
        UiLanguage.EN: "Rating before match must be a number.",
        UiLanguage.JA: "対戦前レートは数値である必要があります",
    },
    "경기 전 레이팅은 0 이상이어야 합니다": {
        UiLanguage.KO: "경기 전 레이팅은 0 이상이어야 합니다",
        UiLanguage.EN: "Rating before match must be 0 or greater.",
        UiLanguage.JA: "対戦前レートは0以上である必要があります",
    },
    "경기 후 레이팅은 숫자여야 합니다": {
        UiLanguage.KO: "경기 후 레이팅은 숫자여야 합니다",
        UiLanguage.EN: "Rating after match must be a number.",
        UiLanguage.JA: "対戦後レートは数値である必要があります",
    },
    "경기 후 레이팅은 0 이상이어야 합니다": {
        UiLanguage.KO: "경기 후 레이팅은 0 이상이어야 합니다",
        UiLanguage.EN: "Rating after match must be 0 or greater.",
        UiLanguage.JA: "対戦後レートは0以上である必要があります",
    },
    "레이팅 변동폭은 숫자여야 합니다": {
        UiLanguage.KO: "레이팅 변동폭은 숫자여야 합니다",
        UiLanguage.EN: "Rating delta must be a number.",
        UiLanguage.JA: "レート増減は数値である必要があります",
    },
    "레이팅 변동폭은 0 이상이어야 합니다": {
        UiLanguage.KO: "레이팅 변동폭은 0 이상이어야 합니다",
        UiLanguage.EN: "Rating delta must be 0 or greater.",
        UiLanguage.JA: "レート増減は0以上である必要があります",
    },
    "계산된 경기 후 레이팅이 0보다 작습니다": {
        UiLanguage.KO: "계산된 경기 후 레이팅이 0보다 작습니다",
        UiLanguage.EN: "Calculated rating after match cannot be negative.",
        UiLanguage.JA: "計算された対戦後レートが0未満です",
    },
    "알 수 없는 모드 상태 종류: {kind}": {
        UiLanguage.KO: "알 수 없는 모드 상태 종류: {kind}",
        UiLanguage.EN: "Unknown standing kind: {kind}",
        UiLanguage.JA: "不明なモード状態種別: {kind}",
    },
    "기록 편집": {
        UiLanguage.KO: "기록 편집",
        UiLanguage.EN: "Edit Record",
        UiLanguage.JA: "記録の編集",
    },
    "알 수 없음": {
        UiLanguage.KO: "알 수 없음",
        UiLanguage.EN: "Unknown",
        UiLanguage.JA: "不明",
    },
    "가장 최근 기록을 삭제할까요?\n\n{summary}": {
        UiLanguage.KO: "가장 최근 기록을 삭제할까요?\n\n{summary}",
        UiLanguage.EN: "Delete the most recent record?\n\n{summary}",
        UiLanguage.JA: "最新の記録を削除しますか？\n\n{summary}",
    },
    "{after} 유지": {
        UiLanguage.KO: "{after} 유지",
        UiLanguage.EN: "{after} (Hold)",
        UiLanguage.JA: "{after} 維持",
    },
    "레이팅 {rating}": {
        UiLanguage.KO: "레이팅 {rating}",
        UiLanguage.EN: "Rating {rating}",
        UiLanguage.JA: "レート {rating}",
    },
    "{score}점": {
        UiLanguage.KO: "{score}점",
        UiLanguage.EN: "{score} pts",
        UiLanguage.JA: "{score} pt",
    },
    "인증됨": {
        UiLanguage.KO: "인증됨",
        UiLanguage.EN: "Authenticated",
        UiLanguage.JA: "認証済み",
    },
    "오프라인": {
        UiLanguage.KO: "오프라인",
        UiLanguage.EN: "Offline",
        UiLanguage.JA: "オフライン",
    },
    "재로그인 필요": {
        UiLanguage.KO: "재로그인 필요",
        UiLanguage.EN: "Re-login Required",
        UiLanguage.JA: "再ログインが必要",
    },
    "보안 저장소 확인 필요": {
        UiLanguage.KO: "보안 저장소 확인 필요",
        UiLanguage.EN: "Check Credential Store",
        UiLanguage.JA: "資格情報ストアの確認が必要",
    },
    "로컬 사용": {
        UiLanguage.KO: "로컬 사용",
        UiLanguage.EN: "Local Mode",
        UiLanguage.JA: "ローカル使用",
    },
    "{display_name} · {state_label} · 로컬 저장": {
        UiLanguage.KO: "{display_name} · {state_label} · 로컬 저장",
        UiLanguage.EN: "{display_name} · {state_label} · Saved Locally",
        UiLanguage.JA: "{display_name} · {state_label} · ローカル保存",
    },
    "모드": {
        UiLanguage.KO: "모드",
        UiLanguage.EN: "Mode",
        UiLanguage.JA: "モード",
    },
    "기록 관리": {
        UiLanguage.KO: "기록 관리",
        UiLanguage.EN: "Manage Records",
        UiLanguage.JA: "記録管理",
    },
    "총 전적": {
        UiLanguage.KO: "총 전적",
        UiLanguage.EN: "Total Record",
        UiLanguage.JA: "総戦績",
    },
    "전체 승률": {
        UiLanguage.KO: "전체 승률",
        UiLanguage.EN: "Overall Win Rate",
        UiLanguage.JA: "全体勝率",
    },
    "평균 소요 턴": {
        UiLanguage.KO: "평균 소요 턴",
        UiLanguage.EN: "Avg Turns",
        UiLanguage.JA: "平均ターン数",
    },
    "선택 해제": {
        UiLanguage.KO: "선택 해제",
        UiLanguage.EN: "Clear selection",
        UiLanguage.JA: "選択を解除",
    },
    "상대 덱별 매치업": {
        UiLanguage.KO: "상대 덱별 매치업",
        UiLanguage.EN: "Matchups by Opponent Deck",
        UiLanguage.JA: "相手デッキ別マッチアップ",
    },
    "판수": {
        UiLanguage.KO: "판수",
        UiLanguage.EN: "Games",
        UiLanguage.JA: "対戦数",
    },
    "이 조건에 해당하는 기록이 없습니다.": {
        UiLanguage.KO: "이 조건에 해당하는 기록이 없습니다.",
        UiLanguage.EN: "No records match this filter.",
        UiLanguage.JA: "この条件に一致する記録はありません。",
    },
    "전체 기록 CSV 내보내기": {
        UiLanguage.KO: "전체 기록 CSV 내보내기",
        UiLanguage.EN: "Export All Games to CSV",
        UiLanguage.JA: "全記録をCSVで出力",
    },
    "전체 기록 XLSX 내보내기": {
        UiLanguage.KO: "전체 기록 XLSX 내보내기",
        UiLanguage.EN: "Export All Games to XLSX",
        UiLanguage.JA: "全記録をXLSXで出力",
    },
    "휴대용 아카이브 내보내기": {
        UiLanguage.KO: "휴대용 아카이브 내보내기",
        UiLanguage.EN: "Export Portable Archive",
        UiLanguage.JA: "ポータブルアーカイブをエクスポート",
    },
    "휴대용 아카이브 가져오기": {
        UiLanguage.KO: "휴대용 아카이브 가져오기",
        UiLanguage.EN: "Import Portable Archive",
        UiLanguage.JA: "ポータブルアーカイブをインポート",
    },
    "점수 시계열": {
        UiLanguage.KO: "점수 시계열",
        UiLanguage.EN: "Standing Progression",
        UiLanguage.JA: "推移チャート",
    },
    "아직 기록이 없습니다.\n메인 화면에서 첫 듀얼 결과를 저장하면 추세가 표시됩니다.": {
        UiLanguage.KO: "아직 기록이 없습니다.\n메인 화면에서 첫 듀얼 결과를 저장하면 추세가 표시됩니다.",
        UiLanguage.EN: "No records yet.\nSave your first duel result on the main screen to view the trend.",
        UiLanguage.JA: "まだ記録がありません。\nメイン画面で最初のデュエル結果を保存すると推移が表示されます。",
    },
    "상태": {
        UiLanguage.KO: "상태",
        UiLanguage.EN: "Standing",
        UiLanguage.JA: "状態",
    },
    "기록이 없습니다.\n메인 화면에서 첫 듀얼 결과를 저장하면 여기에 표시됩니다.": {
        UiLanguage.KO: "기록이 없습니다.\n메인 화면에서 첫 듀얼 결과를 저장하면 여기에 표시됩니다.",
        UiLanguage.EN: "No records yet.\nSave your first duel result on the main screen to see it here.",
        UiLanguage.JA: "記録がありません。\nメイン画面で最初のデュエル結果を保存するとここに表示されます。",
    },
    "편집": {
        UiLanguage.KO: "편집",
        UiLanguage.EN: "Edit",
        UiLanguage.JA: "編集",
    },
    "새로고침": {
        UiLanguage.KO: "새로고침",
        UiLanguage.EN: "Refresh",
        UiLanguage.JA: "更新",
    },
    "편집할 기록을 먼저 선택하세요": {
        UiLanguage.KO: "편집할 기록을 먼저 선택하세요",
        UiLanguage.EN: "Select a record to edit first",
        UiLanguage.JA: "編集する記録を先に選択してください",
    },
    "삭제할 기록을 먼저 선택하세요": {
        UiLanguage.KO: "삭제할 기록을 먼저 선택하세요",
        UiLanguage.EN: "Select a record to delete first",
        UiLanguage.JA: "削除する記録を先に選択してください",
    },
    "누적 점수": {
        UiLanguage.KO: "누적 점수",
        UiLanguage.EN: "Cumulative Points",
        UiLanguage.JA: "累積ポイント",
    },
    "{total}판 {wins}승 {losses}패": {
        UiLanguage.KO: "{total}판 {wins}승 {losses}패",
        UiLanguage.EN: "{total}G {wins}W {losses}L",
        UiLanguage.JA: "{total}戦 {wins}勝 {losses}敗",
    },
    "추세": {
        UiLanguage.KO: "추세",
        UiLanguage.EN: "Trend",
        UiLanguage.JA: "推移",
    },
    "전체에서는 그래프를 표시하지 않습니다.\n모드를 선택하면 추세가 표시됩니다.": {
        UiLanguage.KO: "전체에서는 그래프를 표시하지 않습니다.\n모드를 선택하면 추세가 표시됩니다.",
        UiLanguage.EN: "Charts are not shown in 'All' view.\nSelect a mode to view the trend.",
        UiLanguage.JA: "「すべて」表示ではグラフを表示しません。\nモードを選択すると推移が表示されます。",
    },
    "랭크 진행": {
        UiLanguage.KO: "랭크 진행",
        UiLanguage.EN: "Rank Progression",
        UiLanguage.JA: "ランク推移",
    },
    "점수 {score}": {
        UiLanguage.KO: "점수 {score}",
        UiLanguage.EN: "Points {score}",
        UiLanguage.JA: "ポイント {score}",
    },
    "기록이 {count}개뿐이라 추세를 표시하지 않습니다.\n최근 {latest}": {
        UiLanguage.KO: "기록이 {count}개뿐이라 추세를 표시하지 않습니다.\n최근 {latest}",
        UiLanguage.EN: "Need more than {count} record(s) to plot a trend.\nLatest: {latest}",
        UiLanguage.JA: "記録が{count}件のみのため推移を表示しません。\n最新: {latest}",
    },
    "편집할 행을 먼저 선택하세요.": {
        UiLanguage.KO: "편집할 행을 먼저 선택하세요.",
        UiLanguage.EN: "Please select a row to edit first.",
        UiLanguage.JA: "編集する行を先に選択してください。",
    },
    "삭제할 행을 먼저 선택하세요.": {
        UiLanguage.KO: "삭제할 행을 먼저 선택하세요.",
        UiLanguage.EN: "Please select a row to delete first.",
        UiLanguage.JA: "削除する行を先に選択してください。",
    },
    "기록 삭제": {
        UiLanguage.KO: "기록 삭제",
        UiLanguage.EN: "Delete Record",
        UiLanguage.JA: "記録の削除",
    },
    "다음 기록을 삭제할까요?\n\n{summary}": {
        UiLanguage.KO: "다음 기록을 삭제할까요?\n\n{summary}",
        UiLanguage.EN: "Delete the following record?\n\n{summary}",
        UiLanguage.JA: "次の記録を削除しますか？\n\n{summary}",
    },
    "{label}로 내보내기": {
        UiLanguage.KO: "{label}로 내보내기",
        UiLanguage.EN: "Export to {label}",
        UiLanguage.JA: "{label}にエクスポート",
    },
    "{label} 내보내기 실패": {
        UiLanguage.KO: "{label} 내보내기 실패",
        UiLanguage.EN: "{label} Export Failed",
        UiLanguage.JA: "{label} エクスポート失敗",
    },
    "파일을 저장하지 못했습니다.\n\n{exc}": {
        UiLanguage.KO: "파일을 저장하지 못했습니다.\n\n{exc}",
        UiLanguage.EN: "Failed to save file.\n\n{exc}",
        UiLanguage.JA: "ファイルを保存できませんでした。\n\n{exc}",
    },
    "{label} 저장 완료:\n{path}": {
        UiLanguage.KO: "{label} 저장 완료:\n{path}",
        UiLanguage.EN: "Saved {label}:\n{path}",
        UiLanguage.JA: "{label} 保存完了:\n{path}",
    },
    "휴대용 아카이브를 저장할 폴더 선택": {
        UiLanguage.KO: "휴대용 아카이브를 저장할 폴더 선택",
        UiLanguage.EN: "Select Folder to Save Portable Archive",
        UiLanguage.JA: "ポータブルアーカイブを保存するフォルダを選択",
    },
    "아카이브 폴더 이름": {
        UiLanguage.KO: "아카이브 폴더 이름",
        UiLanguage.EN: "Archive Folder Name",
        UiLanguage.JA: "アーカイブフォルダ名",
    },
    "휴대용 아카이브 내보내기 실패": {
        UiLanguage.KO: "휴대용 아카이브 내보내기 실패",
        UiLanguage.EN: "Portable Archive Export Failed",
        UiLanguage.JA: "ポータブルアーカイブのエクスポート失敗",
    },
    "아카이브를 만들지 못했습니다.\n\n{exc}": {
        UiLanguage.KO: "아카이브를 만들지 못했습니다.\n\n{exc}",
        UiLanguage.EN: "Failed to create archive.\n\n{exc}",
        UiLanguage.JA: "アーカイブを作成できませんでした。\n\n{exc}",
    },
    "휴대용 아카이브 저장 완료:\n{target}": {
        UiLanguage.KO: "휴대용 아카이브 저장 완료:\n{target}",
        UiLanguage.EN: "Portable archive saved:\n{target}",
        UiLanguage.JA: "ポータブルアーカイブ保存完了:\n{target}",
    },
    "아카이브를 읽지 못했습니다.\n\n{exc}": {
        UiLanguage.KO: "아카이브를 읽지 못했습니다.\n\n{exc}",
        UiLanguage.EN: "Failed to read archive.\n\n{exc}",
        UiLanguage.JA: "アーカイブを読み込めませんでした。\n\n{exc}",
    },
    "가져오기 실패": {
        UiLanguage.KO: "가져오기 실패",
        UiLanguage.EN: "Import Failed",
        UiLanguage.JA: "インポート失敗",
    },
    "기록을 가져오지 못했습니다.\n\n{exc}": {
        UiLanguage.KO: "기록을 가져오지 못했습니다.\n\n{exc}",
        UiLanguage.EN: "Failed to import records.\n\n{exc}",
        UiLanguage.JA: "記録をインポートできませんでした。\n\n{exc}",
    },
    "휴대용 아카이브 가져오기 완료:\n신규 {imported}건 · 기존 보존 {preserved}건 · 변경 없음 {unchanged}건": {
        UiLanguage.KO: "휴대용 아카이브 가져오기 완료:\n신규 {imported}건 · 기존 보존 {preserved}건 · 변경 없음 {unchanged}건",
        UiLanguage.EN: "Portable archive import complete:\n{imported} imported · {preserved} preserved · {unchanged} unchanged",
        UiLanguage.JA: "ポータブルアーカイブのインポート完了:\n新規 {imported}件 · 既存保持 {preserved}件 · 変更なし {unchanged}件",
    },
    "시스템": {
        UiLanguage.KO: "시스템",
        UiLanguage.EN: "System",
        UiLanguage.JA: "システム",
    },
    "밝게": {
        UiLanguage.KO: "밝게",
        UiLanguage.EN: "Light",
        UiLanguage.JA: "ライト",
    },
    "어둡게": {
        UiLanguage.KO: "어둡게",
        UiLanguage.EN: "Dark",
        UiLanguage.JA: "ダーク",
    },
    "파랑": {
        UiLanguage.KO: "파랑",
        UiLanguage.EN: "Blue",
        UiLanguage.JA: "ブルー",
    },
    "남색": {
        UiLanguage.KO: "남색",
        UiLanguage.EN: "Indigo",
        UiLanguage.JA: "インディゴ",
    },
    "청록": {
        UiLanguage.KO: "청록",
        UiLanguage.EN: "Teal",
        UiLanguage.JA: "ティール",
    },
    "자홍": {
        UiLanguage.KO: "자홍",
        UiLanguage.EN: "Magenta",
        UiLanguage.JA: "マゼンタ",
    },
    "주황": {
        UiLanguage.KO: "주황",
        UiLanguage.EN: "Amber",
        UiLanguage.JA: "アンバー",
    },
    "끔": {
        UiLanguage.KO: "끔",
        UiLanguage.EN: "Off",
        UiLanguage.JA: "オフ",
    },
    "켬": {
        UiLanguage.KO: "켬",
        UiLanguage.EN: "On",
        UiLanguage.JA: "オン",
    },
    "외관": {
        UiLanguage.KO: "외관",
        UiLanguage.EN: "Appearance",
        UiLanguage.JA: "外観",
    },
    "화면 배율": {
        UiLanguage.KO: "화면 배율",
        UiLanguage.EN: "UI Scale",
        UiLanguage.JA: "表示倍率",
    },
    "접근성 및 성능": {
        UiLanguage.KO: "접근성 및 성능",
        UiLanguage.EN: "Accessibility & Performance",
        UiLanguage.JA: "アクセシビリティとパフォーマンス",
    },
    "모션 줄이기": {
        UiLanguage.KO: "모션 줄이기",
        UiLanguage.EN: "Reduce Motion",
        UiLanguage.JA: "視覚効果を減らす",
    },
    "차트 안티앨리어싱과 승/패 카드 확대 애니메이션을 끕니다.": {
        UiLanguage.KO: "차트 안티앨리어싱과 승/패 카드 확대 애니메이션을 끕니다.",
        UiLanguage.EN: "Disables chart anti-aliasing and Win/Loss card zoom animations.",
        UiLanguage.JA: "チャートのアンチエイリアスと勝敗カードの拡大アニメーションを無効にします。",
    },
    "기록 및 입력": {
        UiLanguage.KO: "기록 및 입력",
        UiLanguage.EN: "Recording & Input",
        UiLanguage.JA: "記録と入力",
    },
    "메모 기능 사용": {
        UiLanguage.KO: "메모 기능 사용",
        UiLanguage.EN: "Enable Notes",
        UiLanguage.JA: "メモ機能を使用",
    },
    "비활성화해도 기존에 저장된 메모는 삭제되지 않으며 화면에서만 숨겨집니다.": {
        UiLanguage.KO: "비활성화해도 기존에 저장된 메모는 삭제되지 않으며 화면에서만 숨겨집니다.",
        UiLanguage.EN: "Disabling hides notes from the screen without deleting existing saved notes.",
        UiLanguage.JA: "無効にしても保存済みのメモは削除されず、画面上でのみ非表示になります。",
    },
    "점수전·레이팅 입력 방식": {
        UiLanguage.KO: "점수전·레이팅 입력 방식",
        UiLanguage.EN: "Point Event & Rating Input Mode",
        UiLanguage.JA: "ポイント戦・レート入力方式",
    },
    "점수전과 레이팅에서 변동폭만 입력할지, 경기 후 점수를 직접 입력할지 선택합니다.": {
        UiLanguage.KO: "점수전과 레이팅에서 변동폭만 입력할지, 경기 후 점수를 직접 입력할지 선택합니다.",
        UiLanguage.EN: "Choose whether to enter only the delta or the final score directly in Point Events and Rating.",
        UiLanguage.JA: "ポイント戦とレートで増減値のみを入力するか、対戦後の値を直接入力するかを選択します。",
    },
    "앱을 새로 열었을 때 기본으로 선택할 경기 모드입니다.": {
        UiLanguage.KO: "앱을 새로 열었을 때 기본으로 선택할 경기 모드입니다.",
        UiLanguage.EN: "Default match mode selected when launching the app.",
        UiLanguage.JA: "アプリ起動時にデフォルトで選択される対戦モードです。",
    },
    "휴대용 기록 이동": {
        UiLanguage.KO: "휴대용 기록 이동",
        UiLanguage.EN: "Portable Record Transfer",
        UiLanguage.JA: "ポータブル記録移行",
    },
    "현재 프로필의 경기 기록을 휴대용 아카이브 폴더(.mdlogger-export)로 내보내거나 가져옵니다.": {
        UiLanguage.KO: "현재 프로필의 경기 기록을 휴대용 아카이브 폴더(.mdlogger-export)로 내보내거나 가져옵니다.",
        UiLanguage.EN: "Export or import match records of the current profile as a portable archive folder (.mdlogger-export).",
        UiLanguage.JA: "現在のプロファイルの対戦記録をポータブルアーカイブフォルダ(.mdlogger-export)としてエクスポートまたはインポートします。",
    },
    "로그인한 계정과 취향 설정(테마·강조색·메모·입력 방식·기본 모드)을 수동으로 주고받습니다. 화면 배율·저사양·모션 줄이기·언어는 기기 전용입니다.": {
        UiLanguage.KO: "로그인한 계정과 취향 설정(테마·강조색·메모·입력 방식·기본 모드)을 수동으로 주고받습니다. 화면 배율·저사양·모션 줄이기·언어는 기기 전용입니다.",
        UiLanguage.EN: "Manually sync preference settings (theme, accent, notes, input mode, default mode) with your account. UI scale, low-spec, reduce motion, and language are device-only.",
        UiLanguage.JA: "ログイン中のアカウントと優先設定（テーマ・アクセント・メモ・入力方式・デフォルトモード）を手動で送受信します。表示倍率・低スペック・視覚効果・言語は端末専用です。",
    },
    "서버에서 설정 가져오기": {
        UiLanguage.KO: "서버에서 설정 가져오기",
        UiLanguage.EN: "Download Settings from Server",
        UiLanguage.JA: "サーバーから設定を取得",
    },
    "현재 설정을 서버에 저장": {
        UiLanguage.KO: "현재 설정을 서버에 저장",
        UiLanguage.EN: "Save Current Settings to Server",
        UiLanguage.JA: "現在の設定をサーバーに保存",
    },
    "계정으로 로그인하면 설정 동기화를 사용할 수 있습니다.": {
        UiLanguage.KO: "계정으로 로그인하면 설정 동기화를 사용할 수 있습니다.",
        UiLanguage.EN: "Log in with an account to use settings sync.",
        UiLanguage.JA: "アカウントにログインすると設定同期を利用できます。",
    },
    "위험 구역": {
        UiLanguage.KO: "위험 구역",
        UiLanguage.EN: "Danger Zone",
        UiLanguage.JA: "危険な操作",
    },
    "설정 초기화는 외관·입력 옵션만 기본값으로 되돌리며 경기 기록은 보존합니다. 앱 초기화는 이 컴퓨터의 모든 로컬 기록·프로필·캐시·로그인 세션을 삭제합니다.": {
        UiLanguage.KO: "설정 초기화는 외관·입력 옵션만 기본값으로 되돌리며 경기 기록은 보존합니다. 앱 초기화는 이 컴퓨터의 모든 로컬 기록·프로필·캐시·로그인 세션을 삭제합니다.",
        UiLanguage.EN: "Reset Settings restores appearance and input options while keeping match records. Reset App deletes all local records, profiles, caches, and login sessions on this computer.",
        UiLanguage.JA: "設定を初期化すると外観・入力オプションのみ初期値に戻り、対戦記録は保持されます。アプリを初期化するとこのPCのすべてのローカル記録・プロファイル・キャッシュ・ログインセッションが削除されます。",
    },
    "서비스 및 법률 정책": {
        UiLanguage.KO: "서비스 및 법률 정책",
        UiLanguage.EN: "Service & Legal Policies",
        UiLanguage.JA: "サービスおよび法的ポリシー",
    },
    "MDLogger는 Yu-Gi-Oh! MASTER DUEL용 비공식 도구이며 KONAMI와 제휴·승인 관계가 없습니다. 배포 라이선스: GPL-3.0-or-later": {
        UiLanguage.KO: "MDLogger는 Yu-Gi-Oh! MASTER DUEL용 비공식 도구이며 KONAMI와 제휴·승인 관계가 없습니다. 배포 라이선스: GPL-3.0-or-later",
        UiLanguage.EN: "MDLogger is an unofficial tool for Yu-Gi-Oh! MASTER DUEL and is not affiliated with or endorsed by KONAMI. License: GPL-3.0-or-later",
        UiLanguage.JA: "MDLoggerはYu-Gi-Oh! MASTER DUEL用の非公式ツールであり、KONAMIとの提携・承認関係はありません。配布ライセンス: GPL-3.0-or-later",
    },
    "외관·접근성·입력 설정만 기본값으로 되돌립니다.\n경기 기록과 계정 데이터는 삭제되지 않습니다.\n\n계속할까요?": {
        UiLanguage.KO: "외관·접근성·입력 설정만 기본값으로 되돌립니다.\n경기 기록과 계정 데이터는 삭제되지 않습니다.\n\n계속할까요?",
        UiLanguage.EN: "Only appearance, accessibility, and input settings will be reset to defaults.\nMatch records and account data will not be deleted.\n\nContinue?",
        UiLanguage.JA: "外観・アクセシビリティ・入力設定のみを初期値に戻します。\n対戦記録とアカウントデータは削除されません。\n\n続行しますか？",
    },
    "이 컴퓨터의 로컬 경기 기록, 프로필, 캐시, 설정, 저장된 로그인 세션을 모두 삭제하고 처음 실행 상태로 되돌립니다.\n서버 계정과 이미 동기화된 클라우드 데이터는 삭제되지 않습니다.\n\n정말 초기화할까요?": {
        UiLanguage.KO: "이 컴퓨터의 로컬 경기 기록, 프로필, 캐시, 설정, 저장된 로그인 세션을 모두 삭제하고 처음 실행 상태로 되돌립니다.\n서버 계정과 이미 동기화된 클라우드 데이터는 삭제되지 않습니다.\n\n정말 초기화할까요?",
        UiLanguage.EN: "This will delete all local match records, profiles, caches, settings, and saved login sessions on this computer.\nYour server account and already synced cloud data will not be deleted.\n\nAre you sure you want to reset?",
        UiLanguage.JA: "このPCのローカル対戦記録、プロファイル、キャッシュ、設定、保存されたログインセッションをすべて削除して初期状態に戻します。\nサーバー上のアカウントと同期済みのクラウドデータは削除されません。\n\n本当に初期化しますか？",
    },
    "설정 가져오기 완료": {
        UiLanguage.KO: "설정 가져오기 완료",
        UiLanguage.EN: "Settings Downloaded",
        UiLanguage.JA: "設定の取得完了",
    },
    "서버에 저장된 취향 설정을 이 기기에 적용했습니다.": {
        UiLanguage.KO: "서버에 저장된 취향 설정을 이 기기에 적용했습니다.",
        UiLanguage.EN: "Applied preference settings saved on the server to this device.",
        UiLanguage.JA: "サーバーに保存された優先設定をこの端末に適用しました。",
    },
    "설정 가져오기 실패": {
        UiLanguage.KO: "설정 가져오기 실패",
        UiLanguage.EN: "Settings Download Failed",
        UiLanguage.JA: "設定の取得失敗",
    },
    "서버 설정을 가져오지 못했습니다.\n\n{exc}": {
        UiLanguage.KO: "서버 설정을 가져오지 못했습니다.\n\n{exc}",
        UiLanguage.EN: "Failed to download settings from the server.\n\n{exc}",
        UiLanguage.JA: "サーバー設定を取得できませんでした。\n\n{exc}",
    },
    "설정 저장 완료": {
        UiLanguage.KO: "설정 저장 완료",
        UiLanguage.EN: "Settings Saved",
        UiLanguage.JA: "設定の保存完了",
    },
    "현재 취향 설정을 서버에 저장했습니다.": {
        UiLanguage.KO: "현재 취향 설정을 서버에 저장했습니다.",
        UiLanguage.EN: "Saved current preference settings to the server.",
        UiLanguage.JA: "現在の優先設定をサーバーに保存しました。",
    },
    "서버에 설정을 저장하지 못했습니다.\n\n{exc}": {
        UiLanguage.KO: "서버에 설정을 저장하지 못했습니다.\n\n{exc}",
        UiLanguage.EN: "Failed to save settings to the server.\n\n{exc}",
        UiLanguage.JA: "サーバーに設定を保存できませんでした。\n\n{exc}",
    },
    "휴대용 기록 가져오기": {
        UiLanguage.KO: "휴대용 기록 가져오기",
        UiLanguage.EN: "Import Portable Archive",
        UiLanguage.JA: "ポータブル記録のインポート",
    },
    "선택한 휴대용 아카이브를 검증했습니다. 아래 내용을 확인한 뒤 가져오기를 진행하세요.": {
        UiLanguage.KO: "선택한 휴대용 아카이브를 검증했습니다. 아래 내용을 확인한 뒤 가져오기를 진행하세요.",
        UiLanguage.EN: "Verified the selected portable archive. Review the summary below and proceed with import.",
        UiLanguage.JA: "選択したポータブルアーカイブを検証しました。以下の内容を確認してインポートを進めてください。",
    },
    "포맷 버전": {
        UiLanguage.KO: "포맷 버전",
        UiLanguage.EN: "Format Version",
        UiLanguage.JA: "フォーマットバージョン",
    },
    "원본 앱 버전": {
        UiLanguage.KO: "원본 앱 버전",
        UiLanguage.EN: "Source App Version",
        UiLanguage.JA: "元アプリバージョン",
    },
    "내보낸 시각": {
        UiLanguage.KO: "내보낸 시각",
        UiLanguage.EN: "Exported At",
        UiLanguage.JA: "エクスポート日時",
    },
    "아카이브 기록 수": {
        UiLanguage.KO: "아카이브 기록 수",
        UiLanguage.EN: "Archive Records",
        UiLanguage.JA: "アーカイブ記録数",
    },
    "{count}건": {
        UiLanguage.KO: "{count}건",
        UiLanguage.EN: "{count} record(s)",
        UiLanguage.JA: "{count}件",
    },
    "신규 추가 예정": {
        UiLanguage.KO: "신규 추가 예정",
        UiLanguage.EN: "New to Import",
        UiLanguage.JA: "新規追加予定",
    },
    "동일 기록 (변경 없음)": {
        UiLanguage.KO: "동일 기록 (변경 없음)",
        UiLanguage.JA: "同一記録 (変更なし)",
        UiLanguage.EN: "Identical (Unchanged)",
    },
    "충돌 기록 (현재 프로필 보존)": {
        UiLanguage.KO: "충돌 기록 (현재 프로필 보존)",
        UiLanguage.EN: "Conflicts (Keep Current Profile)",
        UiLanguage.JA: "競合記録 (現在のプロファイルを保持)",
    },
    "같은 경기 ID가 이미 현재 프로필에 있고 내용이 다르면 현재 프로필 기록을 유지하며 덮어쓰지 않습니다.": {
        UiLanguage.KO: "같은 경기 ID가 이미 현재 프로필에 있고 내용이 다르면 현재 프로필 기록을 유지하며 덮어쓰지 않습니다.",
        UiLanguage.EN: "If a record with the same ID already exists with different content, the current profile's record is preserved and not overwritten.",
        UiLanguage.JA: "同じ対戦IDが現在のプロファイルに既に存在し内容が異なる場合、現在のプロファイルの記録を維持し上書きしません。",
    },
    "관리자 도구 — 덱 / 금제 버전": {
        UiLanguage.KO: "관리자 도구 — 덱 / 금제 버전",
        UiLanguage.EN: "Admin Tools — Decks / Banlist Versions",
        UiLanguage.JA: "管理者ツール — デッキ / リミットレギュレーション",
    },
    "덱 목록": {
        UiLanguage.KO: "덱 목록",
        UiLanguage.EN: "Deck List",
        UiLanguage.JA: "デッキ一覧",
    },
    "덱 관리": {
        UiLanguage.KO: "덱 관리",
        UiLanguage.EN: "Manage Decks",
        UiLanguage.JA: "デッキ管理",
    },
    "금제 버전 관리": {
        UiLanguage.KO: "금제 버전 관리",
        UiLanguage.EN: "Manage Banlist Versions",
        UiLanguage.JA: "リミットレギュレーション管理",
    },
    "기본 보호 덱을 제외한 덱을 추가·이름 변경·삭제합니다. 저장 시 번들 JSON을 갱신합니다.": {
        UiLanguage.KO: "기본 보호 덱을 제외한 덱을 추가·이름 변경·삭제합니다. 저장 시 번들 JSON을 갱신합니다.",
        UiLanguage.EN: "Add, rename, or delete decks (except protected default decks). Saving updates the bundled JSON.",
        UiLanguage.JA: "保護された基本デッキを除くデッキを追加・名前変更・削除します。保存時にバンドルJSONを更新します。",
    },
    "원격 Gist 새로고침": {
        UiLanguage.KO: "원격 Gist 새로고침",
        UiLanguage.EN: "Refresh from Remote Gist",
        UiLanguage.JA: "リモートGistから更新",
    },
    "새 덱 이름": {
        UiLanguage.KO: "새 덱 이름",
        UiLanguage.EN: "New deck name",
        UiLanguage.JA: "新しいデッキ名",
    },
    "선택 이름 변경": {
        UiLanguage.KO: "선택 이름 변경",
        UiLanguage.EN: "Rename Selected",
        UiLanguage.JA: "選択項目の名前変更",
    },
    "경기 시각 기준 자동 스냅샷에 사용되는 금제 버전(이름 + 시작일)을 관리합니다.": {
        UiLanguage.KO: "경기 시각 기준 자동 스냅샷에 사용되는 금제 버전(이름 + 시작일)을 관리합니다.",
        UiLanguage.EN: "Manage banlist versions (name + start date) used for automatic match timestamp snapshots.",
        UiLanguage.JA: "対戦時刻に基づく自動スナップショットに使用されるリミットレギュレーション（名前 + 開始日）を管理します。",
    },
    "이름": {
        UiLanguage.KO: "이름",
        UiLanguage.EN: "Name",
        UiLanguage.JA: "名前",
    },
    "시작일": {
        UiLanguage.KO: "시작일",
        UiLanguage.EN: "Start Date",
        UiLanguage.JA: "開始日",
    },
    "예: 2026.04 금제": {
        UiLanguage.KO: "예: 2026.04 금제",
        UiLanguage.EN: "e.g. 2026.04 Banlist",
        UiLanguage.JA: "例: 2026.04 リミット",
    },
    "저장 실패": {
        UiLanguage.KO: "저장 실패",
        UiLanguage.EN: "Save Failed",
        UiLanguage.JA: "保存失敗",
    },
    "덱 목록을 저장하지 못했습니다:\n{exc}": {
        UiLanguage.KO: "덱 목록을 저장하지 못했습니다:\n{exc}",
        UiLanguage.EN: "Failed to save deck list:\n{exc}",
        UiLanguage.JA: "デッキ一覧を保存できませんでした:\n{exc}",
    },
    "추가할 덱 이름을 입력하세요.": {
        UiLanguage.KO: "추가할 덱 이름을 입력하세요.",
        UiLanguage.EN: "Please enter a deck name to add.",
        UiLanguage.JA: "追加するデッキ名を入力してください。",
    },
    "중복": {
        UiLanguage.KO: "중복",
        UiLanguage.EN: "Duplicate",
        UiLanguage.JA: "重複",
    },
    "'{name}' 덱이 이미 존재합니다.": {
        UiLanguage.KO: "'{name}' 덱이 이미 존재합니다.",
        UiLanguage.EN: "Deck '{name}' already exists.",
        UiLanguage.JA: "'{name}' デッキは既に存在します。",
    },
    "선택 필요": {
        UiLanguage.KO: "선택 필요",
        UiLanguage.EN: "Selection Required",
        UiLanguage.JA: "選択が必要",
    },
    "이름을 변경할 덱을 먼저 선택하세요.": {
        UiLanguage.KO: "이름을 변경할 덱을 먼저 선택하세요.",
        UiLanguage.EN: "Please select a deck to rename first.",
        UiLanguage.JA: "名前を変更するデッキを先に選択してください。",
    },
    "보호된 덱": {
        UiLanguage.KO: "보호된 덱",
        UiLanguage.EN: "Protected Deck",
        UiLanguage.JA: "保護されたデッキ",
    },
    "'{old}'은(는) 기본 보호 덱이라 이름을 변경할 수 없습니다.": {
        UiLanguage.KO: "'{old}'은(는) 기본 보호 덱이라 이름을 변경할 수 없습니다.",
        UiLanguage.EN: "'{old}' is a protected default deck and cannot be renamed.",
        UiLanguage.JA: "'{old}' は保護された基本デッキのため名前を変更できません。",
    },
    "덱 이름 변경": {
        UiLanguage.KO: "덱 이름 변경",
        UiLanguage.EN: "Rename Deck",
        UiLanguage.JA: "デッキ名の変更",
    },
    "'{old}'의 새 이름:": {
        UiLanguage.KO: "'{old}'의 새 이름:",
        UiLanguage.EN: "New name for '{old}':",
        UiLanguage.JA: "'{old}' の新しい名前:",
    },
    "삭제할 덱을 먼저 선택하세요.": {
        UiLanguage.KO: "삭제할 덱을 먼저 선택하세요.",
        UiLanguage.EN: "Please select a deck to delete first.",
        UiLanguage.JA: "削除するデッキを先に選択してください。",
    },
    "'{name}'은(는) 기본 보호 덱이라 삭제할 수 없습니다.": {
        UiLanguage.KO: "'{name}'은(는) 기본 보호 덱이라 삭제할 수 없습니다.",
        UiLanguage.EN: "'{name}' is a protected default deck and cannot be deleted.",
        UiLanguage.JA: "'{name}' は保護された基本デッキのため削除できません。",
    },
    "덱 삭제": {
        UiLanguage.KO: "덱 삭제",
        UiLanguage.EN: "Delete Deck",
        UiLanguage.JA: "デッキの削除",
    },
    "'{name}' 덱을 목록에서 삭제할까요?\n기존 경기 기록의 문자열은 유지됩니다.": {
        UiLanguage.KO: "'{name}' 덱을 목록에서 삭제할까요?\n기존 경기 기록의 문자열은 유지됩니다.",
        UiLanguage.EN: "Delete deck '{name}' from the list?\nExisting match records will keep their saved deck string.",
        UiLanguage.JA: "'{name}' デッキを一覧から削除しますか？\n既存の対戦記録の文字列は維持されます。",
    },
    "원격 Gist에서 덱 목록을 가져오지 못했습니다.\n네트워크 상태나 URL 설정을 확인하세요.": {
        UiLanguage.KO: "원격 Gist에서 덱 목록을 가져오지 못했습니다.\n네트워크 상태나 URL 설정을 확인하세요.",
        UiLanguage.EN: "Failed to fetch deck list from remote Gist.\nPlease check your network connection or URL configuration.",
        UiLanguage.JA: "リモートGistからデッキ一覧を取得できませんでした。\nネットワーク状態やURL設定を確認してください。",
    },
    "새로고침 완료": {
        UiLanguage.KO: "새로고침 완료",
        UiLanguage.EN: "Refresh Complete",
        UiLanguage.JA: "更新完了",
    },
    "원격 Gist에서 덱 {count}개를 불러왔습니다.": {
        UiLanguage.KO: "원격 Gist에서 덱 {count}개를 불러왔습니다.",
        UiLanguage.EN: "Loaded {count} deck(s) from remote Gist.",
        UiLanguage.JA: "リモートGistからデッキ {count}件を読み込みました。",
    },
    "금제 버전 목록을 저장하지 못했습니다:\n{exc}": {
        UiLanguage.KO: "금제 버전 목록을 저장하지 못했습니다:\n{exc}",
        UiLanguage.EN: "Failed to save banlist versions:\n{exc}",
        UiLanguage.JA: "リミットレギュレーション一覧を保存できませんでした:\n{exc}",
    },
    "금제 버전 이름을 입력하세요.": {
        UiLanguage.KO: "금제 버전 이름을 입력하세요.",
        UiLanguage.EN: "Please enter a banlist version name.",
        UiLanguage.JA: "リミットレギュレーション名を入力してください。",
    },
    "'{name}' 버전이 이미 존재합니다.": {
        UiLanguage.KO: "'{name}' 버전이 이미 존재합니다.",
        UiLanguage.EN: "Version '{name}' already exists.",
        UiLanguage.JA: "'{name}' バージョンは既に存在します。",
    },
    "수정할 금제 버전을 먼저 선택하세요.": {
        UiLanguage.KO: "수정할 금제 버전을 먼저 선택하세요.",
        UiLanguage.EN: "Please select a banlist version to update first.",
        UiLanguage.JA: "更新するリミットレギュレーションを先に選択してください。",
    },
    "삭제할 금제 버전을 먼저 선택하세요.": {
        UiLanguage.KO: "삭제할 금제 버전을 먼저 선택하세요.",
        UiLanguage.EN: "Please select a banlist version to delete first.",
        UiLanguage.JA: "削除するリミットレギュレーションを先に選択してください。",
    },
    "금제 버전 삭제": {
        UiLanguage.KO: "금제 버전 삭제",
        UiLanguage.EN: "Delete Banlist Version",
        UiLanguage.JA: "リミットレギュレーションの削除",
    },
    "'{name}' 금제 버전을 삭제할까요?": {
        UiLanguage.KO: "'{name}' 금제 버전을 삭제할까요?",
        UiLanguage.EN: "Delete banlist version '{name}'?",
        UiLanguage.JA: "'{name}' リミットレギュレーションを削除しますか？",
    },
    "기본 모드(랭크·레이팅)와 점수 이벤트 모드의 노출 여부·이름·정렬 순서를 관리합니다.": {
        UiLanguage.KO: "기본 모드(랭크·레이팅)와 점수 이벤트 모드의 노출 여부·이름·정렬 순서를 관리합니다.",
        UiLanguage.EN: "Manage visibility, display names, and sort order of built-in modes (Rank, Rating) and Point Event modes.",
        UiLanguage.JA: "基本モード（ランク・レート）とポイントイベントモードの表示有無・名前・並び順を管理します。",
    },
    "모드 편집 / 추가": {
        UiLanguage.KO: "모드 편집 / 추가",
        UiLanguage.EN: "Edit / Add Mode",
        UiLanguage.JA: "モードの編集 / 追加",
    },
    "예: 2026.03 DC컵": {
        UiLanguage.KO: "예: 2026.03 DC컵",
        UiLanguage.EN: "e.g. 2026.03 Duelist Cup",
        UiLanguage.JA: "例: 2026.03 DCカップ",
    },
    "예: 2026-03 (선택)": {
        UiLanguage.KO: "예: 2026-03 (선택)",
        UiLanguage.EN: "e.g. 2026-03 (optional)",
        UiLanguage.JA: "例: 2026-03 (任意)",
    },
    "정렬 순서": {
        UiLanguage.KO: "정렬 순서",
        UiLanguage.EN: "Sort Order",
        UiLanguage.JA: "並び順",
    },
    "전적 입력 화면에 활성 모드로 표시": {
        UiLanguage.KO: "전적 입력 화면에 활성 모드로 표시",
        UiLanguage.EN: "Show as active mode on the Record screen",
        UiLanguage.JA: "戦績入力画面に有効モードとして表示",
    },
    "새 이벤트 모드 추가": {
        UiLanguage.KO: "새 이벤트 모드 추가",
        UiLanguage.EN: "Add New Event Mode",
        UiLanguage.JA: "新しいイベントモードを追加",
    },
    "선택 모드 저장": {
        UiLanguage.KO: "선택 모드 저장",
        UiLanguage.EN: "Save Selected Mode",
        UiLanguage.JA: "選択したモードを保存",
    },
    "선택 모드 삭제": {
        UiLanguage.KO: "선택 모드 삭제",
        UiLanguage.EN: "Delete Selected Mode",
        UiLanguage.JA: "選択したモードを削除",
    },
    "예": {
        UiLanguage.KO: "예",
        UiLanguage.EN: "Yes",
        UiLanguage.JA: "はい",
    },
    "아니오": {
        UiLanguage.KO: "아니오",
        UiLanguage.EN: "No",
        UiLanguage.JA: "いいえ",
    },
    "모드 표시 이름을 입력하세요.": {
        UiLanguage.KO: "모드 표시 이름을 입력하세요.",
        UiLanguage.EN: "Please enter a mode display name.",
        UiLanguage.JA: "モード表示名を入力してください。",
    },
    "추가 실패": {
        UiLanguage.KO: "추가 실패",
        UiLanguage.EN: "Add Failed",
        UiLanguage.JA: "追加失敗",
    },
    "모드를 추가하지 못했습니다:\n{exc}": {
        UiLanguage.KO: "모드를 추가하지 못했습니다:\n{exc}",
        UiLanguage.EN: "Failed to add mode:\n{exc}",
        UiLanguage.JA: "モードを追加できませんでした:\n{exc}",
    },
    "저장할 모드를 먼저 표에서 선택하세요.": {
        UiLanguage.KO: "저장할 모드를 먼저 표에서 선택하세요.",
        UiLanguage.EN: "Please select a mode from the table first.",
        UiLanguage.JA: "保存するモードを先に表から選択してください。",
    },
    "모드를 수정하지 못했습니다:\n{exc}": {
        UiLanguage.KO: "모드를 수정하지 못했습니다:\n{exc}",
        UiLanguage.EN: "Failed to update mode:\n{exc}",
        UiLanguage.JA: "モードを更新できませんでした:\n{exc}",
    },
    "삭제할 모드를 먼저 표에서 선택하세요.": {
        UiLanguage.KO: "삭제할 모드를 먼저 표에서 선택하세요.",
        UiLanguage.EN: "Please select a mode to delete from the table first.",
        UiLanguage.JA: "削除するモードを先に表から選択してください。",
    },
    "기본 제공 모드(랭크·레이팅)는 삭제할 수 없습니다.\n비활성화하려면 '활성' 체크를 해제하고 저장하세요.": {
        UiLanguage.KO: "기본 제공 모드(랭크·레이팅)는 삭제할 수 없습니다.\n비활성화하려면 '활성' 체크를 해제하고 저장하세요.",
        UiLanguage.EN: "Built-in modes (Rank, Rating) cannot be deleted.\nTo hide them, uncheck 'Active' and save.",
        UiLanguage.JA: "基本モード（ランク・レート）は削除できません。\n非表示にするには「有効」のチェックを外して保存してください。",
    },
    "모드 삭제": {
        UiLanguage.KO: "모드 삭제",
        UiLanguage.EN: "Delete Mode",
        UiLanguage.JA: "モードの削除",
    },
    "'{name}' 모드를 삭제할까요?\n이미 이 모드로 기록된 경기가 있으면 삭제할 수 없습니다.": {
        UiLanguage.KO: "'{name}' 모드를 삭제할까요?\n이미 이 모드로 기록된 경기가 있으면 삭제할 수 없습니다.",
        UiLanguage.EN: "Delete mode '{name}'?\nModes that already have recorded matches cannot be deleted.",
        UiLanguage.JA: "'{name}' モードを削除しますか？\n既にこのモードで記録された対戦がある場合は削除できません。",
    },
    "삭제 불가": {
        UiLanguage.KO: "삭제 불가",
        UiLanguage.EN: "Cannot Delete",
        UiLanguage.JA: "削除不可",
    },
    "모드를 삭제하지 못했습니다:\n{exc}": {
        UiLanguage.KO: "모드를 삭제하지 못했습니다:\n{exc}",
        UiLanguage.EN: "Failed to delete mode:\n{exc}",
        UiLanguage.JA: "モードを削除できませんでした:\n{exc}",
    },
    # ----- profile_router.py 추가 문구 -----
    "파일 열기 실패": {
        UiLanguage.KO: "파일 열기 실패",
        UiLanguage.EN: "Failed to Open File",
        UiLanguage.JA: "ファイルを開けませんでした",
    },
    "라이선스 문서를 찾지 못했습니다.": {
        UiLanguage.KO: "라이선스 문서를 찾지 못했습니다.",
        UiLanguage.EN: "License document not found.",
        UiLanguage.JA: "ライセンス文書が見つかりませんでした。",
    },
    "인증 설정이 준비되지 않았습니다.": {
        UiLanguage.KO: "인증 설정이 준비되지 않았습니다.",
        UiLanguage.EN: "Authentication configuration is not ready.",
        UiLanguage.JA: "認証設定が準備できていません。",
    },
    "{email}로 비밀번호 재설정 안내 메일을 보냈습니다. 메일의 링크에서 새 비밀번호를 설정해 주세요.": {
        UiLanguage.KO: "{email}로 비밀번호 재설정 안내 메일을 보냈습니다. 메일의 링크에서 새 비밀번호를 설정해 주세요.",
        UiLanguage.EN: "Sent a password reset email to {email}. Please use the link in the email to set a new password.",
        UiLanguage.JA: "{email} にパスワード再設定案内メールを送信しました。メール内のリンクから新しいパスワードを設定してください。",
    },
    "비밀번호 재설정 요청이 완료되었습니다.": {
        UiLanguage.KO: "비밀번호 재설정 요청이 완료되었습니다.",
        UiLanguage.EN: "Password reset request completed.",
        UiLanguage.JA: "パスワード再設定リクエストが完了しました。",
    },
    "인증 메일을 다시 보낼 이메일 주소가 없습니다.": {
        UiLanguage.KO: "인증 메일을 다시 보낼 이메일 주소가 없습니다.",
        UiLanguage.EN: "No email address available to resend the verification email.",
        UiLanguage.JA: "認証メールを再送信するメールアドレスがありません。",
    },
    "{email}로 인증 메일을 다시 보냈습니다. 메일함(스팸함 포함)을 확인해 주세요.": {
        UiLanguage.KO: "{email}로 인증 메일을 다시 보냈습니다. 메일함(스팸함 포함)을 확인해 주세요.",
        UiLanguage.EN: "Resent the verification email to {email}. Please check your inbox (including spam).",
        UiLanguage.JA: "{email} に認証メールを再送信しました。受信トレイ（迷惑メールを含む）を確認してください。",
    },
    "인증 메일 재전송 요청이 완료되었습니다.": {
        UiLanguage.KO: "인증 메일 재전송 요청이 완료되었습니다.",
        UiLanguage.EN: "Verification email resend request completed.",
        UiLanguage.JA: "認証メールの再送信リクエストが完了しました。",
    },
    "게스트 기록 가져오기 실패": {
        UiLanguage.KO: "게스트 기록 가져오기 실패",
        UiLanguage.EN: "Failed to Import Guest Records",
        UiLanguage.JA: "ゲスト記録のインポート失敗",
    },
    "게스트 기록을 계정으로 가져오지 못했습니다.\n게스트 원본 DB는 그대로 유지됩니다.\n\n사유: {exc}": {
        UiLanguage.KO: "게스트 기록을 계정으로 가져오지 못했습니다.\n게스트 원본 DB는 그대로 유지됩니다.\n\n사유: {exc}",
        UiLanguage.EN: "Failed to import guest records into your account.\nThe original guest DB remains untouched.\n\nReason: {exc}",
        UiLanguage.JA: "ゲスト記録をアカウントにインポートできませんでした。\n元のゲストDBはそのまま保持されます。\n\n理由: {exc}",
    },
    "아직 서버에 업로드되지 않은 기록 {unsynced}건이 있습니다.\n로그아웃 후에도 이 컴퓨터의 계정 프로필에는 남지만, 서버에는 지금 올라가지 않습니다.\n계속 로그아웃할까요?": {
        UiLanguage.KO: "아직 서버에 업로드되지 않은 기록 {unsynced}건이 있습니다.\n로그아웃 후에도 이 컴퓨터의 계정 프로필에는 남지만, 서버에는 지금 올라가지 않습니다.\n계속 로그아웃할까요?",
        UiLanguage.EN: "There are {unsynced} record(s) not yet uploaded to the server.\nThey will remain in the account profile on this computer after logging out, but won't be uploaded right now.\nLog out anyway?",
        UiLanguage.JA: "まだサーバーにアップロードされていない記録が {unsynced}件あります。\nログアウト後もこのPCのアカウントプロファイルには残りますが、今はサーバーにアップロードされません。\nこのままログアウトしますか？",
    },
    "모든 기기에서 세션을 종료합니다.\n아직 업로드되지 않은 기록 {unsynced}건은 이 컴퓨터의 계정 프로필에 남지만, 다시 로그인하기 전까지 서버에 동기화되지 않습니다.\n계속할까요?": {
        UiLanguage.KO: "모든 기기에서 세션을 종료합니다.\n아직 업로드되지 않은 기록 {unsynced}건은 이 컴퓨터의 계정 프로필에 남지만, 다시 로그인하기 전까지 서버에 동기화되지 않습니다.\n계속할까요?",
        UiLanguage.EN: "This will sign out all devices.\n{unsynced} unuploaded record(s) will remain on this computer, but won't sync until you log in again.\nContinue?",
        UiLanguage.JA: "すべての端末でセッションを終了します。\nまだアップロードされていない記録 {unsynced}件はこのPCに残りますが、再ログインするまでサーバーに同期されません。\n続行しますか？",
    },
    "현재 이 기기를 포함한 모든 기기의 로그인 세션을 종료할까요?": {
        UiLanguage.KO: "현재 이 기기를 포함한 모든 기기의 로그인 세션을 종료할까요?",
        UiLanguage.EN: "Sign out of all devices including this one?",
        UiLanguage.JA: "この端末を含むすべての端末のログインセッションを終了しますか？",
    },
    "전체 로그아웃 실패": {
        UiLanguage.KO: "전체 로그아웃 실패",
        UiLanguage.EN: "Global Sign-Out Failed",
        UiLanguage.JA: "全端末ログアウト失敗",
    },
    "계정 전환": {
        UiLanguage.KO: "계정 전환",
        UiLanguage.EN: "Switch Account",
        UiLanguage.JA: "アカウント切り替え",
    },
    "아직 서버에 업로드되지 않은 기록 {unsynced}건이 있습니다.\n계정을 전환해도 현재 프로필 DB는 유지되지만, 지금 업로드되지는 않습니다.\n계속 전환할까요?": {
        UiLanguage.KO: "아직 서버에 업로드되지 않은 기록 {unsynced}건이 있습니다.\n계정을 전환해도 현재 프로필 DB는 유지되지만, 지금 업로드되지는 않습니다.\n계속 전환할까요?",
        UiLanguage.EN: "There are {unsynced} record(s) not yet uploaded to the server.\nSwitching accounts keeps the current profile DB, but they won't be uploaded right now.\nSwitch anyway?",
        UiLanguage.JA: "まだサーバーにアップロードされていない記録が {unsynced}件あります。\nアカウントを切り替えても現在のプロファイルDBは保持されますが、今はアップロードされません。\nこのまま切り替えますか？",
    },
    "온라인 로그인 상태에서 내 계정 데이터를 내보낼 수 있습니다.": {
        UiLanguage.KO: "온라인 로그인 상태에서 내 계정 데이터를 내보낼 수 있습니다.",
        UiLanguage.EN: "You can export your account data when logged in online.",
        UiLanguage.JA: "オンラインでログインしている状態でのみアカウントデータをエクスポートできます。",
    },
    "JSON 파일 (*.json)": {
        UiLanguage.KO: "JSON 파일 (*.json)",
        UiLanguage.EN: "JSON Files (*.json)",
        UiLanguage.JA: "JSONファイル (*.json)",
    },
    "내 계정 데이터를 저장했습니다:\n{file_path}": {
        UiLanguage.KO: "내 계정 데이터를 저장했습니다:\n{file_path}",
        UiLanguage.EN: "Saved your account data to:\n{file_path}",
        UiLanguage.JA: "アカウントデータを保存しました:\n{file_path}",
    },
    "데이터 내보내기 실패": {
        UiLanguage.KO: "데이터 내보내기 실패",
        UiLanguage.EN: "Data Export Failed",
        UiLanguage.JA: "データエクスポート失敗",
    },
    "계정을 삭제하려면 온라인 로그인 상태여야 합니다.": {
        UiLanguage.KO: "계정을 삭제하려면 온라인 로그인 상태여야 합니다.",
        UiLanguage.EN: "You must be logged in online to delete your account.",
        UiLanguage.JA: "アカウントを削除するにはオンラインでログインしている必要があります。",
    },
    "계정과 서버에 저장된 개인 경기 기록·동기화 데이터를 영구 삭제합니다.\n이 작업은 되돌릴 수 없습니다. 계속할까요?": {
        UiLanguage.KO: "계정과 서버에 저장된 개인 경기 기록·동기화 데이터를 영구 삭제합니다.\n이 작업은 되돌릴 수 없습니다. 계속할까요?",
        UiLanguage.EN: "This will permanently delete your account and all personal match records and sync data on the server.\nThis action cannot be undone. Continue?",
        UiLanguage.JA: "アカウントとサーバーに保存された個人の対戦記録・同期データを完全に削除します。\nこの操作は元に戻せません。続行しますか？",
    },
    "비밀번호 재확인": {
        UiLanguage.KO: "비밀번호 재확인",
        UiLanguage.EN: "Confirm Password",
        UiLanguage.JA: "パスワードの再確認",
    },
    "계정 삭제를 진행하려면 현재 비밀번호를 다시 입력해 주세요.": {
        UiLanguage.KO: "계정 삭제를 진행하려면 현재 비밀번호를 다시 입력해 주세요.",
        UiLanguage.EN: "Please re-enter your current password to confirm account deletion.",
        UiLanguage.JA: "アカウント削除を進めるには現在のパスワードをもう一度入力してください。",
    },
    "삭제 확인 문구 입력": {
        UiLanguage.KO: "삭제 확인 문구 입력",
        UiLanguage.EN: "Enter Deletion Confirmation",
        UiLanguage.JA: "削除確認フレーズの入力",
    },
    "영구 삭제에 동의하면 DELETE 를 정확히 입력해 주세요.": {
        UiLanguage.KO: "영구 삭제에 동의하면 DELETE 를 정확히 입력해 주세요.",
        UiLanguage.EN: "Type DELETE in all caps to confirm permanent deletion.",
        UiLanguage.JA: "完全削除に同意する場合は DELETE と正確に入力してください。",
    },
    "확인 문구가 일치하지 않아 계정 삭제를 취소했습니다.": {
        UiLanguage.KO: "확인 문구가 일치하지 않아 계정 삭제를 취소했습니다.",
        UiLanguage.EN: "Confirmation text did not match. Account deletion cancelled.",
        UiLanguage.JA: "確認フレーズが一致しないため、アカウント削除をキャンセルしました。",
    },
    "계정 삭제 실패": {
        UiLanguage.KO: "계정 삭제 실패",
        UiLanguage.EN: "Account Deletion Failed",
        UiLanguage.JA: "アカウント削除失敗",
    },
    "계정과 서버 데이터가 삭제되었습니다.": {
        UiLanguage.KO: "계정과 서버 데이터가 삭제되었습니다.",
        UiLanguage.EN: "Your account and server data have been deleted.",
        UiLanguage.JA: "アカウントとサーバーデータが削除されました。",
    },
    "온라인 로그인 상태에서 지금 동기화를 실행할 수 있습니다.": {
        UiLanguage.KO: "온라인 로그인 상태에서 지금 동기화를 실행할 수 있습니다.",
        UiLanguage.EN: "Sync Now is available when logged in online.",
        UiLanguage.JA: "オンラインでログインしている状態でのみ今すぐ同期を実行できます。",
    },
    "동기화 충돌 확인": {
        UiLanguage.KO: "동기화 충돌 확인",
        UiLanguage.EN: "Review Sync Conflicts",
        UiLanguage.JA: "同期の競合を確認",
    },
    "해결할 동기화 충돌이 없습니다.": {
        UiLanguage.KO: "해결할 동기화 충돌이 없습니다.",
        UiLanguage.EN: "There are no sync conflicts to resolve.",
        UiLanguage.JA: "解決する同期の競合はありません。",
    },
    "충돌 해결은 온라인 로그인 상태에서 진행할 수 있습니다.": {
        UiLanguage.KO: "충돌 해결은 온라인 로그인 상태에서 진행할 수 있습니다.",
        UiLanguage.EN: "Conflict resolution requires an active online login session.",
        UiLanguage.JA: "競合の解決はオンラインでログインしている状態で行えます。",
    },
    "충돌 해결 실패": {
        UiLanguage.KO: "충돌 해결 실패",
        UiLanguage.EN: "Conflict Resolution Failed",
        UiLanguage.JA: "競合解決の失敗",
    },
    "충돌을 해결하지 못했습니다. 선택한 내용은 보존되었으며 네트워크 확인 후 다시 시도해 주세요.\n\n사유: {exc}": {
        UiLanguage.KO: "충돌을 해결하지 못했습니다. 선택한 내용은 보존되었으며 네트워크 확인 후 다시 시도해 주세요.\n\n사유: {exc}",
        UiLanguage.EN: "Failed to resolve conflict. Your selections were preserved; please check your connection and try again.\n\nReason: {exc}",
        UiLanguage.JA: "競合を解決できませんでした。選択内容は保持されています。ネットワークを確認して再試行してください。\n\n理由: {exc}",
    },
    "알 수 없는 충돌 해결 작업입니다: {action}": {
        UiLanguage.KO: "알 수 없는 충돌 해결 작업입니다: {action}",
        UiLanguage.EN: "Unknown conflict resolution action: {action}",
        UiLanguage.JA: "不明な競合解決操作です: {action}",
    },
    "동기화 중에는 앱을 초기화할 수 없습니다.\n동기화가 끝난 뒤 다시 시도해 주세요.": {
        UiLanguage.KO: "동기화 중에는 앱을 초기화할 수 없습니다.\n동기화가 끝난 뒤 다시 시도해 주세요.",
        UiLanguage.EN: "Cannot reset the app while sync is in progress.\nPlease wait for sync to finish and try again.",
        UiLanguage.JA: "同期中はアプリを初期化できません。\n同期が完了してから再試行してください。",
    },
    "아직 서버에 업로드되지 않은 기록 {unsynced}건이 있습니다.\n앱 초기화를 진행하면 이 로컬 기록도 함께 삭제됩니다.\n정말 계속할까요?": {
        UiLanguage.KO: "아직 서버에 업로드되지 않은 기록 {unsynced}건이 있습니다.\n앱 초기화를 진행하면 이 로컬 기록도 함께 삭제됩니다.\n정말 계속할까요?",
        UiLanguage.EN: "There are {unsynced} record(s) not yet uploaded to the server.\nResetting the app will permanently delete these local records too.\nContinue anyway?",
        UiLanguage.JA: "まだサーバーにアップロードされていない記録が {unsynced}件あります。\nアプリを初期化するとこれらのローカル記録も削除されます。\n本当に続行しますか？",
    },
    "앱 초기화 실패": {
        UiLanguage.KO: "앱 초기화 실패",
        UiLanguage.EN: "App Reset Failed",
        UiLanguage.JA: "アプリ初期化失敗",
    },
    "로컬 데이터를 초기화하지 못했습니다.\n사유: {exc}": {
        UiLanguage.KO: "로컬 데이터를 초기화하지 못했습니다.\n사유: {exc}",
        UiLanguage.EN: "Failed to reset local data.\nReason: {exc}",
        UiLanguage.JA: "ローカルデータを初期化できませんでした。\n理由: {exc}",
    },
    "이 컴퓨터의 로컬 데이터와 설정을 초기화했습니다.": {
        UiLanguage.KO: "이 컴퓨터의 로컬 데이터와 설정을 초기화했습니다.",
        UiLanguage.EN: "Reset local data and settings on this computer.",
        UiLanguage.JA: "このPCのローカルデータと設定を初期化しました。",
    },
    # ----- update_controller.py 추가 문구 -----
    "업데이트 진행 중": {
        UiLanguage.KO: "업데이트 진행 중",
        UiLanguage.EN: "Update in Progress",
        UiLanguage.JA: "アップデート進行中",
    },
    "이미 업데이트를 확인하거나 설치 파일을 준비하고 있습니다.": {
        UiLanguage.KO: "이미 업데이트를 확인하거나 설치 파일을 준비하고 있습니다.",
        UiLanguage.EN: "Already checking for updates or preparing the installer.",
        UiLanguage.JA: "既にアップデートを確認中か、インストーラーを準備しています。",
    },
    "업데이트 확인": {
        UiLanguage.KO: "업데이트 확인",
        UiLanguage.EN: "Check for Updates",
        UiLanguage.JA: "アップデート確認",
    },
    "Linux 및 소스 실행 환경에서는 자동 설치를 지원하지 않습니다.\n최신 릴리스는 GitHub Releases에서 확인해 주세요.": {
        UiLanguage.KO: "Linux 및 소스 실행 환경에서는 자동 설치를 지원하지 않습니다.\n최신 릴리스는 GitHub Releases에서 확인해 주세요.",
        UiLanguage.EN: "Automatic installation is not supported on Linux or source builds.\nPlease check GitHub Releases for the latest version.",
        UiLanguage.JA: "Linuxおよびソース実行環境では自動インストールに対応していません。\n最新リリースはGitHub Releasesを確認してください。",
    },
    "최신 버전 정보를 확인하고 있습니다...": {
        UiLanguage.KO: "최신 버전 정보를 확인하고 있습니다...",
        UiLanguage.EN: "Checking for the latest version...",
        UiLanguage.JA: "最新バージョン情報を確認しています...",
    },
    "현재 최신 버전({version})을 사용 중입니다.": {
        UiLanguage.KO: "현재 최신 버전({version})을 사용 중입니다.",
        UiLanguage.EN: "You are using the latest version ({version}).",
        UiLanguage.JA: "現在最新バージョン({version})を使用中です。",
    },
    "앱 종료 대기": {
        UiLanguage.KO: "앱 종료 대기",
        UiLanguage.EN: "Waiting for App to Close",
        UiLanguage.JA: "アプリ終了待機",
    },
    "열려 있는 창이 닫히지 않아 업데이트 설치를 시작하지 못했습니다. 저장 중인 작업을 마친 뒤 다시 시도해 주세요.": {
        UiLanguage.KO: "열려 있는 창이 닫히지 않아 업데이트 설치를 시작하지 못했습니다. 저장 중인 작업을 마친 뒤 다시 시도해 주세요.",
        UiLanguage.EN: "Could not start the update because an open window did not close. Finish any unsaved work and try again.",
        UiLanguage.JA: "開いているウィンドウが閉じなかったためアップデートを開始できませんでした。作業を保存してから再試行してください。",
    },
    "설치 프로그램을 실행하지 못했습니다: {exc}": {
        UiLanguage.KO: "설치 프로그램을 실행하지 못했습니다: {exc}",
        UiLanguage.EN: "Failed to launch the installer: {exc}",
        UiLanguage.JA: "インストーラーを起動できませんでした: {exc}",
    },
    # ----- settings_window.py / account_views.py / dialogs / router / update_controller / app.py -----
    "앱 설정을 기본값으로 되돌리기": {
        UiLanguage.KO: "앱 설정을 기본값으로 되돌리기",
        UiLanguage.EN: "Reset App Settings to Defaults",
        UiLanguage.JA: "アプリ設定を初期値に戻す",
    },
    "설정과 이 기기에 저장된 모든 앱 데이터 삭제하기": {
        UiLanguage.KO: "설정과 이 기기에 저장된 모든 앱 데이터 삭제하기",
        UiLanguage.EN: "Delete Settings and All App Data on This Device",
        UiLanguage.JA: "設定とこの端末のすべてのアプリデータを削除",
    },
    "밝게/어둡게 또는 시스템 설정을 따릅니다.": {
        UiLanguage.KO: "밝게/어둡게 또는 시스템 설정을 따릅니다.",
        UiLanguage.EN: "Follow light, dark, or system theme.",
        UiLanguage.JA: "ライト・ダークまたはシステム設定に従います。",
    },
    "버튼·선택 등에 쓰이는 강조 색상입니다.": {
        UiLanguage.KO: "버튼·선택 등에 쓰이는 강조 색상입니다.",
        UiLanguage.EN: "Accent color used for buttons and selections.",
        UiLanguage.JA: "ボタンや選択に使われるアクセントカラーです。",
    },
    "버튼·글자·아이콘·간격 등 모든 UI 요소를 같은 비율로 조정합니다. 다음 앱 실행부터 적용됩니다.": {
        UiLanguage.KO: "버튼·글자·아이콘·간격 등 모든 UI 요소를 같은 비율로 조정합니다. 다음 앱 실행부터 적용됩니다.",
        UiLanguage.EN: "Scales all UI elements proportionally. Takes effect on next app launch.",
        UiLanguage.JA: "ボタン・文字・アイコン・余白など全UI要素を同じ比率で調整します。次回起動時から適用されます。",
    },
    "전적 입력 버튼의 확대 애니메이션을 줄입니다.": {
        UiLanguage.KO: "전적 입력 버튼의 확대 애니메이션을 줄입니다.",
        UiLanguage.EN: "Reduces scale animations on record buttons.",
        UiLanguage.JA: "戦績入力ボタンの拡大アニメーションを抑えます。",
    },
    "애니메이션과 일부 시각 효과를 줄여 CPU·GPU 사용량을 낮춥니다. 기록과 동기화 기능은 그대로 유지됩니다.": {
        UiLanguage.KO: "애니메이션과 일부 시각 효과를 줄여 CPU·GPU 사용량을 낮춥니다. 기록과 동기화 기능은 그대로 유지됩니다.",
        UiLanguage.EN: "Reduces animations and visual effects to lower CPU/GPU usage. Recording and sync remain unchanged.",
        UiLanguage.JA: "アニメーションと一部の視覚効果を抑えてCPU・GPU使用量を下げます。記録と同期機能はそのまま維持されます。",
    },
    "끄면 입력·기록 표의 메모가 숨겨집니다. 기존 메모는 삭제되지 않습니다.": {
        UiLanguage.KO: "끄면 입력·기록 표의 메모가 숨겨집니다. 기존 메모는 삭제되지 않습니다.",
        UiLanguage.EN: "Hides memo fields in forms and tables when turned off. Existing memos are preserved.",
        UiLanguage.JA: "オフにすると入力・記録表のメモが非表示になります。既存のメモは削除されません。",
    },
    "앱 시작 시 기록할 모드를 선택합니다.": {
        UiLanguage.KO: "앱 시작 시 기록할 모드를 선택합니다.",
        UiLanguage.EN: "Select the mode to use when the app starts.",
        UiLanguage.JA: "アプリ起動時に記録するモードを選択します。",
    },
    "변동폭만 입력: 점수 변화의 절댓값만 입력하면 승/패에 따라 자동으로 더하거나 뺍니다. 변화한 점수 직접 입력: 경기 후 점수를 직접 입력합니다.": {
        UiLanguage.KO: "변동폭만 입력: 점수 변화의 절댓값만 입력하면 승/패에 따라 자동으로 더하거나 뺍니다. 변화한 점수 직접 입력: 경기 후 점수를 직접 입력합니다.",
        UiLanguage.EN: "Delta only: enter the absolute change and it is added or subtracted by Win/Loss. Direct score: enter the final post-match score.",
        UiLanguage.JA: "変動幅のみ入力: スコア変化の絶対値を入力すると勝敗に応じて自動加減算します。変化後のスコア直接入力: 対戦後のスコアを直接入力します。",
    },
    "설정 동기화는 로그인 후 사용할 수 있습니다.": {
        UiLanguage.KO: "설정 동기화는 로그인 후 사용할 수 있습니다.",
        UiLanguage.EN: "Settings sync is available after signing in.",
        UiLanguage.JA: "設定同期はログイン後に利用できます。",
    },
    "온라인 연결이 필요합니다.": {
        UiLanguage.KO: "온라인 연결이 필요합니다.",
        UiLanguage.EN: "An online connection is required.",
        UiLanguage.JA: "オンライン接続が必要です。",
    },
    "MDLogger는 Yu-Gi-Oh! MASTER DUEL을 위한 비공식 전적 기록 및 통계 도구이며, KONAMI 또는 관련 권리자와 제휴·후원·승인 관계가 없습니다. Yu-Gi-Oh! MASTER DUEL 및 관련 명칭, 표장, 게임 자산에 관한 권리는 각 권리자에게 있습니다.": {
        UiLanguage.KO: "MDLogger는 Yu-Gi-Oh! MASTER DUEL을 위한 비공식 전적 기록 및 통계 도구이며, KONAMI 또는 관련 권리자와 제휴·후원·승인 관계가 없습니다. Yu-Gi-Oh! MASTER DUEL 및 관련 명칭, 표장, 게임 자산에 관한 권리는 각 권리자에게 있습니다.",
        UiLanguage.EN: "MDLogger is an unofficial match tracker and statistics tool for Yu-Gi-Oh! MASTER DUEL and is not affiliated with, sponsored, or endorsed by KONAMI or related rights holders. All rights to Yu-Gi-Oh! MASTER DUEL and related names, marks, and assets belong to their respective owners.",
        UiLanguage.JA: "MDLoggerはYu-Gi-Oh! MASTER DUEL向けの非公式戦績記録・統計ツールであり、KONAMIまたは関連権利者との提携・後援・承認関係はありません。Yu-Gi-Oh! MASTER DUELおよび関連名称・標章・ゲーム資産に関する権利は各権利者に帰属します。",
    },
    "비공식 도구 및 권리 관계 안내": {
        UiLanguage.KO: "비공식 도구 및 권리 관계 안내",
        UiLanguage.EN: "Unofficial Tool & Rights Notice",
        UiLanguage.JA: "非公式ツールおよび権利関係のご案内",
    },
    "오픈소스 라이선스 안내": {
        UiLanguage.KO: "오픈소스 라이선스 안내",
        UiLanguage.EN: "Open Source Licenses",
        UiLanguage.JA: "オープンソースライセンスのご案内",
    },
    "오픈소스 라이선스 고지 파일을 찾을 수 없습니다. 앱을 다시 설치해 주세요.": {
        UiLanguage.KO: "오픈소스 라이선스 고지 파일을 찾을 수 없습니다. 앱을 다시 설치해 주세요.",
        UiLanguage.EN: "Could not find the open source license notice file. Please reinstall the app.",
        UiLanguage.JA: "オープンソースライセンス告知ファイルが見つかりません。アプリを再インストールしてください。",
    },
    "오픈소스 라이선스 고지 파일을 기본 문서 뷰어로 열 수 없습니다.": {
        UiLanguage.KO: "오픈소스 라이선스 고지 파일을 기본 문서 뷰어로 열 수 없습니다.",
        UiLanguage.EN: "Could not open the open source license notice file in the default viewer.",
        UiLanguage.JA: "オープンソースライセンス告知ファイルを既定のビューアーで開けませんでした。",
    },
    "이 앱이 관리하는 설정, 경기 기록, 프로필, 동기화 및 덱 캐시를 모두 삭제합니다.\n\n현재 및 앱이 기억하는 로그인 정보도 제거되며 시작 화면으로 돌아갑니다.\n서버에 저장된 계정과 데이터, 현재 데이터 폴더 외부 파일은 삭제되지 않습니다.\n\n계속하시겠습니까?": {
        UiLanguage.KO: "이 앱이 관리하는 설정, 경기 기록, 프로필, 동기화 및 덱 캐시를 모두 삭제합니다.\n\n현재 및 앱이 기억하는 로그인 정보도 제거되며 시작 화면으로 돌아갑니다.\n서버에 저장된 계정과 데이터, 현재 데이터 폴더 외부 파일은 삭제되지 않습니다.\n\n계속하시겠습니까?",
        UiLanguage.EN: "Deletes all app-managed settings, match records, profiles, sync state, and deck caches on this device.\n\nSaved sign-in credentials will also be removed and the app will return to the start screen.\nServer accounts/data and files outside the data folder are not deleted.\n\nDo you want to continue?",
        UiLanguage.JA: "このアプリが管理する設定、対戦記録、プロフィール、同期状態、デッキキャッシュをすべて削除します。\n\n保存されているログイン情報も削除され、起動画面に戻ります。\nサーバー上のアカウントとデータ、現在のデータフォルダ外のファイルは削除されません。\n\n続行しますか？",
    },
    "설정 업로드 완료": {
        UiLanguage.KO: "설정 업로드 완료",
        UiLanguage.EN: "Settings Uploaded",
        UiLanguage.JA: "設定アップロード完了",
    },
    "취향 설정을 업로드했습니다.": {
        UiLanguage.KO: "취향 설정을 업로드했습니다.",
        UiLanguage.EN: "Uploaded preference settings.",
        UiLanguage.JA: "好み設定をアップロードしました。",
    },
    "설정 다운로드 완료": {
        UiLanguage.KO: "설정 다운로드 완료",
        UiLanguage.EN: "Settings Downloaded",
        UiLanguage.JA: "設定ダウンロード完了",
    },
    "취향 설정을 적용했습니다.": {
        UiLanguage.KO: "취향 설정을 적용했습니다.",
        UiLanguage.EN: "Applied preference settings.",
        UiLanguage.JA: "好み設定を適用しました。",
    },
    "MDLogger · 계정": {
        UiLanguage.KO: "MDLogger · 계정",
        UiLanguage.EN: "MDLogger · Account",
        UiLanguage.JA: "MDLogger · アカウント",
    },
    "온라인 계정 또는 지속형 게스트로 시작할 수 있습니다.": {
        UiLanguage.KO: "온라인 계정 또는 지속형 게스트로 시작할 수 있습니다.",
        UiLanguage.EN: "Start with an online account or as a persistent guest.",
        UiLanguage.JA: "オンラインアカウントまたは継続型ゲストとして開始できます。",
    },
    "비밀번호 확인": {
        UiLanguage.KO: "비밀번호 확인",
        UiLanguage.EN: "Confirm Password",
        UiLanguage.JA: "パスワード確認",
    },
    "[필수] 만 14세 이상입니다": {
        UiLanguage.KO: "[필수] 만 14세 이상입니다",
        UiLanguage.EN: "[Required] I am 14 years of age or older",
        UiLanguage.JA: "[必須] 14歳以上です",
    },
    "[필수] 서비스 이용약관에 동의합니다": {
        UiLanguage.KO: "[필수] 서비스 이용약관에 동의합니다",
        UiLanguage.EN: "[Required] I agree to the Terms of Service",
        UiLanguage.JA: "[必須] 利用規約に同意します",
    },
    "[필수] 개인정보 수집·이용 및 국외 이전에 동의합니다": {
        UiLanguage.KO: "[필수] 개인정보 수집·이용 및 국외 이전에 동의합니다",
        UiLanguage.EN: "[Required] I agree to the collection, use, and cross-border transfer of personal data",
        UiLanguage.JA: "[必須] 個人情報の収集・利用および国外移転に同意します",
    },
    "비밀번호를 잊으셨나요?": {
        UiLanguage.KO: "비밀번호를 잊으셨나요?",
        UiLanguage.EN: "Forgot password?",
        UiLanguage.JA: "パスワードをお忘れですか？",
    },
    "또는": {
        UiLanguage.KO: "또는",
        UiLanguage.EN: "or",
        UiLanguage.JA: "または",
    },
    "본 서비스는 만 14세 이상만 이용 가능하며, 회원가입 시 서비스 이용약관 및 개인정보 처리방침에 동의해야 합니다.": {
        UiLanguage.KO: "본 서비스는 만 14세 이상만 이용 가능하며, 회원가입 시 서비스 이용약관 및 개인정보 처리방침에 동의해야 합니다.",
        UiLanguage.EN: "This service is available to users aged 14 and older. Creating an account requires agreeing to the Terms of Service and Privacy Policy.",
        UiLanguage.JA: "本サービスは14歳以上のみ利用可能であり、会員登録時には利用規約およびプライバシーポリシーへの同意が必要です。",
    },
    "이용약관": {
        UiLanguage.KO: "이용약관",
        UiLanguage.EN: "Terms of Service",
        UiLanguage.JA: "利用規約",
    },
    "이메일을 확인해 주세요": {
        UiLanguage.KO: "이메일을 확인해 주세요",
        UiLanguage.EN: "Please check your email",
        UiLanguage.JA: "メールをご確認ください",
    },
    "로그인으로 돌아가기": {
        UiLanguage.KO: "로그인으로 돌아가기",
        UiLanguage.EN: "Back to Log In",
        UiLanguage.JA: "ログインに戻る",
    },
    "새 계정 만들기": {
        UiLanguage.KO: "새 계정 만들기",
        UiLanguage.EN: "Create a New Account",
        UiLanguage.JA: "新しいアカウントを作成",
    },
    "계정 만들기": {
        UiLanguage.KO: "계정 만들기",
        UiLanguage.EN: "Create Account",
        UiLanguage.JA: "アカウント作成",
    },
    "이미 계정이 있습니다": {
        UiLanguage.KO: "이미 계정이 있습니다",
        UiLanguage.EN: "I already have an account",
        UiLanguage.JA: "既にアカウントをお持ちの方",
    },
    "{email} 주소로 보낸 인증 링크를 연 뒤 로그인해 주세요.": {
        UiLanguage.KO: "{email} 주소로 보낸 인증 링크를 연 뒤 로그인해 주세요.",
        UiLanguage.EN: "Open the verification link sent to {email}, then sign in.",
        UiLanguage.JA: "{email} 宛に送信された認証リンクを開いてからログインしてください。",
    },
    "인증 메일을 보내고 있습니다.": {
        UiLanguage.KO: "인증 메일을 보내고 있습니다.",
        UiLanguage.EN: "Sending verification email...",
        UiLanguage.JA: "認証メールを送信しています。",
    },
    "온라인 계정 설정이 없습니다. 게스트로는 계속 사용할 수 있습니다.": {
        UiLanguage.KO: "온라인 계정 설정이 없습니다. 게스트로는 계속 사용할 수 있습니다.",
        UiLanguage.EN: "Online account configuration is unavailable. You can continue as a guest.",
        UiLanguage.JA: "オンラインアカウント設定がありません。ゲストとして継続利用できます。",
    },
    "온라인 기능을 확인하고 있습니다…": {
        UiLanguage.KO: "온라인 기능을 확인하고 있습니다…",
        UiLanguage.EN: "Checking online access…",
        UiLanguage.JA: "オンライン機能を確認しています…",
    },
    "저장된 로그인 정보를 확인하고 있습니다…": {
        UiLanguage.KO: "저장된 로그인 정보를 확인하고 있습니다…",
        UiLanguage.EN: "Checking your saved session…",
        UiLanguage.JA: "保存されたログイン情報を確認しています…",
    },
    "요청을 처리하고 있습니다…": {
        UiLanguage.KO: "요청을 처리하고 있습니다…",
        UiLanguage.EN: "Processing request…",
        UiLanguage.JA: "リクエストを処理しています…",
    },
    "비밀번호는 6자 이상 입력해 주세요.": {
        UiLanguage.KO: "비밀번호는 6자 이상 입력해 주세요.",
        UiLanguage.EN: "Password must be at least 6 characters.",
        UiLanguage.JA: "パスワードは6文字以上入力してください。",
    },
    "비밀번호가 서로 다릅니다.": {
        UiLanguage.KO: "비밀번호가 서로 다릅니다.",
        UiLanguage.EN: "Passwords do not match.",
        UiLanguage.JA: "パスワードが一致しません。",
    },
    "필수 약관 및 만 14세 이상 확인에 모두 동의해 주세요.": {
        UiLanguage.KO: "필수 약관 및 만 14세 이상 확인에 모두 동의해 주세요.",
        UiLanguage.EN: "Please agree to all required terms and the 14+ age confirmation.",
        UiLanguage.JA: "必須規約および14歳以上の確認すべてに同意してください。",
    },
    "재설정 메일을 받을 이메일 주소를 입력해 주세요.": {
        UiLanguage.KO: "재설정 메일을 받을 이메일 주소를 입력해 주세요.",
        UiLanguage.EN: "Enter the email address to receive the password reset link.",
        UiLanguage.JA: "再設定メールを受け取るメールアドレスを入力してください。",
    },
    "계정으로 계속하기 전에 확인해 주세요": {
        UiLanguage.KO: "계정으로 계속하기 전에 확인해 주세요",
        UiLanguage.EN: "Please review before continuing with an account",
        UiLanguage.JA: "アカウントで続行する前にご確認ください",
    },
    "게스트로 계속하기 전에 확인해 주세요": {
        UiLanguage.KO: "게스트로 계속하기 전에 확인해 주세요",
        UiLanguage.EN: "Please review before continuing as a guest",
        UiLanguage.JA: "ゲストで続行する前にご確認ください",
    },
    "1. 개인정보 수집 및 동기화\n회원가입 시 이메일 주소와 계정 식별자(UUID), 기기 식별자 및 앱 버전 정보가 수집됩니다. 입력하신 듀얼 기록(승패, 선후공, 덱, 턴 수, 랭크·점수, 메모 등)은 기기 간 동기화 및 계정 복구를 위해 서버로 전송·저장됩니다.\n\n2. 전체 사용자 통계 활용\n입력하신 듀얼 기록 중 이메일과 개인 메모를 제외한 비식별 전적 데이터는 전체 사용자 메타 통계 및 상성 분석에 합산되어 활용됩니다.\n\n3. 국외 이전 및 보관\n데이터는 클라우드 인프라(Supabase Inc., AWS 해외 리전 등)에 암호화되어 전송·보관됩니다. 설정에서 언제든 데이터를 내보내거나 계정을 삭제할 수 있습니다.": {
        UiLanguage.KO: "1. 개인정보 수집 및 동기화\n회원가입 시 이메일 주소와 계정 식별자(UUID), 기기 식별자 및 앱 버전 정보가 수집됩니다. 입력하신 듀얼 기록(승패, 선후공, 덱, 턴 수, 랭크·점수, 메모 등)은 기기 간 동기화 및 계정 복구를 위해 서버로 전송·저장됩니다.\n\n2. 전체 사용자 통계 활용\n입력하신 듀얼 기록 중 이메일과 개인 메모를 제외한 비식별 전적 데이터는 전체 사용자 메타 통계 및 상성 분석에 합산되어 활용됩니다.\n\n3. 국외 이전 및 보관\n데이터는 클라우드 인프라(Supabase Inc., AWS 해외 리전 등)에 암호화되어 전송·보관됩니다. 설정에서 언제든 데이터를 내보내거나 계정을 삭제할 수 있습니다.",
        UiLanguage.EN: "1. Personal Data Collection & Sync\nWhen you register, your email address, account UUID, device identifier, and app version are collected. Your duel records (result, turn order, decks, turns, rank/score, memo, etc.) are transmitted and stored on the server for cross-device sync and account recovery.\n\n2. Aggregate Community Statistics\nDe-identified match data (excluding email and personal memos) is aggregated for community meta statistics and matchup analysis.\n\n3. Cross-Border Transfer & Storage\nData is encrypted in transit and stored on cloud infrastructure (Supabase Inc., AWS regions). You can export your data or delete your account anytime in Settings.",
        UiLanguage.JA: "1. 個人情報の収集および同期\n会員登録時にメールアドレス、アカウント識別子(UUID)、端末識別子、アプリバージョン情報が収集されます。入力したデュエル記録（勝敗、先攻・後攻、デッキ、ターン数、ランク・スコア、メモ等）は端末間同期およびアカウント復旧のためサーバーへ送信・保存されます。\n\n2. 全体統計への活用\n入力したデュエル記録のうちメールアドレスと個人メモを除いた非識別戦績データは、全体メタ統計および相性分析に集計・活用されます。\n\n3. 国外移転および保管\nデータはクラウドインフラ（Supabase Inc.、AWS海外リージョン等）に暗号化されて送信・保管されます。設定からいつでもデータのエクスポートやアカウント削除が可能です。",
    },
    "1. 로컬 저장 및 서버 전송\n게스트 기록은 이 컴퓨터에 먼저 저장되며, 네트워크 연결 시 전체 사용자 통계 산출을 위해 듀얼 전적 데이터(승패, 선후공, 덱, 턴 수, 랭크·점수 등)와 무작위 설치 식별자(UUID)가 서버로 자동 전송됩니다.\n\n2. 개인 메모 보호\n게스트 모드에서 작성한 개인 메모는 이 기기에만 저장되며 서버로 전송되지 않습니다.\n\n3. 국외 이전 및 계정 전환\n전송된 데이터는 클라우드 인프라(Supabase Inc., AWS 해외 리전 등)에 보관됩니다. 나중에 계정을 만들면 이 기기의 게스트 기록을 계정으로 가져올 수 있습니다.": {
        UiLanguage.KO: "1. 로컬 저장 및 서버 전송\n게스트 기록은 이 컴퓨터에 먼저 저장되며, 네트워크 연결 시 전체 사용자 통계 산출을 위해 듀얼 전적 데이터(승패, 선후공, 덱, 턴 수, 랭크·점수 등)와 무작위 설치 식별자(UUID)가 서버로 자동 전송됩니다.\n\n2. 개인 메모 보호\n게스트 모드에서 작성한 개인 메모는 이 기기에만 저장되며 서버로 전송되지 않습니다.\n\n3. 국외 이전 및 계정 전환\n전송된 데이터는 클라우드 인프라(Supabase Inc., AWS 해외 리전 등)에 보관됩니다. 나중에 계정을 만들면 이 기기의 게스트 기록을 계정으로 가져올 수 있습니다.",
        UiLanguage.EN: "1. Local Storage & Server Transmission\nGuest records are saved on this computer first. When online, duel match data (result, turn order, decks, turns, rank/score, etc.) and a random installation UUID are automatically sent to the server for aggregate statistics.\n\n2. Personal Memo Privacy\nPersonal memos written in guest mode stay only on this device and are never sent to the server.\n\n3. Cross-Border Storage & Account Upgrade\nTransmitted data is stored on cloud infrastructure (Supabase Inc., AWS regions). If you create an account later, you can import your guest records into your account.",
        UiLanguage.JA: "1. ローカル保存およびサーバー送信\nゲスト記録はこのPCにまず保存され、オンライン接続時に全体統計算出のためデュエル戦績データ（勝敗、先攻・後攻、デッキ、ターン数、ランク・スコア等）とランダムなインストール識別子(UUID)がサーバーへ自動送信されます。\n\n2. 個人メモの保護\nゲストモードで作成した個人メモはこの端末にのみ保存され、サーバーには送信されません。\n\n3. 国外移転およびアカウント移行\n送信されたデータはクラウドインフラ（Supabase Inc.、AWS海外リージョン等）に保管されます。後からアカウントを作成した場合、この端末のゲスト記録をアカウントへ取り込むことができます。",
    },
    "이 데이터 전송은 서비스 제공의 필수 조건입니다.": {
        UiLanguage.KO: "이 데이터 전송은 서비스 제공의 필수 조건입니다.",
        UiLanguage.EN: "This data transmission is required to use the service.",
        UiLanguage.JA: "このデータ送信はサービス提供の必須条件です。",
    },
    "개인정보 처리방침 전문 보기": {
        UiLanguage.KO: "개인정보 처리방침 전문 보기",
        UiLanguage.EN: "View Full Privacy Policy",
        UiLanguage.JA: "プライバシーポリシー全文を見る",
    },
    "돌아가기": {
        UiLanguage.KO: "돌아가기",
        UiLanguage.EN: "Back",
        UiLanguage.JA: "戻る",
    },
    "확인하고 계정으로 계속": {
        UiLanguage.KO: "확인하고 계정으로 계속",
        UiLanguage.EN: "Agree & Continue with Account",
        UiLanguage.JA: "確認してアカウントで続行",
    },
    "확인하고 게스트로 계속": {
        UiLanguage.KO: "확인하고 게스트로 계속",
        UiLanguage.EN: "Agree & Continue as Guest",
        UiLanguage.JA: "確認してゲストで続行",
    },
    "게스트 기록 {record_count}건이 있습니다.": {
        UiLanguage.KO: "게스트 기록 {record_count}건이 있습니다.",
        UiLanguage.EN: "You have {record_count} guest record(s).",
        UiLanguage.JA: "ゲスト記録が {record_count} 件あります。",
    },
    "이 기록을 현재 계정으로 가져올지 선택해 주세요. 원본 게스트 기록은 어떤 경우에도 삭제되지 않습니다.": {
        UiLanguage.KO: "이 기록을 현재 계정으로 가져올지 선택해 주세요. 원본 게스트 기록은 어떤 경우에도 삭제되지 않습니다.",
        UiLanguage.EN: "Choose whether to import these records into your account. Original guest records are never deleted.",
        UiLanguage.JA: "この記録を現在のアカウントに取り込むか選択してください。元のゲスト記録はいかなる場合も削除されません。",
    },
    "현재 계정으로 가져오기": {
        UiLanguage.KO: "현재 계정으로 가져오기",
        UiLanguage.EN: "Import into Current Account",
        UiLanguage.JA: "現在のアカウントに取り込む",
    },
    "기록을 계정으로 복사한 뒤 계정으로 전환합니다.": {
        UiLanguage.KO: "기록을 계정으로 복사한 뒤 계정으로 전환합니다.",
        UiLanguage.EN: "Copies guest records into the account and switches to the account.",
        UiLanguage.JA: "記録をアカウントにコピーしてからアカウントへ切り替えます。",
    },
    "게스트에 보관하고 계정으로 전환": {
        UiLanguage.KO: "게스트에 보관하고 계정으로 전환",
        UiLanguage.EN: "Keep in Guest & Switch to Account",
        UiLanguage.JA: "ゲストに残してアカウントへ切り替え",
    },
    "가져오지 않고 계정으로 전환합니다. 기록은 게스트에 남아 있습니다.": {
        UiLanguage.KO: "가져오지 않고 계정으로 전환합니다. 기록은 게스트에 남아 있습니다.",
        UiLanguage.EN: "Switches to the account without importing. Records remain in the guest profile.",
        UiLanguage.JA: "取り込まずにアカウントへ切り替えます。記録はゲストに残ります。",
    },
    "전환을 취소하고 게스트로 계속 사용합니다.": {
        UiLanguage.KO: "전환을 취소하고 게스트로 계속 사용합니다.",
        UiLanguage.EN: "Cancels switching and continues using the guest profile.",
        UiLanguage.JA: "切り替えをキャンセルしてゲストのまま利用します。",
    },
    "플레이 시각": {
        UiLanguage.KO: "플레이 시각",
        UiLanguage.EN: "Played At",
        UiLanguage.JA: "プレイ時刻",
    },
    "개인 메모": {
        UiLanguage.KO: "개인 메모",
        UiLanguage.EN: "Personal Memo",
        UiLanguage.JA: "個人メモ",
    },
    "삭제 상태": {
        UiLanguage.KO: "삭제 상태",
        UiLanguage.EN: "Deletion State",
        UiLanguage.JA: "削除状態",
    },
    "다른 장치와 이 장치에서 같은 기록을 변경했습니다.": {
        UiLanguage.KO: "다른 장치와 이 장치에서 같은 기록을 변경했습니다.",
        UiLanguage.EN: "The same record was modified on both this device and another device.",
        UiLanguage.JA: "別の端末とこの端末で同じ記録が変更されました。",
    },
    "어느 값도 자동으로 버리지 않습니다. 전체 버전을 선택하거나, 필드별 선택 내용을 확인한 뒤 적용하세요.": {
        UiLanguage.KO: "어느 값도 자동으로 버리지 않습니다. 전체 버전을 선택하거나, 필드별 선택 내용을 확인한 뒤 적용하세요.",
        UiLanguage.EN: "No values are discarded automatically. Choose an entire version or review your per-field selections before applying.",
        UiLanguage.JA: "どの値も自動では破棄されません。バージョン全体を選択するか、項目ごとの選択内容を確認してから適用してください。",
    },
    "가져올 휴대용 아카이브 선택": {
        UiLanguage.KO: "가져올 휴대용 아카이브 선택",
        UiLanguage.EN: "Select Portable Archive to Import",
        UiLanguage.JA: "インポートするポータブルアーカイブを選択",
    },
    "휴대용 아카이브(.mdlogger-export) 폴더를 선택하면 현재 프로필 DB로 가져옵니다.": {
        UiLanguage.KO: "휴대용 아카이브(.mdlogger-export) 폴더를 선택하면 현재 프로필 DB로 가져옵니다.",
        UiLanguage.EN: "Select a portable archive (.mdlogger-export) folder to import into the current profile DB.",
        UiLanguage.JA: "ポータブルアーカイブ(.mdlogger-export)フォルダを選択すると現在のプロフィールDBへインポートします。",
    },
    "아카이브 폴더 경로": {
        UiLanguage.KO: "아카이브 폴더 경로",
        UiLanguage.EN: "Archive folder path",
        UiLanguage.JA: "アーカイブフォルダのパス",
    },
    "찾아보기": {
        UiLanguage.KO: "찾아보기",
        UiLanguage.EN: "Browse",
        UiLanguage.JA: "参照",
    },
    "아카이브 폴더 선택": {
        UiLanguage.KO: "아카이브 폴더 선택",
        UiLanguage.EN: "Select Archive Folder",
        UiLanguage.JA: "アーカイブフォルダを選択",
    },
    "경로 필요": {
        UiLanguage.KO: "경로 필요",
        UiLanguage.EN: "Path Required",
        UiLanguage.JA: "パスが必要",
    },
    "휴대용 아카이브 폴더를 선택하세요.": {
        UiLanguage.KO: "휴대용 아카이브 폴더를 선택하세요.",
        UiLanguage.EN: "Please select a portable archive folder.",
        UiLanguage.JA: "ポータブルアーカイブフォルダを選択してください。",
    },
    "올바른 아카이브 폴더가 아닙니다. MDLogger에서 내보낸 폴더를 그대로 선택해 주세요.": {
        UiLanguage.KO: "올바른 아카이브 폴더가 아닙니다. MDLogger에서 내보낸 폴더를 그대로 선택해 주세요.",
        UiLanguage.EN: "This is not a valid archive folder. Select the original folder exported by MDLogger.",
        UiLanguage.JA: "有効なアーカイブフォルダーではありません。MDLoggerがエクスポートした元のフォルダーをそのまま選んでください。",
    },
    "이 앱은 해당 아카이브 형식을 지원하지 않습니다. 앱을 최신 버전으로 업데이트하거나 호환되는 버전에서 다시 내보낸 아카이브를 사용해 주세요.": {
        UiLanguage.KO: "이 앱은 해당 아카이브 형식을 지원하지 않습니다. 앱을 최신 버전으로 업데이트하거나 호환되는 버전에서 다시 내보낸 아카이브를 사용해 주세요.",
        UiLanguage.EN: "This version of MDLogger doesn't support the archive format. Update MDLogger or use an archive exported from a compatible version.",
        UiLanguage.JA: "このバージョンのMDLoggerはアーカイブ形式に対応していません。最新版に更新するか、対応するバージョンで出力したアーカイブを使ってください。",
    },
    "아카이브의 크기 또는 기록 수가 가져오기 한도를 넘었습니다. 더 작은 아카이브를 사용해 주세요.": {
        UiLanguage.KO: "아카이브의 크기 또는 기록 수가 가져오기 한도를 넘었습니다. 더 작은 아카이브를 사용해 주세요.",
        UiLanguage.EN: "The archive is too large or contains too many records to import. Use a smaller archive.",
        UiLanguage.JA: "アーカイブのサイズまたは記録件数がインポートの上限を超えています。より小さいアーカイブを使用してください。",
    },
    "아카이브의 무결성을 확인할 수 없어 기록을 가져오지 않았습니다. 변경되지 않은 원본을 사용하거나 다시 내보내 주세요.": {
        UiLanguage.KO: "아카이브의 무결성을 확인할 수 없어 기록을 가져오지 않았습니다. 변경되지 않은 원본을 사용하거나 다시 내보내 주세요.",
        UiLanguage.EN: "The archive failed its integrity check, so no records were imported. Use the original unmodified archive or export it again.",
        UiLanguage.JA: "アーカイブの整合性を確認できなかったため、記録はインポートされませんでした。変更していない元のアーカイブを使うか、再度エクスポートしてください。",
    },
    "아카이브 파일을 읽지 못했습니다. 폴더와 파일의 읽기 권한을 확인해 주세요.": {
        UiLanguage.KO: "아카이브 파일을 읽지 못했습니다. 폴더와 파일의 읽기 권한을 확인해 주세요.",
        UiLanguage.EN: "Could not read the archive files. Check that you have permission to read the folder and its files.",
        UiLanguage.JA: "アーカイブを読み取れませんでした。フォルダーとファイルの読み取り権限を確認してください。",
    },
    "아카이브의 기록 또는 형식이 올바르지 않습니다. 원본 앱에서 다시 내보내 주세요.": {
        UiLanguage.KO: "아카이브의 기록 또는 형식이 올바르지 않습니다. 원본 앱에서 다시 내보내 주세요.",
        UiLanguage.EN: "The archive's format or records are invalid. Export the archive again from the original MDLogger installation.",
        UiLanguage.JA: "アーカイブの形式または記録が無効です。元のMDLoggerで再度エクスポートしてください。",
    },
    "현재 프로필로 기록을 가져오지 못했습니다. 저장 공간과 데이터 폴더의 접근 권한을 확인한 뒤 다시 시도해 주세요.": {
        UiLanguage.KO: "현재 프로필로 기록을 가져오지 못했습니다. 저장 공간과 데이터 폴더의 접근 권한을 확인한 뒤 다시 시도해 주세요.",
        UiLanguage.EN: "Could not import records into the current profile. Check available disk space and permissions for the data folder, then try again.",
        UiLanguage.JA: "現在のプロフィールに記録をインポートできませんでした。空き容量とデータフォルダーへのアクセス権限を確認してからもう一度お試しください。",
    },
    "같은 이름의 폴더가 이미 있습니다. 다른 이름으로 저장해 주세요.": {
        UiLanguage.KO: "같은 이름의 폴더가 이미 있습니다. 다른 이름으로 저장해 주세요.",
        UiLanguage.EN: "A folder with that name already exists. Save the archive under a different name.",
        UiLanguage.JA: "同じ名前のフォルダーがすでにあります。別の名前で保存してください。",
    },
    "기록 수 또는 데이터 크기가 아카이브 내보내기 한도를 넘었습니다.": {
        UiLanguage.KO: "기록 수 또는 데이터 크기가 아카이브 내보내기 한도를 넘었습니다.",
        UiLanguage.EN: "The number of records or their size exceeds the archive export limit.",
        UiLanguage.JA: "記録件数またはデータサイズがアーカイブのエクスポート上限を超えています。",
    },
    "일부 기록의 형식이 올바르지 않아 아카이브를 만들지 못했습니다.": {
        UiLanguage.KO: "일부 기록의 형식이 올바르지 않아 아카이브를 만들지 못했습니다.",
        UiLanguage.EN: "Could not create the archive because some records are in an invalid format.",
        UiLanguage.JA: "一部の記録の形式が無効なため、アーカイブを作成できませんでした。",
    },
    "아카이브를 저장하지 못했습니다. 저장 공간과 대상 폴더의 쓰기 권한을 확인해 주세요.": {
        UiLanguage.KO: "아카이브를 저장하지 못했습니다. 저장 공간과 대상 폴더의 쓰기 권한을 확인해 주세요.",
        UiLanguage.EN: "Could not save the archive. Check available disk space and write permission for the destination folder.",
        UiLanguage.JA: "アーカイブを保存できませんでした。空き容量と保存先フォルダーへの書き込み権限を確認してください。",
    },
    "이미 있는 기록은 건너뛰며 삭제한 기록은 복원하지 않습니다.": {
        UiLanguage.KO: "이미 있는 기록은 건너뛰며 삭제한 기록은 복원하지 않습니다.",
        UiLanguage.EN: "Existing records are skipped. Deleted records are not restored.",
        UiLanguage.JA: "既存の記録はスキップされ、削除した記録は復元されません。",
    },
    "이미 가져온 아카이브입니다.": {
        UiLanguage.KO: "이미 가져온 아카이브입니다.",
        UiLanguage.EN: "This archive has already been imported.",
        UiLanguage.JA: "既にインポート済みのアーカイブです。",
    },
    "가져온 기록: {imported}개\n건너뛴 기록: {skipped}개\n실패한 기록: {failed}개": {
        UiLanguage.KO: "가져온 기록: {imported}개\n건너뛴 기록: {skipped}개\n실패한 기록: {failed}개",
        UiLanguage.EN: "Imported: {imported}\nSkipped: {skipped}\nFailed: {failed}",
        UiLanguage.JA: "インポート: {imported}件\nスキップ: {skipped}件\n失敗: {failed}件",
    },
    "가져오기 완료": {
        UiLanguage.KO: "가져오기 완료",
        UiLanguage.EN: "Import Complete",
        UiLanguage.JA: "インポート完了",
    },
    "MDLogger 업데이트": {
        UiLanguage.KO: "MDLogger 업데이트",
        UiLanguage.EN: "MDLogger Update",
        UiLanguage.JA: "MDLogger アップデート",
    },
    "새 버전 {version}을 사용할 수 있습니다.": {
        UiLanguage.KO: "새 버전 {version}을 사용할 수 있습니다.",
        UiLanguage.EN: "New version {version} is available.",
        UiLanguage.JA: "新しいバージョン {version} が利用可能です。",
    },
    "현재 버전: {current_version}\n설치 파일을 확인한 뒤 앱을 종료하고 업데이트합니다. Windows 관리자 권한 확인이 나타날 수 있습니다. 설치가 끝나면 앱이 다시 실행되며 기록은 보존됩니다.": {
        UiLanguage.KO: "현재 버전: {current_version}\n설치 파일을 확인한 뒤 앱을 종료하고 업데이트합니다. Windows 관리자 권한 확인이 나타날 수 있습니다. 설치가 끝나면 앱이 다시 실행되며 기록은 보존됩니다.",
        UiLanguage.EN: "Current version: {current_version}\nThe app will verify the installer, close, and update. A Windows administrator prompt may appear. After installation, the app restarts and your records are preserved.",
        UiLanguage.JA: "現在のバージョン: {current_version}\nインストーラーを確認した後、アプリを終了してアップデートします。Windowsの管理者権限確認が表示される場合があります。完了するとアプリが再起動し、記録は保持されます。",
    },
    "진행하려면 업데이트를 선택하세요.": {
        UiLanguage.KO: "진행하려면 업데이트를 선택하세요.",
        UiLanguage.EN: "Select Update to proceed.",
        UiLanguage.JA: "続行するにはアップデートを選択してください。",
    },
    "업데이트 상태": {
        UiLanguage.KO: "업데이트 상태",
        UiLanguage.EN: "Update Status",
        UiLanguage.JA: "アップデート状態",
    },
    "설치 파일을 내려받고 서명을 확인하고 있습니다.": {
        UiLanguage.KO: "설치 파일을 내려받고 서명을 확인하고 있습니다.",
        UiLanguage.EN: "Downloading installer and verifying signature...",
        UiLanguage.JA: "インストーラーをダウンロードし署名を確認しています。",
    },
    "안전하게 앱을 종료할 준비를 하고 있습니다.": {
        UiLanguage.KO: "안전하게 앱을 종료할 준비를 하고 있습니다.",
        UiLanguage.EN: "Preparing to close the app safely...",
        UiLanguage.JA: "安全にアプリを終了する準備をしています。",
    },
    "모드 편집": {
        UiLanguage.KO: "모드 편집",
        UiLanguage.EN: "Edit Mode",
        UiLanguage.JA: "モード編集",
    },
    "모드 추가": {
        UiLanguage.KO: "모드 추가",
        UiLanguage.EN: "Add Mode",
        UiLanguage.JA: "モード追加",
    },
    "월간 업데이트": {
        UiLanguage.KO: "월간 업데이트",
        UiLanguage.EN: "Monthly Update",
        UiLanguage.JA: "月次更新",
    },
    (
        "현재 UTC 월의 랭크·레이팅 모드를 생성하거나 활성화합니다.\n"
        "UTC 기준 매월 2일부터 이전 월 모드를 비활성화합니다.\n"
        "이벤트 포인트 모드는 그대로 유지합니다. 계속할까요?"
    ): {
        UiLanguage.KO: (
            "현재 UTC 월의 랭크·레이팅 모드를 생성하거나 활성화합니다.\n"
            "UTC 기준 매월 2일부터 이전 월 모드를 비활성화합니다.\n"
            "이벤트 포인트 모드는 그대로 유지합니다. 계속할까요?"
        ),
        UiLanguage.EN: (
            "Creates or activates ranked and rating modes for the current UTC month.\n"
            "Starting on the 2nd of the month in UTC, it deactivates the previous month's modes.\n"
            "Event points modes stay as they are. Continue?"
        ),
        UiLanguage.JA: (
            "UTCの今月分のランク・レーティングモードを作成または有効化します。\n"
            "UTCで毎月2日以降は、前月のモードを無効化します。\n"
            "イベントポイントモードはそのまま維持します。続行しますか？"
        ),
    },
    "활성화한 모드 ({ids})": {
        UiLanguage.KO: "활성화한 모드 ({ids})",
        UiLanguage.EN: "Activated modes ({ids})",
        UiLanguage.JA: "有効化したモード（{ids}）",
    },
    "비활성화한 모드 ({ids})": {
        UiLanguage.KO: "비활성화한 모드 ({ids})",
        UiLanguage.EN: "Deactivated modes ({ids})",
        UiLanguage.JA: "無効化したモード（{ids}）",
    },
    "이미 최신 상태여서 변경된 모드가 없습니다.": {
        UiLanguage.KO: "이미 최신 상태여서 변경된 모드가 없습니다.",
        UiLanguage.EN: "Modes are already up to date.",
        UiLanguage.JA: "モードはすでに最新の状態です。",
    },
    "예: dc-cup-2026-09": {
        UiLanguage.KO: "예: dc-cup-2026-09",
        UiLanguage.EN: "e.g. dc-cup-2026-09",
        UiLanguage.JA: "例: dc-cup-2026-09",
    },
    "모드 id *": {
        UiLanguage.KO: "모드 id *",
        UiLanguage.EN: "Mode ID *",
        UiLanguage.JA: "モードID *",
    },
    "종류 *": {
        UiLanguage.KO: "종류 *",
        UiLanguage.EN: "Kind *",
        UiLanguage.JA: "種別 *",
    },
    "예: 26.09 DC컵": {
        UiLanguage.KO: "예: 26.09 DC컵",
        UiLanguage.EN: "e.g. 26.09 DC Cup",
        UiLanguage.JA: "例: 26.09 DCカップ",
    },
    "표시명 *": {
        UiLanguage.KO: "표시명 *",
        UiLanguage.EN: "Display Name *",
        UiLanguage.JA: "表示名 *",
    },
    "예: dc_cup_2026_09": {
        UiLanguage.KO: "예: dc_cup_2026_09",
        UiLanguage.EN: "e.g. dc_cup_2026_09",
        UiLanguage.JA: "例: dc_cup_2026_09",
    },
    "문맥 id *": {
        UiLanguage.KO: "문맥 id *",
        UiLanguage.EN: "Context ID *",
        UiLanguage.JA: "コンテキストID *",
    },
    "예: 26.09": {
        UiLanguage.KO: "예: 26.09",
        UiLanguage.EN: "e.g. 26.09",
        UiLanguage.JA: "例: 26.09",
    },
    "시즌 표기": {
        UiLanguage.KO: "시즌 표기",
        UiLanguage.EN: "Season Label",
        UiLanguage.JA: "シーズン表記",
    },
    "예: 2": {
        UiLanguage.KO: "예: 2",
        UiLanguage.EN: "e.g. 2",
        UiLanguage.JA: "例: 2",
    },
    "활성 (일반 앱에서 기록 추가 가능)": {
        UiLanguage.KO: "활성 (일반 앱에서 기록 추가 가능)",
        UiLanguage.EN: "Active (available for recording in app)",
        UiLanguage.JA: "有効 (通常アプリで記録追加可能)",
    },
    "서버에 저장": {
        UiLanguage.KO: "서버에 저장",
        UiLanguage.EN: "Save to Server",
        UiLanguage.JA: "サーバーに保存",
    },
    "모드 id, 표시명, 문맥 id는 필수입니다.": {
        UiLanguage.KO: "모드 id, 표시명, 문맥 id는 필수입니다.",
        UiLanguage.EN: "Mode ID, Display Name, and Context ID are required.",
        UiLanguage.JA: "モードID、表示名、コンテキストIDは必須です。",
    },
    "정렬 순서는 정수여야 합니다.": {
        UiLanguage.KO: "정렬 순서는 정수여야 합니다.",
        UiLanguage.EN: "Sort order must be an integer.",
        UiLanguage.JA: "並び順は整数である必要があります。",
    },
    "MDLogger 관리자 — 모드/시즌 관리": {
        UiLanguage.KO: "MDLogger 관리자 — 모드/시즌 관리",
        UiLanguage.EN: "MDLogger Admin — Mode/Season Manager",
        UiLanguage.JA: "MDLogger 管理者 — モード/シーズン管理",
    },
    "모드/시즌 관리": {
        UiLanguage.KO: "모드/시즌 관리",
        UiLanguage.EN: "Mode/Season Manager",
        UiLanguage.JA: "モード/シーズン管理",
    },
    "서버 game_modes 기준정보를 관리합니다. 저장한 변경은 일반 앱의 다음 동기화에서 반영됩니다.": {
        UiLanguage.KO: "서버 game_modes 기준정보를 관리합니다. 저장한 변경은 일반 앱의 다음 동기화에서 반영됩니다.",
        UiLanguage.EN: "Manages server game_modes reference data. Saved changes apply on the next sync in the app.",
        UiLanguage.JA: "サーバーの game_modes 基準情報を管理します。保存した変更は通常アプリの次回同期で反映されます。",
    },
    "연결 대상: {url}": {
        UiLanguage.KO: "연결 대상: {url}",
        UiLanguage.EN: "Connected to: {url}",
        UiLanguage.JA: "接続先: {url}",
    },
    "표시명": {
        UiLanguage.KO: "표시명",
        UiLanguage.EN: "Display Name",
        UiLanguage.JA: "表示名",
    },
    "문맥 id": {
        UiLanguage.KO: "문맥 id",
        UiLanguage.EN: "Context ID",
        UiLanguage.JA: "コンテキストID",
    },
    "활성/비활성 전환": {
        UiLanguage.KO: "활성/비활성 전환",
        UiLanguage.EN: "Toggle Active",
        UiLanguage.JA: "有効/無効切替",
    },
    "서버 기준정보를 불러오는 중입니다.": {
        UiLanguage.KO: "서버 기준정보를 불러오는 중입니다.",
        UiLanguage.EN: "Loading server reference data...",
        UiLanguage.JA: "サーバー基準情報を読み込んでいます。",
    },
    "작업 상태": {
        UiLanguage.KO: "작업 상태",
        UiLanguage.EN: "Operation Status",
        UiLanguage.JA: "作業状態",
    },
    "모드 목록을 불러오는 중입니다.": {
        UiLanguage.KO: "모드 목록을 불러오는 중입니다.",
        UiLanguage.EN: "Loading mode list...",
        UiLanguage.JA: "モード一覧を読み込んでいます。",
    },
    "비활성": {
        UiLanguage.KO: "비활성",
        UiLanguage.EN: "Inactive",
        UiLanguage.JA: "無効",
    },
    "모드 {count}개를 서버에서 불러왔습니다.": {
        UiLanguage.KO: "모드 {count}개를 서버에서 불러왔습니다.",
        UiLanguage.EN: "Loaded {count} mode(s) from the server.",
        UiLanguage.JA: "サーバーからモード {count} 件を読み込みました。",
    },
    "모드를 저장하는 중입니다.": {
        UiLanguage.KO: "모드를 저장하는 중입니다.",
        UiLanguage.EN: "Saving mode...",
        UiLanguage.JA: "モードを保存しています。",
    },
    "편집할 모드를 먼저 선택하세요.": {
        UiLanguage.KO: "편집할 모드를 먼저 선택하세요.",
        UiLanguage.EN: "Select a mode to edit first.",
        UiLanguage.JA: "編集するモードを先に選択してください。",
    },
    "전환할 모드를 먼저 선택하세요.": {
        UiLanguage.KO: "전환할 모드를 먼저 선택하세요.",
        UiLanguage.EN: "Select a mode to toggle first.",
        UiLanguage.JA: "切り替えるモードを先に選択してください。",
    },
    "모드 상태를 저장하는 중입니다.": {
        UiLanguage.KO: "모드 상태를 저장하는 중입니다.",
        UiLanguage.EN: "Saving mode status...",
        UiLanguage.JA: "モード状態を保存しています。",
    },
    "삭제할 모드를 먼저 선택하세요.": {
        UiLanguage.KO: "삭제할 모드를 먼저 선택하세요.",
        UiLanguage.EN: "Select a mode to delete first.",
        UiLanguage.JA: "削除するモードを先に選択してください。",
    },
    "서버에서 모드 '{mode_id}'를 삭제할까요?\n\n기존 기록 보존을 위해 비활성화를 우선 권장합니다.": {
        UiLanguage.KO: "서버에서 모드 '{mode_id}'를 삭제할까요?\n\n기존 기록 보존을 위해 비활성화를 우선 권장합니다.",
        UiLanguage.EN: "Delete mode '{mode_id}' from the server?\n\nDeactivating is recommended instead to preserve existing records.",
        UiLanguage.JA: "サーバーからモード '{mode_id}' を削除しますか？\n\n既存の記録を保持するため、無効化を推奨します。",
    },
    "모드를 삭제하는 중입니다.": {
        UiLanguage.KO: "모드를 삭제하는 중입니다.",
        UiLanguage.EN: "Deleting mode...",
        UiLanguage.JA: "モードを削除しています。",
    },
    "모드 선택": {
        UiLanguage.KO: "모드 선택",
        UiLanguage.EN: "Select Mode",
        UiLanguage.JA: "モード選択",
    },
    "서버 요청 실패": {
        UiLanguage.KO: "서버 요청 실패",
        UiLanguage.EN: "Server Request Failed",
        UiLanguage.JA: "サーバーリクエスト失敗",
    },
    "게스트 기록을 가져오지 못했습니다. 게스트 데이터는 그대로 보존됩니다.\n{error}": {
        UiLanguage.KO: "게스트 기록을 가져오지 못했습니다. 게스트 데이터는 그대로 보존됩니다.\n{error}",
        UiLanguage.EN: "Could not import guest records. Guest data remains intact.\n{error}",
        UiLanguage.JA: "ゲスト記録を取り込めませんでした。ゲストデータはそのまま保持されます。\n{error}",
    },
    "{skipped_count}건은 이미 계정에 있어 건너뛰었습니다.": {
        UiLanguage.KO: "{skipped_count}건은 이미 계정에 있어 건너뛰었습니다.",
        UiLanguage.EN: "{skipped_count} record(s) were already in the account and skipped.",
        UiLanguage.JA: "{skipped_count}件は既にアカウントにあるためスキップしました。",
    },
    "{error} OS 보안 저장소를 확인한 뒤 다시 시도해 주세요.": {
        UiLanguage.KO: "{error} OS 보안 저장소를 확인한 뒤 다시 시도해 주세요.",
        UiLanguage.EN: "{error} Check your OS credential store and try again.",
        UiLanguage.JA: "{error} OSのセキュリティストレージを確認してから再試行してください。",
    },
    "최신 충돌 정보를 불러오지 못했습니다. 잠시 후 다시 열어 주세요.": {
        UiLanguage.KO: "최신 충돌 정보를 불러오지 못했습니다. 잠시 후 다시 열어 주세요.",
        UiLanguage.EN: "Could not load the latest conflict information. Please reopen shortly.",
        UiLanguage.JA: "最新の競合情報を読み込めませんでした。しばらくしてから再度開いてください。",
    },
    "충돌 해결 요청을 시작하지 못했습니다. 잠시 후 다시 시도해 주세요.": {
        UiLanguage.KO: "충돌 해결 요청을 시작하지 못했습니다. 잠시 후 다시 시도해 주세요.",
        UiLanguage.EN: "Could not start the conflict resolution request. Please try again shortly.",
        UiLanguage.JA: "競合解決リクエストを開始できませんでした。しばらくしてから再試行してください。",
    },
    "최신 충돌 정보를 불러오지 못했습니다. 창을 닫고 다시 열어 주세요.": {
        UiLanguage.KO: "최신 충돌 정보를 불러오지 못했습니다. 창을 닫고 다시 열어 주세요.",
        UiLanguage.EN: "Could not load the latest conflict information. Please close and reopen the window.",
        UiLanguage.JA: "最新の競合情報を読み込めませんでした。ウィンドウを閉じて再度開いてください。",
    },
    "이 충돌은 이미 해결되었거나 더 이상 존재하지 않습니다. 창을 닫아 주세요.": {
        UiLanguage.KO: "이 충돌은 이미 해결되었거나 더 이상 존재하지 않습니다. 창을 닫아 주세요.",
        UiLanguage.EN: "This conflict has already been resolved or no longer exists. Please close the window.",
        UiLanguage.JA: "この競合は既に解決されたか存在しません。ウィンドウを閉じてください。",
    },
    "충돌을 해결하지 못했습니다.": {
        UiLanguage.KO: "충돌을 해결하지 못했습니다.",
        UiLanguage.EN: "Could not resolve the conflict.",
        UiLanguage.JA: "競合を解決できませんでした。",
    },
    "잠시 후 다시 적용해 주세요.": {
        UiLanguage.KO: "잠시 후 다시 적용해 주세요.",
        UiLanguage.EN: "Please try applying again shortly.",
        UiLanguage.JA: "しばらくしてから再度適用してください。",
    },
    "인증 요청을 완료하지 못했습니다. 잠시 후 다시 시도해 주세요.": {
        UiLanguage.KO: "인증 요청을 완료하지 못했습니다. 잠시 후 다시 시도해 주세요.",
        UiLanguage.EN: "Could not complete the authentication request. Please try again shortly.",
        UiLanguage.JA: "認証リクエストを完了できませんでした。しばらくしてから再試行してください。",
    },
    "인증 메일을 보내지 못했습니다. 잠시 후 다시 시도해 주세요.": {
        UiLanguage.KO: "인증 메일을 보내지 못했습니다. 잠시 후 다시 시도해 주세요.",
        UiLanguage.EN: "Could not send the verification email. Please try again shortly.",
        UiLanguage.JA: "認証メールを送信できませんでした。しばらくしてから再試行してください。",
    },
    "온라인 계정 세션을 저장할 수 없습니다.": {
        UiLanguage.KO: "온라인 계정 세션을 저장할 수 없습니다.",
        UiLanguage.EN: "Could not save the online account session.",
        UiLanguage.JA: "オンラインアカウントのセッションを保存できません。",
    },
    "인증 상태가 변경되어 로그인 요청을 취소했습니다. 다시 로그인해 주세요.": {
        UiLanguage.KO: "인증 상태가 변경되어 로그인 요청을 취소했습니다. 다시 로그인해 주세요.",
        UiLanguage.EN: "Authentication state changed, so the sign-in request was cancelled. Please sign in again.",
        UiLanguage.JA: "認証状態が変更されたためログイン要求をキャンセルしました。再度ログインしてください。",
    },
    "로그인은 완료했지만 자동 로그인 상태를 저장하지 못했습니다. 앱을 다시 시작하면 로그인해 주세요.": {
        UiLanguage.KO: "로그인은 완료했지만 자동 로그인 상태를 저장하지 못했습니다. 앱을 다시 시작하면 로그인해 주세요.",
        UiLanguage.EN: "Signed in, but could not save auto sign-in state. Please sign in again next time you start the app.",
        UiLanguage.JA: "ログインは完了しましたが自動ログイン状態を保存できませんでした。次回起動時にログインしてください。",
    },
    "동의 상태를 저장할 수 없습니다. {error}": {
        UiLanguage.KO: "동의 상태를 저장할 수 없습니다. {error}",
        UiLanguage.EN: "Could not save consent status. {error}",
        UiLanguage.JA: "同意状態を保存できません。{error}",
    },
    "로컬 데이터 파일과 저장 공간을 확인해 주세요.": {
        UiLanguage.KO: "로컬 데이터 파일과 저장 공간을 확인해 주세요.",
        UiLanguage.EN: "Please check your local data files and available disk space.",
        UiLanguage.JA: "ローカルデータファイルと空き容量を確認してください。",
    },
    "프로필을 열 수 없습니다. {detail}": {
        UiLanguage.KO: "프로필을 열 수 없습니다. {detail}",
        UiLanguage.EN: "Could not open the profile. {detail}",
        UiLanguage.JA: "プロフィールを開けません。{detail}",
    },
    "동기화를 중지하거나 열린 창을 안전하게 닫지 못했습니다. 동기화 상태를 확인한 뒤 다시 시도해 주세요.": {
        UiLanguage.KO: "동기화를 중지하거나 열린 창을 안전하게 닫지 못했습니다. 동기화 상태를 확인한 뒤 다시 시도해 주세요.",
        UiLanguage.EN: "MDLogger could not safely stop syncing or close an open window. Check the sync status and try again.",
        UiLanguage.JA: "同期を安全に停止できなかったか、開いているウィンドウを閉じられませんでした。同期の状態を確認してからもう一度お試しください。",
    },
    "{error}\nOS 보안 저장소를 확인한 뒤 다시 시도해 주세요.": {
        UiLanguage.KO: "{error}\nOS 보안 저장소를 확인한 뒤 다시 시도해 주세요.",
        UiLanguage.EN: "{error}\nCheck your OS credential store and try again.",
        UiLanguage.JA: "{error}\nOSのセキュリティストレージを確認してから再試行してください。",
    },
    "저장된 로그인 정보를 모두 제거하지 못했습니다. 다른 MDLogger 창을 닫고 OS 보안 저장소를 확인한 뒤 다시 시도해 주세요.": {
        UiLanguage.KO: "저장된 로그인 정보를 모두 제거하지 못했습니다. 다른 MDLogger 창을 닫고 OS 보안 저장소를 확인한 뒤 다시 시도해 주세요.",
        UiLanguage.EN: "Could not remove all saved sign-in credentials. Close other MDLogger windows, check your system credential store, and try again.",
        UiLanguage.JA: "保存したログイン情報をすべて削除できませんでした。他のMDLoggerウィンドウを閉じ、OSの資格情報ストアを確認してからもう一度お試しください。",
    },
    "초기화 복구를 완료하지 못해 데이터 사용을 중지했습니다. 복구 자료는 보존되어 있습니다. 저장 공간과 파일 접근 권한을 확인한 뒤 앱을 다시 실행해 주세요.": {
        UiLanguage.KO: "초기화 복구를 완료하지 못해 데이터 사용을 중지했습니다. 복구 자료는 보존되어 있습니다. 저장 공간과 파일 접근 권한을 확인한 뒤 앱을 다시 실행해 주세요.",
        UiLanguage.EN: "MDLogger could not finish recovering from the reset and has stopped using local data. Recovery files were kept. Check available disk space and file permissions, then restart MDLogger.",
        UiLanguage.JA: "初期化からの復旧を完了できなかったため、ローカルデータの利用を停止しました。復旧用ファイルは保持されています。空き容量とファイルへのアクセス権限を確認し、MDLoggerを再起動してください。",
    },
    "데이터 복구가 완료되기 전에는 프로필을 열 수 없습니다.": {
        UiLanguage.KO: "데이터 복구가 완료되기 전에는 프로필을 열 수 없습니다.",
        UiLanguage.EN: "Profiles cannot be opened until data recovery is complete.",
        UiLanguage.JA: "データ復旧が完了するまでプロフィールを開けません。",
    },
    "초기화 중 오류가 발생했습니다. 복구 절차를 수행했습니다. 로그인 정보는 다시 입력해야 할 수 있습니다.": {
        UiLanguage.KO: "초기화 중 오류가 발생했습니다. 복구 절차를 수행했습니다. 로그인 정보는 다시 입력해야 할 수 있습니다.",
        UiLanguage.EN: "The reset failed. MDLogger ran its recovery procedure. You may need to sign in again.",
        UiLanguage.JA: "初期化に失敗したため、復旧処理を実行しました。再度ログインが必要な場合があります。",
    },
    "저장된 로그인 정보를 모두 제거할 수 없습니다.": {
        UiLanguage.KO: "저장된 로그인 정보를 모두 제거할 수 없습니다.",
        UiLanguage.EN: "Could not remove all saved sign-in credentials.",
        UiLanguage.JA: "保存されたログイン情報をすべて削除できませんでした。",
    },
    "저장된 로그인 정보를 제거할 수 없습니다.": {
        UiLanguage.KO: "저장된 로그인 정보를 제거할 수 없습니다.",
        UiLanguage.EN: "Could not remove saved sign-in credentials.",
        UiLanguage.JA: "保存されたログイン情報を削除できませんでした。",
    },
    "재시도 항목을 다시 처리하지 못했습니다.\n{error}\n자동으로 다시 시도됩니다.": {
        UiLanguage.KO: "재시도 항목을 다시 처리하지 못했습니다.\n{error}\n자동으로 다시 시도됩니다.",
        UiLanguage.EN: "Could not reprocess retry items.\n{error}\nThey will be retried automatically.",
        UiLanguage.JA: "再試行項目を処理できませんでした。\n{error}\n自動的に再試行されます。",
    },
    "JSON 문서 (*.json)": {
        UiLanguage.KO: "JSON 문서 (*.json)",
        UiLanguage.EN: "JSON Document (*.json)",
        UiLanguage.JA: "JSON ドキュメント (*.json)",
    },
    "파일을 저장하지 못했습니다.\n{error}": {
        UiLanguage.KO: "파일을 저장하지 못했습니다.\n{error}",
        UiLanguage.EN: "Could not save the file.\n{error}",
        UiLanguage.JA: "ファイルを保存できませんでした。\n{error}",
    },
    "계정 개인 데이터를 저장했습니다.\n{path}": {
        UiLanguage.KO: "계정 개인 데이터를 저장했습니다.\n{path}",
        UiLanguage.EN: "Saved account personal data.\n{path}",
        UiLanguage.JA: "アカウントの個人データを保存しました。\n{path}",
    },
    "모든 기기에서 이 계정을 로그아웃합니다. 이 기기의 로컬 기록은 유지됩니다.\n계속할까요?": {
        UiLanguage.KO: "모든 기기에서 이 계정을 로그아웃합니다. 이 기기의 로컬 기록은 유지됩니다.\n계속할까요?",
        UiLanguage.EN: "Signs out this account on all devices. Local records on this device are kept.\nContinue?",
        UiLanguage.JA: "すべての端末からこのアカウントをログアウトします。この端末のローカル記録は維持されます。\n続行しますか？",
    },
    "{count}대의 기기에서 로그아웃하였습니다.": {
        UiLanguage.KO: "{count}대의 기기에서 로그아웃하였습니다.",
        UiLanguage.EN: "Signed out from {count} device(s).",
        UiLanguage.JA: "{count}台の端末からログアウトしました。",
    },
    "계정과 서버에 저장된 개인 기록(경기, 메모, 장치 정보 등)을 삭제합니다.\n이 기기의 로컬 데이터는 삭제되지 않습니다. 듀얼 환경 분석용으로 이미 보관된 관측 데이터는 삭제되거나 철회되지 않습니다.\n\n계정을 삭제할까요?": {
        UiLanguage.KO: "계정과 서버에 저장된 개인 기록(경기, 메모, 장치 정보 등)을 삭제합니다.\n이 기기의 로컬 데이터는 삭제되지 않습니다. 듀얼 환경 분석용으로 이미 보관된 관측 데이터는 삭제되거나 철회되지 않습니다.\n\n계정을 삭제할까요?",
        UiLanguage.EN: "This deletes your account and personal records on the server, including matches, notes, and device information.\nIt does not delete local data on this device. Data already retained for Duel environment analysis is neither deleted nor withdrawn.\n\nDelete your account?",
        UiLanguage.JA: "アカウントとサーバーに保存されている個人記録（対戦記録、メモ、端末情報など）を削除します。\nこの端末のローカルデータは削除されません。デュエル環境の分析用にすでに保存されている観測データの削除や撤回は行われません。\n\nアカウントを削除しますか？",
    },
    "이메일 인증 후 로그인해 주세요.": {
        UiLanguage.KO: "이메일 인증 후 로그인해 주세요.",
        UiLanguage.EN: "Please verify your email before signing in.",
        UiLanguage.JA: "メール認証後にログインしてください。",
    },
    "네트워크에 연결할 수 없습니다. 연결을 확인하거나 게스트로 계속해 주세요.": {
        UiLanguage.KO: "네트워크에 연결할 수 없습니다. 연결을 확인하거나 게스트로 계속해 주세요.",
        UiLanguage.EN: "Cannot connect to the network. Check your connection or continue as a guest.",
        UiLanguage.JA: "ネットワークに接続できません。接続を確認するかゲストで続行してください。",
    },
    "인증 서버가 요청을 처리하지 못했습니다. 잠시 후 다시 시도해 주세요.{hint}": {
        UiLanguage.KO: "인증 서버가 요청을 처리하지 못했습니다. 잠시 후 다시 시도해 주세요.{hint}",
        UiLanguage.EN: "The authentication server could not process the request. Please try again shortly.{hint}",
        UiLanguage.JA: "認証サーバーがリクエストを処理できませんでした。しばらくしてから再試行してください。{hint}",
    },
    " (코드: {code})": {
        UiLanguage.KO: " (코드: {code})",
        UiLanguage.EN: " (code: {code})",
        UiLanguage.JA: " (コード: {code})",
    },
    "업데이트 준비 취소를 확인하지 못했습니다. 다시 시도해 주세요.": {
        UiLanguage.KO: "업데이트 준비 취소를 확인하지 못했습니다. 다시 시도해 주세요.",
        UiLanguage.EN: "Could not confirm cancellation of update preparation. Please try again.",
        UiLanguage.JA: "アップデート準備のキャンセルを確認できませんでした。再試行してください。",
    },
    "업데이트 다운로드를 취소했습니다.": {
        UiLanguage.KO: "업데이트 다운로드를 취소했습니다.",
        UiLanguage.EN: "The update download was canceled.",
        UiLanguage.JA: "更新ファイルのダウンロードをキャンセルしました。",
    },
    "업데이트 서버에 연결하지 못했습니다. 인터넷 연결을 확인한 뒤 다시 시도해 주세요.": {
        UiLanguage.KO: "업데이트 서버에 연결하지 못했습니다. 인터넷 연결을 확인한 뒤 다시 시도해 주세요.",
        UiLanguage.EN: "Could not reach the update server. Check your internet connection and try again.",
        UiLanguage.JA: "更新サーバーに接続できませんでした。インターネット接続を確認してからもう一度お試しください。",
    },
    "업데이트 설치 준비 시간이 초과되었습니다. 앱은 계속 사용할 수 있습니다.": {
        UiLanguage.KO: "업데이트 설치 준비 시간이 초과되었습니다. 앱은 계속 사용할 수 있습니다.",
        UiLanguage.EN: "Preparation for the update timed out. You can continue using the app.",
        UiLanguage.JA: "更新の準備が時間内に終わりませんでした。アプリは引き続き使用できます。",
    },
    "업데이트 다운로드 시간이 초과되었습니다. 잠시 후 다시 시도해 주세요.": {
        UiLanguage.KO: "업데이트 다운로드 시간이 초과되었습니다. 잠시 후 다시 시도해 주세요.",
        UiLanguage.EN: "The update download timed out. Try again in a moment.",
        UiLanguage.JA: "更新ファイルのダウンロードが時間切れになりました。しばらくしてからもう一度お試しください。",
    },
    "업데이트 서명이 만료되었거나 아직 유효하지 않습니다. 기기의 날짜와 시간을 확인해 주세요.": {
        UiLanguage.KO: "업데이트 서명이 만료되었거나 아직 유효하지 않습니다. 기기의 날짜와 시간을 확인해 주세요.",
        UiLanguage.EN: "The update signature has expired or is not yet valid. Check your device's date and time.",
        UiLanguage.JA: "更新ファイルの署名が期限切れか、まだ有効ではありません。端末の日付と時刻を確認してください。",
    },
    "업데이트에 필요한 구성 요소를 찾을 수 없습니다. 공식 배포 페이지에서 MDLogger를 다시 설치해 주세요.": {
        UiLanguage.KO: "업데이트에 필요한 구성 요소를 찾을 수 없습니다. 공식 배포 페이지에서 MDLogger를 다시 설치해 주세요.",
        UiLanguage.EN: "A component required for updates is missing. Reinstall MDLogger from the official release page.",
        UiLanguage.JA: "更新に必要なファイルが見つかりません。公式配布ページからMDLoggerを再インストールしてください。",
    },
    "설치 파일을 검증하지 못해 업데이트하지 않았습니다. 파일을 다시 내려받아 주세요.": {
        UiLanguage.KO: "설치 파일을 검증하지 못해 업데이트하지 않았습니다. 파일을 다시 내려받아 주세요.",
        UiLanguage.EN: "The installer could not be verified, so the update was not installed. Download the installer again.",
        UiLanguage.JA: "インストーラーを検証できなかったため、更新しませんでした。インストーラーを再度ダウンロードしてください。",
    },
    "업데이트 파일을 읽거나 쓸 수 없습니다. 저장 공간과 접근 권한을 확인해 주세요.": {
        UiLanguage.KO: "업데이트 파일을 읽거나 쓸 수 없습니다. 저장 공간과 접근 권한을 확인해 주세요.",
        UiLanguage.EN: "Could not read or write the update files. Check your available disk space and file permissions.",
        UiLanguage.JA: "更新ファイルを読み取れないか、書き込めませんでした。空き容量とアクセス権限を確認してください。",
    },
    "공식 업데이트 정보를 검증하지 못했습니다. 설치하지 않았으니 잠시 후 다시 확인해 주세요.": {
        UiLanguage.KO: "공식 업데이트 정보를 검증하지 못했습니다. 설치하지 않았으니 잠시 후 다시 확인해 주세요.",
        UiLanguage.EN: "Could not verify the official update information. Nothing was installed. Check for updates again in a moment.",
        UiLanguage.JA: "公式の更新情報を検証できなかったため、インストールしていません。しばらくしてからもう一度、更新を確認してください。",
    },
    "업데이트를 확인하지 못했습니다. 잠시 후 다시 시도해 주세요.": {
        UiLanguage.KO: "업데이트를 확인하지 못했습니다. 잠시 후 다시 시도해 주세요.",
        UiLanguage.EN: "Could not check for updates. Try again in a moment.",
        UiLanguage.JA: "更新を確認できませんでした。しばらくしてからもう一度お試しください。",
    },
    "설치 파일을 받거나 저장하지 못했습니다. 인터넷 연결과 저장 공간을 확인한 뒤 다시 시도해 주세요.": {
        UiLanguage.KO: "설치 파일을 받거나 저장하지 못했습니다. 인터넷 연결과 저장 공간을 확인한 뒤 다시 시도해 주세요.",
        UiLanguage.EN: "Could not download or save the installer. Check your internet connection and available disk space, then try again.",
        UiLanguage.JA: "インストーラーをダウンロードまたは保存できませんでした。インターネット接続と空き容量を確認してからもう一度お試しください。",
    },
    "앱을 안전하게 종료할 준비를 마치지 못했습니다. 진행 중인 작업을 확인한 뒤 다시 시도해 주세요.": {
        UiLanguage.KO: "앱을 안전하게 종료할 준비를 마치지 못했습니다. 진행 중인 작업을 확인한 뒤 다시 시도해 주세요.",
        UiLanguage.EN: "MDLogger could not get ready to close safely. Check for any tasks in progress, then try again.",
        UiLanguage.JA: "アプリを安全に終了する準備ができませんでした。実行中の作業を確認してからもう一度お試しください。",
    },
    "업데이트 설치를 준비하지 못했습니다. 앱은 계속 사용할 수 있습니다. 다시 시도해 주세요.": {
        UiLanguage.KO: "업데이트 설치를 준비하지 못했습니다. 앱은 계속 사용할 수 있습니다. 다시 시도해 주세요.",
        UiLanguage.EN: "Could not prepare the update for installation. You can keep using MDLogger and try again later.",
        UiLanguage.JA: "更新をインストールする準備ができませんでした。アプリは引き続き使用できます。時間をおいてもう一度お試しください。",
    },
    "입력이나 프로필 상태가 변경되어 업데이트 준비를 취소했습니다.": {
        UiLanguage.KO: "입력이나 프로필 상태가 변경되어 업데이트 준비를 취소했습니다.",
        UiLanguage.EN: "Update preparation was cancelled because input or profile state changed.",
        UiLanguage.JA: "入力またはプロフィール状態が変更されたため、アップデート準備をキャンセルしました。",
    },
    "진행 중인 작업을 아직 종료하지 못했습니다. 잠시 후 다시 시도해 주세요.": {
        UiLanguage.KO: "진행 중인 작업을 아직 종료하지 못했습니다. 잠시 후 다시 시도해 주세요.",
        UiLanguage.EN: "Ongoing tasks have not finished yet. Please try again shortly.",
        UiLanguage.JA: "進行中の作業がまだ終了していません。しばらくしてから再試行してください。",
    },
    "업데이트 설치 파일을 다시 내려받아 주세요.": {
        UiLanguage.KO: "업데이트 설치 파일을 다시 내려받아 주세요.",
        UiLanguage.EN: "Please download the update installer again.",
        UiLanguage.JA: "アップデートインストーラーを再ダウンロードしてください。",
    },
    "업데이트 설치를 승인하지 못했습니다. 앱은 종료되지 않았습니다. 잠시 후 다시 시도해 주세요.": {
        UiLanguage.KO: "업데이트 설치를 승인하지 못했습니다. 앱은 종료되지 않았습니다. 잠시 후 다시 시도해 주세요.",
        UiLanguage.EN: "MDLogger could not authorize the update and stayed open. Try again in a moment.",
        UiLanguage.JA: "更新のインストールを承認できなかったため、アプリは終了していません。しばらくしてからもう一度お試しください。",
    },
    "이전 업데이트 준비를 취소하지 못했습니다. 잠시 후 다시 시도해 주세요.": {
        UiLanguage.KO: "이전 업데이트 준비를 취소하지 못했습니다. 잠시 후 다시 시도해 주세요.",
        UiLanguage.EN: "Could not cancel previous update preparation. Please try again shortly.",
        UiLanguage.JA: "前回のアップデート準備をキャンセルできませんでした。しばらくしてから再試行してください。",
    },
    "입력 중인 전적이나 열린 편집 창을 먼저 정리해 주세요. 다운로드한 설치 파일은 보존됩니다.": {
        UiLanguage.KO: "입력 중인 전적이나 열린 편집 창을 먼저 정리해 주세요. 다운로드한 설치 파일은 보존됩니다.",
        UiLanguage.EN: "Please finish or close any active match input or edit dialog first. The downloaded installer will be kept.",
        UiLanguage.JA: "入力中の戦績や開いている編集ウィンドウを先に整理してください。ダウンロード済みのインストーラーは保持されます。",
    },
    "계정 기록은 이 PC에 먼저 저장되고 서버의 개인 기록과 동기화됩니다.\n\n1. 계정 개인 기록 동기화: 승패, 선·후공, 덱 분류, 턴 수, 종료 방식, 플레이 문맥과 점수, 기록 시각·시간대, 경기 식별자, 자유 입력 메모(note)를 동기화합니다. 장치 식별자(installation_id), 표시 이름(로그인 이메일), 앱·payload 버전도 전송합니다.\n\n2. 듀얼 환경 분석: 서버는 개인 기록에서 허용된 경기 정보만 추출하여 별도 관측으로 보관합니다. 분석 관측에는 메모·이메일·표시 이름·비밀번호·인증 토큰·로컬 경로·OS 사용자명을 포함하지 않습니다. 가명 기여자 키와 경기 식별자를 사용하며 완전한 익명 데이터는 아닙니다.\n\n수정이 서버에 반영되면 분석 관측도 갱신됩니다. 경기 삭제는 개인 기록의 삭제 표시와 분석 관측의 철회 표시로 처리하며, 분석 관측 자체는 보존합니다. 계정 삭제는 개인 데이터를 삭제하지만 분석 관측을 삭제하거나 철회하지 않습니다. 앱 초기화는 서버 데이터 삭제가 아닙니다.\n\n오프라인에서도 기록할 수 있으며, 연결이 복구되면 전송이 재개됩니다.": {
        UiLanguage.KO: "계정 기록은 이 PC에 먼저 저장되고 서버의 개인 기록과 동기화됩니다.\n\n1. 계정 개인 기록 동기화: 승패, 선·후공, 덱 분류, 턴 수, 종료 방식, 플레이 문맥과 점수, 기록 시각·시간대, 경기 식별자, 자유 입력 메모(note)를 동기화합니다. 장치 식별자(installation_id), 표시 이름(로그인 이메일), 앱·payload 버전도 전송합니다.\n\n2. 듀얼 환경 분석: 서버는 개인 기록에서 허용된 경기 정보만 추출하여 별도 관측으로 보관합니다. 분석 관측에는 메모·이메일·표시 이름·비밀번호·인증 토큰·로컬 경로·OS 사용자명을 포함하지 않습니다. 가명 기여자 키와 경기 식별자를 사용하며 완전한 익명 데이터는 아닙니다.\n\n수정이 서버에 반영되면 분석 관측도 갱신됩니다. 경기 삭제는 개인 기록의 삭제 표시와 분석 관측의 철회 표시로 처리하며, 분석 관측 자체는 보존합니다. 계정 삭제는 개인 데이터를 삭제하지만 분석 관측을 삭제하거나 철회하지 않습니다. 앱 초기화는 서버 데이터 삭제가 아닙니다.\n\n오프라인에서도 기록할 수 있으며, 연결이 복구되면 전송이 재개됩니다.",
        UiLanguage.EN: "Account records are saved on this PC first and synced with your personal records on the server.\n\n1. Account Record Sync: Syncs win/loss, turn order, deck category, turn count, end reason, play context and score, played time/timezone, match ID, and free-form memo (note). Also sends installation ID, display name (sign-in email), and app/payload version.\n\n2. Duel Environment Analytics: The server extracts permitted match fields from personal records into separate analytics observations. Observations exclude memos, emails, display names, passwords, auth tokens, local paths, and OS usernames. They use pseudonymous contributor keys and match IDs and are not fully anonymous.\n\nEdits synced to the server update analytics observations. Deleting a match marks the personal record deleted and marks the observation retracted while retaining the observation record. Deleting your account deletes personal data without deleting or retracting analytics observations. Resetting the app does not delete server data.\n\nYou can record offline and sync will resume when reconnected.",
        UiLanguage.JA: "アカウント記録はこのPCにまず保存され、サーバー上の個人記録と同期されます。\n\n1. アカウント個人記録の同期: 勝敗、先攻・後攻、デッキ分類、ターン数、終了方式、プレイコンテキストとスコア、記録時刻・タイムゾーン、対戦識別子、自由入力メモ(note)を同期します。端末識別子(installation_id)、表示名(ログインメール)、アプリ・payloadバージョンも送信します。\n\n2. デュエル環境分析: サーバーは個人記録から許可された対戦情報のみを抽出し、個別の観測データとして保管します。分析観測にはメモ・メール・表示名・パスワード・認証トークン・ローカルパス・OSユーザー名は含まれません。仮名貢献者キーと対戦識別子を使用し、完全な匿名データではありません。\n\n修正がサーバーに反映されると分析観測も更新されます。対戦削除は個人記録の削除表示と分析観測の撤回表示として処理され、分析観測自体は保持されます。アカウント削除は個人データを削除しますが、分析観測の削除や撤回は行いません。アプリ初期化はサーバーデータの削除ではありません。\n\nオフラインでも記録でき、接続復旧時に送信が再開されます。",
    },
    "게스트 기록은 이 PC에 계속 보관됩니다. 네트워크에 연결되면 듀얼 환경 분석을 위해 아래 게임 정보가 자동으로 전송됩니다.\n\n전송: 승패, 선·후공, 덱 분류, 턴 수, 종료 방식, 플레이 문맥과 점수, 기록 시각·시간대 오프셋(timezone_offset_minutes), 장치 식별자(installation_id), 경기 고유 식별자(sync_id), 앱·payload 버전\n\n전송하지 않음: 자유 입력 메모, 이메일, 표시 이름, 로그인 비밀번호·인증 토큰, 로컬 파일 경로와 OS 사용자명\n\n서버는 가명 기여자 키와 경기 식별자로 분석 관측을 보관합니다. 완전한 익명 데이터는 아닙니다. 수정·삭제 요청이 서버에 반영되면 관측이 갱신되거나 철회 표시됩니다. 철회 후에도 분석 관측 자체는 보존합니다. 앱 초기화는 서버 관측 철회가 아닙니다.\n\n오프라인에서도 기록할 수 있으며, 연결이 복구되면 전송이 재개됩니다.": {
        UiLanguage.KO: "게스트 기록은 이 PC에 계속 보관됩니다. 네트워크에 연결되면 듀얼 환경 분석을 위해 아래 게임 정보가 자동으로 전송됩니다.\n\n전송: 승패, 선·후공, 덱 분류, 턴 수, 종료 방식, 플레이 문맥과 점수, 기록 시각·시간대 오프셋(timezone_offset_minutes), 장치 식별자(installation_id), 경기 고유 식별자(sync_id), 앱·payload 버전\n\n전송하지 않음: 자유 입력 메모, 이메일, 표시 이름, 로그인 비밀번호·인증 토큰, 로컬 파일 경로와 OS 사용자명\n\n서버는 가명 기여자 키와 경기 식별자로 분석 관측을 보관합니다. 완전한 익명 데이터는 아닙니다. 수정·삭제 요청이 서버에 반영되면 관측이 갱신되거나 철회 표시됩니다. 철회 후에도 분석 관측 자체는 보존합니다. 앱 초기화는 서버 관측 철회가 아닙니다.\n\n오프라인에서도 기록할 수 있으며, 연결이 복구되면 전송이 재개됩니다.",
        UiLanguage.EN: "Guest records remain stored on this PC. When connected to the network, the following match information is automatically sent for duel environment analytics.\n\nSent: win/loss, turn order, deck category, turn count, end reason, play context and score, played time & timezone offset (timezone_offset_minutes), installation ID (installation_id), match sync ID (sync_id), app/payload version\n\nNot Sent: personal memos, email, display name, sign-in password/auth tokens, local file paths, OS username\n\nThe server stores analytics observations using a pseudonymous contributor key and match ID. It is not fully anonymous data. When edits or deletions reach the server, observations are updated or marked retracted while retaining the observation record. Resetting the app does not retract server observations.\n\nYou can record offline and transmission will resume when reconnected.",
        UiLanguage.JA: "ゲスト記録はこのPCに引き続き保管されます。ネットワーク接続時には、デュエル環境分析のため以下の対戦情報が自動送信されます。\n\n送信項目: 勝敗、先攻・後攻、デッキ分類、ターン数、終了方式、プレイコンテキストとスコア、記録時刻・タイムゾーンオフセット(timezone_offset_minutes)、端末識別子(installation_id)、対戦固有識別子(sync_id)、アプリ・payloadバージョン\n\n非送信項目: 自由入力メモ、メールアドレス、表示名、ログインパスワード・認証トークン、ローカルファイルパスおよびOSユーザー名\n\nサーバーは仮名貢献者キーと対戦識別子で分析観測を保管します。完全な匿名データではありません。修正・削除要求がサーバーに反映されると観測が更新または撤回表示されます。撤回後も分析観測自体は保持されます。アプリ初期化はサーバー観測の撤回ではありません。\n\nオフラインでも記録でき、接続復旧時に送信が再開されます。",
    },
    "{field}에 적용할 값": {
        UiLanguage.KO: "{field}에 적용할 값",
        UiLanguage.EN: "Value to apply for {field}",
        UiLanguage.JA: "{field}に適用する値",
    },
}


def normalize_ui_language(value: UiLanguage | str | None) -> UiLanguage:
    """언어 값을 ``UiLanguage``로 정규화한다. 알 수 없는 값은 ``KO``로 복귀."""
    if isinstance(value, UiLanguage):
        return value
    if isinstance(value, str):
        try:
            return UiLanguage(value)
        except ValueError:
            pass
    return UiLanguage.KO


def current_ui_language() -> UiLanguage:
    """현재 활성화된 데스크톱 UI 언어를 반환한다."""
    return _current_language


def set_ui_language(language: UiLanguage | str | None) -> UiLanguage:
    """현재 프로세스의 활성 UI 언어를 설정한다."""
    global _current_language
    _current_language = normalize_ui_language(language)
    return _current_language


def install_translators(
    app: QCoreApplication | None,
    language: UiLanguage | str | None = None,
) -> list[QTranslator]:
    """선택 언어의 ``QTranslator``(Qt 표준 + 앱 번들 ``.qm``)를 설치한다.

    번역 파일이 없어도 예외 없이 동작하며, 이전에 설치한 번역기는 제거한다.
    한국어 앱 문구는 원문이지만 Qt의 표준 버튼에는 한국어 번역이 필요하다.
    """
    global _installed_translators
    resolved = set_ui_language(language)

    if app is None:
        return []

    for old in _installed_translators:
        app.removeTranslator(old)
    _installed_translators = []

    locale = QLocale(resolved.value)
    qt_translations_path = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)

    for prefix in ("qtbase", "qt"):
        qt_translator = QTranslator(app)
        if qt_translator.load(locale, prefix, "_", qt_translations_path):
            app.installTranslator(qt_translator)
            _installed_translators.append(qt_translator)

    _load_bundled_qm(app, resolved)

    return list(_installed_translators)


def _load_bundled_qm(app: QCoreApplication, language: UiLanguage) -> None:
    """패키지에 번들된 ``mdlogger_<lang>.qm``이 있으면 로드해 설치한다."""
    try:
        ref = importlib.resources.files(_QM_RESOURCE_DIR[0])
        for part in (*_QM_RESOURCE_DIR[1:], f"mdlogger_{language.value}.qm"):
            ref = ref.joinpath(part)
        if not ref.is_file():
            return
        with importlib.resources.as_file(ref) as qm_path:
            app_translator = QTranslator(app)
            if app_translator.load(str(qm_path)):
                app.installTranslator(app_translator)
                _installed_translators.append(app_translator)
    except (OSError, TypeError, ValueError, ModuleNotFoundError):
        return


def translate(
    context: str,
    source_text: str,
    *,
    language: UiLanguage | str | None = None,
    **kwargs: Any,
) -> str:
    """Qt 번역기 → 내장 카탈로그 → 한국어 원문 순으로 안전하게 번역한다.

    빈 문자열이나 미번역 키는 절대 반환하지 않고 ``source_text``로 복귀한다.
    """
    if not source_text:
        return ""

    resolved = (
        _current_language if language is None else normalize_ui_language(language)
    )

    text: str | None = None
    if language is None and resolved is not UiLanguage.KO:
        qt_candidate = QCoreApplication.translate(context, source_text)
        if qt_candidate and qt_candidate != source_text:
            text = qt_candidate

    if not text:
        entry = MESSAGE_CATALOG.get(source_text)
        if entry is not None:
            candidate = entry.get(resolved)
            if candidate and candidate.strip():
                text = candidate

    if not text:
        text = source_text

    if kwargs or extract_placeholders(text):
        try:
            return text.format(**kwargs)
        except (KeyError, ValueError, IndexError):
            try:
                return source_text.format(**kwargs)
            except (KeyError, ValueError, IndexError):
                return source_text
    return text


def tr_text(
    source_text: str,
    *,
    language: UiLanguage | str | None = None,
    **kwargs: Any,
) -> str:
    """기본 ``MDLogger`` 문맥으로 문자열을 번역한다."""
    return translate("MDLogger", source_text, language=language, **kwargs)


def extract_placeholders(template: str) -> set[str]:
    """번역 템플릿 안의 ``{name}`` 치환 변수 집합을 반환한다."""
    return set(_PLACEHOLDER_RE.findall(template))


# ----- 도메인 라벨 조회 헬퍼 -----


def _lookup_domain_label(
    table: Mapping[str, Mapping[UiLanguage, str]],
    code: str | None,
    *,
    language: UiLanguage | str | None = None,
    default: str = "—",
) -> str:
    if code is None:
        return default
    resolved = (
        _current_language if language is None else normalize_ui_language(language)
    )
    entry = table.get(code)
    if entry is None:
        return str(code)
    return entry.get(resolved) or entry.get(UiLanguage.KO) or str(code)


def result_label(
    code: str | None,
    *,
    language: UiLanguage | str | None = None,
    default: str = "—",
) -> str:
    return _lookup_domain_label(
        RESULT_TRANSLATIONS, code, language=language, default=default
    )


def turn_order_label(
    code: str | None,
    *,
    language: UiLanguage | str | None = None,
    default: str = "—",
) -> str:
    return _lookup_domain_label(
        TURN_ORDER_TRANSLATIONS, code, language=language, default=default
    )


def end_reason_label(
    code: str | None,
    *,
    language: UiLanguage | str | None = None,
    default: str = "—",
) -> str:
    return _lookup_domain_label(
        END_REASON_TRANSLATIONS, code, language=language, default=default
    )


def standing_kind_label(
    code: str | None,
    *,
    language: UiLanguage | str | None = None,
    default: str = "—",
) -> str:
    return _lookup_domain_label(
        STANDING_KIND_TRANSLATIONS, code, language=language, default=default
    )


def rank_tier_label(
    code: str | None,
    *,
    language: UiLanguage | str | None = None,
    default: str = "—",
) -> str:
    return _lookup_domain_label(
        RANK_TIER_TRANSLATIONS, code, language=language, default=default
    )


def mode_display_name(name: str, *, language: UiLanguage | str | None = None) -> str:
    """기본 모드와 정해진 시즌 이름만 번역하고 다른 이름은 원문을 보존한다."""
    resolved = (
        current_ui_language() if language is None else normalize_ui_language(language)
    )
    if resolved is UiLanguage.KO:
        return name
    if label := _BUILTIN_MODE_LABELS.get(name):
        return tr_text(label, language=resolved)

    period, _, stem = name.partition(" ")
    label = _BUILTIN_MODE_LABELS.get(stem)
    if label is None:
        return name
    if label == "월드 챔피언십 예선":
        if re.fullmatch(r"[0-9]{4}", period):
            return tr_text("{year} WCQ", language=resolved, year=period)
        return name
    if match := _MODE_MONTH.fullmatch(period):
        year, month = match.groups()
        year = f"20{year}" if len(year) == 2 else year
        month_number = int(month)
        month_label = (
            QLocale(resolved.value).monthName(
                month_number, QLocale.FormatType.ShortFormat
            )
            if resolved is UiLanguage.EN
            else str(month_number)
        )
        return tr_text(
            "{label} ({year}년 {month}월)",
            language=resolved,
            label=tr_text(label, language=resolved),
            year=year,
            month=month_label,
        )
    return name


# ----- 덱 다국어 표시명 및 검색 별칭 해석 -----


def parse_deck_translations(data: Any) -> dict[str, DeckTranslation]:
    """``deck_translations.json`` 구조를 검증해 매핑 사전을 반환한다."""
    if not isinstance(data, Mapping):
        return {}
    raw_decks = data.get("decks")
    if not isinstance(raw_decks, Mapping):
        return {}
    out: dict[str, DeckTranslation] = {}
    for raw_key, raw_entry in raw_decks.items():
        if not isinstance(raw_key, str):
            continue
        key = raw_key.strip()
        if not key or not isinstance(raw_entry, Mapping):
            continue
        en = str(raw_entry.get("en") or "").strip() or key
        ja = str(raw_entry.get("ja") or "").strip() or key
        raw_aliases = raw_entry.get("aliases")
        aliases: list[str] = []
        if isinstance(raw_aliases, Sequence) and not isinstance(
            raw_aliases, (str, bytes)
        ):
            for item in raw_aliases:
                if isinstance(item, str) and item.strip():
                    aliases.append(item.strip())
        out[key] = DeckTranslation(
            ko=key,
            en=en,
            ja=ja,
            aliases=tuple(aliases),
        )
    return out


@lru_cache(maxsize=1)
def bundled_deck_translations() -> dict[str, DeckTranslation]:
    """번들된 ``deck_translations.json``을 로드한다. 손상 시 빈 사전."""
    try:
        ref = importlib.resources.files(_DECK_TRANSLATIONS_RESOURCE[0])
        for part in _DECK_TRANSLATIONS_RESOURCE[1:]:
            ref = ref.joinpath(part)
        data = json.loads(ref.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, TypeError, ValueError, ModuleNotFoundError):
        return {}
    return parse_deck_translations(data)


def _theme_keys(themes: frozenset[str] | Sequence[str] | None) -> frozenset[str]:
    if themes is None:
        # 화면에서는 명시적으로 목록을 넘긴다. 단독 호출은 기존 활성 목록을 쓴다.
        from .decks import active_themes

        themes = active_themes()
    return frozenset(themes)


def deck_display_name(
    deck_key: str | None,
    language: UiLanguage | str | None = None,
    *,
    catalog: Mapping[str, DeckTranslation] | None = None,
    themes: frozenset[str] | Sequence[str] | None = None,
) -> str:
    """저장된 한국어 덱 키에 대응하는 현재 언어의 표시명을 반환한다.

    미등록·역사적·사용자 정의 덱 이름은 원문을 그대로 보존한다.
    """
    if not deck_key:
        return ""
    resolved = (
        _current_language if language is None else normalize_ui_language(language)
    )
    if resolved is UiLanguage.KO:
        return deck_key
    translations = bundled_deck_translations() if catalog is None else catalog
    if " " in deck_key:
        from .deck_selection import parse_deck

        keys = parse_deck(deck_key, _theme_keys(themes))
        if keys:
            return " ".join(
                translations[k].display_name(resolved) if k in translations else k
                for k in keys
            )
    entry = translations.get(deck_key)
    if entry is None:
        return deck_key
    return entry.display_name(resolved)


def deck_search_terms(
    deck_key: str,
    *,
    catalog: Mapping[str, DeckTranslation] | None = None,
) -> tuple[str, ...]:
    """덱 하나에 연결된 검색어(한국어 원문, 영어/일본어 표시명, 별칭) 목록."""
    translations = bundled_deck_translations() if catalog is None else catalog
    entry = translations.get(deck_key)
    if entry is None:
        cleaned = deck_key.strip()
        return (cleaned,) if cleaned else ()
    return entry.search_terms()


def resolve_deck_input(
    text: str,
    candidates: Sequence[str],
    language: UiLanguage | str | None = None,
    *,
    catalog: Mapping[str, DeckTranslation] | None = None,
    themes: frozenset[str] | Sequence[str] | None = None,
) -> str | None:
    """사용자 입력(원문·번역 표시명·별칭·부분 문자열)을 후보의 한국어 저장 키로 해석한다.

    - 후보(``candidates``)에 없는 삭제된 덱이나 미등록 덱은 반환하지 않는다.
    - 두 개 이상의 후보가 동일한 표시명·별칭·부분 문자열에 매칭되면 모호하므로 ``None``을 반환한다.
    """
    cleaned = text.strip()
    if not cleaned:
        return None

    def folded(value: str) -> str:
        return normalize("NFKC", value).casefold()

    query = folded(cleaned)
    translations = bundled_deck_translations() if catalog is None else catalog
    resolved_lang = (
        _current_language if language is None else normalize_ui_language(language)
    )

    # 1) 저장 키(한국어 원문) 정확 일치 우선
    if cleaned in candidates:
        return cleaned
    key_exact = [deck for deck in candidates if folded(deck) == query]
    if key_exact:
        return key_exact[0] if len(key_exact) == 1 else None

    # 후보에는 조합도 포함될 수 있으므로 테마 목록과 분리한다.
    themes = _theme_keys(themes)

    def display(deck: str) -> str:
        return folded(
            deck_display_name(
                deck, language=resolved_lang, catalog=translations, themes=themes
            )
        )

    # 2) 현재 표시 언어의 표시명 정확 일치 (단일 후보일 때만 확정)
    display_exact = [deck for deck in candidates if display(deck) == query]
    if len(display_exact) == 1:
        return display_exact[0]
    if len(display_exact) > 1:
        return None

    # 3) 타 언어 표시명 또는 별칭 정확 일치 (단일 후보일 때만 확정)
    alias_exact = [
        deck
        for deck in candidates
        if any(
            folded(term) == query
            for term in deck_search_terms(deck, catalog=translations)
        )
    ]
    if len(alias_exact) == 1:
        return alias_exact[0]
    if len(alias_exact) > 1:
        return None

    # 4) 저장 키 + 현재 언어 표시명 부분 일치 (단일 후보일 때만 확정)
    primary_partial = [
        deck for deck in candidates if query in folded(deck) or query in display(deck)
    ]
    if len(primary_partial) == 1:
        return primary_partial[0]
    if len(primary_partial) > 1:
        return None

    # 5) 전체 검색어(타 언어 표시명·별칭 포함) 부분 일치 (단일 후보일 때만 확정)
    all_partial = [
        deck
        for deck in candidates
        if any(
            query in folded(term)
            for term in deck_search_terms(deck, catalog=translations)
        )
    ]
    if len(all_partial) == 1:
        return all_partial[0]
    return None
