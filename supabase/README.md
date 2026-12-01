# MDLogger Supabase

데스크톱과 웹이 공유하는 SQL 스키마·RLS·RPC 및 Edge Function 소스다.
아래는 **저장소 계약**이며 현재 hosted 배포 상태를 보증하지 않는다.

## 구성

`migrations/`에는 `0001`부터 `0033`까지 **33개 SQL 파일**이 있다.

| 범위 | 주요 역할 |
| --- | --- |
| `0001`~`0021` | 개인 기록·프로필·장치, RLS, change-version 동기화·CAS, 분석 projection, 계정 운영, 환경·릴리스 정책, 권한 보완 |
| `0022`~`0024` | 게임 모드와 전후 상태, 등록·게스트 payload v2 |
| `0025`~`0027` | 취향 설정, 점수 입력 방식, 덱 카탈로그 캐시 |
| `0028`~`0029` | 릴리스 정책 값 변경. `0029`는 hosted 적용 보류 경계가 있으므로 아래 주의사항 필수 |
| `0030` | `game_create_receipts`, 생성 요청 멱등성 및 기존 쓰기 계약 호환 wrapper |
| `0031` | 개인 기록 상태·통계·목록 읽기 모델 |
| `0032` | 단일 관리자 허용 목록·MFA가 필요한 읽기 전용 분석 조회 및 성공 감사 |
| `0033` | 관리자 조회 기간 상한을 달력 기준 6개월로 확대 |

Edge Function은 **4개**이며 [`config.toml`](config.toml)에 모두 JWT 검증을 명시한다.

| 함수 | 역할 |
| --- | --- |
| `guest-ingest` | 로그인 없는 게스트의 분석 필드 allowlist 업로드, rate limit, upsert/withdraw |
| `account-delete` | 요청자 인증 후 Auth 삭제, 개인 데이터 FK cascade와 보완 정리 |
| `revoke-sessions` | 요청자 전체 refresh 세션 폐기와 장치 행 정리 |
| `deck-catalog` | 로그인 사용자용 Gist 프록시, 5분 캐시 재검증, 원본 장애 시 마지막 정상 목록 |

## 현재 계약

- 등록 쓰기는 `apply_game_changes(sync_schema_version=1, payload_version=2, changes)`를 사용한다. 수정은 `expected_change_version` CAS, 삭제는 tombstone이다. `played_at`은 로컬 naive ISO 문자열을 유지하고 UTC offset은 별도 필드다.
- `0030`의 생성 전용 `request_id`는 동일 요청의 성공 영수증을 재생한다. 같은 ID로 payload를 바꾸면 거절하며 이후 수정·삭제된 행을 되살리지 않는다. `request_id` 없는 기존 요청 형식도 유지한다.
- `0031`의 `get_record_state`, `get_game_statistics`, `list_game_history`는 본인 데이터만 RLS 아래 읽는다. 목록은 `(played_at, id)` 커서와 snapshot 변경 감지를 사용한다. 전체 사용자 메타 통계 API가 아니다.
- 취향 설정은 `user_settings`/`upsert_user_settings`로 수동 동기화한다. 장치 전용 설정은 업로드 대상이 아니다.
- 개인 기록과 분석용 `analytics.duel_observations`는 별도다. 분석 행에는 메모·이메일·직접 Auth user ID 대신 제한된 필드와 가명 키를 보관한다. 등록 기록 수정은 projection을 갱신하고 tombstone 및 게스트 withdraw는 철회 처리한다. 철회 마커는 upsert로 해제하지 않는다.
- 계정 삭제는 개인 데이터와 생성 영수증을 제거하지만 분석 관측을 일괄 철회하지 않는다. `export_account_data`는 profile·games·devices 사본이며 설정·Auth 정보·분석·생성 영수증을 포함한 전체 백업이 아니다.
- 클라이언트에는 publishable(anon) key만 둔다. service-role/secret key는 서버 전용이며 `analytics`와 내부 영수증 테이블에 대한 클라이언트 직접 접근을 허용하지 않는다.

## 로컬 개발

Supabase CLI와 로컬 컨테이너 런타임이 필요하다. **폐기 가능한 로컬 개발 DB**만
대상으로 루트에서 실행한다. `db reset`은 로컬 데이터도 지운다.

```sh
supabase start
supabase db reset --local
supabase functions serve
```

`--linked`나 원격 `--db-url`을 로컬 검사에 추가하지 않는다. 함수 환경 파일도
로컬 URL·키만 사용한다. 함수 실행에는 외부 Gist 조회가 있을 수 있으므로
로컬 DB 사용과 완전한 네트워크 격리는 별개다. 테스트·기능 확인을 위해
hosted 사용자 데이터를 조회하거나 소스 앱을 운영 서버에 자동 연결하지 않는다.

## 관리자 기록 조회 앱

로컬 스택은 `config.toml`에서 인증 앱(TOTP) 등록·검증을 켠다. 설정 변경 전에 띄운
스택에는 `supabase stop` 후 `supabase start`로 반영한다. 기존 로컬 데이터를 보존하려면
`--no-backup`이나 `db reset`을 사용하지 않는다.

`uv run mdlogger-records-admin`은 기존 시즌 관리 명령인 `uv run mdlogger-admin`과
별개다. `MDLOGGER_RECORDS_ADMIN_ENV`(`local`, `test`, `production`),
`MDLOGGER_RECORDS_ADMIN_URL`, `MDLOGGER_RECORDS_ADMIN_PUBLISHABLE_KEY`를 프로젝트 루트의
`.env`에 설정하고 루트에서 실행한다. 같은 이름의 실행 환경 변수가 있으면 그 값을 우선한다.
HTTPS가 기본이며, `local`은 `127.0.0.1` 또는 `[::1]`만 받는다.
기존 공개 anon 키도 사용할 수 있지만 service-role/secret 키는 받지 않는다.

승인된 프로젝트에서 `0032` 적용 후, 운영자가 신뢰된 DB 관리 경로를 통해
`admin_records_private.allowlist`에 전용 Auth 계정 UUID 한 개를 활성 상태로 등록한다.
마이그레이션은 계정이나 권한을 자동으로 부여하지 않는다. 해당 계정은 앱에서 로그인한 뒤
TOTP를 등록하거나 검증한다. 세션은 디스크에 저장하지 않으며 만료되면 다시 로그인한다.
권한을 회수할 때는 허용 목록을 먼저 비활성화한다. API의 다음 요청부터 차단되지만,
이미 표시된 데이터나 유효 토큰이 원격에서 즉시 사라진다고 가정하지 않는다.

`0033` 적용 후 조회 종료일은 기록자의 현지 플레이 날짜 기준 시작일에서 최대 6개월 뒤까지
선택할 수 있다. 철회 건은 상세와 유효 집계에 포함하지 않으며, 덱·매치업 수치는 자기 보고
관측의 빈도이지 확정 티어가 아니다.
출처는 원래 분석 행의 출처로, 가져오기나 실제 사람 수를 정확하게 나타내지 않는다.
기간 후보가 2만 건을 넘으면 일부만 집계하지 않고 더 짧은 기간을 요구한다.
성공한 조회는 `admin_records_private.query_audit`에 남긴다. 덱 이름 등 자유 입력 필터는
원문 대신 입력 여부와 정규화된 필터의 해시를 남긴다.
보고서 스냅샷·내보내기는 아직 제공하지 않는다. 운영 활성화 전에 감사 보존·열람 권한,
MFA 복구와 사고 대응 절차 및 운영 마이그레이션 이력을 별도로 확인한다.

## Hosted 변경

대상 프로젝트, 백업·복구 수단, 적용 SQL과 구버전 호환성을 소유자가 확인한 뒤
별도로 승인된 변경만 실행한다. 이미 연결된 대상이 맞는지 확인한 운영 환경에서
다음은 **적용하지 않는 사전 확인**이다.

```sh
supabase migration list --linked
supabase db push --linked --dry-run
```

**`0029_release_policy_v100.sql`의 의도적인 적용 공백을 자동으로 메우지 않는다.**
이 파일은 최소 지원 버전과 최신 버전을 `1.0.0`으로 바꾼다. 이후 `0030`·`0031`이
적용되어 있어도 누락 이력을 오류로 단정할 수 없다. 로컬 reset은 모든 마이그레이션을
적용하므로 hosted 이력과 다를 수 있다. 실제 이력·정책을 먼저 확인하고,
전체 `db push`, `--include-all`, 이력 repair로 우회하지 않는다.

함수 배포도 별도 변경이다. 승인된 함수와 확인한 프로젝트만
`supabase functions deploy <function-name> --project-ref <verified-project-ref>`로
지정한다. 이미 적용된 SQL은 수정하지 않고 새 migration으로 forward-fix한다.
DB 복원과 릴리스 정책 상향은 일반 기능 배포에 묶지 않는다.
[릴리스 문서](../docs/release.md)를 운영 기준으로 사용한다.
