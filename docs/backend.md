# MDLogger Supabase

[`supabase/`](../supabase/)에는 데스크톱과 웹이 공유하는 SQL 스키마·RLS·RPC 및 Edge Function 소스가 있다.
아래는 **저장소 계약**이며 현재 hosted 배포 상태를 보증하지 않는다.

## 구성

Git이 추적하는 `migrations/`의 SQL 파일은 `0001`~`0028`, `0030`~`0031`, `0035`다. 로컬 작업 폴더에는 Git이 추적하지 않는 SQL도 있을 수 있으므로 reset이나 배포 전에는 실제 파일 목록을 확인한다.

| 범위 | 주요 역할 |
| --- | --- |
| `0001`~`0021` | 개인 기록·프로필·장치, RLS, change-version 동기화·CAS, 분석 projection, 계정 운영, 환경·릴리스 정책, 권한 보완 |
| `0022`~`0024` | 게임 모드와 전후 상태, 등록·게스트 payload v2 |
| `0025`~`0027` | 취향 설정, 점수 입력 방식, 덱 카탈로그 캐시 |
| `0028` | 릴리스 정책 값 변경 |
| `0030` | `game_create_receipts`, 생성 요청 멱등성 및 기존 쓰기 계약 호환 wrapper |
| `0031` | 개인 기록 상태·통계·목록 읽기 모델 |
| `0035` | 랭크·레이팅 모드 월간 자동 롤오버 원장·RPC 및 `pg_cron` 스케줄 |

[`config.toml`](../supabase/config.toml)은 로컬 프로젝트 ID를 `mdlogger`로 두고 TOTP 등록·검증을 켠다. 이는 앱이 모든 사용자에게 MFA를 요구한다는 뜻이 아니다. Edge Function **4개**에 모두 `verify_jwt = true`를 명시한다. 게스트 클라이언트는 사용자 로그인 토큰 대신 공개 anon 키를 보내며, 나머지 세 함수는 `getUser`로 요청자도 확인한다.

| 함수 | 역할 |
| --- | --- |
| `guest-ingest` | 로그인 없는 게스트의 분석 필드 allowlist 업로드, rate limit, upsert/withdraw |
| `account-delete` | 요청자 인증 후 Auth 삭제, 개인 데이터 FK cascade와 보완 정리 |
| `revoke-sessions` | 요청자 전체 refresh 세션 폐기와 장치 행 정리 |
| `deck-catalog` | 로그인 사용자용 Gist 프록시. 요청 시 캐시가 5분 이상 지났으면 재검증한다. 원본 장애 시 기존 캐시를 반환하고 캐시가 없으면 503을 반환한다. |

## 현재 계약

- 등록 쓰기는 `apply_game_changes(sync_schema_version=1, payload_version=2, changes)`를 사용한다. 수정은 `expected_change_version` CAS, 삭제는 tombstone이다. `played_at`은 로컬 naive ISO 문자열을 유지하고 UTC offset은 별도 필드다.
- `0030`의 생성 전용 `request_id`는 동일 요청의 성공 영수증을 재생한다. 같은 ID로 payload를 바꾸면 거절하며 이후 수정·삭제된 행을 되살리지 않는다. `request_id` 없는 기존 요청 형식도 유지한다.
- `0031`의 `get_record_state`, `get_game_statistics`, `list_game_history`는 본인 데이터만 RLS 아래 읽는다. 목록은 `(played_at, id)` 커서와 snapshot 변경 감지를 사용한다. 전체 사용자 메타 통계 API가 아니다.
- 취향 설정은 `user_settings`/`upsert_user_settings`로 수동 동기화한다. 표시 언어(`ui_language`)를 비롯한 장치 전용 설정은 업로드 대상이 아니다.
- 개인 기록과 분석용 `analytics.duel_observations`는 별도다. 분석 행에는 메모·이메일·직접 Auth user ID 대신 제한된 필드와 가명 키를 보관한다. 등록 기록 수정은 projection을 갱신하고 tombstone 및 게스트 withdraw는 철회 처리한다. 철회 마커는 upsert로 해제하지 않는다.
- 계정 삭제는 개인 데이터와 생성 영수증을 제거하지만 분석 관측을 일괄 철회하지 않는다. `export_account_data`는 profile·games·devices 사본이며 설정·Auth 정보·분석·생성 영수증을 포함한 전체 백업이 아니다.
- 클라이언트에는 publishable(anon) key만 둔다. service-role/secret key는 서버 전용이며 `analytics`와 내부 영수증 테이블에 대한 클라이언트 직접 접근을 허용하지 않는다.

## 로컬 개발

함수의 Deno 설정은 [`functions/deno.json`](../supabase/functions/deno.json) 하나이며 `compilerOptions.strict`는 `true`다. 별도 JSONC 설정은 없다. [`functions/deno.lock`](../supabase/functions/deno.lock)은 JSON 형식의 의존성 잠금 파일이다. `supabase/functions/`에서 `deno check --frozen */index.ts`로 잠금 파일을 갱신하거나 함수를 실행하지 않고 네 진입점을 검사할 수 있다.

아래 명령은 [Supabase CLI 3.4.0](https://github.com/supabase/cli/releases/tag/v3.4.0) 기준이다.
`supabase --version`으로 확인한 뒤 로컬 컨테이너 런타임과 **폐기 가능한 로컬 개발 DB**에서만 실행한다.
3.x의 `db reset`은 기본 대상인 로컬 DB의 데이터도 지운다.

```sh
supabase start
supabase db reset
supabase functions serve
```

로컬 검사에는 `--remote`나 구버전의 `--linked`, `--db-url`을 추가하지 않는다. 함수 환경 파일도
로컬 URL·키만 사용한다. 함수 실행에는 외부 Gist 조회가 있을 수 있으므로
로컬 DB 사용과 완전한 네트워크 격리는 별개다. 테스트·기능 확인을 위해
hosted 사용자 데이터를 조회하거나 소스 앱을 운영 서버에 자동 연결하지 않는다.

## Hosted 변경

대상 프로젝트, 백업·복구 수단, 적용 SQL과 구버전 호환성을 소유자가 확인한 뒤
별도로 승인된 변경만 실행한다. 이미 연결된 대상이 맞는지 확인한 운영 환경에서
다음 Supabase CLI 2.122.0 명령으로 적용 전 이력을 조회하고 dry-run을 실행한다.

```sh
: "${VERIFIED_PROJECT_REF:?set the verified project ref first}"
supabase migration list --project-ref "$VERIFIED_PROJECT_REF"
supabase db push --project-ref "$VERIFIED_PROJECT_REF" --dry-run --skip-vault
```

`0029`는 hosted에 적용된 적이 없고 이후 번호가 이미 적용된 상태에서 일반
`db push`를 막으므로 소유자 결정으로 저장소에서 제거했다. 이력이 다르면 원인과
정책 영향을 먼저 확인한다. `--include-all`이나 `migration repair`로 이력 차이를
무조건 우회하지 않는다.

함수 배포도 별도 변경이다. 승인된 함수와 확인한 프로젝트만
`supabase functions deploy <function-name> --project-ref <verified-project-ref>`로
지정한다. 이미 적용된 SQL은 수정하지 않고 새 migration으로 forward-fix한다.
DB 복원과 릴리스 정책 상향은 일반 기능 배포에 묶지 않는다.
[릴리스 문서](release.md)를 운영 기준으로 사용한다.
