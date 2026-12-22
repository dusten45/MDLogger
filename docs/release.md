# MDLogger Windows 릴리스 가이드

공식 데스크톱 배포 대상은 **Windows x64**다. [Windows release](../.github/workflows/windows-release.yml)를 수동으로 실행해 설치 파일과 서명된 업데이트 정보를 만든다. 워크플로는 GitHub Release 초안까지만 만들며, 소유자가 검토한 뒤 공개한다. 로컬에서 설치 파일을 컴파일할 필요는 없다.

| 목적 | 실행 방법 | 결과 |
| --- | --- | --- |
| 정식 릴리스 준비 | `Windows release`에서 `create_draft=true`(기본값) | 서명·검증 후 배포 파일 4개를 첨부한 초안 생성 |
| 서명까지 미리 검증 | 같은 워크플로에서 `create_draft=false` | 서명 키와 승인 절차는 그대로 사용하고 Actions 아티팩트만 보관 |
| Windows·Flatpak 통합 빌드 확인 | [Desktop build verification](../.github/workflows/desktop-release.yml)에서 `create_draft=false`(기본값) | 내부 검토용 빌드 및 검증 기록 |
| 웹/PWA 게시 | [웹 가이드](web.md)의 배포 절차 | 데스크톱 태그와 별개로 웹 배포 |

**통합 빌드 결과는 정식 릴리스로 공개하지 않는다.** Linux용 Flatpak의 공식 배포는 중단했다. 통합 워크플로는 Windows 업데이트 매니페스트에 서명하지 않는다. [업데이터](../src/mdlogger/updater.py)는 `/releases/latest` 한 건만 조회하므로, 서명 파일이 빠진 상위 버전을 최신 릴리스로 공개하면 기존 앱의 업데이트 확인이 실패한다.

통합 워크플로의 초안 옵션은 검토용이다. 같은 태그에 이미 초안이 있으면 Windows 워크플로가 덮어쓰기를 거부하므로 정식 배포용 태그로 통합 빌드를 확인할 때는 이 옵션을 끈다.

## v2.2.4 출시 준비

개인 통계와 복수 테마 선택의 검토용 태그 `v2.2.3`은 보존한다. 서버의 `themes-1` 전환을 확인한 뒤 정식판 후보 `2.2.4`에서 기존 프로필 전환을 활성화했다. 변경한 소스가 CI를 통과하면 해당 커밋에 정식 태그 `v2.2.4`를 만든다.

### 사용자에게 안내할 변경 사항

- **기존 경기와 메모가 초기화된다.** 데스크톱은 업데이트 후 각 프로필을 처음 열 때 해당 프로필의 기존 경기와 미동기화 기록을 삭제한다. 보관할 기록은 업데이트 전에 내보낸다. 전환 전 아카이브는 새 버전에서 가져올 수 없다. 구버전은 서버에 경기를 저장할 수 없다.
- 내 덱과 상대 덱에 테마를 여러 개 선택할 수 있다. 이름을 누르면 목록이 닫히고 ＋를 누르면 계속 선택할 수 있다. Esc로 목록을 열기 직전 선택을 복원한다.
- 종합 분석에서 최근 10·20·50·100판과 전체 전적, 이동 승률, 연승·연패를 확인한다. 덱 분석은 양쪽 덱과 선후공을 조합해 필터링한다. 시즌 비교는 A에서 B로의 변화를 표시한다.
- 작은 창에서도 입력 확인 버튼을 사용할 수 있다. 긴 목록을 다시 열 때는 표를 채운 후 열 너비를 한 번만 조정한다.
- CSV·XLSX는 필터와 무관하게 현재 프로필의 삭제되지 않은 전체 경기를 내보낸다. 같은 프로필에서 아카이브를 다시 가져와도 삭제한 기록은 복원되지 않는다.

### 검증 범위

Windows 오프라인 게스트에서 합성 100판의 승패와 최근 구간을 수기로 대조했다. 시즌 순서 교환, 여러 줄 태그, 기록 수정·삭제·재시작, CSV 수식 방지 표시를 확인했다. 별도 메모리 DB와 Qt offscreen 환경에서 논리 CPU 1개로 제한해 측정한 기록 관리 탭 진입 중앙값은 100판 22.3 ms, 500판 75.4 ms, 2,000판 187.9 ms였다. 실제 저사양 기기나 장시간 누수를 평가한 수치는 아니다.

새 Supabase PostgreSQL 인스턴스에 Git 추적 마이그레이션 33개를 적용했다. 네트워크를 차단하고 [분석 pgTAP](../supabase/tests/database/0037_personal_analysis.sql) 20개를 실행해 RLS, 구버전 차단, 신버전 등록·게스트 쓰기와 집계를 확인했다. 롤백과 컨테이너 정리를 확인했다. 운영 SQL, 실제 인증·다기기 동기화, 모바일 PWA, 서명된 설치판 업데이트는 별도 확인 대상이다.

## 경기 데이터 전환이 있는 릴리스

**`themes-1`은 기존 경기와 메모를 삭제하는 일회성 전환이다.** 서버 전환은 전체 계정과 게스트 관측에 영향을 준다. 기존 프로필에서 사용자가 보관할 경기 기록을 미리 내보낼 수 있도록 변경 범위와 일정을 공지한다. 전환 전 아카이브는 새 버전으로 가져올 수 없다.

1. **배포 전 검증.** 아래 조건을 충족하기 전에는 배포를 보류한다.
   - [ ] 격리된 실행에서 두 클라이언트의 공통 사례, SQLite 전환·재시도, [서버 권한과 분석](../supabase/tests/database/0037_personal_analysis.sql), 신규 쓰기와 구버전 차단을 확인했다. 운영 요청·테스트 계정·미정리 자원은 모두 0건이다.
   - [ ] 시험용 데이터 생성 코드가 앱 시작, 설치 파일, 웹 번들, 운영 마이그레이션과 분리돼 있다. CI 결과와 대상 커밋을 대조했다.
   - [ ] 공개 Gist를 사용자가 직접 갱신했는지 확인했다. 미확인이면 원격 목록을 끄고 승인된 데스크톱·웹 번들만 사용한다. 구형 캐시 및 ETag를 가져오지 않는다.
2. **대상 및 범위 승인.** 운영자가 프로젝트 참조값, DB 이름과 클러스터 식별자, 전체 계정 및 게스트 범위, 예상 건수, 의존 테이블·트리거, 백업 및 장애 대응 절차를 확인한다. 승인 시각과 작업자를 기록한다. 일부 계정만 승인된 경우에는 전체 전환 스크립트를 실행하지 않는다.
3. **호환 경로 설치.** [백엔드 계약](backend.md#경기-데이터-전환과-개인-분석)에 따라 `game_epoch`, `personal_analysis`와 호환되는 `guest-ingest`를 준비한다. 기존 요청이 전환 전까지 동작하는지 확인한다. 새 `deck-catalog`의 게시 시점은 구버전 클라이언트의 목록 의존성을 고려해 정한다.
4. **별도 승인된 전환.** 쓰기를 일시 중지하고 실행 직전에 대상과 승인 범위를 다시 대조한다. [운영 전용 SQL](../scripts/game_epoch_cutover.sql)은 같은 세션에 승인된 시스템 식별자, DB 이름과 범위가 있어야 동작한다. 적용 후 경기·생성 영수증·관측과 관련 배치가 비었고 `get_game_epoch()`가 `themes-1`인지 확인한다. 계정·설정·모드·변경 번호는 보존한다.
5. **신버전 개방.** 서버 전환을 확인한 뒤에만 [프로필 전환 설정](../src/mdlogger/profiles.py)의 `PROFILE_CUTOVER_APPROVED`를 활성화한 소스를 승인하고 릴리스 검사를 마친다. 기존 프로필은 처음 열 때 소유자를 확인하고 경기·발신 대기열·충돌·가져오기 이력과 동기화 위치를 한 트랜잭션에서 정리한다. 웹과 데스크톱을 배포하고 신버전 쓰기를 연다. 구버전의 대기 요청은 계속 거부한다.
6. **장애 대응.** 전환 상태가 불명확하면 쓰기를 중지하고 서버 상태와 작업 이력을 먼저 확인한다. 이미 완료한 전환을 초기화하거나 구버전 큐를 재생하지 않는다. 새 기록을 보존하면서 호환되는 수정 버전으로 복구한다.

## 1. 버전과 릴리스 환경 준비

1. [현재 공개 릴리스](https://github.com/dusten45/MDLogger/releases)를 확인하고 [`_version.py`](../src/mdlogger/_version.py)의 `__version__`을 더 높은 `X.Y.Z`로 변경한다. 같은 버전의 소스만 바꾸면 기존 앱이 업데이트를 제안하지 않는다.
2. 릴리스에 포함할 변경과 버전 변경을 커밋한다. [일반 CI](../.github/workflows/ci.yml)가 검사한 커밋과 태그를 붙일 커밋의 SHA를 대조한다. 의존성이 바뀌었다면 [소스와 라이선스](#소스와-라이선스)도 확인한다.
3. 배포할 저장소가 `dusten45/MDLogger`인지 확인한다. [Windows 워크플로](../.github/workflows/windows-release.yml)의 첫 작업은 이 저장소에서만 실행된다. 아래 두 GitHub Environment의 설정을 확인한다.

| Environment | 필요한 설정 | 사용 단계 |
| --- | --- | --- |
| `desktop-release-build` | Variables에 `MDLOGGER_SUPABASE_URL`과 `MDLOGGER_SUPABASE_ANON_KEY` | 클라이언트에 포함할 공개 설정 생성 |
| `desktop-release` | Secret에 `MDLOGGER_UPDATE_SIGNING_KEY`, 소유자 승인 규칙 | 검증한 설치 파일의 업데이트 정보 서명 및 초안 생성 |

서버 관리자 키와 DB 비밀번호를 클라이언트에 넣지 않는다. 서명 개인 키는 서명 단계에서만 사용하고 로그, 파일, 명령행 인수, 아티팩트에 남기지 않는다.

## 2. 태그 생성과 워크플로 실행

저장소 루트에서 `git remote get-url origin`, `git status --short`와 `git rev-parse HEAD`로 대상 저장소, 깨끗한 작업 트리와 CI 통과 커밋을 확인한다. 아래 PowerShell 예시는 **annotated tag**를 만들고 해당 태그 하나를 원격에 게시한다.

```powershell
$version = uv run --locked python -c "from mdlogger._version import __version__; print(__version__)"
if ($LASTEXITCODE -ne 0 -or $version -notmatch '^\d+\.\d+\.\d+$') { throw "버전을 확인하세요." }
$tag = "v$version"
git tag -a $tag -m $tag HEAD
if ($LASTEXITCODE -ne 0) { throw "태그 생성에 실패했습니다." }
git push origin "refs/tags/$tag"
if ($LASTEXITCODE -ne 0) { throw "원격 태그와 저장소를 확인하세요." }
```

1. GitHub Actions에서 [Windows release](https://github.com/dusten45/MDLogger/actions/workflows/windows-release.yml)를 열고 **Run workflow**를 선택한다. 실행할 워크플로의 브랜치와 빌드할 소스의 `tag` 입력을 구분한다. `tag`에는 방금 게시한 `vX.Y.Z`를 입력한다.
2. 초안을 만들려면 `create_draft`를 켜 둔다. 검증만 하려면 끈다. 기존 초안이나 공개 릴리스가 있으면 같은 태그로 덮어쓰지 않는다.
3. 서명 승인 전에 대상 태그, 커밋, 빌드 결과를 대조한다. 승인 후에는 서명과 독립 실행기 검사가 모두 통과했는지 확인한다.

| 작업 | 확인하는 내용 |
| --- | --- |
| `prepare` | [태그 검사](../scripts/release/validate_release_version.py)로 태그 종류, 버전, 커밋, 필수 파일과 깨끗한 체크아웃을 확인한다. [소스 아카이브](../scripts/release/create_source_archive.py)와 체크섬을 만든다. |
| `windows` | 소스 체크섬을 확인한 뒤 잠금 의존성을 설치한다. Ruff·ty, 라이선스, 의존성 감사를 거쳐 PyInstaller와 Inno Setup으로 빌드한다. [설치 검사](../scripts/release/verify_windows_release.ps1)에 `-VerifyUpdater`를 지정해 재설치, 테스트 데이터 보존, 기동 및 독립 실행기도 확인한다. |
| `sign-and-draft` | [서명 도구](../scripts/release/windows_release.py)가 소스와 빌드 검증 기록을 대조하고 매니페스트에 서명한다. [독립 실행기 검사](../scripts/release/verify_windows_update_signature.ps1)는 정상 파일을 허용하고 변조된 매니페스트·설치 파일 및 서명 누락을 거부하는지 검사한다. 초안 생성 직전에 원격 태그를 다시 확인한다. |

일반 CI는 Ubuntu에서 두 Python 버전으로 회귀 테스트를 실행한다. [변경 경로와 이전 CI 결과](../scripts/ci_windows_changes.py)에 따라 Windows 패키징은 생략될 수 있다. 일반 CI 성공만으로 릴리스 서명이나 실제 업데이트 설치까지 확인했다고 판단하지 않는다.

## 3. 초안 검토와 공개

`<version>`은 태그에서 앞의 `v`를 뺀 값이다. 같은 실행에서 만든 다음 네 파일을 한 릴리스에 첨부한다.

| 파일 | 용도 |
| --- | --- |
| `MDLoggerSetup-<version>.exe` | Windows x64 설치 파일 |
| `MDLoggerSetup-<version>.exe.sha256` | 설치 파일의 SHA-256을 별도로 대조할 때 사용 |
| `MDLogger-<version>-update.json` | 버전, 플랫폼, 다운로드 URL, 크기, SHA-256, 발급·만료 시각이 담긴 매니페스트 |
| `MDLogger-<version>-update.json.sig` | 매니페스트 원문 바이트에 대한 전자서명 |

- [ ] 제목이 `vX.Y.Z` 태그와 정확히 일치한다. 제목만 고칠 때는 태그, 버전, 첨부 파일과 본문을 유지한다.
- [ ] 초안의 안내용 주석을 지우고 직전 정식 릴리스 이후 사용자에게 달라진 점을 적었다.
- [ ] 네 파일의 이름과 버전, 설치 파일의 크기와 SHA-256, 매니페스트의 만료 시각을 확인했다. 실행기 단독 파일과 내부 검증 기록은 첨부하지 않는다.
- [ ] Actions의 `windows-build-<run_id>`에서 설치·업데이트 검증 기록을, `windows-signed-release-<run_id>`에서 서명 결과와 `windows-release-provenance.json`을 확인했다.
- [ ] 아래 수동 검사 결과와 미확인 항목을 구분해 검토했다. 정식 공개 시 사전 릴리스 표시를 해제한다.

공개 후 [최신 릴리스](https://github.com/dusten45/MDLogger/releases/latest)가 의도한 태그를 가리키고 네 파일 모두 다운로드 가능한지 확인한다. 이전 버전의 Windows 설치판에서 업데이트를 확인하고 새 버전 설치 후 다시 업데이트를 제안하지 않는지 확인한다.

### 게시 전후 파일 재검증

초안이나 공개 릴리스에서 위 네 파일을 같은 폴더에 내려받는다. 해당 태그를 체크아웃한 저장소 루트에서 아래 경로와 버전을 실제 값으로 바꿔 실행한다. 이 검사는 설치 파일을 실행하지 않는다.

```powershell
$assets = "C:\path\to\downloaded-assets"
$version = "X.Y.Z"
$installer = Join-Path $assets "MDLoggerSetup-$version.exe"
$expected = ((Get-Content -LiteralPath "$installer.sha256" -Raw -ErrorAction Stop).Trim() -split '\s+')[0]
if ((Get-FileHash -LiteralPath $installer -Algorithm SHA256 -ErrorAction Stop).Hash -ine $expected) {
    throw "설치 파일 체크섬이 일치하지 않습니다."
}
uv run --locked python -m scripts.release.windows_release verify `
    --manifest (Join-Path $assets "MDLogger-$version-update.json") `
    --signature (Join-Path $assets "MDLogger-$version-update.json.sig") `
    --installer $installer
if ($LASTEXITCODE -ne 0) { throw "업데이트 파일 검증에 실패했습니다." }
```

## 업데이트와 검증

Windows 설치판은 v2.1.0부터 시작 후 백그라운드에서 최신 정식 릴리스를 확인한다. 이전 버전은 앱을 닫고 새 설치 파일을 직접 실행한다. 다운로드와 설치는 사용자가 선택한 뒤 진행한다.

앱은 설치 파일, 매니페스트, 서명 파일을 찾고 [내장 공개 키](../src/mdlogger/data/update-trusted-keys.json)로 매니페스트의 RSA/SHA-256 PKCS#1 v1.5 서명을 확인한다. 설치 파일의 무결성은 서명된 매니페스트에 적힌 크기와 해시로 확인한다. 별도 `.sha256` 파일은 수동 대조용이다. Windows의 Authenticode 확인은 별도로 이루어지므로 UAC 승인 요청이나 SmartScreen 경고가 나타날 수 있다.

- 매니페스트의 기본 유효기간은 서명 시점부터 90일이며 최대 366일이다. 오래 보관한 초안은 공개 전에 `expires_at`을 다시 확인한다. 서명한 JSON은 공백이나 줄바꿈도 바꾸지 않는다.
- 새 서명 키로 전환할 때는 새 공개 키를 신뢰하는 앱을 기존 키로 먼저 서명해 배포한다. 네트워크에서 받은 키를 자동으로 신뢰하지 않는다.
- 검증 실패 시 태그를 이동하거나 검사를 우회하지 않는다. 파일이 서로 다른 실행에서 왔는지, 태그가 바뀌었는지, 서명이 만료됐는지 확인한다. 공개한 제품의 수정은 새 커밋과 더 높은 버전의 새 태그로 배포한다.

### Windows 실기기 검사

별도 Windows 테스트 계정과 폐기 가능한 자료를 사용한다. `MDLOGGER_DATA_DIR`은 로컬 프로필만 분리한다. 운영 서버에 연결되지 않도록 테스트 설정과 네트워크도 별도로 확인한다. 업데이트 캐시는 `%LOCALAPPDATA%\MDLogger\updates`에 남는다.

| 상황 | 확인할 결과 |
| --- | --- |
| 정상 설치 | 이전 앱이 종료된 뒤 실행기가 설치 파일만 승격한다. 원래 사용자로 재실행한 앱의 새 PID, 버전과 시작 확인 기록을 대조한다. |
| UAC 취소·다른 관리자 자격 증명 | 취소 후 다시 시도할 수 있고, 다른 관리자가 승인해도 원래 사용자의 프로필로 돌아온다. |
| 데이터 보존 | 기본 데이터 폴더와 별도 `MDLOGGER_DATA_DIR`에서 계정, 경기 기록, 미전송 자료를 각각 확인한다. |
| 다중 창·동기화 지연·설치 실패 | 창을 닫거나 대기 시간이 초과돼도 강제로 앱을 종료하지 않는다. 실패 후 재시도와 재부팅 필요 시 자동 재부팅이 없는지 확인한다. |

초안은 앱의 자동 조회 대상에서 제외된다. 공개 전에 수행한 설치·서명 검사와 공개 후 기존 설치판에서 다운로드부터 재실행까지 확인한 결과를 따로 기록한다.

## 소스와 라이선스

해당 태그의 GitHub `Source code (zip/tar.gz)`로 MDLogger 소스를 제공한다. 빌드용 소스 아카이브, 체크섬과 출처 기록은 Actions 아티팩트에 보관한다. Windows 워크플로의 아티팩트 보관 설정은 30일이다. 제3자 소스는 [소스 제공 안내](../licenses/sources/desktop-source-offer.md)와 [출처 기록](../licenses/sources/desktop-license-provenance.md)의 URL 및 해시를 확인한다. 제3자 소스 아카이브를 릴리스에 자동 첨부하지 않는다.

의존성이나 패키징을 변경하면 다음 항목을 확인한다.

- [`.python-version`](../.python-version), [지원 범위](../pyproject.toml), [잠금 파일](../uv.lock), CI와 Windows 워크플로의 Python 버전, CPython 배포 출처를 대조한다. [정기 의존성 감사](../.github/workflows/security-audit.yml) 결과도 검토한다.
- [라이선스 정책](../scripts/desktop_license_policy.json)과 [생성 도구](../scripts/generate_desktop_licenses.py)를 사용한다. Windows에서 `uv run --locked python scripts/generate_desktop_licenses.py --check`로 검사한다. Ubuntu의 별도 Python 환경에서 실행할 명령은 [CI](../.github/workflows/ci.yml)의 `Verify desktop license artifacts` 단계를 따른다.
- 고지와 인벤토리는 생성 도구로 갱신한다. 소스 삭제 시 Git 추적 파일을 기준으로 수집하는 목록도 확인한다. 원문 누락이나 해시 차이는 출처를 확인하고 해결한다. 공급자 라이선스 원문과 소스 제공 안내를 보존한다.
- PySide6·shiboken6 휠의 SBOM만으로 전체 네이티브 Qt 구성 요소를 판단할 수 없다. 실제 Windows 설치 폴더의 라이선스와 [배포 파일 검사](../scripts/release/release_validation.py)를 대조한다. WebEngine·PDF·Multimedia, Chromium·FFmpeg와 출처 미확인 팔레트를 제외하고, 내부 인벤토리와 관리용 소스 문서를 설치 경로로 안내하지 않는다.

### 보존하는 Linux 관련 파일

[Flatpak 설정](../flatpak/), [로컬 빌드 스크립트](../scripts/flatpak_build.sh), [검증 스크립트](../scripts/release/verify_flatpak_release.sh)와 Linux 라이선스 자료를 유지한다. Windows 태그 검사도 Flatpak 검증 스크립트의 존재를 확인하며, 공통 라이선스 검사는 두 플랫폼의 인벤토리를 사용한다. Ubuntu CI와 소스의 플랫폼별 동작은 유지한다. 기존 Linux 설치본과 사용자 데이터에는 배포 정책 변경으로 인한 별도 조치가 필요 없다.

## 웹과 서버 변경

- 웹 배포는 [웹 가이드](web.md)를 따른다. 회원가입·설정 화면에서 [이용약관](https://mdlogger.hhajae.com/terms)과 [개인정보 처리방침](https://mdlogger.hhajae.com/privacy) 본문이 열리는지 확인한다. 도메인 변경 시 이미 설치된 버전에 남아 있는 링크도 확인한다.
- 서버 변경은 [백엔드 사전 확인 절차](backend.md#hosted-변경)를 따른다. 동기화 스키마 1, 페이로드 2, 로컬 시각 `played_at`과 별도 UTC 오프셋을 유지한다. 웹의 중복 생성 방지와 기록 조회에는 `0030`과 `0031`이 필요하다.
- GitHub 공개와 서버의 `release_policy` 변경은 별개다. 최소 지원 버전이나 최신 버전을 올릴 때는 적용 이력과 로컬의 최신 번호보다 큰 새 마이그레이션을 작성하고 별도 승인을 받는다. Linux 공식 배포 중단만으로 기존 클라이언트의 서버 접근 정책을 바꾸지 않는다.

## 부록. Windows 로컬 빌드

설치 문제를 재현할 때는 별도 Windows 환경에서 [Windows 워크플로의 `windows` 작업](../.github/workflows/windows-release.yml)을 따라간다. [개발 환경](../README.md#run-from-source)을 준비하고 공개 가능한 테스트 설정으로 `scripts/generate_build_config.py`를 실행한다. 이 도구는 환경변수가 없으면 저장소 루트의 `.env`를 읽는다. `.env`와 생성된 `_bundled_config.py`는 커밋하지 않는다.

[PyInstaller 설정](../MDLogger.spec)은 독립 실행기와 `dist/MDLogger/`를 만들고, [Inno Setup 스크립트](../scripts/installer_windows.iss)는 `dist/installer/MDLoggerSetup-<version>.exe`를 만든다. [Inno Setup 준비 스크립트](../scripts/ensure_inno_setup.ps1)는 기본 실행 시 지정 버전을 내려받아 모든 사용자용으로 설치한다. 기존 설치만 검사하려면 `-VerifyOnly`를 사용한다.

설치·재설치 검사는 실제로 시스템을 변경하므로 기존 설치가 없는 테스트 환경에서 실행한다. 로컬 빌드만으로는 서명된 업데이트 정보가 생성되지 않는다.
