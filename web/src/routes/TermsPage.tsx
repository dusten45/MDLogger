import { LegalDocument, LegalRevisionNotice } from "./LegalDocument";

export function TermsPage() {
    return (
        <LegalDocument
            title={{ ko: "서비스 이용약관", en: "Terms of Service", ja: "サービス利用規約" }}
            relatedPage="privacy"
        >
            {(text) => (
                <>
                    <section className="legal-section">
                        <p><strong>{text({
                            ko: "Linux 데스크톱 공식 배포 안내",
                            en: "Official distribution of the Linux desktop app",
                            ja: "Linux版デスクトップアプリの公式配布について",
                        })}</strong></p>
                        <p>{text({
                            ko: <>공식 데스크톱 설치 파일은 Windows x64용으로만 제공합니다. Linux용 Flatpak의 공식 배포가 중단되어도 기존 앱을 삭제할 필요는 없습니다. 기기에만 저장한 경기 기록은 <a href="/">웹/PWA</a>에 로그인해도 자동으로 옮겨지지 않습니다.</>,
                            en: <>We provide official desktop installers for Windows x64 only. You can keep your existing Linux installation after official distribution of Flatpak bundles ends. Signing in to the <a href="/">web app/PWA</a> will not automatically transfer match records stored only on your device.</>,
                            ja: <>デスクトップアプリの公式インストーラーはWindows x64向けのみ提供します。Linux向けFlatpakの公式配布が終了しても、既存のアプリを削除する必要はありません。端末にのみ保存した対戦記録は、<a href="/">ウェブアプリ／PWA</a>にログインしても自動では移行されません。</>,
                        })}</p>
                        <p>{text({
                            ko: "경기 기록과 메모를 Windows로 옮기려면 Linux 앱의 통계 창에서 ‘휴대용 아카이브 내보내기’를 선택하세요. 생성된 폴더 전체를 복사한 뒤 Windows 앱에서 ‘휴대용 아카이브 가져오기’로 해당 폴더를 선택하세요. CSV와 XLSX는 기록을 열람하거나 가공할 때 사용할 수 있습니다.",
                            en: "To move match records and notes to Windows, select “Export Portable Archive” in the Stats window of the Linux app. Copy the entire folder to Windows. In the Windows app, select “Import Portable Archive” and choose that folder. You can use CSV and XLSX files to view or process records.",
                            ja: "対戦記録とメモをWindowsに移すには、Linux版アプリの統計画面で「ポータブルアーカイブをエクスポート」を選択してください。作成されたフォルダを丸ごとコピーし、Windows版アプリで「ポータブルアーカイブをインポート」を選んでそのフォルダを指定してください。記録の閲覧や加工にはCSVとXLSXを利用できます。",
                        })}</p>
                    </section>

                    <section className="legal-section">
                        <h2>{text({ ko: "제1조 (목적)", en: "Article 1 (Purpose)", ja: "第1条（目的）" })}</h2>
                        <p>{text({
                            ko: "본 약관은 MDLogger 웹/PWA와 데스크톱 앱의 이용 조건 및 이용자와 운영자의 권리·의무를 정합니다. 기존 Linux 데스크톱 앱을 통한 서비스 이용에도 이 약관이 적용됩니다.",
                            en: "These Terms set out the conditions for using the MDLogger web app/PWA and desktop app, and the rights and obligations of users and the operator. They also apply when you use the Service through an existing Linux desktop app.",
                            ja: "本規約は、MDLoggerのウェブアプリ／PWAおよびデスクトップアプリの利用条件ならびに利用者と運営者の権利・義務を定めます。既存のLinux版デスクトップアプリを通じてサービスを利用する場合にも、本規約が適用されます。",
                        })}</p>
                    </section>

                    <section className="legal-section">
                        <h2>{text({ ko: "제2조 (용어의 정의)", en: "Article 2 (Definitions)", ja: "第2条（用語の定義）" })}</h2>
                        <ul>
                            <li>{text({
                                ko: <><strong>서비스:</strong> MDLogger의 전적 기록·통계 및 동기화 기능</>,
                                en: <><strong>Service:</strong> MDLogger's match logging, statistics, and sync features</>,
                                ja: <><strong>サービス：</strong>MDLoggerの対戦成績の記録・統計および同期機能</>,
                            })}</li>
                            <li>{text({
                                ko: <><strong>회원:</strong> 이메일과 인증 수단으로 계정을 만들어 이용하는 사람</>,
                                en: <><strong>Member:</strong> A person who uses the Service with an account created using an email address and a means of authentication</>,
                                ja: <><strong>会員：</strong>メールアドレスと認証手段を用いてアカウントを作成し、サービスを利用する人</>,
                            })}</li>
                            <li>{text({
                                ko: <><strong>게스트:</strong> 회원가입 없이 데스크톱에 기록하며, 안내 확인 후 연결 시 허용된 경기 정보를 분석 서버로 전송하는 사람</>,
                                en: <><strong>Guest:</strong> A person who logs matches in the desktop app without signing up and, after acknowledging the notice, sends permitted match data to the analytics server when connected</>,
                                ja: <><strong>ゲスト：</strong>会員登録をせずにデスクトップアプリで対戦を記録し、案内を確認した後は、ネットワーク接続時に送信対象として認められた対戦情報を分析サーバーに送信する人</>,
                            })}</li>
                            <li>{text({
                                ko: <><strong>이용자:</strong> 회원과 게스트 모두</>,
                                en: <><strong>User:</strong> Members and guests alike</>,
                                ja: <><strong>利用者：</strong>会員とゲストの両方</>,
                            })}</li>
                        </ul>
                    </section>

                    <section className="legal-section">
                        <h2>{text({ ko: "제3조 (약관의 효력 및 변경)", en: "Article 3 (Effect and Amendment of the Terms)", ja: "第3条（規約の効力および変更）" })}</h2>
                        <p>① {text({
                            ko: <>본 약관은 <a href="https://mdlogger.hhajae.com/terms">서비스 웹사이트</a> 및 애플리케이션 내에 게시하거나 기타의 방법으로 이용자에게 공지함으로써 효력이 발생합니다.</>,
                            en: <>These Terms take effect when posted on the <a href="https://mdlogger.hhajae.com/terms">Service website</a> and in the app, or when users are notified by other means.</>,
                            ja: <>本規約は、<a href="https://mdlogger.hhajae.com/terms">サービスのウェブサイト</a>およびアプリ内に掲載するか、その他の方法で利用者に告知することにより、効力を生じます。</>,
                        })}</p>
                        <p>② {text({
                            ko: "서비스는 「약관의 규제에 관한 법률」, 「정보통신망 이용촉진 및 정보보호 등에 관한 법률」 등 관련 법령을 위배하지 않는 범위에서 본 약관을 개정할 수 있습니다.",
                            en: "The Service may amend these Terms to the extent that the amendments do not violate applicable laws and regulations, including the Act on the Regulation of Terms and Conditions and the Act on Promotion of Information and Communications Network Utilization and Information Protection.",
                            ja: "サービスは、韓国の「約款の規制に関する法律」「情報通信網の利用促進および情報保護等に関する法律」などの関係法令に違反しない範囲で、本規約を改定することができます。",
                        })}</p>
                        <p>③ {text({
                            ko: "약관이 변경될 경우 서비스는 적용일자 및 개정사유를 명시하여 현행약관과 함께 서비스 내에 적용일자 최소 7일 전부터 공지합니다. 이용자에게 불리한 변경의 경우에는 최소 30일 전부터 공지합니다.",
                            en: "If these Terms change, the Service will announce the changes alongside the current Terms within the Service, stating when the changes take effect and why they were made. Notice will be posted starting at least 7 days before the effective date, or at least 30 days before it if the changes are unfavorable to users.",
                            ja: "本規約を変更する場合、サービスは、適用日および改定理由を明示し、現行の規約と併せて適用日の少なくとも7日前からサービス内で告知します。利用者に不利な変更については、少なくとも30日前から告知します。",
                        })}</p>
                        <p>④ {text({
                            ko: "회원이 개정약관의 적용에 동의하지 않는 경우 이용계약을 해지(회원 탈퇴)할 수 있습니다.",
                            en: "A member who does not agree to the application of the amended Terms may terminate the service agreement (end their membership).",
                            ja: "会員は、改定後の規約の適用に同意しない場合、利用契約を解約（退会）することができます。",
                        })}</p>
                    </section>

                    <section className="legal-section">
                        <h2>{text({ ko: "제4조 (이용계약의 체결 및 계정 관리)", en: "Article 4 (Entering into the Service Agreement and Managing Accounts)", ja: "第4条（利用契約の締結およびアカウント管理）" })}</h2>
                        <p>① {text({
                            ko: "회원가입은 만 14세 이상 확인, 이용약관·개인정보 처리방침 동의 및 이메일 인증을 포함한 가입 절차를 거칩니다.",
                            en: "The sign-up process includes confirming that the applicant is at least 14 years old, agreeing to the Terms of Service and Privacy Policy, and verifying the applicant's email address.",
                            ja: "会員登録にあたっては、満14歳以上であることの確認、利用規約およびプライバシーポリシーへの同意、メールアドレスの認証を含む登録手続を行います。",
                        })}</p>
                        <p>② {text({
                            ko: "본 서비스는 만 14세 이상의 이용자를 대상으로 제공되며, 만 14세 미만의 아동은 회원 가입을 할 수 없습니다. 만 14세 미만 아동의 계정 생성이 확인된 경우 서비스는 사전 통지 없이 해당 계정을 삭제하고 이용계약을 해지할 수 있습니다.",
                            en: "The Service is offered to users aged 14 or older. Children under 14 cannot sign up. If the Service confirms that a child under 14 has created an account, it may delete the account and terminate the service agreement without prior notice.",
                            ja: "本サービスは満14歳以上の利用者を対象としており、満14歳未満の児童は会員登録できません。満14歳未満の児童がアカウントを作成したことが確認された場合、サービスは事前通知なしに当該アカウントを削除し、利用契約を解約することができます。",
                        })}</p>
                        <p>③ {text({
                            ko: "회원은 자신의 계정 및 비밀번호를 안전하게 관리할 책임이 있으며, 제3자에게 이를 양도하거나 대여할 수 없습니다.",
                            en: "Members are responsible for keeping their accounts and passwords secure and may not transfer or lend them to a third party.",
                            ja: "会員は、自らのアカウントおよびパスワードを安全に管理する責任を負い、第三者に譲渡または貸与することはできません。",
                        })}</p>
                        <p>④ {text({
                            ko: "회원의 계정 관리 소홀로 인하여 발생하는 모든 책임은 회원 본인에게 있습니다.",
                            en: "Members bear full responsibility for any consequences of neglecting to manage their own account.",
                            ja: "会員がアカウントの管理を怠ったことにより生じる責任は、すべて当該会員本人が負います。",
                        })}</p>
                    </section>

                    <section className="legal-section">
                        <h2>{text({ ko: "제5조 (서비스의 제공 및 변경)", en: "Article 5 (Provision of and Changes to the Service)", ja: "第5条（サービスの提供および変更）" })}</h2>
                        <p>① {text({
                            ko: "서비스는 다음과 같은 기능을 제공합니다.",
                            en: "The Service provides the following features:",
                            ja: "サービスは、次の機能を提供します。",
                        })}</p>
                        <ol>
                            <li>{text({
                                ko: "게임 경기 결과 기록 및 본인 전적 통계 열람",
                                en: "Logging match results and viewing statistics for your own match history",
                                ja: "対戦結果の記録および自分の対戦成績の統計の閲覧",
                            })}</li>
                            <li>{text({
                                ko: "회원의 개인 경기 기록 동기화 및 취향 설정의 수동 동기화",
                                en: "Syncing members' personal match records and manually syncing preference settings",
                                ja: "会員の個人対戦記録の同期および好みの設定の手動同期",
                            })}</li>
                            <li>{text({
                                ko: "계정 데이터 내보내기(JSON) 및 데스크톱의 경기 기록 내보내기(CSV, XLSX, 휴대용 경기 아카이브)",
                                en: "Exporting account data as JSON and exporting match records from the desktop app as CSV, XLSX, or a portable match archive",
                                ja: "アカウントデータのエクスポート（JSON）およびデスクトップアプリからの対戦記録のエクスポート（CSV、XLSX、ポータブル対戦アーカイブ）",
                            })}</li>
                        </ol>
                        <p>{text({
                            ko: <>웹/PWA에서 경기를 조회하거나 저장하려면 로그인과 인터넷 연결이 필요합니다. 데스크톱에서는 오프라인으로 기록할 수 있으며 연결이 복구되면 전송이 재개됩니다. 듀얼 환경 분석용 관측의 수집·보관 범위는 <a href="/privacy">개인정보 처리방침</a>에 따릅니다.</>,
                            en: <>You must sign in and have an internet connection to view or save matches in the web app/PWA. You can log matches offline in the desktop app. Transmission resumes when the connection is restored. The <a href="/privacy">Privacy Policy</a> describes which observations we collect and retain to analyze the duel environment.</>,
                            ja: <>ウェブアプリ／PWAで対戦記録を閲覧・保存するには、ログインとインターネット接続が必要です。デスクトップアプリではオフラインで記録でき、接続が復旧すると送信が再開されます。対戦環境の分析に用いる観測データの収集・保管範囲は、<a href="/privacy">プライバシーポリシー</a>に従います。</>,
                        })}</p>
                        <p>② {text({
                            ko: "서비스는 현재 무료로 제공되며, 결제·유료 구독·환불 대상 상품이 존재하지 않습니다.",
                            en: "The Service is currently provided free of charge. There are no payments, paid subscriptions, or products eligible for refunds.",
                            ja: "サービスは現在無料で提供されており、決済、有料サブスクリプション、返金の対象となる商品はありません。",
                        })}</p>
                        <p>③ {text({
                            ko: "운영상·기술상 필요로 서비스를 변경하거나 중단할 수 있습니다. 중대한 변경이나 종료 시 사전 공지하고 경기 기록을 내보낼 수 있는 합리적인 기간을 부여합니다. 사전 통지가 불가능한 부득이한 사정이 있으면 사후에 지체 없이 통지합니다.",
                            en: "The Service may be changed or suspended where operationally or technically necessary. For a material change or discontinuation, the Service will give advance notice and allow a reasonable period to export match records. If unavoidable circumstances make advance notice impossible, the Service will notify users without delay afterward.",
                            ja: "運営上または技術上の必要に応じて、サービスを変更または停止することがあります。重大な変更を行う場合、またはサービスを終了する場合は、事前に告知し、対戦記録をエクスポートできる合理的な期間を設けます。やむを得ない事情で事前通知ができない場合は、事後に遅滞なく通知します。",
                        })}</p>
                    </section>

                    <section className="legal-section">
                        <h2>{text({ ko: "제6조 (이용자의 의무 및 오픈소스 권리 보장)", en: "Article 6 (User Obligations and Protection of Open-Source Rights)", ja: "第6条（利用者の義務およびオープンソースに関する権利の保障）" })}</h2>
                        <p>① {text({
                            ko: "이용자는 온라인 서비스 이용과 관련하여 다음 행위를 하여서는 안 됩니다.",
                            en: "Users must not engage in any of the following in connection with their use of the online Service:",
                            ja: "利用者は、オンラインサービスの利用に関連して、次の行為をしてはなりません。",
                        })}</p>
                        <ol>
                            <li>{text({
                                ko: "타인의 정보(이메일, 비밀번호 등)를 도용하거나 부정하게 사용하는 행위",
                                en: "Misappropriating or improperly using another person's information, such as an email address or password",
                                ja: "他人の情報（メールアドレス、パスワード等）を盗用し、または不正に使用すること",
                            })}</li>
                            <li>{text({
                                ko: "서비스의 원격 서버 및 네트워크 시스템에 비정상적인 방법으로 부하를 주거나 온라인 서비스 운영을 방해하는 행위",
                                en: "Using abnormal methods to place a load on the Service's remote servers or network systems, or interfering with the operation of the online Service",
                                ja: "異常な方法でサービスのリモートサーバーやネットワークシステムに負荷をかけ、またはオンラインサービスの運営を妨害すること",
                            })}</li>
                            <li>{text({
                                ko: "서비스의 원격 서버 및 API 인프라에 대하여 무단으로 크롤링, 스크래핑하거나 비정상적인 자동화 요청을 전송하는 행위",
                                en: "Crawling or scraping the Service's remote servers or API infrastructure without authorization, or sending abnormal automated requests to them",
                                ja: "サービスのリモートサーバーやAPIインフラを無断でクロールまたはスクレイピングし、あるいは異常な自動リクエストを送信すること",
                            })}</li>
                            <li>{text({
                                ko: "허위의 게임 기록 데이터를 대량으로 조작하여 원격 서버에 비정상적으로 업로드하는 행위",
                                en: "Falsifying match data in bulk and uploading it to remote servers by abnormal means",
                                ja: "対戦記録データを大量に捏造・改ざんし、異常な方法でリモートサーバーにアップロードすること",
                            })}</li>
                            <li>{text({
                                ko: "관계 법령 및 공공질서, 미풍양속에 반하는 행위",
                                en: "Acting in violation of applicable laws and regulations, public order, or accepted standards of decency",
                                ja: "関係法令または公序良俗に反する行為",
                            })}</li>
                        </ol>
                        <p>② {text({
                            ko: <>본 약관의 어떠한 조항도 이용자가 <strong>GNU 일반 공중 사용 허가서(GPL-3.0-or-later)</strong> 및 포함된 제3자 오픈소스 라이선스에 따라 MDLogger 클라이언트 소프트웨어의 소스 코드를 열람, 분석, 복제, 수정, 재배포할 수 있는 자유와 권리를 제한하지 않습니다.</>,
                            en: <>Nothing in these Terms limits users' freedom or rights under the <strong>GNU General Public License (GPL-3.0-or-later)</strong> and the included third-party open-source licenses to view, analyze, copy, modify, or redistribute the source code of the MDLogger client software.</>,
                            ja: <>本規約のいかなる条項も、<strong>GNU一般公衆利用許諾書（GPL-3.0-or-later）</strong>および同梱の第三者のオープンソースライセンスに基づき、MDLoggerクライアントソフトウェアのソースコードを閲覧、分析、複製、改変、再配布する利用者の自由および権利を制限するものではありません。</>,
                        })}</p>
                    </section>

                    <section className="legal-section">
                        <h2>{text({ ko: "제7조 (계약 해지 및 회원 탈퇴)", en: "Article 7 (Termination of the Service Agreement and Membership)", ja: "第7条（契約の解約および退会）" })}</h2>
                        <p>① {text({
                            ko: "회원은 설정의 계정 삭제 기능으로 탈퇴를 요청할 수 있습니다. 계정 삭제는 인증 사용자와 개인 경기 기록·프로필·장치·동기화 커서·설정·중복 저장 방지 이력을 서비스 DB에서 삭제합니다. 계정 삭제만으로 분석 관측이 삭제되거나 철회되지는 않습니다.",
                            en: "Members may request to end their membership through Delete Account in Settings. Account deletion removes the authentication user, personal match records, profile, device records, sync cursors, settings, and records used to prevent duplicate saves from the Service database. Deleting an account does not by itself delete or withdraw analytics observations.",
                            ja: "会員は、設定の「アカウント削除」機能から退会を申請できます。アカウントを削除すると、認証ユーザー、個人の対戦記録、プロフィール、端末情報、同期カーソル、設定、および重複保存防止の履歴がサービスのデータベースから削除されます。アカウントの削除だけでは、分析用観測データの削除や撤回は行われません。",
                        })}</p>
                        <p>② {text({
                            ko: <>경기 수정이 서버에 반영되면 분석 관측도 갱신됩니다. 개별 경기 삭제는 개인 기록에 삭제 표시를 남기고, 분석 관측에는 철회 표시(<code>withdrawn_at</code>)를 남기며 관측 행 자체는 보존합니다. 게스트도 수정·철회 요청이 서버에 반영되어야 합니다.</>,
                            en: <>When a match edit is applied on the server, the corresponding analytics observation is updated as well. Deleting an individual match leaves a deletion marker on the personal record and marks the analytics observation as withdrawn (<code>withdrawn_at</code>), while retaining the observation row itself. For guests as well, edit and withdrawal requests take effect only once they are applied on the server.</>,
                            ja: <>対戦記録の修正がサーバーに反映されると、分析用観測データも更新されます。個別の対戦記録を削除すると、個人記録には削除の印が、分析用観測データには撤回の印（<code>withdrawn_at</code>）が残りますが、観測データの行自体は保持されます。ゲストの場合も、修正・撤回のリクエストは、サーバーに反映されて初めて効力を持ちます。</>,
                        })}</p>
                        <p>③ {text({
                            ko: "앱 초기화는 이 기기의 로컬 데이터 정리이며 서버 기록 삭제나 분석 관측 철회가 아닙니다. 계정 삭제와 개별 기록 삭제, 로컬 초기화는 서로 다른 기능입니다. 인프라 로그·백업 및 사용자가 내보낸 파일까지 즉시 복구 불가능하게 지워지는 것은 아닙니다.",
                            en: "App reset clears local data on this device; it does not delete server records or withdraw analytics observations. Account deletion, deletion of individual records, and local reset are separate functions. This does not mean that infrastructure logs, backups, or files exported by users are immediately and irreversibly erased.",
                            ja: "アプリの初期化は、この端末のローカルデータを消去するものであり、サーバー上の記録の削除や分析用観測データの撤回ではありません。アカウント削除、個別の記録の削除、ローカルデータの初期化は、それぞれ異なる機能です。インフラのログ・バックアップや利用者がエクスポートしたファイルまで、直ちに復元不能な形で消去されるわけではありません。",
                        })}</p>
                    </section>

                    <section className="legal-section">
                        <h2>{text({ ko: "제8조 (면책 조항)", en: "Article 8 (Disclaimer of Liability)", ja: "第8条（免責事項）" })}</h2>
                        <p>① {text({
                            ko: "서비스는 천재지변, 전쟁, 기간통신사업자의 서비스 중지, 클라우드 인프라 장애 등 불가항력으로 인하여 서비스를 제공할 수 없는 경우에는 서비스 제공에 관한 책임이 면제됩니다.",
                            en: "The Service is not liable for failure to provide the Service when prevented from doing so by force majeure, such as a natural disaster, war, suspension of service by a facilities-based telecommunications business operator, or a cloud infrastructure outage.",
                            ja: "自然災害、戦争、基幹電気通信事業者によるサービスの停止、クラウドインフラの障害等の不可抗力によりサービスを提供できない場合、サービスはその提供に関する責任を負いません。",
                        })}</p>
                        <p>② {text({
                            ko: "서비스는 이용자의 귀책사유로 인한 서비스 이용의 장애에 대하여는 책임을 지지 않습니다.",
                            en: "The Service is not liable for disruptions in its use that are attributable to the user.",
                            ja: "利用者の責めに帰すべき事由によりサービスの利用に支障が生じた場合、サービスは責任を負いません。",
                        })}</p>
                        <p>③ {text({
                            ko: "서비스는 무료로 제공되는 서비스의 특성상, 데이터의 유실이나 서비스 중단 등으로 인하여 이용자에게 발생한 손해에 대하여 고의 또는 중대한 과실이 없는 한 책임을 지지 않습니다. 중요한 경기 기록은 주기적으로 내보내 보관해 주세요.",
                            en: "Because the Service is provided free of charge, it is not liable for losses users suffer due to data loss, service interruption, or similar events, except in cases of willful misconduct or gross negligence. Please regularly export and keep copies of important match records.",
                            ja: "本サービスは無料で提供されるため、データの消失やサービスの中断等によって利用者に生じた損害について、故意または重大な過失がない限り、責任を負いません。重要な対戦記録は定期的にエクスポートし、保管してください。",
                        })}</p>
                        <p>{text({
                            ko: "계정 JSON에는 사용자 ID와 내보낸 시각, 본인의 프로필·개인 경기 기록·등록 장치가 담깁니다. 설정·인증 정보·분석 관측·중복 저장 방지 이력은 포함하지 않으며 전체 계정 백업이나 복원 파일이 아닙니다.",
                            en: "The account JSON export includes your user ID, the time of export, your profile, personal match records, and registered devices. It does not include settings, authentication information, analytics observations, or records used to prevent duplicate saves, and is not a full account backup or a file for restoring the account.",
                            ja: "アカウントのJSONエクスポートには、ユーザーID、エクスポート日時、本人のプロフィール・対戦記録・登録済み端末が含まれます。設定、認証情報、分析用観測データ、重複保存防止の履歴は含まれず、アカウント全体のバックアップや復元用のファイルではありません。",
                        })}</p>
                    </section>

                    <section className="legal-section">
                        <h2>{text({ ko: "제9조 (준거법 및 재판관할)", en: "Article 9 (Governing Law and Jurisdiction)", ja: "第9条（準拠法および裁判管轄）" })}</h2>
                        <p>① {text({
                            ko: "서비스와 이용자 간에 제기된 소송은 대한민국 법을 준거법으로 합니다.",
                            en: "Lawsuits between the Service and users are governed by the laws of the Republic of Korea.",
                            ja: "サービスと利用者との間で提起された訴訟の準拠法は、大韓民国の法律とします。",
                        })}</p>
                        <p>② {text({
                            ko: "서비스와 이용자 간에 발생한 분쟁에 관한 소송은 민사소송법상의 관할법원에 제기합니다.",
                            en: "Lawsuits concerning disputes between the Service and users must be brought before the court with jurisdiction under the Civil Procedure Act.",
                            ja: "サービスと利用者との間の紛争に関する訴訟は、民事訴訟法に基づく管轄裁判所に提起します。",
                        })}</p>
                    </section>

                    <section className="legal-section">
                        <h2>{text({ ko: "부칙", en: "Supplementary Provisions", ja: "附則" })}</h2>
                        <LegalRevisionNotice text={text} />
                    </section>
                </>
            )}
        </LegalDocument>
    );
}
