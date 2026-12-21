import { LegalDocument, LegalRevisionNotice } from "./LegalDocument";

const googlePrivacy = <a href="https://policies.google.com/privacy">https://policies.google.com/privacy</a>;
const googleRetention = <a href="https://policies.google.com/technologies/retention">https://policies.google.com/technologies/retention</a>;
const mediationCommittee = <a href="https://www.kopico.go.kr">https://www.kopico.go.kr</a>;
const infringementReportCenter = <a href="https://privacy.kisa.or.kr">https://privacy.kisa.or.kr</a>;
const privacyContactName = <span lang="ko">노연우</span>;

export function PrivacyPolicyPage() {
    return (
        <LegalDocument
            title={{ ko: "개인정보 처리방침", en: "Privacy Policy", ja: "プライバシーポリシー" }}
            relatedPage="terms"
        >
            {(text) => (
                <>
                    <section className="legal-section">
                        <p>{text({
                            ko: <>이 방침은 <a href="/">MDLogger 웹/PWA</a>와 데스크톱 앱의 데이터 처리 범위와 문의 방법을 안내합니다.</>,
                            en: <>This Policy explains how the <a href="/">MDLogger web app/PWA</a> and desktop app handle data and how to contact us.</>,
                            ja: <>本方針では、<a href="/">MDLoggerのウェブアプリ／PWA</a>とデスクトップアプリにおけるデータの取扱範囲とお問い合わせ方法を説明します。</>,
                        })}</p>
                        <p>{text({
                            ko: <strong>Linux 데스크톱 공식 배포 안내</strong>,
                            en: <strong>Official distribution of the Linux desktop app</strong>,
                            ja: <strong>Linux版デスクトップアプリの公式配布について</strong>,
                        })}</p>
                        <p>{text({
                            ko: "Linux용 Flatpak의 공식 배포를 중단해도 기존 Linux 앱으로 기록하거나 동기화한 데이터에는 이 방침이 계속 적용됩니다. 배포 중단으로 기기의 기록이나 서버의 계정·경기 기록이 삭제되지는 않습니다. 개별 경기 삭제, 계정 삭제 및 앱 초기화의 차이는 제7조에서 확인할 수 있습니다.",
                            en: "This Policy continues to cover data recorded or synced with the Linux app after official distribution of Linux Flatpak bundles ends. This change does not delete records on your device or your account and match records on the server. Article 7 explains the differences between deleting a match, deleting an account, and resetting the app.",
                            ja: "Linux向けFlatpakの公式配布終了後も、既存のLinux版アプリで記録または同期したデータには引き続き本方針が適用されます。配布終了によって、端末の記録やサーバー上のアカウント・対戦記録が削除されることはありません。個別の対戦記録の削除、アカウントの削除、アプリの初期化の違いについては、第7条をご覧ください。",
                        })}</p>
                        <p>{text({
                            ko: <><a href="https://mdlogger.hhajae.com/privacy">웹 개인정보 처리방침</a>과 이 문서의 요금제, 로그 보유기간, 백업, 메일 발송 및 호스팅 구성에 관한 설명은 <strong>2026년 10월 26일</strong> 당시의 운영 환경을 기준으로 합니다.</>,
                            en: <>The descriptions of service plans, log retention, backups, email delivery, and hosting in the <a href="https://mdlogger.hhajae.com/privacy">online Privacy Policy</a> and this document reflect the operating environment as of <strong>October 26, 2026</strong>.</>,
                            ja: <><a href="https://mdlogger.hhajae.com/privacy">ウェブ版プライバシーポリシー</a>と本書に記載した料金プラン、ログの保有期間、バックアップ、メール送信およびホスティング構成は、<strong>2026年10月26日</strong>時点の運用環境に基づいています。</>,
                        })}</p>
                    </section>

                    <section className="legal-section">
                        <h2>{text({ ko: "제1조 (개인정보의 처리 목적)", en: "Article 1 (Purposes of Processing Personal Information)", ja: "第1条（個人情報の取扱目的）" })}</h2>
                        <ol>
                            <li>{text({
                                ko: "회원 가입·인증, 비밀번호 재설정 및 계정 관리",
                                en: "Member registration and authentication, password resets, and account management",
                                ja: "会員登録・認証、パスワードの再設定およびアカウント管理",
                            })}</li>
                            <li>{text({
                                ko: "개인 경기 기록 저장·동기화, 본인 전적 통계 및 취향 설정의 수동 동기화",
                                en: "Storing and syncing personal match records, providing statistics for users' own match histories, and manually syncing preference settings",
                                ja: "個人の対戦記録の保存・同期、本人の対戦成績の統計の提供、および好みの設定の手動同期",
                            })}</li>
                            <li>{text({
                                ko: "게스트·회원 경기 관측을 이용한 듀얼 환경 분석",
                                en: "Analyzing the duel environment using match observations from guests and members",
                                ja: "ゲストおよび会員の対戦の観測データを用いた対戦環境の分析",
                            })}</li>
                            <li>{text({
                                ko: "비정상 요청 방지, 오류 진단 및 서비스 보안",
                                en: "Preventing abnormal requests, diagnosing errors, and securing the Service",
                                ja: "異常なリクエストの防止、エラーの診断およびサービスのセキュリティ確保",
                            })}</li>
                        </ol>
                    </section>

                    <section className="legal-section">
                        <h2>{text({ ko: "제2조 (개인정보의 처리 및 보유 기간)", en: "Article 2 (Processing and Retention Periods for Personal Information)", ja: "第2条（個人情報の取扱期間および保有期間）" })}</h2>
                        <ul>
                            <li>{text({
                                ko: <><strong>계정·개인 동기화 데이터:</strong> 계정 삭제 시 서비스 DB에서 삭제합니다. 개별 경기 삭제는 삭제 표시를 남기는 방식이며, 중복 저장 방지 이력도 계정 삭제 전까지 유지됩니다.</>,
                                en: <><strong>Account and personal sync data:</strong> This data is deleted from the Service database when the account is deleted. Deleting an individual match leaves a deletion marker, and records used to prevent duplicate saves are also kept until the account is deleted.</>,
                                ja: <><strong>アカウント・個人の同期データ：</strong>アカウントの削除時にサービスのデータベースから削除します。個別の対戦記録は削除の印を付ける方式で削除し、重複保存防止の履歴もアカウントの削除まで保持します。</>,
                            })}</li>
                            <li>{text({
                                ko: <><strong>분석 관측:</strong> <code>analytics.duel_observations</code>에 별도 보관합니다. 현재 구현에는 관측과 철회 표시의 자동 삭제 기한이 없습니다. 계정 삭제만으로 분석 관측이 삭제되거나 철회되지는 않습니다.</>,
                                en: <><strong>Analytics observations:</strong> These are kept separately in <code>analytics.duel_observations</code>. The current implementation has no automatic deletion deadline for observations or their withdrawal markers. Deleting an account does not by itself delete or withdraw analytics observations.</>,
                                ja: <><strong>分析用観測データ：</strong><code>analytics.duel_observations</code>に別途保管します。現行の実装では、観測データおよび撤回の印が自動で削除される期限は設けていません。アカウントの削除だけでは、分析用観測データの削除や撤回は行われません。</>,
                            })}</li>
                            <li>{text({
                                ko: <><strong>Supabase 플랫폼 로그:</strong> 당시 사용한 Free 요금제의 안내 기준은 API·Database 로그 1일, Auth Audit Logs 1시간입니다(<a href="https://supabase.com/pricing">공식 요금제표</a>). 이는 서비스 DB의 경기·분석·진단 테이블에 적용되는 삭제 기한이 아닙니다.</>,
                                en: <><strong>Supabase platform logs:</strong> For the Free plan used at the time, the <a href="https://supabase.com/pricing">official pricing table</a> listed retention periods of 1 day for API and Database logs and 1 hour for Auth Audit Logs. These durations are not deletion deadlines for the match, analytics, or diagnostic tables in the Service database.</>,
                                ja: <><strong>Supabaseプラットフォームのログ：</strong>当時使用していたFreeプランの<a href="https://supabase.com/pricing">公式料金表</a>では、API・Databaseログの保有期間は1日、Auth Audit Logsの保有期間は1時間でした。これらは、サービスのデータベース内の対戦記録・分析・診断用テーブルに適用される削除期限ではありません。</>,
                            })}</li>
                            <li>{text({
                                ko: <><strong>서비스 DB의 진단·요청 제한 기록:</strong> 플랫폼 로그와 별도로 저장합니다. 2026년 10월 26일 당시 이 기록을 정기적으로 삭제하는 예약 작업은 설정되어 있지 않았습니다. 정리 함수의 기본값만으로 실제 보유기간을 알 수는 없습니다.</>,
                                en: <><strong>Diagnostic and rate-limit records in the Service database:</strong> We store these separately from platform logs. As of October 26, 2026, no scheduled job was configured to delete them periodically. The cleanup function's default values alone do not tell us how long the records are kept.</>,
                                ja: <><strong>サービスのデータベース内の診断・リクエスト制限の記録：</strong>プラットフォームのログとは別に保存します。2026年10月26日時点では、これらの記録を定期的に削除するジョブは設定されていませんでした。削除用関数の既定値だけでは実際の保有期間は分かりません。</>,
                            })}</li>
                            <li>{text({
                                ko: <><strong>운영 DB 백업:</strong> 당시 사용한 Supabase Free 요금제에는 자동 백업과 특정 시점 복구(PITR)가 포함되지 않았으며, 운영자가 따로 보관하는 DB 백업도 없었습니다. 공급자 내부의 보안·복구 사본은 각 공급자의 정책에 따릅니다.</>,
                                en: <><strong>Production database backups:</strong> The Supabase Free plan in use at the time did not include automatic backups or point-in-time recovery (PITR). The operator did not keep a separate database backup. Each provider’s policies govern any internal copies kept for security or recovery.</>,
                                ja: <><strong>本番データベースのバックアップ：</strong>当時利用していたSupabase Freeプランには自動バックアップとポイントインタイムリカバリ（PITR）が含まれておらず、運営者が別途保管していたデータベースのバックアップもありませんでした。各事業者がセキュリティや復旧のために内部で保管するコピーには、各社の方針が適用されます。</>,
                            })}</li>
                            <li>{text({
                                ko: <><strong>Gmail 인증 메일:</strong> 당시 인증 메일 발송에 사용한 운영자의 개인 Gmail 계정에는 메일이 삭제 전까지 남을 수 있습니다. MDLogger 계정을 삭제해도 이 메일은 자동 삭제되지 않습니다. Google의 정보 유형별 보관 정책에 따라 보유기간이 달라집니다.</>,
                                en: <><strong>Gmail authentication emails:</strong> Messages may remain in the operator’s personal Gmail account used at the time to send authentication emails until they are deleted. Deleting your MDLogger account does not automatically delete those emails. Retention periods vary under Google’s policies for each type of information.</>,
                                ja: <><strong>Gmailの認証メール：</strong>当時、認証メールの送信に使用していた運営者の個人用Gmailアカウントには、メールが削除されるまで残る場合があります。MDLoggerアカウントを削除しても、このメールは自動では削除されません。保有期間は情報の種類ごとにGoogleの保管方針に従って異なります。</>,
                            })}</li>
                        </ul>
                    </section>

                    <section className="legal-section">
                        <h2>{text({ ko: "제3조 (처리하는 개인정보의 항목)", en: "Article 3 (Categories of Personal Information Processed)", ja: "第3条（取り扱う個人情報の項目）" })}</h2>
                        <h3>{text({ ko: "1. 회원 계정", en: "1. Member Accounts", ja: "1. 会員アカウント" })}</h3>
                        <p>{text({
                            ko: "이메일, 비밀번호(인증 서버에서 해시로 저장), 로그인 일시와 인증 토큰을 처리합니다. 회원가입 화면에서 연령·약관·개인정보 동의를 확인하지만, 서버에 동의 버전·시각을 별도로 저장하지 않습니다. 데스크톱의 듀얼 데이터 안내 확인 상태는 기기에 저장합니다.",
                            en: "We process email addresses, passwords (stored as hashes on the authentication server), sign-in dates and times, and authentication tokens. The sign-up screen checks age and consent to the Terms of Service and Privacy Policy, but the server does not separately store the versions agreed to or the time of consent. The desktop app stores on the device whether the user has acknowledged the duel data notice.",
                            ja: "メールアドレス、パスワード（認証サーバーでハッシュとして保存）、ログイン日時および認証トークンを取り扱います。会員登録画面では年齢と、利用規約およびプライバシーポリシーへの同意を確認しますが、同意した文書の版や同意日時をサーバーに別途保存することはありません。デスクトップアプリで対戦データに関する案内を確認したかどうかは、端末に保存します。",
                        })}</p>

                        <h3>{text({ ko: "2. 회원의 개인 기록·설정 동기화", en: "2. Syncing Members' Personal Records and Settings", ja: "2. 会員の個人記録・設定の同期" })}</h3>
                        <ul>
                            <li>{text({
                                ko: <>플레이 일시와 시간대 오프셋, 승패, 선·후공, 덱 분류, 턴 수, 종료 사유, 플레이 모드·문맥, 랭크·레이팅·이벤트 점수 변동, 환경·클라이언트 버전, 경기 식별자 및 개인 메모(<code>note</code>)</>,
                                en: <>Play date and time, time zone offset, win or loss, whether the player went first or second, deck classification, turn count, reason the match ended, play mode and context, changes in rank, rating, and event points, environment and client versions, match identifier, and personal note (<code>note</code>)</>,
                                ja: <>プレイ日時とタイムゾーンオフセット、勝敗、先攻・後攻、デッキ分類、ターン数、対戦の終了理由、プレイモード・プレイ時の状況、ランク・レート・イベントポイントの変動、環境・クライアントのバージョン、対戦識別子および個人メモ（<code>note</code>）</>,
                            })}</li>
                            <li>{text({
                                ko: <>데스크톱 장치 식별자(<code>installation_id</code>), 플랫폼·장치 표시 이름·동기화 상태. 현재 데스크톱 장치 표시 이름에는 로그인 이메일이 사용됩니다.</>,
                                en: <>Desktop device identifier (<code>installation_id</code>), platform, device display name, and sync status. The sign-in email address is currently used as the desktop device's display name.</>,
                                ja: <>デスクトップ端末の識別子（<code>installation_id</code>）、プラットフォーム、端末の表示名および同期状態。現在、デスクトップ端末の表示名にはログイン用のメールアドレスを使用しています。</>,
                            })}</li>
                            <li>{text({
                                ko: "사용자가 수동으로 동기화하는 테마·강조색·메모 사용 여부·기본 모드·점수 입력 방식",
                                en: "Settings the user syncs manually: theme, accent color, whether notes are enabled, default mode, and score entry method",
                                ja: "利用者が手動で同期するテーマ、アクセントカラー、メモを使用するかどうか、既定のモードおよびスコア入力方式",
                            })}</li>
                            <li>{text({
                                ko: <>중복 저장 방지 이력(<code>game_create_receipts</code>): 요청 식별자, SHA-256 요청 해시, 경기 ID·버전과 처리 일시. 메모나 원문 요청 사본을 추가로 저장하지 않습니다.</>,
                                en: <>Records used to prevent duplicate saves (<code>game_create_receipts</code>): request identifier, SHA-256 hash of the request, match ID and version, and the date and time the request was processed. These records do not also store notes or copies of the original request.</>,
                                ja: <>重複保存防止の履歴（<code>game_create_receipts</code>）：リクエスト識別子、リクエストのSHA-256ハッシュ、対戦ID・バージョンおよび処理日時。メモや元のリクエストのコピーは追加で保存しません。</>,
                            })}</li>
                        </ul>

                        <h3>{text({ ko: "3. 듀얼 환경 분석 데이터 (게스트 및 회원 공통)", en: "3. Duel Environment Analytics Data (Guests and Members)", ja: "3. 対戦環境の分析データ（ゲスト・会員共通）" })}</h3>
                        <p>{text({
                            ko: <>경기 식별자, 플레이 시각(<code>played_at_local</code>)·시간대 오프셋(<code>timezone_offset_minutes</code>), 승패·선후공·덱·턴·종료 사유, 플레이 문맥·점수 변동, 환경·클라이언트·payload 버전을 별도 분석 관측으로 보관합니다. 회원은 개인 기록에서 허용된 항목을 추출하고, 게스트는 설치 식별자와 허용된 경기 항목을 전송합니다.</>,
                            en: <>Separate analytics observations store match identifiers, play time (<code>played_at_local</code>) and time zone offset (<code>timezone_offset_minutes</code>), win or loss, whether the player went first or second, decks, turns, reason the match ended, play context and score changes, and the environment, client, and payload versions. For members, permitted fields are extracted from their personal records. Guests transmit their installation identifier and the permitted match fields.</>,
                            ja: <>対戦識別子、プレイ時刻（<code>played_at_local</code>）・タイムゾーンオフセット（<code>timezone_offset_minutes</code>）、勝敗、先攻・後攻、デッキ、ターン、対戦の終了理由、プレイ時の状況・スコアの変動、環境・クライアント・ペイロードのバージョンを、分析用観測データとして別途保管します。会員の場合は個人記録から許可された項目を抽出し、ゲストの場合はインストール識別子と許可された対戦項目を送信します。</>,
                        })}</p>
                        <p>{text({
                            ko: "분석 관측에는 자유 입력 메모, 이메일, 표시 이름, 비밀번호·인증 토큰, 로컬 파일 경로와 OS 사용자명을 포함하지 않습니다. 계정 또는 설치 식별자에서 만든 가명 기여자 키와 경기 식별자를 사용하므로 완전한 익명 데이터라는 뜻은 아닙니다.",
                            en: "Analytics observations do not include free-text notes, email addresses, display names, passwords or authentication tokens, local file paths, or OS usernames. They use a pseudonymous contributor key derived from the account or installation identifier, along with the match identifier, so the data is not completely anonymous.",
                            ja: "分析用観測データには、自由入力のメモ、メールアドレス、表示名、パスワード・認証トークン、ローカルファイルのパスおよびOSのユーザー名は含まれません。アカウント識別子またはインストール識別子から生成した仮名化された提供者キーと対戦識別子を使用するため、完全に匿名のデータではありません。",
                        })}</p>

                        <h3>{text({ ko: "4. 네트워크·진단 정보", en: "4. Network and Diagnostic Information", ja: "4. ネットワーク・診断情報" })}</h3>
                        <ul>
                            <li>{text({
                                ko: "서비스 요청 시 IP 주소, User-Agent 등 네트워크 정보가 인프라에 전달됩니다. 게스트 요청 제한에는 IP 주소, 설치 식별자 기반 해시와 요청 횟수를 사용하며, 처리 건수·거부 이유 등 진단 정보를 저장합니다.",
                                en: "When a request is made to the Service, network information such as the IP address and User-Agent is sent to the infrastructure. Guest requests are rate-limited using IP addresses, hashes based on installation identifiers, and request counts. We store diagnostic information such as how many items were processed and why requests were rejected.",
                                ja: "サービスへのリクエスト時に、IPアドレスやUser-Agentなどのネットワーク情報がインフラに送信されます。ゲストからのリクエストの制限には、IPアドレス、インストール識別子に基づくハッシュおよびリクエスト回数を用い、処理件数や拒否理由などの診断情報を保存します。",
                            })}</li>
                            <li>{text({
                                ko: "가입 인증·비밀번호 재설정 등 인증 메일 발송 시 수신 이메일 주소와 메일 제목·본문(인증·재설정 링크 등)이 Gmail SMTP로 전달됩니다. 경기 기록과 메모는 인증 메일에 포함하지 않습니다.",
                                en: "When authentication emails are sent for sign-up verification, password resets, or similar purposes, the recipient's email address and the message subject and body (including verification or reset links) are sent to Gmail SMTP. Match records and notes are not included in authentication emails.",
                                ja: "会員登録時の認証やパスワードの再設定などの認証メールを送信する際は、受信者のメールアドレス、メールの件名・本文（認証・再設定用のリンク等）がGmail SMTPに送信されます。認証メールに対戦記録やメモは含めません。",
                            })}</li>
                            <li>{text({
                                ko: <>데스크톱 덱 목록 조회는 기본적으로 GitHub Gist에 직접 요청하며 User-Agent는 <code>mdlogger-decks-sync</code>입니다. 웹은 로그인 후 <code>deck-catalog</code> 서버 함수에 요청합니다. 이 함수가 원본 목록을 조회할 때 이용자의 로그인 토큰을 Gist에 전달하지 않습니다.</>,
                                en: <>By default, the desktop app requests the deck list directly from GitHub Gist, using <code>mdlogger-decks-sync</code> as its User-Agent. After sign-in, the web app requests the list from the <code>deck-catalog</code> server function. The function does not forward the user's sign-in token to Gist when fetching the list.</>,
                                ja: <>デスクトップアプリは既定でGitHub Gistに直接デッキ一覧をリクエストし、User-Agentには<code>mdlogger-decks-sync</code>を使用します。ウェブアプリはログイン後にサーバー関数<code>deck-catalog</code>に一覧をリクエストします。この関数は元の一覧を取得する際、利用者のログイントークンをGistに転送しません。</>,
                            })}</li>
                            <li>{text({
                                ko: <>Windows 설치판은 시작 후 공개 GitHub Releases를 자동 확인합니다. 업데이트 확인·다운로드 요청의 User-Agent는 <code>MDLogger-Updater</code>이며 경기 기록·메모·이메일·인증 토큰·장치 식별자를 포함하지 않습니다. 설치 파일 다운로드·설치는 사용자가 선택한 후 진행합니다.</>,
                                en: <>The installed Windows app automatically checks public GitHub Releases after startup. Update checks and download requests use the <code>MDLogger-Updater</code> User-Agent and do not include match records, notes, email addresses, authentication tokens, or device identifiers. The installer is downloaded and the update is installed only after the user chooses to proceed.</>,
                                ja: <>Windowsのインストール版は、起動後に公開されているGitHub Releasesを自動で確認します。アップデートの確認・ダウンロードのリクエストでは、User-Agentに<code>MDLogger-Updater</code>を使用し、対戦記録、メモ、メールアドレス、認証トークンおよび端末識別子は含めません。インストーラーのダウンロードとアップデートのインストールは、利用者が選択した後に行います。</>,
                            })}</li>
                        </ul>

                        <h3>{text({ ko: "5. 로컬 데이터와 업데이트 캐시", en: "5. Local Data and Update Cache", ja: "5. ローカルデータとアップデートキャッシュ" })}</h3>
                        <ul>
                            <li>{text({
                                ko: "게스트 메모는 분석 서버로 전송하지 않습니다. 게스트 기록을 회원 계정으로 가져오면 메모도 개인 기록 동기화 대상이 됩니다.",
                                en: "Guest notes are not sent to the analytics server. If guest records are imported into a member account, notes are included in personal record syncing.",
                                ja: "ゲストのメモは分析サーバーに送信しません。ゲストの記録を会員アカウントに取り込むと、メモも個人記録の同期対象になります。",
                            })}</li>
                            <li>{text({
                                ko: <>표시 언어(<code>ui_language</code>)는 데스크톱에서는 기기에, 웹에서는 해당 브라우저에 저장하며 계정과 동기화하지 않습니다. 데스크톱의 UI 배율(<code>ui_scale</code>)·저사양 모드·애니메이션 감소와 웹의 글자 크기(<code>font_scale</code>)도 동기화하지 않습니다.</>,
                                en: <>The desktop app stores the display language (<code>ui_language</code>) on the device; the web app stores it in the browser. Neither syncs it to the account. Desktop UI scaling (<code>ui_scale</code>), low-spec mode, reduced animation, and web font size (<code>font_scale</code>) are not synced either.</>,
                                ja: <>表示言語（<code>ui_language</code>）はデスクトップアプリでは端末に、ウェブアプリでは利用中のブラウザーに保存し、アカウントとは同期しません。デスクトップアプリのUI倍率（<code>ui_scale</code>）、低スペックモード、アニメーションの軽減、およびウェブアプリの文字サイズ（<code>font_scale</code>）も同期しません。</>,
                            })}</li>
                            <li>{text({
                                ko: <>Windows 업데이트 캐시 <code>%LOCALAPPDATA%\MDLogger\updates</code>에는 설치 파일·서명·실행기·상태 및 진단 로그·재실행할 데이터 폴더 경로가 남을 수 있습니다. 경기 기록·로그인 토큰은 복사하지 않습니다. <code>MDLOGGER_DATA_DIR</code>과 별개이며 업데이트가 실행 중이 아닐 때 수동 삭제할 수 있습니다.</>,
                                en: <>The Windows update cache, <code>%LOCALAPPDATA%\MDLogger\updates</code>, may retain installers, signatures, the launcher, status information and diagnostic logs, and the path to the data folder used when relaunching the app. Match records and sign-in tokens are not copied. The cache is separate from <code>MDLOGGER_DATA_DIR</code> and can be deleted manually when an update is not running.</>,
                                ja: <>Windowsのアップデートキャッシュ（<code>%LOCALAPPDATA%\MDLogger\updates</code>）には、インストーラー、署名、ランチャー、状態情報、診断ログ、およびアプリの再起動時に使用するデータフォルダーのパスが残る場合があります。対戦記録やログイントークンはコピーしません。このキャッシュは<code>MDLOGGER_DATA_DIR</code>とは別であり、アップデートの実行中でなければ手動で削除できます。</>,
                            })}</li>
                        </ul>
                    </section>

                    <section className="legal-section">
                        <h2>{text({ ko: "제4조 (개인정보의 제3자 제공)", en: "Article 4 (Disclosure of Personal Information to Third Parties)", ja: "第4条（個人情報の第三者提供）" })}</h2>
                        <p>{text({
                            ko: "현재 서비스는 이용자의 개인정보를 판매하거나 광고 목적으로 제공하지 않습니다. 서비스 운영과 인증 메일 발송에 사용하는 외부 업체의 처리 범위는 제5조와 제6조에 안내합니다.",
                            en: "The Service does not currently sell users' personal information or disclose it for advertising purposes. Articles 5 and 6 describe what is processed by the external providers used to operate the Service and send authentication emails.",
                            ja: "現在、サービスは、利用者の個人情報を販売したり、広告目的で提供したりすることはありません。サービスの運営および認証メールの送信に利用する外部事業者の取扱範囲は、第5条および第6条に記載します。",
                        })}</p>
                    </section>

                    <section className="legal-section">
                        <h2>{text({ ko: "제5조 (개인정보 처리의 위탁)", en: "Article 5 (Outsourcing of Personal Information Processing)", ja: "第5条（個人情報の取扱いの委託）" })}</h2>
                        <ul>
                            <li>{text({
                                ko: <><strong>Supabase, Inc.:</strong> 데이터베이스, 사용자 인증 및 서버 함수(Edge Functions)</>,
                                en: <><strong>Supabase, Inc.:</strong> Database, user authentication, and server functions (Edge Functions)</>,
                                ja: <><strong>Supabase, Inc.：</strong>データベース、利用者認証およびサーバー関数（Edge Functions）</>,
                            })}</li>
                            <li>{text({
                                ko: <><strong>Cloudflare, Inc.:</strong> 웹 정적 파일 호스팅(Workers Assets), CDN 및 네트워크 보안</>,
                                en: <><strong>Cloudflare, Inc.:</strong> Hosting static web files (Workers Assets), CDN, and network security</>,
                                ja: <><strong>Cloudflare, Inc.：</strong>ウェブの静的ファイルのホスティング（Workers Assets）、CDNおよびネットワークセキュリティ</>,
                            })}</li>
                            <li>{text({
                                ko: <><strong>Google LLC (Gmail):</strong> 운영자의 개인 Gmail 계정을 이용한 인증 메일 SMTP 발송</>,
                                en: <><strong>Google LLC (Gmail):</strong> Sending authentication emails over SMTP using the operator's personal Gmail account</>,
                                ja: <><strong>Google LLC (Gmail)：</strong>運営者の個人用Gmailアカウントを用いた、SMTPによる認証メールの送信</>,
                            })}</li>
                        </ul>
                        <p>{text({
                            ko: "2026년 10월 26일 당시 웹은 Cloudflare Workers Free로 정적 파일만 배포했습니다. 사용자 정의 Worker 코드, Logpush, Tail Workers 및 Cloudflare Cron 작업은 사용하지 않았습니다. Cloudflare 자체의 네트워크·보안 기록은 별도로 남을 수 있습니다.",
                            en: "As of October 26, 2026, the web app used Cloudflare Workers Free to serve only static files. It did not use custom Worker code, Logpush, Tail Workers, or Cloudflare Cron jobs. Cloudflare may keep its own network and security records separately.",
                            ja: "2026年10月26日時点では、ウェブアプリはCloudflare Workers Freeで静的ファイルのみを配信していました。カスタムWorkerコード、Logpush、Tail WorkersおよびCloudflareのCronジョブは使用していませんでした。Cloudflare独自のネットワークやセキュリティに関する記録が別途残る場合があります。",
                        })}</p>
                        <p>{text({
                            ko: "위탁 내용 또는 수탁자가 변경되면 이 방침에 반영합니다.",
                            en: "Any changes to the scope of outsourced processing or to the service providers will be reflected in this Policy.",
                            ja: "委託内容または委託先に変更があった場合は、本方針に反映します。",
                        })}</p>
                    </section>

                    <section className="legal-section">
                        <h2>{text({ ko: "제6조 (개인정보의 국외 이전)", en: "Article 6 (Cross-Border Transfers of Personal Information)", ja: "第6条（個人情報の国外移転）" })}</h2>
                        <p>{text({
                            ko: "온라인 기능과 인증 메일 발송에는 아래 외부 인프라를 이용합니다. 제2조에 명시한 서비스 운영 범위와 별개로 공급자 내부의 처리 위치·보안 기록에는 각 공급자의 정책이 적용됩니다.",
                            en: "The external infrastructure below is used for online features and to send authentication emails. Separately from the scope of Service operations described in Article 2, each provider's own policies apply to its internal processing locations and security records.",
                            ja: "オンライン機能および認証メールの送信には、以下の外部インフラを利用します。第2条に記載したサービスの運営範囲とは別に、提供事業者内部での処理場所やセキュリティ記録には、各事業者の方針が適用されます。",
                        })}</p>
                        <p>{text({
                            ko: <>2026년 10월 26일 운영 메타데이터에서 확인한 Supabase 프로젝트 리전은 대한민국 서울(<code>ap-northeast-2</code>)입니다. 이는 인증·백업·지원·글로벌 전송의 모든 처리 위치를 뜻하지 않습니다.</>,
                            en: <>The Supabase project region, as verified in production metadata on October 26, 2026, is Seoul, Republic of Korea (<code>ap-northeast-2</code>). This does not identify every location where authentication, backups, support, or global transfers are handled.</>,
                            ja: <>2026年10月26日に運用メタデータで確認したSupabaseプロジェクトのリージョンは、大韓民国のソウル（<code>ap-northeast-2</code>）です。このリージョンは、認証、バックアップ、サポートおよびグローバルなデータ転送に関わるすべての処理場所を示すものではありません。</>,
                        })}</p>
                        <ul>
                            <li>{text({
                                ko: <><strong>Supabase, Inc.</strong> (<code>privacy@supabase.com</code>): 가입·로그인·동기화·게스트 전송 시 계정, 개인 기록·설정·장치 정보와 분석 관측을 처리합니다.</>,
                                en: <><strong>Supabase, Inc.</strong> (<code>privacy@supabase.com</code>): Processes account data, personal records, settings, device information, and analytics observations during sign-up, sign-in, syncing, and guest data transmission.</>,
                                ja: <><strong>Supabase, Inc.</strong>（<code>privacy@supabase.com</code>）：会員登録、ログイン、同期およびゲストからの送信の際に、アカウント、個人記録、設定、端末情報および分析用観測データを取り扱います。</>,
                            })}</li>
                            <li>{text({
                                ko: <><strong>Cloudflare, Inc.</strong> (<code>privacyquestions@cloudflare.com</code>): 웹 접속 시 IP 주소·User-Agent·접속 일시 등 네트워크 정보를 처리합니다.</>,
                                en: <><strong>Cloudflare, Inc.</strong> (<code>privacyquestions@cloudflare.com</code>): Processes network information such as IP addresses, User-Agents, and access timestamps when users access the website.</>,
                                ja: <><strong>Cloudflare, Inc.</strong>（<code>privacyquestions@cloudflare.com</code>）：ウェブへのアクセス時に、IPアドレス、User-Agent、アクセス日時などのネットワーク情報を取り扱います。</>,
                            })}</li>
                            <li>{text({
                                ko: <><strong>GitHub, Inc.</strong> (<code>privacy@github.com</code>): 데스크톱 덱 목록 조회와 Windows 업데이트 확인·다운로드 시 IP 주소·User-Agent 등 요청 정보를 처리합니다.</>,
                                en: <><strong>GitHub, Inc.</strong> (<code>privacy@github.com</code>): Processes request information such as IP addresses and User-Agents when the desktop app retrieves the deck list and when Windows updates are checked or downloaded.</>,
                                ja: <><strong>GitHub, Inc.</strong>（<code>privacy@github.com</code>）：デスクトップアプリでのデッキ一覧の取得時と、Windows版のアップデートの確認・ダウンロード時に、IPアドレス、User-Agentなどのリクエスト情報を取り扱います。</>,
                            })}</li>
                            <li>{text({
                                ko: <><strong>Google LLC (Gmail)</strong> (<code>googlekrsupport@google.com</code>): 인증 메일 발송 시 수신 이메일 주소와 제목·본문 등을 처리합니다. Google은 전 세계의 서버에서 정보를 처리하므로 이용자의 거주 국가 밖에서 처리될 수 있습니다.</>,
                                en: <><strong>Google LLC (Gmail)</strong> (<code>googlekrsupport@google.com</code>): Processes recipients' email addresses, message subjects and bodies, and similar data when sending authentication emails. Google processes information on servers worldwide, so information may be processed outside the user's country of residence.</>,
                                ja: <><strong>Google LLC (Gmail)</strong>（<code>googlekrsupport@google.com</code>）：認証メールの送信時に、受信者のメールアドレス、件名・本文などを取り扱います。Googleは世界各地のサーバーで情報を処理するため、利用者の居住国外で処理される場合があります。</>,
                            })}</li>
                        </ul>
                        <p>{text({
                            ko: <>Google의 개인정보처리방침({googlePrivacy})과 데이터 보관 정책({googleRetention})이 적용됩니다. 특정 국가만 사용하거나 발송 메일이 일률적으로 1일 또는 30일 안에 지워진다고 보장하지 않습니다.</>,
                            en: <>Google's Privacy Policy ({googlePrivacy}) and data retention policy ({googleRetention}) apply. We do not guarantee that processing is limited to any one country or that all sent emails are deleted within 1 day or within 30 days.</>,
                            ja: <>Googleのプライバシーポリシー（{googlePrivacy}）およびデータ保持ポリシー（{googleRetention}）が適用されます。特定の国だけで処理されることや、送信済みメールが一律に1日以内または30日以内に削除されることは保証しません。</>,
                        })}</p>
                        <p>{text({
                            ko: "분석 전송만 끄는 전역 설정은 없습니다. 데스크톱은 네트워크 연결 없이 로컬 기록·내보내기를 이용할 수 있으나, 연결이 복구되면 전송이 재개됩니다. 웹/PWA의 경기 기능은 온라인 연결이 필요합니다. 계정 삭제는 향후 계정 이용을 종료하지만 이미 보관된 분석 관측을 삭제하지는 않습니다.",
                            en: "There is no global setting that turns off analytics transmission alone. The desktop app supports local match logging and exporting without a network connection, but transmission resumes when the connection is restored. Match features in the web app/PWA require an online connection. Deleting an account ends future use of that account but does not delete analytics observations already retained.",
                            ja: "分析用データの送信だけを無効にする全体設定はありません。デスクトップアプリではネットワーク接続なしでローカルに記録し、データをエクスポートできますが、接続が復旧すると送信が再開されます。ウェブアプリ／PWAの対戦機能にはオンライン接続が必要です。アカウントを削除すると以後そのアカウントは利用できなくなりますが、すでに保管された分析用観測データは削除されません。",
                        })}</p>
                        <p>{text({
                            ko: <><code>MDLOGGER_DECKS_URL=</code> 설정은 덱 목록 조회만 끄며 분석 전송이나 Windows 자동 업데이트 확인을 끄지 않습니다.</>,
                            en: <>Setting <code>MDLOGGER_DECKS_URL=</code> disables only deck list retrieval. It does not disable analytics transmission or automatic update checks on Windows.</>,
                            ja: <><code>MDLOGGER_DECKS_URL=</code>を設定すると、デッキ一覧の取得だけが無効になります。分析用データの送信やWindows版のアップデートの自動確認は無効になりません。</>,
                        })}</p>
                    </section>

                    <section className="legal-section">
                        <h2>{text({ ko: "제7조 (개인정보의 파기 절차 및 방법)", en: "Article 7 (Personal Information Deletion Procedures and Methods)", ja: "第7条（個人情報の消去手続および方法）" })}</h2>
                        <ul>
                            <li>{text({
                                ko: <><strong>경기 수정·삭제:</strong> 경기 수정이 서버에 반영되면 분석 관측도 갱신됩니다. 개별 경기 삭제는 개인 기록에 삭제 표시를 남기고, 분석 관측에는 철회 표시(<code>withdrawn_at</code>)를 남기며 관측 행 자체는 보존합니다. 게스트도 수정·철회 요청이 서버에 반영되어야 하며, 오프라인 변경이 즉시 서버에 적용되는 것은 아닙니다.</>,
                                en: <><strong>Editing and deleting matches:</strong> When a match edit is applied on the server, the corresponding analytics observation is updated as well. Deleting an individual match leaves a deletion marker on the personal record and marks the analytics observation as withdrawn (<code>withdrawn_at</code>), while retaining the observation row itself. For guests as well, edit and withdrawal requests must be applied on the server to take effect. Offline changes are not immediately applied on the server.</>,
                                ja: <><strong>対戦記録の修正・削除：</strong>対戦記録の修正がサーバーに反映されると、分析用観測データも更新されます。個別の対戦記録を削除すると、個人記録には削除の印が、分析用観測データには撤回の印（<code>withdrawn_at</code>）が残りますが、観測データの行自体は保持されます。ゲストの場合も、修正・撤回のリクエストは、サーバーに反映されて初めて効力を持ちます。オフラインでの変更は、サーバーに直ちに反映されるわけではありません。</>,
                            })}</li>
                            <li>{text({
                                ko: <><strong>계정 삭제:</strong> Auth 사용자와 연결된 개인 경기 기록(<code>games</code>), 프로필(<code>profiles</code>), 장치(<code>devices</code>), 동기화 커서(<code>game_change_cursors</code>), 설정(<code>user_settings</code>), 중복 저장 방지 이력(<code>game_create_receipts</code>)을 서비스 DB에서 삭제합니다. 계정 삭제만으로 분석 관측이 삭제되거나 철회되지는 않습니다.</>,
                                en: <><strong>Account deletion:</strong> The Auth user and associated personal match records (<code>games</code>), profile (<code>profiles</code>), devices (<code>devices</code>), sync cursors (<code>game_change_cursors</code>), settings (<code>user_settings</code>), and records used to prevent duplicate saves (<code>game_create_receipts</code>) are deleted from the Service database. Deleting an account does not by itself delete or withdraw analytics observations.</>,
                                ja: <><strong>アカウント削除：</strong>Authのユーザーと、それにひも付く個人の対戦記録（<code>games</code>）、プロフィール（<code>profiles</code>）、端末情報（<code>devices</code>）、同期カーソル（<code>game_change_cursors</code>）、設定（<code>user_settings</code>）、および重複保存防止の履歴（<code>game_create_receipts</code>）をサービスのデータベースから削除します。アカウントの削除だけでは、分析用観測データの削除や撤回は行われません。</>,
                            })}</li>
                            <li>{text({
                                ko: <><strong>앱 초기화:</strong> 앱 초기화는 이 기기의 로컬 데이터 정리이며 서버 기록 삭제나 분석 관측 철회가 아닙니다. 로컬 DB·설정·경기 캐시·저장된 인증 토큰을 정리합니다. 실패하면 복구 자료를 보존하여 다음 실행에서 복구하고, 완료 후에는 이전 경기 데이터의 복구 사본을 남기지 않습니다. 별도 Windows 업데이트 캐시는 제3조의 수동 정리 대상입니다.</>,
                                en: <><strong>App reset:</strong> App reset clears local data on this device; it does not delete server records or withdraw analytics observations. It clears the local database, settings, match cache, and stored authentication tokens. If a reset fails, the app retains recovery data and uses it to recover on the next launch. Once the reset is complete, no recovery copy of the previous match data is kept. The separate Windows update cache can be cleared manually as described in Article 3.</>,
                                ja: <><strong>アプリの初期化：</strong>アプリの初期化は、この端末のローカルデータを消去するものであり、サーバー上の記録の削除や分析用観測データの撤回ではありません。ローカルデータベース、設定、対戦記録のキャッシュおよび保存済みの認証トークンを消去します。初期化に失敗した場合は復旧用のデータを保持し、次回起動時に復旧します。初期化が完了した後は、以前の対戦データの復旧用コピーを残しません。別途保存されるWindowsのアップデートキャッシュは、第3条に記載のとおり手動で削除できます。</>,
                            })}</li>
                        </ul>
                        <p>{text({
                            ko: "위 삭제는 서비스 DB와 로컬 파일의 처리 범위이며, 저장장치·공급자 내부 기록의 즉시 복구 불가능한 물리 삭제를 보장하지 않습니다. 다른 기기의 로컬 사본, 사용자가 내보낸 파일, Gmail과 수신자 메일함의 발송된 인증 메일 사본까지 원격으로 지우지는 않습니다.",
                            en: "These deletions concern the Service database and local files. They do not guarantee immediate, irreversible physical erasure from storage devices or from providers' internal records. Local copies on other devices, files exported by users, and copies of sent authentication emails in Gmail or recipients' mailboxes are not erased remotely.",
                            ja: "上記の削除はサービスのデータベースとローカルファイルを対象とするもので、記憶装置上のデータや提供事業者の内部記録が直ちに復元不能な形で物理的に消去されることを保証するものではありません。他の端末のローカルコピー、利用者がエクスポートしたファイル、Gmailや受信者のメールボックスに残る送信済み認証メールのコピーまで、遠隔で削除することはありません。",
                        })}</p>
                    </section>

                    <section className="legal-section">
                        <h2>{text({ ko: "제8조 (정보주체와 법정대리인의 권리·의무 및 행사방법)", en: "Article 8 (Data Subjects and Legal Representatives: Rights, Obligations, and How to Exercise Rights)", ja: "第8条（本人および法定代理人の権利・義務と権利の行使方法）" })}</h2>
                        <p>{text({
                            ko: "기록 화면에서 개인 기록을 열람·수정·삭제하고, 설정의 계정 기능에서 데이터 내보내기와 계정 삭제를 요청할 수 있습니다. 열람·정정·삭제·처리정지 등 추가 요청은 제11조 이메일로 접수합니다.",
                            en: "You can view, edit, and delete personal records on the records screen, and request a data export or account deletion through the account functions in Settings. Additional requests, including access, correction, deletion, or suspension of processing, are accepted at the email address in Article 11.",
                            ja: "記録画面で個人記録の閲覧・修正・削除ができ、設定のアカウント機能からデータのエクスポートおよびアカウント削除を申請できます。閲覧、訂正、削除、取扱いの停止等の追加の申請は、第11条のメールアドレスで受け付けます。",
                        })}</p>
                        <p>{text({
                            ko: "계정 JSON에는 사용자 ID와 내보낸 시각, 본인의 프로필·개인 경기 기록·등록 장치가 담깁니다. 경기 메모와 삭제 표시된 기록도 포함되므로 파일을 안전하게 보관해 주세요. 설정·인증 정보·분석 관측·중복 저장 방지 이력은 포함하지 않으며 전체 계정 백업이나 복원 파일이 아닙니다.",
                            en: "The account JSON export includes your user ID, the time of export, your profile, personal match records, and registered devices. It includes match notes and records marked as deleted, so please keep the file secure. It does not include settings, authentication information, analytics observations, or records used to prevent duplicate saves, and is not a full account backup or a file for restoring the account.",
                            ja: "アカウントのJSONエクスポートには、ユーザーID、エクスポート日時、本人のプロフィール・対戦記録・登録済み端末が含まれます。対戦メモや削除の印が付いた記録も含まれるため、ファイルは安全に保管してください。設定、認証情報、分析用観測データ、重複保存防止の履歴は含まれず、アカウント全体のバックアップや復元用のファイルではありません。",
                        })}</p>
                        <p>{text({
                            ko: <>데스크톱에서 경기 기록을 다른 기기로 옮길 때는 휴대용 경기 아카이브(<code>.mdlogger-export</code>)를 사용할 수 있습니다. 이 폴더에는 개인 메모를 포함한 경기 기록이 암호화되지 않은 상태로 저장됩니다. 폴더를 전달하면 받는 사람도 메모를 읽을 수 있으므로 보관 위치와 공유 대상을 확인해 주세요.</>,
                            en: <>You can use a portable match archive (<code>.mdlogger-export</code>) to transfer match records from the desktop app to another device. The folder stores match records, including personal notes, without encryption. Anyone who receives the folder can read your notes, so choose where you store it and who you share it with carefully.</>,
                            ja: <>デスクトップアプリから別の端末に対戦記録を移す際は、ポータブルアーカイブ（<code>.mdlogger-export</code>）を使用できます。このフォルダには、個人のメモを含む対戦記録が暗号化されずに保存されます。フォルダを受け取った人もメモを読めるため、保存先と共有相手をご確認ください。</>,
                        })}</p>
                        <p>{text({
                            ko: "만 14세 미만은 회원가입을 할 수 없습니다. 해당 계정이 확인되면 삭제할 수 있으며, 분석 관측의 처리 범위는 제7조와 같습니다.",
                            en: "People under 14 cannot register as members. If such an account is found, it may be deleted. Analytics observations are handled as described in Article 7.",
                            ja: "満14歳未満の方は会員登録できません。該当するアカウントが確認された場合は、削除することがあります。分析用観測データの取扱範囲は、第7条のとおりです。",
                        })}</p>
                    </section>

                    <section className="legal-section">
                        <h2>{text({ ko: "제9조 (개인정보의 안전성 확보 조치)", en: "Article 9 (Measures to Protect Personal Information)", ja: "第9条（個人情報の安全管理措置）" })}</h2>
                        <ul>
                            <li>{text({
                                ko: "비밀번호 해시, HTTPS 전송 및 데이터베이스 행 단위 접근 제어(RLS)를 사용합니다.",
                                en: "We use password hashing, HTTPS transmission, and database row-level access controls (RLS).",
                                ja: "パスワードのハッシュ化、HTTPSによる通信、およびデータベースの行単位のアクセス制御（RLS）を使用します。",
                            })}</li>
                            <li>{text({
                                ko: "데스크톱 Refresh Token은 OS 자격증명 저장소를 이용하며, 클라이언트에 서버 관리자 키를 넣지 않습니다.",
                                en: "The desktop app uses the OS credential store for refresh tokens. Server administrator keys are not embedded in the client.",
                                ja: "デスクトップアプリのリフレッシュトークンには、OSの資格情報ストアを使用します。サーバーの管理者キーをクライアントに含めることはありません。",
                            })}</li>
                            <li>{text({
                                ko: "분석 스키마는 일반 클라이언트의 직접 접근을 차단하고, POSIX 환경의 로컬 데이터에는 사용자 전용 권한을 적용합니다.",
                                en: "The analytics schema blocks direct access by regular clients, and local data in POSIX environments is protected with user-only permissions.",
                                ja: "分析スキーマは一般クライアントからの直接アクセスを遮断し、POSIX環境のローカルデータには利用者本人のみがアクセスできる権限を適用します。",
                            })}</li>
                        </ul>
                    </section>

                    <section className="legal-section">
                        <h2>{text({ ko: "제10조 (개인정보 자동 수집 장치의 설치·운영 및 거부에 관한 사항)", en: "Article 10 (Installation, Operation, and Blocking of Automatic Personal Information Collection Tools)", ja: "第10条（個人情報の自動収集手段の導入・運用および拒否について）" })}</h2>
                        <p>{text({
                            ko: "웹/PWA는 localStorage에 로그인 세션과 설정을 보관하고, 서비스 워커는 정적 앱 파일을 캐시합니다. 경기 데이터를 IndexedDB에 영구 저장하거나 오프라인 전송 대기열에 보관하지 않습니다. 경기 조회·저장은 온라인 전용이며 API·인증 응답은 서비스 워커 캐시 대상이 아닙니다.",
                            en: "The web app/PWA stores sign-in sessions and settings in localStorage, and the service worker caches static app files. Match data is not stored permanently in IndexedDB or kept in an offline transmission queue. Viewing and saving match records require an online connection; API and authentication responses are not cached by the service worker.",
                            ja: "ウェブアプリ／PWAではログインセッションと設定をlocalStorageに保存し、サービスワーカーはアプリの静的ファイルをキャッシュします。対戦データをIndexedDBに永続的に保存したり、オフライン送信用のキューに保持したりすることはありません。対戦記録の閲覧・保存はオンライン専用であり、APIや認証のレスポンスはサービスワーカーのキャッシュ対象ではありません。",
                        })}</p>
                        <p>{text({
                            ko: "브라우저의 사이트 데이터 삭제로 세션·설정·캐시를 지울 수 있지만 서버 기록은 삭제되지 않습니다. 저장소를 차단하면 로그인 유지나 설정 저장이 제한될 수 있습니다. 광고 트래커나 제3자 마케팅 분석 도구는 사용하지 않습니다.",
                            en: "You can clear the session, settings, and cache by deleting site data in your browser, but this does not delete server records. Blocking browser storage may limit your ability to stay signed in or save settings. We do not use advertising trackers or third-party marketing analytics tools.",
                            ja: "ブラウザーのサイトデータを削除すると、セッション、設定、キャッシュを消去できますが、サーバー上の記録は削除されません。ブラウザーのストレージをブロックすると、ログイン状態の維持や設定の保存が制限される場合があります。広告トラッカーや第三者のマーケティング分析ツールは使用しません。",
                        })}</p>
                    </section>

                    <section className="legal-section">
                        <h2>{text({ ko: "제11조 (개인정보 보호책임자 및 고충처리 연락처)", en: "Article 11 (Privacy Officer and Contact for Complaints)", ja: "第11条（個人情報保護責任者および苦情の連絡先）" })}</h2>
                        <ul>
                            <li>{text({
                                ko: "운영 주체 및 개인정보 문의 담당: ",
                                en: "Service operator and contact for privacy inquiries: ",
                                ja: "運営者・個人情報に関する問い合わせ担当：",
                            })}{privacyContactName}</li>
                            <li>{text({ ko: "이메일: ", en: "Email: ", ja: "メールアドレス：" })}ahsjdkfl1177@gmail.com</li>
                        </ul>
                    </section>

                    <section className="legal-section">
                        <h2>{text({ ko: "제12조 (정보주체의 권익침해에 대한 구제방법)", en: "Article 12 (Remedies for Infringement of Data Subjects' Rights and Interests)", ja: "第12条（本人の権利・利益の侵害に対する救済方法）" })}</h2>
                        <p>{text({
                            ko: <>개인정보분쟁조정위원회(1833-6972, {mediationCommittee}) 또는 개인정보침해신고센터(118, {infringementReportCenter})에 상담·분쟁조정을 신청할 수 있습니다.</>,
                            en: <>You may request a consultation or dispute mediation from the Personal Information Dispute Mediation Committee (1833-6972, {mediationCommittee}) or the Personal Information Infringement Report Center (118, {infringementReportCenter}).</>,
                            ja: <>個人情報紛争調停委員会（1833-6972、{mediationCommittee}）または個人情報侵害申告センター（118、{infringementReportCenter}）に、相談または紛争調停を申し込むことができます。</>,
                        })}</p>
                    </section>

                    <section className="legal-section">
                        <h2>{text({ ko: "제13조 (개인정보 처리방침의 변경)", en: "Article 13 (Changes to This Privacy Policy)", ja: "第13条（プライバシーポリシーの変更）" })}</h2>
                        <LegalRevisionNotice text={text} includeHistory />
                    </section>
                </>
            )}
        </LegalDocument>
    );
}
