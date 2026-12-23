# MDLogger Supabase

[`supabase/`](../supabase/)에는 데스크톱과 웹이 공유하는 SQL 스키마, 행 단위 접근 제어(RLS), RPC와 Edge Function 소스가 있다.
이 문서는 저장소의 구현을 설명한다. 운영 DB의 마이그레이션 이력, 예약 작업과 함수 배포 상태는 해당 프로젝트에서 별도로 확인한다.

## 구성

Git이 추적하는 `migrations/`의 SQL 파일은 `0001`~`0028`, `0030`~`0031`, `0035`, 아래 표의 타임스탬프 세 건이다. 검토판의 `0036`과 `0037`은 운영 적용 시 부여된 버전으로 파일명만 변경했다. 이미 적용한 SQL을 다시 실행하지 않는다. 로컬 작업 폴더에는 Git이 추적하지 않는 SQL도 있을 수 있으므로 reset이나 배포 전에는 실제 파일 목록을 확인한다.

| 범위 | 주요 역할 |
| --- | --- |
| `0001`~`0021` | 개인 기록·프로필·장치, RLS, change-version 동기화·CAS, 분석 projection, 계정 운영, 환경·릴리스 정책, 권한 보완 |
| `0022`~`0024` | 게임 모드와 전후 상태, 등록·게스트 payload v2 |
| `0025`~`0027` | 취향 설정, 점수 입력 방식, 덱 카탈로그 캐시 |
| `0028` | 릴리스 정책 값 변경 |
| `0030` | `game_create_receipts`, 생성 요청 멱등성 및 기존 쓰기 계약 호환 wrapper |
| `0031` | 개인 기록 상태·통계·목록 읽기 모델 |
| `0035` | 랭크·레이팅 모드 월간 자동 롤오버 원장·RPC 및 `pg_cron` 스케줄 |
| [`20261222165952`](../supabase/migrations/20261222165952_game_epoch.sql) | 경기 전환 상태, 등록·게스트 쓰기 검사, 신버전 테마 캐시 |
| [`20261222170000`](../supabase/migrations/20261222170000_personal_analysis.sql) | 본인 경기의 종합·덱·시즌 분석 RPC |
| [20261223013415](../supabase/migrations/20261223013415_undo_latest_game.sql) | 본인의 최신 경기 ID·변경 버전을 등록 쓰기와 같은 계정별 잠금 아래 확인한 뒤 취소하는 `undo_latest_game` RPC |

[`config.toml`](../supabase/config.toml)은 로컬 프로젝트 ID를 `mdlogger`로 두고 TOTP 등록·검증을 켠다. 이는 앱이 모든 사용자에게 MFA를 요구한다는 뜻이 아니다. Edge Function **4개**에 모두 `verify_jwt = true`를 명시한다. 게스트 클라이언트는 사용자 로그인 토큰 대신 공개 anon 키를 보내며, 나머지 세 함수는 `getUser`로 요청자도 확인한다.

| 함수 | 역할 |
| --- | --- |
| `guest-ingest` | 로그인 없는 게스트의 분석 필드 allowlist 업로드, rate limit, upsert/withdraw |
| `account-delete` | 요청자 인증 후 Auth 삭제, 개인 데이터 FK cascade와 보완 정리 |
| `revoke-sessions` | 요청자 전체 refresh 세션 폐기와 장치 행 정리 |
| `deck-catalog` | 로그인 사용자용 읽기 전용 프록시. 기본 원본은 데스크톱과 같은 공개 Gist다. 서버의 `THEME_CATALOG_URL`로 원본을 재지정할 수 있다. `theme_catalog_cache`를 5분 간격으로 재검증하며 구형 캐시와 ETag는 재사용하지 않는다. |

## 현재 계약

- 등록 쓰기는 `apply_game_changes(sync_schema_version=1, payload_version=2, changes, p_epoch='themes-1')`를 사용한다. 수정은 `expected_change_version` CAS, 삭제는 tombstone이다. `played_at`은 로컬 naive ISO 문자열을 유지하고 UTC offset은 별도 필드다.
- `0030`의 생성 전용 `request_id`는 동일 요청의 성공 영수증을 재생한다. 같은 ID로 payload를 바꾸면 거절하며 이후 수정·삭제된 행을 되살리지 않는다. `request_id` 없는 기존 요청 형식도 유지한다.
- `0031`의 `get_record_state`, `get_game_statistics`, `list_game_history`는 본인 데이터만 RLS 아래 읽는다. 목록은 `(played_at, id)` 커서와 snapshot 변경 감지를 사용한다. 전체 사용자 메타 통계 API가 아니다.
- 취향 설정은 `user_settings`/`upsert_user_settings`로 수동 동기화한다. 표시 언어(`ui_language`)를 비롯한 장치 전용 설정은 업로드 대상이 아니다.
- 개인 기록과 분석용 `analytics.duel_observations`는 별도다. 분석 행에는 메모·이메일·직접 Auth user ID 대신 제한된 필드와 가명 키를 보관한다. 등록 기록 수정은 projection을 갱신하고 tombstone 및 게스트 withdraw는 철회 처리한다. 철회 마커는 upsert로 해제하지 않는다.
- 계정 삭제는 개인 데이터와 생성 영수증을 제거하지만 분석 관측을 일괄 철회하지 않는다. `export_account_data`는 profile·games·devices 사본이며 설정·Auth 정보·분석·생성 영수증을 포함한 전체 백업이 아니다.
- 클라이언트에는 publishable(anon) key만 둔다. service-role/secret key는 서버 전용이며 `analytics`와 내부 영수증 테이블에 대한 클라이언트 직접 접근을 허용하지 않는다.

## 경기 데이터 전환과 개인 분석

마이그레이션 설치만으로 경기를 지우거나 전환을 활성화하지 않는다. 등록 계정의 기기 등록과 웹 기록 조회에 앞서 `get_game_epoch()`를 확인한다. 서버는 쓰기 트랜잭션이 끝날 때까지 전환 상태 행의 공유 잠금을 유지한다.

| 서버 상태 | 등록 쓰기 | 게스트 요청 | 새 분석 RPC |
| --- | --- | --- | --- |
| 전환 전 `NULL` | `p_epoch` 생략 또는 `NULL` | 기존 v2, `game_epoch` 없음 | 거부 |
| 전환 후 `themes-1` | `p_epoch='themes-1'` | v3, `game_epoch='themes-1'` | 로그인한 사용자만 허용 |

`guest-ingest`는 요청의 전환 값을 그대로 전달한다. 내부 관측 형식은 v2를 유지한다. 이전 요청을 새 요청으로 승격하지 않는다. 인증된 사용자에게 내부 쓰기 함수나 테이블 직접 쓰기 권한을 부여하지 않는다.

`get_personal_analysis(p_view, p_mode_id, p_compare_mode_id)`는 호출자의 RLS와 동일한 스냅샷에서 집계한다. `overview`는 전체 승패 순서와 최근 최대 100판, `decks`는 실제 덱 쌍과 선후공별 집계, `seasons`는 선택 가능한 회차 또는 같은 종류의 서로 다른 두 문맥을 반환한다. 메모·사용자 ID·경기 UUID를 응답에 넣지 않는다.

[분석 pgTAP](../supabase/tests/database/0037_personal_analysis.sql)은 외부 통신이 차단된 실행 전용 새 DB에서만 수행한다. 대상과 마이그레이션을 확인한 감독 프로세스가 세션에 실행 ID(`mdlogger.test_run`, 소문자 16진수 32자)를 전달해야 한다. 임의 서버에 이 표시를 넣어 보호 조건을 우회하지 않는다. SQL은 트랜잭션 안에서 전환 후 상태를 모의하고 롤백한다. [운영 전환 스크립트](../scripts/game_epoch_cutover.sql)는 시험과 분리하며 [출시 절차](release.md#경기-데이터-전환이-있는-릴리스)를 따른다.

## 랭크·레이팅 월간 시즌 전환

[마이그레이션 0035](../supabase/migrations/0035_monthly_game_modes_rollover.sql)는
`pg_cron`에 매일 실행하는 작업(`0 0 * * *`)을 등록한다. 이 작업이 호출하는
`public.rollover_monthly_game_modes()`는 기본적으로 **UTC 날짜**를 기준으로 시즌을 정한다.
경기별 `played_at`은 계속 사용자의 로컬 시각으로 저장한다.

| 실행 시점 | 기본 동작 |
| --- | --- |
| 해당 월 첫 실행 | `rank-YYYY-MM`과 `rating-YYYY-MM` 모드를 생성하거나 다시 활성화한다. 빠진 과거 시즌은 소급 생성하지 않는다. |
| 매월 1일 | 이전 시즌의 활성 상태를 변경하지 않는다. 기존에 활성화된 시즌은 새 시즌과 함께 선택할 수 있다. |
| 2일 이후 첫 실행 | 이번 달보다 오래된 월별 랭크·레이팅 모드를 비활성화한다. 1일에 실행하지 못했다면 당월 활성화도 함께 처리한다. |

이벤트 점수전, 월별 ID 규칙을 따르지 않는 모드와 미래 시즌은 이전 시즌 정리 대상에서 제외한다.
`game_mode_monthly_rollovers`에 활성화와 비활성화 완료 시점을 따로 기록해 기본 실행에서 완료된 단계를 건너뛴다.
일반 클라이언트는 이 원장을 조회하거나 전환 함수를 실행할 수 없다.
[회귀 테스트](../supabase/tests/database/0035_monthly_game_modes_rollover.sql)는 연도 변경, 실행 누락, 재실행과 권한을 검사한다.
이 예약 작업은 경기 기록이나 진단 데이터를 삭제하지 않는다.

## 로컬 개발

함수의 Deno 설정은 [`functions/deno.json`](../supabase/functions/deno.json) 하나이며 `compilerOptions.strict`는 `true`다. 별도 JSONC 설정은 없다. [`functions/deno.lock`](../supabase/functions/deno.lock)은 JSON 형식의 의존성 잠금 파일이다. `supabase/functions/`에서 `deno check --frozen */index.ts`로 잠금 파일을 갱신하거나 함수를 실행하지 않고 네 진입점을 검사할 수 있다.

이 문서의 로컬·원격 명령은 [Supabase CLI 3.x](https://supabase.com/docs/reference/cli/supabase-db-reset) 기준이다.
저장소 루트에서 `supabase --version`으로 버전을 확인한다. 아래 명령은 로컬 컨테이너 런타임과
**폐기 가능한 로컬 개발 DB**에서만 실행한다.

```sh
supabase start
supabase functions serve
```

로컬 DB를 처음부터 다시 만들어야 할 때만 `supabase start` 후 `supabase db reset`을 실행한다.
이 명령은 **로컬 DB의 기존 데이터를 지우고** 작업 폴더의 마이그레이션을 다시 적용한다.

로컬 검사에는 `--remote`, `--linked`, `--project-ref`, `--db-url`을 추가하지 않는다. 함수 환경 파일도
로컬 URL·키만 사용한다. 함수 실행에는 외부 Gist 조회가 있을 수 있으므로
로컬 DB 사용과 완전한 네트워크 격리는 별개다. 테스트·기능 확인을 위해
hosted 사용자 데이터를 조회하거나 소스 앱을 운영 서버에 자동 연결하지 않는다.

## Hosted 변경

대상 프로젝트, 백업·복구 수단, 적용 SQL과 구버전 호환성을 소유자가 확인한 뒤
별도로 승인된 변경만 실행한다. CLI 3.x에서 [이력 조회](https://supabase.com/docs/reference/cli/supabase-migration-list)와
[적용 예정 목록 확인](https://supabase.com/docs/reference/cli/supabase-db-push)은 기본적으로 로컬 DB를 대상으로 한다.
운영 점검 시 확인한 프로젝트 참조값을 `VERIFIED_PROJECT_REF`에 지정하고 다음 명령을 실행한다.
두 명령 모두 출력된 대상이 의도한 프로젝트인지 확인한다.

```sh
: "${VERIFIED_PROJECT_REF:?set the verified project ref first}"
supabase migration list --remote="$VERIFIED_PROJECT_REF"
supabase db push --remote="$VERIFIED_PROJECT_REF" --dry-run --skip-vault
```

`0029`는 hosted에 적용된 적이 없고 이후 번호가 이미 적용된 상태에서 일반
`db push`를 막으므로 소유자 결정으로 저장소에서 제거했다. 이력이 다르면 원인과
정책 영향을 먼저 확인한다. `--include-all`이나 `migration repair`로 이력 차이를
무조건 우회하지 않는다.

[함수 배포](https://supabase.com/docs/reference/cli/supabase-functions-deploy)는 별도 변경이다.
`supabase functions deploy <함수명> --remote=<프로젝트 참조값>`은 실제로 배포하므로
승인된 함수명과 확인한 대상만 명시한다. 이미 적용된 SQL은 보존하고 새 마이그레이션으로 수정한다.
DB 복원과 릴리스 정책 상향은 일반 기능 배포에 묶지 않는다.
[릴리스 문서](release.md)를 운영 기준으로 사용한다.
