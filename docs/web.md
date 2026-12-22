# MDLogger Web

[MDLogger 웹앱](https://mdlogger.hhajae.com/)은 React, TypeScript, Vite로 구성한다.
데스크톱 앱과 [Supabase 백엔드](backend.md)를 공유하며 웹 배포는 독립적으로 진행한다.
브라우저와 설치형 PWA 모두 경기 조회·저장·통계에 **로그인과 네트워크 연결**이 필요하다.

| 접근 조건 | [경로](../web/src/App.tsx) |
| --- | --- |
| 로그인 필요 | 기록(`/`), 통계(`/stats`), 기록 목록(`/history`), 설정(`/settings`) |
| 로그인 없이 접근 가능 | 로그인(`/login`), 인증 콜백(`/auth/callback`), [이용약관](https://mdlogger.hhajae.com/terms), [개인정보 처리방침](https://mdlogger.hhajae.com/privacy) |

데스크톱의 [기본 문서 주소](../src/mdlogger/paths.py)도 이 도메인의 `/terms`와 `/privacy`를 사용한다.
도메인을 변경할 때는 기존 설치판의 링크와 인증 콜백도 확인한다. 웹을 배포해도 이미 설치된 앱의 기본 주소는 그대로 남는다.

## 개발

Node.js는 GitHub CI와 같은 [`web/.nvmrc`](../web/.nvmrc)의 버전을 사용한다.
아래 명령은 모두 `web/`에서 실행한다. 개발 서버를 시작하기 전에
[`.env.example`](../web/.env.example)을 참고해 `.env.development`에
`VITE_SUPABASE_URL`과 `VITE_SUPABASE_ANON_KEY`를 설정한다.
경기 데이터 검증에는 해당 실행 전용으로 만든 격리된 로컬 Supabase만 사용한다.
localhost에서 실행해도 지정한 서버로 실제 요청이 전달된다.

```sh
npm ci --no-audit
npm run dev
```

빌드의 `tsc`는 `typescript-compiler`라는 npm 별칭으로 설치한 TypeScript 7이다.
`typescript-eslint`는 아직 6.x JavaScript API가 필요하므로 `typescript`는
[Microsoft의 호환 패키지](https://devblogs.microsoft.com/typescript/announcing-typescript-7-0/#running-side-by-side-with-typescript-6.0)를 가리킨다.
`npx tsc`는 npm 배치에 따라 6.x를 실행할 수 있어 `npm run build`는 7.x 실행 파일을 직접 호출한다.
`@typescript/native`는 ESLint의 실험적인 7.1 API용 peer 이름이므로 빌드용 별칭으로 쓰지 않는다.

배포 워크플로는 같은 두 변수를 빌드에 전달하고 `VITE_BUILD_ID`에 대상 커밋 SHA를 넣는다.
이 ID를 지정하지 않으면 클라이언트 버전은 `web-dev`이다.
publishable(anon) key만 브라우저에 포함할 수 있으며 service-role/secret key와
DB 비밀번호는 환경 파일·번들에 넣지 않는다.

### 덱 목록과 개인 통계

- [승인된 번들](../web/src/decks/decks.json)을 기본으로 사용한다. 사용자가 원격 목록을 갱신한 뒤 서버의 `THEME_CATALOG_URL`과 웹 빌드의 `VITE_THEME_CATALOG_ENABLED=true`를 함께 설정한다. 신버전 목록이 유효하지 않으면 현재 세션의 마지막 정상 목록 또는 번들을 사용한다.
- 복수 테마는 한국어 원본 키의 코드 포인트 순으로 정렬해 공백 한 칸으로 연결한다. 별칭은 검색에만 쓰고, 공백이 있는 키도 하나의 테마로 복원한다.
- 통계는 [개인 분석 RPC](backend.md#경기-데이터-전환과-개인-분석)를 사용한다. 종합과 덱 분석은 모드를 공유한다. 최근 구간 및 덱 포함 조건은 전달받은 집계에서 다시 계산하며 시즌 비교는 별도의 두 회차를 사용한다.
- 서버 전환 전에는 새 웹 클라이언트의 기록 기능을 사용할 수 없다. [출시 순서](release.md#경기-데이터-전환이-있는-릴리스)를 확인한 뒤 게시한다.

| 명령 | 용도 |
| --- | --- |
| `npm run lint` | ESLint |
| `npm run build` | 타입 검사, 정적 자산·Service Worker 빌드 |
| `npm run test:i18n` | 번역 카탈로그·표시 형식·가입 문서 회귀 검사 |
| `npm run preview` | 빌드 결과 로컬 미리보기 |
| `npm run generate:icons` | 원본 아이콘에서 PWA 파생 자산 생성 |
| `npm run generate:licenses` | 제3자 고지 재생성 |

## 배포 전 검사

다음은 **게시 없이** 실행하는 검사다. `check:deploy-env`는 프로세스 환경을 읽으므로
두 Supabase 변수를 셸에도 설정한다. 이 검사는 키가 비어 있지 않은지와
URL이 자격 증명 없는 HTTPS 주소인지 확인할 뿐, 키의 권한이나 서버 연결을 검증하지 않는다.

```sh
npm audit --include=dev
npm run lint
python ../scripts/isolated_tests.py i18n
python ../scripts/isolated_tests.py analysis
npm run check:deploy-env
npm run check:licenses
npm run check:license-artifacts
npm run build
npm run check:license-bundle
npm run strip:source-maps
npm run check:secrets
```

`check:licenses`는 생성 결과와 저장소의 인벤토리·고지·라이선스 파일을 비교하고,
`check:license-artifacts`는 해당 경로에 미커밋 변경이 없는지 확인한다. 일반 `build`는
`dist/`에 소스 맵을 남긴다. `check:license-bundle`에서 이 맵을 사용하므로 **번들 검사 후**
맵을 제거하고 게시할 파일을 스캔한다. `npm audit`에는 레지스트리 접근이 필요하다.

[일반 CI](../.github/workflows/ci.yml)는 `npm audit --include=dev`로 빌드 의존성까지 검사하고
라이선스 파일을 재생성해 Git 상태를 확인한다. 테스트용 공개 설정으로 빌드한 뒤 lint, i18n 테스트,
정적 파일·번들 라이선스·비밀값 검사를 수행한다. 마지막으로
`npx --no-install wrangler deploy --dry-run`으로 배포 절차를 게시 없이 검증한다.

## 게시 대상과 배포 방법

[Wrangler 설정](../web/wrangler.jsonc)에서 `workers_dev`와 `preview_urls`를 모두 `false`로 지정한다.
게시 전에 대상 Worker에 연결된 도메인과 빌드에 사용할 Supabase 프로젝트를 확인한다.

| 실행 방법 | 게시 여부와 검사 범위 |
| --- | --- |
| `npm run preview` | 이미 빌드한 파일을 로컬에서 확인한다. |
| `npm run prepare:deploy` | 의존성 감사, 배포 환경·라이선스 검사, 빌드, 번들 검사, 소스 맵 제거와 비밀값 검사를 수행하고 종료한다. |
| `npm run deploy` | Wrangler가 `prepare:deploy`를 실행한 뒤 실제 게시한다. lint와 i18n 테스트는 별도로 실행한다. |
| [Deploy web](../.github/workflows/web-deploy.yml) | 선택한 GitHub Environment의 설정으로 검사·빌드·lint를 수행하고 Wrangler로 실제 게시한다. i18n 테스트 결과는 해당 커밋의 일반 CI에서 확인한다. |

**`Deploy web`에서 `preview`를 선택해도 실제 게시된다.** `target`은 설정과 자격 증명을 가져올
환경을 선택한다. `preview`와 `production` 모두 같은 빌드 명령을 사용하며 `production`은
`main`에서만 실행된다. `preview`를 선택해도 `.env.preview`나 별도 Worker가 자동 선택되지 않는다.
`worker_name`의 기본값은 `mdlogger-web`이다.

배포 후에는 대상 도메인에서 로그인 없이 `/terms`와 `/privacy`를 직접 열어 본문까지 확인한다.
SPA는 알 수 없는 경로에도 `index.html`을 반환할 수 있어 HTTP 상태 코드만으로는 화면을 확인할 수 없다.
정책 문구를 바꿀 때는 [약관 원문](terms-of-service.md)과 [방침 원문](privacy-policy.md)을
[약관 화면](../web/src/routes/TermsPage.tsx), [방침 화면](../web/src/routes/PrivacyPolicyPage.tsx)의
세 언어 문구 및 [공통 날짜](../web/src/routes/LegalDocument.tsx)와 대조한다.

## Workers Builds

Cloudflare 대시보드의 연결된 빌드는 GitHub Actions와 별도 환경이다. Root directory는 `/web/`, Build command는 `npm run build`, Deploy command는 `npx wrangler deploy`를 사용한다. 배포 단계의 custom build가 게시할 자산을 다시 빌드하고 검증하므로 첫 빌드 결과를 무검사로 업로드하지 않는다. 검사만 하려면 `npm run prepare:deploy` 또는 `npx wrangler deploy --dry-run`을 사용한다.

`VITE_SUPABASE_URL`과 `VITE_SUPABASE_ANON_KEY`는 Worker 실행 환경뿐 아니라 **Build Variables and Secrets**에 있어야 한다. `NODE_VERSION`이 있으면 `web/.nvmrc`와 일치시키고, 이전 의존성 캐시 문제에는 캐시를 비운 재빌드를 사용한다. `Installing nodejs` 단계에서 실패하면 npm이나 앱 코드 실행 전의 도구 설치 문제다. 이 단계의 실패를 TypeScript 설정이나 라이선스 검사 우회로 해결하지 않는다.

루트 `.python-version`은 데스크톱 전용이다. 웹은 Python을 실행하지 않지만 빌드 서비스가 부모 폴더의 버전 파일도 탐색할 수 있다. 로그에 Python 설치 오류가 나오면 웹 빌드 설정을 확인하며 데스크톱 보안 버전을 낮추지 않는다. `SKIP_DEPENDENCY_INSTALL`은 의존성 자동 설치 설정이지 런타임 설치를 생략하는 보장은 아니다.

## PWA 경계

- Manifest, 표준·maskable 아이콘, 정적 앱 셸 precache, 설치 안내와 업데이트 알림을 구현했다.
- 정적 앱 셸만 오프라인에서 사용할 수 있다. 경기 조회·저장·통계는 온라인 전용이며 Supabase 요청을 Service Worker에 캐시하지 않는다.
- IndexedDB 경기 저장소나 영속적인 오프라인 outbox는 없다. 미확인 생성 요청의 재시도 상태는 로그인 범위의 메모리에만 유지되며 새로고침·탭 종료 뒤 복구를 보장하지 않는다.
- 새 버전은 알림 후 사용자가 새로고침한다. 설치 매니페스트는 표시 언어별로 제공하며, 시작 URL과 앱 식별자는 같다. 이미 설치된 앱의 표시 이름 갱신 시점은 브라우저가 결정한다. `/sw.js`와 매니페스트의 `no-cache` 및 CSP는 [`public/_headers`](../web/public/_headers)에서 관리한다.
- Android TWA는 미구현 제안이다. 도입 여부는 장기 소유 HTTPS 도메인, Digital Asset Links, 패키지명·서명, 인증 callback과 Play 정책을 별도로 검토해 결정한다.

## 코드 위치

- `src/auth/`, `src/games/`: 인증, 서버 RPC와 경기 계약
- `src/routes/`, `src/components/`: 화면과 공용 UI
- `src/settings/`, `src/theme/`: 로컬 취향 설정, 수동 동기화, 테마
- `src/lib/`, `vite.config.ts`, `public/`: 환경 설정, PWA, 정적 자산·헤더
- `scripts/`: 아이콘·라이선스 생성, 배포 환경·산출물 검사
