"""경기 입력을 검증하고 생성·편집에 사용할 값을 확정한다."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .models import (
    RANK_CODES,
    RANK_DIVISION_MIN,
    GameMode,
    RankStanding,
    RankTierError,
    StandingKind,
)

MAX_INPUT = 9_999_999
MIN_TURNS, MAX_TURNS = 1, 99


@dataclass(frozen=True, slots=True)
class InputIssue:
    field: Literal[
        "result",
        "mode",
        "my_deck",
        "opp_deck",
        "before",
        "delta",
        "after",
        "rank",
        "turns",
    ]
    reason: Literal["required", "range", "negative", "invalid"] = "required"

    @property
    def depends_on_base(self) -> bool:
        """직전 경기 값이 바뀌면 같은 입력으로도 검증을 통과할 수 있다."""
        return (self.field == "delta" and self.reason == "negative") or (
            self.field == "before" and self.reason == "required"
        )


@dataclass(frozen=True, slots=True)
class Points:
    """문자열은 수동 입력이고, 정수와 None은 그대로 유지할 기존 값이다."""

    before: int | str | None
    value: int | str | None
    delta: bool

    @classmethod
    def edited(
        cls, kind: StandingKind, original: dict, before: str, after: str
    ) -> Points:
        """계산 결과가 수동 입력 범위를 벗어나도 다른 필드를 편집할 수 있다."""

        def preserve(text: str, field: str) -> str | int | None:
            stored = original[f"{kind.value}_{field}"]
            if stored is None and not text:
                return None
            return stored if isinstance(stored, int) and text == str(stored) else text

        return cls(preserve(before, "before"), preserve(after, "after"), delta=False)

    def calculate(
        self, result: str | None, *, preview: bool = False, rating: bool = False
    ) -> tuple[int | None, int | None] | InputIssue:
        before = _number(self.before, "before", preview_zero=preview and not rating)
        if isinstance(before, InputIssue):
            return before
        value = _number(
            self.value,
            "delta" if self.delta else "after",
            preview_zero=preview and (self.delta or not rating),
        )
        if isinstance(value, InputIssue):
            return value
        if not self.delta:
            return before, value
        if before is None or value is None:
            return InputIssue("before" if before is None else "delta")
        if result not in ("win", "lose"):
            return InputIssue("result")
        after = before + value if result == "win" else before - value
        if after < 0 and not rating and not preview:
            return InputIssue("delta", "negative")
        return before, after


def _number(
    value: str | int | None,
    field: Literal["before", "delta", "after"],
    *,
    preview_zero: bool,
) -> int | None | InputIssue:
    if value is None:
        return None  # 변경하지 않은 원본의 빈칸
    if value == "":
        return 0 if preview_zero else InputIssue(field)
    if isinstance(value, int):
        if field != "delta" or 0 <= value <= MAX_INPUT:
            return value
    elif value.isascii() and value.isdecimal():
        try:
            number = int(value)
        except ValueError:
            return InputIssue(field, "range")
        if number <= MAX_INPUT:
            return number
    return InputIssue(field, "range")


def visible_turns(turns: int | None) -> int:
    return max(MIN_TURNS, min(MAX_TURNS, turns or MIN_TURNS))


def rebase_rank(
    previous: RankStanding | int | None,
    current: RankStanding | int | None,
    before: tuple[str, int] | None,
    after: tuple[str, int] | None,
) -> tuple[tuple[str, int] | None, tuple[str, int] | None]:
    """직전 경기에서 자동으로 채운 랭크만 최신 값으로 바꾼다."""

    def initial(value: RankStanding | int | None) -> tuple[str, int]:
        if isinstance(value, RankStanding):
            return value.tier, value.division
        return RANK_CODES[0], RANK_DIVISION_MIN

    old, new = initial(previous), initial(current)
    return new if before == old else before, new if after == old else after


def build_game(
    *,
    mode: GameMode | None,
    result: str | None,
    turn_order: str | None,
    turns: int,
    end_reason: str | None,
    my_deck: str | None,
    opp_deck: str | None,
    note: str,
    memo_enabled: bool,
    original: dict | None = None,
    points: Points | None = None,
    rank_before: tuple[str, int] | None = None,
    rank_after: tuple[str, int] | None = None,
) -> dict | InputIssue:
    if result not in ("win", "lose"):
        return InputIssue("result")
    if not my_deck:
        return InputIssue("my_deck")
    if not opp_deck:
        return InputIssue("opp_deck")
    if mode is None or (original is None and not mode.play_context_id):
        return InputIssue("mode")
    if not MIN_TURNS <= turns <= MAX_TURNS:
        return InputIssue("turns", "range")
    values = {
        "standing_kind": mode.standing_kind.value,
        "play_context_id": mode.play_context_id,
        "result": result,
        "turn_order": turn_order,
        "turns": turns,
        "end_reason": end_reason,
        "my_deck": my_deck,
        "opp_deck": opp_deck,
        "note": note.strip() if memo_enabled else "",
    }
    if original is not None:
        values["played_at"] = original["played_at"]
        if turns == visible_turns(original["turns"]):
            values["turns"] = original["turns"]
        if not memo_enabled or note == (original["note"] or ""):
            values["note"] = original["note"]

    if mode.standing_kind is StandingKind.RANK:
        if rank_before is None or rank_after is None:
            return InputIssue("rank")
        try:
            before = RankStanding(*rank_before)
            after = RankStanding(*rank_after)
        except RankTierError:
            return InputIssue("rank", "invalid")
        values.update(
            rank_tier_before=before.tier,
            rank_division_before=before.division,
            rank_tier_after=after.tier,
            rank_division_after=after.division,
        )
    else:
        if points is None:
            return InputIssue("before")
        change = points.calculate(
            result, rating=mode.standing_kind is StandingKind.RATING
        )
        if isinstance(change, InputIssue):
            return change
        key = mode.standing_kind.value
        if change[0] is None and (
            original is None or original.get(f"{key}_before") is not None
        ):
            return InputIssue("before")
        if change[1] is None and (
            original is None or original.get(f"{key}_after") is not None
        ):
            return InputIssue("after")
        values[f"{key}_before"], values[f"{key}_after"] = change
    return values
