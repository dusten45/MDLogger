# MDLogger Web

React + TypeScript + Vite 기반의 웹앱이다. 기록(`/`), 통계(`/stats`), 기록 목록(`/history`),
설정(`/settings`)은 로그인이 필요하다. 로그인(`/login`), 인증 콜백(`/auth/callback`),
약관(`/terms`), 개인정보 처리방침(`/privacy`)은 로그인 없이 접근할 수 있다.
서버 계약은 [백엔드 가이드](backend.md), 배포 기준은
[릴리스 문서](release.md)를 따른다.

## 개발

Node.js는 [`web/.nvmrc`](../web/.nvmrc)의 버전을 사용한다. Workers Builds 이미지에 사전 설치된 보안 패치 적용 LTS를 선택하며 GitHub CI도 같은 파일을 읽는다. Node의 가장 높은 메이저 버전과는 별개다. 아래 명령은 `web/`에서 실행한다.

```sh
npm ci --no-audit
npm run dev
```

빌드의 `tsc`는 `typescript-compiler`라는 npm 별칭으로 설치한 TypeScript 7이다.
`typescript-eslint`는 아직 6.x JavaScript API가 필요하므로 `typescript`는
[Microsoft의 호환 패키지](https://devblogs.microsoft.com/typescript/announcing-typescript-7-0/#running-side-by-side-with-typescript-6.0)를 가리킨다.
`npx tsc`는 npm 배치에 따라 6.x를 실행할 수 있어 `npm run build`는 7.x 실행 파일을 직접 호출한다.
`@typescript/native`는 ESLint의 실험적인 7.1 API용 peer 이름이므로 빌드용 별칭으로 쓰지 않는다.

`.env.example`을 참고해 로컬 전용 `.env.development`에
`VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY`를 설정한다. 로컬 Supabase 또는
명시적으로 허가된 테스트 프로젝트를 사용한다. 프런트엔드가 localhost에서
실행되어도 지정한 서버에는 실제 요청이 전달된다.

배포 워크플로는 같은 두 변수를 빌드에 전달하고 `VITE_BUILD_ID`에 대상 커밋 SHA를 넣는다.
이 ID를 지정하지 않으면 클라이언트 버전은 `web-dev`이다.
publishable(anon) key만 브라우저에 포함할 수 있으며 service-role/secret key와
DB 비밀번호는 환경 파일·번들에 넣지 않는다.

| 명령 | 용도 |
| --- | --- |
| `npm run lint` | ESLint |
| `npm run build` | 타입 검사, 정적 자산·Service Worker 빌드 |
| `npm run test:i18n` | 번역 카탈로그·표시 형식·가입 문서 회귀 검사 |
| `npm run preview` | 빌드 결과 로컬 미리보기 |
| `npm run generate:icons` | 원본 아이콘에서 PWA 파생 자산 생성 |
| `npm run generate:licenses` | 제3자 고지 재생성 |

## 배포 전 검사

다음은 `web/`에서 **게시 없이** 실행하는 검사다. `check:deploy-env`는 Vite의 `.env.*`가 아니라
프로세스 환경을 읽으므로 두 Supabase 변수를 셸에 export한다. 이 검사는 키가 비어 있지 않은지와
URL이 자격 증명 없는 HTTPS 주소인지 확인할 뿐, 키의 권한이나 서버 연결을 검증하지 않는다.

```sh
npm audit
npm run lint
npm run test:i18n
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

- [일반 CI](../.github/workflows/ci.yml)는 라이선스 파일을 재생성해 Git 상태를 확인하고, 테스트용 공개 설정으로 빌드한다. lint, i18n 테스트, 정적 파일 존재 여부, 번들 라이선스 및 비밀값 검사를 수행하며 게시하지 않는다.
- `npm run deploy`는 `wrangler deploy`로 **실제 게시**한다. [Wrangler 설정](../web/wrangler.jsonc)의 `build.command`가 `prepare:deploy`를 먼저 실행하므로 `npx wrangler deploy`도 audit·환경·라이선스 검사, 빌드, 소스 맵 제거, 비밀값 검사를 거친다. lint와 i18n 테스트는 별도로 실행한다.
- 수동 [Deploy web 워크플로](../.github/workflows/web-deploy.yml)는 lint를 포함하지만 i18n 테스트는 실행하지 않는다. `target`은 설정과 자격 증명을 가져올 GitHub Environment(`preview` 또는 `production`)이며, `production`은 `main`에서만 실행된다. 두 대상 모두 같은 `npm run build`를 사용한다. `preview`를 선택해도 `.env.preview`나 별도 Worker 이름이 자동 선택되지 않는다. 게시 전 `worker_name`을 확인한다(기본값 `mdlogger-web`).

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
