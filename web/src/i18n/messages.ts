// 웹 다국어 메시지 사전 및 번역 도우미 (데스크톱 `src/mdlogger/i18n.py`와 동일한 용어 기준).
// 번역 누락 또는 자리표시자 오류 시 한국어 원문으로 안전하게 폴백한다.

import { parseUiLanguage, type UiLanguage } from "../settings/webSettings";

export type MessageEntry = Readonly<Record<UiLanguage, string>>;

export const RESULT_TRANSLATIONS: Readonly<Record<string, MessageEntry>> = {
    win: { ko: "승", en: "Win", ja: "勝ち" },
    lose: { ko: "패", en: "Loss", ja: "負け" },
};

export const TURN_ORDER_TRANSLATIONS: Readonly<Record<string, MessageEntry>> = {
    first: { ko: "선공", en: "Going First", ja: "先攻" },
    second: { ko: "후공", en: "Going Second", ja: "後攻" },
};

export const END_REASON_TRANSLATIONS: Readonly<Record<string, MessageEntry>> = {
    regular: { ko: "정규 결착", en: "Normal Finish", ja: "通常決着" },
    surrender: { ko: "서렌", en: "Surrender", ja: "サレンダー" },
    timeout: { ko: "시간 제한", en: "Time Limit", ja: "時間切れ" },
    disconnect: { ko: "연결 두절", en: "Disconnect", ja: "切断" },
};

export const RANK_TIER_TRANSLATIONS: Readonly<Record<string, MessageEntry>> = {
    rookie: { ko: "루키", en: "Rookie", ja: "ルーキー" },
    bronze: { ko: "브론즈", en: "Bronze", ja: "ブロンズ" },
    silver: { ko: "실버", en: "Silver", ja: "シルバー" },
    gold: { ko: "골드", en: "Gold", ja: "ゴールド" },
    platinum: { ko: "플래티넘", en: "Platinum", ja: "プラチナ" },
    diamond: { ko: "다이아몬드", en: "Diamond", ja: "ダイヤモンド" },
    master: { ko: "마스터", en: "Master", ja: "マスター" },
};

export const MESSAGE_CATALOG: Readonly<Record<string, MessageEntry>> = {
    "소요 턴은 1~99 사이의 정수로 입력하세요.": {
        ko: "소요 턴은 1~99 사이의 정수로 입력하세요.",
        en: "Enter a whole number of turns from 1 to 99.",
        ja: "ターン数は1～99の整数で入力してください。",
    },
    "선택 해제": { ko: "선택 해제", en: "Clear selection", ja: "選択を解除" },
    "시즌 비교": { ko: "시즌 비교", en: "Compare seasons", ja: "シーズン比較" },
    "이벤트": { ko: "이벤트", en: "Event", ja: "イベント" },
    "비교 순서 바꾸기": { ko: "비교 순서 바꾸기", en: "Swap seasons", ja: "比較順を入れ替え" },
    "비교할 다른 회차가 필요합니다.": { ko: "비교할 다른 회차가 필요합니다.", en: "Select a second season or event to compare.", ja: "比較には別のシーズンまたはイベントが必要です。" },
    "지표": { ko: "지표", en: "Metric", ja: "項目" },
    "최근": { ko: "최근", en: "Recent", ja: "直近" },
    "차이": { ko: "차이", en: "Difference", ja: "差" },
    "변화": { ko: "변화", en: "Change", ja: "変化" },
    "전체 승률": { ko: "전체 승률", en: "Overall win rate", ja: "総合勝率" },
    "현재 연속 결과": { ko: "현재 연속 결과", en: "Current streak", ja: "現在の連勝・連敗" },
    "최다 연승": { ko: "최다 연승", en: "Longest win streak", ja: "最多連勝" },
    "최다 연패": { ko: "최다 연패", en: "Longest losing streak", ja: "最多連敗" },
    "최다 사용 덱": { ko: "최다 사용 덱", en: "Most played decks", ja: "最多使用デッキ" },
    "최다 상대 덱": { ko: "최다 상대 덱", en: "Most faced decks", ja: "最多対戦デッキ" },
    "전적": { ko: "전적", en: "Record", ja: "戦績" },
    "정확히 일치": { ko: "정확히 일치", en: "Exact match", ja: "完全一致" },
    "모두 포함(AND)": { ko: "모두 포함(AND)", en: "All (AND)", ja: "すべて含む（AND）" },
    "하나 이상 포함(OR)": { ko: "하나 이상 포함(OR)", en: "Any (OR)", ja: "いずれかを含む（OR）" },
    "테마 포함": { ko: "테마 포함", en: "Contains themes", ja: "テーマを含む" },
    "종합 분석": { ko: "종합 분석", en: "Overview", ja: "総合分析" },
    "덱 분석": { ko: "덱 분석", en: "Deck analysis", ja: "デッキ分析" },
    "직전 승": { ko: "직전 승", en: "Last game won", ja: "直前は勝利" },
    "직전 패": { ko: "직전 패", en: "Last game lost", ja: "直前は敗北" },
    "{n}연승": { ko: "{n}연승", en: "{n} wins in a row", ja: "{n}連勝" },
    "{n}연패": { ko: "{n}연패", en: "{n} losses in a row", ja: "{n}連敗" },
    "{n}판": { ko: "{n}판", en: "{n} games", ja: "{n}戦" },
    "{n}판 더 필요합니다.": { ko: "{n}판 더 필요합니다.", en: "Games still needed: {n}", ja: "あと{n}戦必要です。" },
    "{total}판 {wins}승 {losses}패": { ko: "{total}판 {wins}승 {losses}패", en: "{total} games · {wins}W {losses}L", ja: "{total}戦 {wins}勝 {losses}敗" },
    "{wins}승/{games}판": { ko: "{wins}승/{games}판", en: "{wins}W/{games} games", ja: "{games}戦{wins}勝" },
    "90% 신뢰 구간": { ko: "90% 신뢰 구간", en: "90% confidence interval", ja: "90%信頼区間" },
    "턴": { ko: "턴", en: "turns", ja: "ターン" },
    "최근 경기": { ko: "최근 경기", en: "Recent games", ja: "直近の対戦" },
    "경기 순번": { ko: "경기 순번", en: "Game number", ja: "対戦番号" },
    "이동 승률": { ko: "이동 승률", en: "Rolling win rate", ja: "移動勝率" },
    "최근 10판": { ko: "최근 10판", en: "Last 10 games", ja: "直近10戦" },
    "최신": { ko: "최신", en: "Latest", ja: "最新" },
    "최근 {n}판 / 선택 {size}판": { ko: "최근 {n}판 / 선택 {size}판", en: "Last {n} games / {size} selected", ja: "直近{n}戦 / 選択{size}戦" },
    "일치 방식": { ko: "일치 방식", en: "Match type", ja: "一致条件" },
    "선후공": { ko: "선후공", en: "Turn order", ja: "先攻・後攻" },
    "필터 초기화": { ko: "필터 초기화", en: "Clear filters", ja: "絞り込みを解除" },
    "이 조건에 해당하는 기록이 없습니다.": { ko: "이 조건에 해당하는 기록이 없습니다.", en: "No games match these filters.", ja: "条件に一致する記録がありません。" },
    "{deck} 제거": { ko: "{deck} 제거", en: "Remove {deck}", ja: "{deck}を外す" },
    "{deck} 추가 후 계속 선택": { ko: "{deck} 추가 후 계속 선택", en: "Add {deck} and keep choosing", ja: "{deck}を追加して選択を続ける" },
    "내 덱별 성적": { ko: "내 덱별 성적", en: "My deck results", ja: "自分のデッキ別戦績" },
    "상대 덱별 매치업": { ko: "상대 덱별 매치업", en: "Opponent matchups", ja: "相手デッキ別戦績" },
    "조건이 비슷한 경기를 독립적으로 치른다고 가정해 승률을 추정한 범위입니다. 상대나 덱 구성이 바뀌면 실제 승률도 달라질 수 있습니다.": { ko: "조건이 비슷한 경기를 독립적으로 치른다고 가정해 승률을 추정한 범위입니다. 상대나 덱 구성이 바뀌면 실제 승률도 달라질 수 있습니다.", en: "This range estimates your win rate assuming independent games under similar conditions. Your actual win rate may change with the opponents and decks you face.", ja: "同じような条件で各対戦が独立していると仮定した勝率の推定範囲です。対戦相手やデッキ構成が変わると、実際の勝率も変わることがあります。" },
    "총 전적": { ko: "총 전적", en: "Total record", ja: "通算戦績" },
    "경기 시각이 올바르지 않습니다.": { ko: "경기 시각이 올바르지 않습니다.", en: "Invalid game time.", ja: "対戦日時が正しくありません。" },
    "서버 경기 데이터 전환을 기다리고 있습니다.": { ko: "서버 경기 데이터 전환을 기다리고 있습니다.", en: "Waiting for the server to switch to the new game format.", ja: "サーバーの対戦データ切り替えを待っています。" },
    "기존 경기 데이터 전환이 아직 승인되지 않았습니다.": { ko: "기존 경기 데이터 전환이 아직 승인되지 않았습니다.", en: "The game data transition has not been approved yet.", ja: "既存の対戦データの切り替えはまだ承認されていません。" },
    "이전 경기 기록은 가져올 수 없습니다.": { ko: "이전 경기 기록은 가져올 수 없습니다.", en: "Earlier game records cannot be imported.", ja: "以前の対戦記録はインポートできません。" },
    // 내비게이션 및 공통
    기록: { ko: "기록", en: "Record", ja: "記録" },
    통계: { ko: "통계", en: "Stats", ja: "統計" },
    이력: { ko: "이력", en: "History", ja: "履歴" },
    "기록 목록": { ko: "기록 목록", en: "History", ja: "履歴" },
    설정: { ko: "설정", en: "Settings", ja: "設定" },
    "주요 내비게이션": {
        ko: "주요 내비게이션",
        en: "Primary Navigation",
        ja: "メインナビゲーション",
    },
    "MDLogger는 Yu-Gi-Oh! MASTER DUEL을 위한 비공식 전적 기록 및 통계 도구이며, KONAMI 또는 관련 권리자와 제휴·후원·승인 관계가 없습니다. Yu-Gi-Oh! MASTER DUEL 및 관련 명칭, 표장, 게임 자산에 관한 권리는 각 권리자에게 있습니다.": {
        ko: "MDLogger는 Yu-Gi-Oh! MASTER DUEL을 위한 비공식 전적 기록 및 통계 도구이며, KONAMI 또는 관련 권리자와 제휴·후원·승인 관계가 없습니다. Yu-Gi-Oh! MASTER DUEL 및 관련 명칭, 표장, 게임 자산에 관한 권리는 각 권리자에게 있습니다.",
        en: "MDLogger is an unofficial match logging and analytics tool for Yu-Gi-Oh! MASTER DUEL. It is not affiliated with, endorsed by, sponsored by, or approved by KONAMI or the relevant rights holders. Rights in Yu-Gi-Oh! MASTER DUEL and related names, marks, and game assets belong to their respective rights holders.",
        ja: "MDLoggerは『遊戯王 マスターデュエル』の対戦記録と戦績分析のための非公式ツールです。KONAMIおよびその他の権利者とは提携しておらず、これらの権利者による後援、推奨、承認を受けていません。『遊戯王 マスターデュエル』および関連する名称、標章、ゲーム素材に関する権利は、それぞれの権利者に帰属します。",
    },
    언어: { ko: "언어", en: "Language", ja: "言語" },
    전체: { ko: "전체", en: "All", ja: "全体" },
    새로고침: { ko: "새로고침", en: "Refresh", ja: "更新" },
    닫기: { ko: "닫기", en: "Close", ja: "閉じる" },
    취소: { ko: "취소", en: "Cancel", ja: "キャンセル" },
    저장: { ko: "저장", en: "Save", ja: "保存" },
    수정: { ko: "수정", en: "Edit", ja: "編集" },
    삭제: { ko: "삭제", en: "Delete", ja: "削除" },
    "다시 시도": { ko: "다시 시도", en: "Retry", ja: "再試行" },
    "처리 중...": { ko: "처리 중...", en: "Processing...", ja: "処理中..." },
    "저장 중...": { ko: "저장 중...", en: "Saving...", ja: "保存中..." },
    "불러오는 중...": {
        ko: "불러오는 중...",
        en: "Loading...",
        ja: "読み込み中...",
    },

    // 기본 모드명
    랭크전: { ko: "랭크전", en: "Ranked", ja: "ランク戦" },
    랭크: { ko: "랭크", en: "Rank", ja: "ランク" },
    레이팅: { ko: "레이팅", en: "Rating", ja: "レート" },
    레이팅전: { ko: "레이팅전", en: "Rating Duels", ja: "レート戦" },
    점수전: { ko: "점수전", en: "Point Event", ja: "ポイント戦" },
    "듀얼리스트 컵": {
        ko: "듀얼리스트 컵",
        en: "Duelist Cup",
        ja: "デュエリストカップ",
    },
    "{season} {mode}": {
        ko: "{season} {mode}",
        en: "{mode} ({season})",
        ja: "{mode} {season}",
    },
    "월드 챔피언십 예선": {
        ko: "월드 챔피언십 예선",
        en: "World Championship Qualifiers",
        ja: "WCS予選",
    },
    "{year} WCQ": {
        ko: "{year} WCQ",
        en: "WCS {year} Qualifiers",
        ja: "WCS{year}予選",
    },
    "{myDeck} 대 {oppDeck}": {
        ko: "{myDeck} 대 {oppDeck}",
        en: "{myDeck} vs. {oppDeck}",
        ja: "{myDeck} 対 {oppDeck}",
    },

    // 승패·선후공·종료 방식·티어
    승: { ko: "승", en: "Win", ja: "勝" },
    패: { ko: "패", en: "Loss", ja: "敗" },
    "승/패": { ko: "승/패", en: "Win / Loss", ja: "勝敗" },
    선공: { ko: "선공", en: "Going First", ja: "先攻" },
    후공: { ko: "후공", en: "Going Second", ja: "後攻" },
    "선/후공": { ko: "선/후공", en: "Turn Order", ja: "先攻/後攻" },
    "정규 결착": {
        ko: "정규 결착",
        en: "Normal Finish",
        ja: "通常決着",
    },
    서렌: { ko: "서렌", en: "Surrender", ja: "サレンダー" },
    "시간 제한": { ko: "시간 제한", en: "Time Limit", ja: "時間切れ" },
    "연결 두절": { ko: "연결 두절", en: "Disconnect", ja: "切断" },
    루키: { ko: "루키", en: "Rookie", ja: "ルーキー" },
    브론즈: { ko: "브론즈", en: "Bronze", ja: "ブロンズ" },
    실버: { ko: "실버", en: "Silver", ja: "シルバー" },
    골드: { ko: "골드", en: "Gold", ja: "ゴールド" },
    플래티넘: { ko: "플래티넘", en: "Platinum", ja: "プラチナ" },
    다이아몬드: { ko: "다이아몬드", en: "Diamond", ja: "ダイヤモンド" },
    마스터: { ko: "마스터", en: "Master", ja: "マスター" },
    "{before} 유지": {
        ko: "{before} 유지",
        en: "{before} (Unchanged)",
        ja: "{before} 維持",
    },

    // 공통 배너·프롬프트·상태
    "인증 서비스를 확인할 수 없습니다": {
        ko: "인증 서비스를 확인할 수 없습니다",
        en: "Authentication Service Unavailable",
        ja: "認証サービスを確認できません",
    },
    "네트워크 연결을 확인한 뒤 다시 시도해 주세요.": {
        ko: "네트워크 연결을 확인한 뒤 다시 시도해 주세요.",
        en: "Please check your network connection and try again.",
        ja: "ネットワーク接続を確認してからもう一度お試しください。",
    },
    "MDLogger GitHub 저장소 (새 탭에서 열림)": {
        ko: "MDLogger GitHub 저장소 (새 탭에서 열림)",
        en: "MDLogger GitHub Repository (opens in new tab)",
        ja: "MDLogger GitHubリポジトリ (新しいタブで開く)",
    },
    "오프라인 상태 알림": {
        ko: "오프라인 상태 알림",
        en: "Offline Status Notice",
        ja: "オフライン状態の通知",
    },
    "오프라인 상태입니다": {
        ko: "오프라인 상태입니다",
        en: "You are offline",
        ja: "オフライン状態です",
    },
    "네트워크 연결이 끊어졌습니다. 기록 및 통계 조회를 이용하려면 인터넷 연결을 확인해 주세요.":
        {
            ko: "네트워크 연결이 끊어졌습니다. 기록 및 통계 조회를 이용하려면 인터넷 연결을 확인해 주세요.",
            en: "Network connection lost. Please check your internet connection to view or record matches and stats.",
            ja: "ネットワーク接続が切断されました。記録や統計を利用するにはインターネット接続を確認してください。",
        },
    "앱 업데이트 알림": {
        ko: "앱 업데이트 알림",
        en: "App Update Available",
        ja: "アプリ更新の通知",
    },
    "새 버전이 배포되었습니다": {
        ko: "새 버전이 배포되었습니다",
        en: "A new version is available",
        ja: "新しいバージョンが公開されました",
    },
    "최신 기능과 변경 사항을 적용하려면 새로고침하세요.": {
        ko: "최신 기능과 변경 사항을 적용하려면 새로고침하세요.",
        en: "Refresh to apply the latest features and updates.",
        ja: "最新の機能と変更を適用するには更新してください。",
    },
    "인증 확인 중...": {
        ko: "인증 확인 중...",
        en: "Checking authentication...",
        ja: "認証を確認中...",
    },
    "인증 처리 중...": {
        ko: "인증 처리 중...",
        en: "Processing authentication...",
        ja: "認証を処理中...",
    },
    "비공식 도구 및 권리 관계 안내": {
        ko: "비공식 도구 및 권리 관계 안내",
        en: "Unofficial Tool & Rights Notice",
        ja: "非公式ツールおよび権利関係のご案内",
    },

    // 로그인·회원가입·비밀번호 재설정
    로그인: { ko: "로그인", en: "Log In", ja: "ログイン" },
    회원가입: { ko: "회원가입", en: "Sign Up", ja: "新規登録" },
    이메일: { ko: "이메일", en: "Email", ja: "メールアドレス" },
    비밀번호: { ko: "비밀번호", en: "Password", ja: "パスワード" },
    "비밀번호 재설정": {
        ko: "비밀번호 재설정",
        en: "Reset Password",
        ja: "パスワード再設定",
    },
    "인증 방식": {
        ko: "인증 방식",
        en: "Authentication Mode",
        ja: "認証方式",
    },
    "새 비밀번호 설정": {
        ko: "새 비밀번호 설정",
        en: "Set New Password",
        ja: "新しいパスワードの設定",
    },
    "새 비밀번호": {
        ko: "새 비밀번호",
        en: "New Password",
        ja: "新しいパスワード",
    },
    "비밀번호 변경": {
        ko: "비밀번호 변경",
        en: "Update Password",
        ja: "パスワードを変更",
    },
    "보내는 중...": { ko: "보내는 중...", en: "Sending...", ja: "送信中..." },
    "재설정 링크 보내기": {
        ko: "재설정 링크 보내기",
        en: "Send Reset Link",
        ja: "再設定リンクを送信",
    },
    "로그인으로 돌아가기": {
        ko: "로그인으로 돌아가기",
        en: "Back to Log In",
        ja: "ログインに戻る",
    },
    "비밀번호를 잊으셨나요?": {
        ko: "비밀번호를 잊으셨나요?",
        en: "Forgot your password?",
        ja: "パスワードをお忘れですか？",
    },
    "비밀번호 재설정 링크를 보냈습니다. 이메일을 확인해 주세요.": {
        ko: "비밀번호 재설정 링크를 보냈습니다. 이메일을 확인해 주세요.",
        en: "Password reset link sent. Please check your email.",
        ja: "パスワード再設定リンクを送信しました。メールをご確認ください。",
    },
    "필수 약관 및 만 14세 이상 확인에 모두 동의해 주세요.": {
        ko: "필수 약관 및 만 14세 이상 확인에 모두 동의해 주세요.",
        en: "Please agree to all required terms and the age confirmation (14+).",
        ja: "必須規約および14歳以上の確認すべてに同意してください。",
    },
    "이메일 인증 링크를 보냈습니다. 이메일을 확인해 주세요.": {
        ko: "이메일 인증 링크를 보냈습니다. 이메일을 확인해 주세요.",
        en: "Verification link sent. Please check your email.",
        ja: "確認リンクを送信しました。メールをご確認ください。",
    },
    "회원가입 필수 동의": {
        ko: "회원가입 필수 동의",
        en: "Required Sign-Up Consents",
        ja: "新規登録の必須同意",
    },
    "[필수] 만 14세 이상입니다": {
        ko: "[필수] 만 14세 이상입니다",
        en: "[Required] I am at least 14 years old",
        ja: "[必須] 14歳以上です",
    },
    "[필수]": { ko: "[필수]", en: "[Required]", ja: "[必須]" },
    이용약관: { ko: "이용약관", en: "Terms of Service", ja: "利用規約" },
    "{policy}에 동의합니다": {
        ko: "{policy}에 동의합니다",
        en: "I agree to the {policy}",
        ja: "{policy}に同意します",
    },
    "개인정보 처리방침": {
        ko: "개인정보 처리방침",
        en: "Privacy Policy",
        ja: "プライバシーポリシー",
    },
    "{policy}(개인정보 수집·이용 및 국외 이전)에 동의합니다": {
        ko: "{policy}(개인정보 수집·이용 및 국외 이전)에 동의합니다",
        en: "I agree to the {policy}, including the collection, use, and cross-border transfer of personal data",
        ja: "{policy}（個人情報の収集・利用および国外移転）に同意します",
    },
    "본 서비스는 만 14세 이상만 이용 가능하며, 회원가입 시 서비스 이용약관 및 개인정보 처리방침에 동의해야 합니다.":
        {
            ko: "본 서비스는 만 14세 이상만 이용 가능하며, 회원가입 시 서비스 이용약관 및 개인정보 처리방침에 동의해야 합니다.",
            en: "This service is available only to users aged 14 and older. Signing up requires agreement to the Terms of Service and Privacy Policy.",
            ja: "本サービスは14歳以上の方のみご利用いただけます。新規登録には利用規約およびプライバシーポリシーへの同意が必要です。",
        },
    "오픈소스 라이선스": {
        ko: "오픈소스 라이선스",
        en: "Open Source Licenses",
        ja: "オープンソースライセンス",
    },
    "서비스 이용약관": {
        ko: "서비스 이용약관",
        en: "Terms of Service",
        ja: "サービス利用規約",
    },

    // 경기 입력 폼 (GameDetailForm & RankPanel)
    "진행 정보": { ko: "진행 정보", en: "Match Info", ja: "対戦情報" },
    "소요 턴": { ko: "소요 턴", en: "Turns", ja: "ターン数" },
    덱: { ko: "덱", en: "Decks", ja: "デッキ" },
    "내 덱": { ko: "내 덱", en: "My Deck", ja: "自分のデッキ" },
    "상대 덱": { ko: "상대 덱", en: "Opponent Deck", ja: "相手のデッキ" },
    "선택 안 함": { ko: "선택 안 함", en: "No selection", ja: "選択なし" },
    "덱 이름 또는 별칭": { ko: "덱 이름 또는 별칭", en: "Deck name or alias", ja: "デッキ名または別名" },
    "일치하는 덱이 없습니다.": { ko: "일치하는 덱이 없습니다.", en: "No matching decks.", ja: "一致するデッキがありません。" },
    선택하세요: { ko: "선택하세요", en: "Select...", ja: "選択してください" },
    "종료 방식": { ko: "종료 방식", en: "End Reason", ja: "決着方法" },
    "모드 상태": { ko: "모드 상태", en: "Standing", ja: "モード状態" },
    메모: { ko: "메모", en: "Note", ja: "メモ" },
    "메모 (선택)": {
        ko: "메모 (선택)",
        en: "Note (optional)",
        ja: "メモ (任意)",
    },
    "경기 전 점수": {
        ko: "경기 전 점수",
        en: "Points Before",
        ja: "対戦前ポイント",
    },
    "경기 후 점수": {
        ko: "경기 후 점수",
        en: "Points After",
        ja: "対戦後ポイント",
    },
    "점수 변동폭": {
        ko: "점수 변동폭",
        en: "Point Delta",
        ja: "ポイント増減",
    },
    "경기 전 레이팅": {
        ko: "경기 전 레이팅",
        en: "Rating Before",
        ja: "対戦前レート",
    },
    "경기 후 레이팅": {
        ko: "경기 후 레이팅",
        en: "Rating After",
        ja: "対戦後レート",
    },
    "레이팅 변동폭": {
        ko: "레이팅 변동폭",
        en: "Rating Delta",
        ja: "レート増減",
    },
    "경기 후: {after}": {
        ko: "경기 후: {after}",
        en: "After Match: {after}",
        ja: "対戦後: {after}",
    },
    "경기 전": { ko: "경기 전", en: "Before", ja: "対戦前" },
    "경기 전 티어": {
        ko: "경기 전 티어",
        en: "Tier Before",
        ja: "対戦前ティア",
    },
    "경기 전 단계": {
        ko: "경기 전 단계",
        en: "Division Before",
        ja: "対戦前ディビジョン",
    },
    "빠른 변동": {
        ko: "빠른 변동",
        en: "Quick Change",
        ja: "クイック変更",
    },
    "변동 없음": { ko: "변동 없음", en: "No Change", ja: "変動なし" },
    "한 단계 승급": {
        ko: "한 단계 승급",
        en: "Promote (+1)",
        ja: "1段階昇格",
    },
    "한 단계 강등": {
        ko: "한 단계 강등",
        en: "Demote (-1)",
        ja: "1段階降格",
    },
    "경기 후": { ko: "경기 후", en: "After", ja: "対戦後" },
    "경기 후 티어": {
        ko: "경기 후 티어",
        en: "Tier After",
        ja: "対戦後ティア",
    },
    "경기 후 단계": {
        ko: "경기 후 단계",
        en: "Division After",
        ja: "対戦後ディビジョン",
    },

    // 폼 검증·컨트롤러·API 메시지
    "내 덱 / 상대 덱을 후보에서 정확히 선택하세요": {
        ko: "내 덱 / 상대 덱을 후보에서 정확히 선택하세요",
        en: "Please select both My Deck and Opponent Deck from the list.",
        ja: "自分のデッキと相手のデッキを候補から選択してください。",
    },
    "이 모드는 더 이상 기록할 수 없습니다. 모드를 다시 선택하세요.": {
        ko: "이 모드는 더 이상 기록할 수 없습니다. 모드를 다시 선택하세요.",
        en: "This mode is unavailable. Select another mode.",
        ja: "このモードでは記録できません。モードを選び直してください。",
    },
    "모드를 선택하세요": {
        ko: "모드를 선택하세요",
        en: "Please select a mode.",
        ja: "モードを選択してください。",
    },
    "승/패를 선택하세요": {
        ko: "승/패를 선택하세요",
        en: "Please select Win or Loss.",
        ja: "勝敗を選択してください。",
    },
    "선택한 모드의 경기 문맥이 없습니다.": {
        ko: "선택한 모드의 경기 문맥이 없습니다.",
        en: "The selected mode has no play context.",
        ja: "選択したモードの対戦コンテキストがありません。",
    },
    "경기 전/후 점수를 입력하세요": {
        ko: "경기 전/후 점수를 입력하세요",
        en: "Please enter points before and after the match.",
        ja: "対戦前後のポイントを入力してください。",
    },
    "점수 변동폭을 입력하세요": {
        ko: "점수 변동폭을 입력하세요",
        en: "Please enter the point delta.",
        ja: "ポイント増減を入力してください。",
    },
    "경기 후 점수는 0 이상이어야 합니다.": {
        ko: "경기 후 점수는 0 이상이어야 합니다.",
        en: "Points after the match must be 0 or higher.",
        ja: "対戦後ポイントは0以上である必要があります。",
    },
    "경기 후 점수를 입력하세요": {
        ko: "경기 후 점수를 입력하세요",
        en: "Please enter the points after the match.",
        ja: "対戦後ポイントを入力してください。",
    },
    "경기 전/후 레이팅을 입력하세요": {
        ko: "경기 전/후 레이팅을 입력하세요",
        en: "Please enter the rating before and after the match.",
        ja: "対戦前後のレートを入力してください。",
    },
    "경기 전 레이팅을 입력하세요": {
        ko: "경기 전 레이팅을 입력하세요",
        en: "Please enter the rating before the match.",
        ja: "対戦前レートを入力してください。",
    },
    "레이팅 변동폭을 입력하세요": {
        ko: "레이팅 변동폭을 입력하세요",
        en: "Please enter the rating delta.",
        ja: "レート増減を入力してください。",
    },
    "경기 후 레이팅을 입력하세요": {
        ko: "경기 후 레이팅을 입력하세요",
        en: "Please enter the rating after the match.",
        ja: "対戦後レートを入力してください。",
    },
    "랭크를 선택하세요": {
        ko: "랭크를 선택하세요",
        en: "Please select a rank.",
        ja: "ランクを選択してください。",
    },
    "다른 기기에서 수정된 기록입니다.": {
        ko: "다른 기기에서 수정된 기록입니다.",
        en: "This record was modified on another device.",
        ja: "他の端末で変更された記録です。",
    },
    "저장 결과를 확인할 수 없습니다. 같은 요청으로 다시 확인하세요.": {
        ko: "저장 결과를 확인할 수 없습니다. 같은 요청으로 다시 확인하세요.",
        en: "Could not verify save result. Please retry with the same request.",
        ja: "保存結果を確認できませんでした。同じリクエストで再確認してください。",
    },
    "기록 화면을 불러오지 못했습니다.": {
        ko: "기록 화면을 불러오지 못했습니다.",
        en: "Failed to load the record screen.",
        ja: "記録画面を読み込めませんでした。",
    },
    "모드를 바꾸면 입력한 점수, 레이팅, 랭크가 초기화됩니다. 계속할까요?": {
        ko: "모드를 바꾸면 입력한 점수, 레이팅, 랭크가 초기화됩니다. 계속할까요?",
        en: "Changing modes will reset any score, rating or rank you entered. Continue?",
        ja: "モードを変更すると、入力したポイント、レート、ランクが初期化されます。続行しますか？",
    },
    "입력을 확인하세요.": {
        ko: "입력을 확인하세요.",
        en: "Please check your input.",
        ja: "入力内容を確認してください。",
    },
    "저장 결과를 확인하지 못했습니다. 같은 요청으로 다시 확인하세요. 확인 전 페이지를 닫지 마세요.":
        {
            ko: "저장 결과를 확인하지 못했습니다. 같은 요청으로 다시 확인하세요. 확인 전 페이지를 닫지 마세요.",
            en: "Could not verify the save result. Retry with the same request and do not close the page until confirmed.",
            ja: "保存結果を確認できませんでした。同じリクエストで再確認してください。確認前にページを閉じないでください。",
        },
    "기록 저장에 실패했습니다.": {
        ko: "기록 저장에 실패했습니다.",
        en: "Failed to save the record.",
        ja: "記録の保存に失敗しました。",
    },
    "기록을 저장했습니다.": {
        ko: "기록을 저장했습니다.",
        en: "Record saved.",
        ja: "記録を保存しました。",
    },
    "기록은 저장했습니다. 최신 상태 조회에 실패했습니다. 새로고침 후 다음 기록을 입력하세요.":
        {
            ko: "기록은 저장했습니다. 최신 상태 조회에 실패했습니다. 새로고침 후 다음 기록을 입력하세요.",
            en: "Record saved, but failed to fetch the latest state. Please refresh before entering the next match.",
            ja: "記録は保存されましたが最新状態の取得に失敗しました。更新してから次の記録を入力してください。",
        },
    "기록을 저장했습니다. 최신 상태 조회에 실패했습니다. 새로고침 후 다음 기록을 입력하세요.":
        {
            ko: "기록을 저장했습니다. 최신 상태 조회에 실패했습니다. 새로고침 후 다음 기록을 입력하세요.",
            en: "Record saved, but failed to fetch the latest state. Please refresh before entering the next match.",
            ja: "記録を保存しましたが最新状態の取得に失敗しました。更新してから次の記録を入力してください。",
        },
    "마지막 기록을 취소할까요?": {
        ko: "마지막 기록을 취소할까요?",
        en: "Undo the latest match?",
        ja: "最新の記録を取り消しますか？",
    },
    "경기 전 상태가 바뀌었습니다. 확인 후 다시 저장하세요.": {
        ko: "경기 전 상태가 바뀌었습니다. 확인 후 다시 저장하세요.",
        en: "The starting value changed. Review it and save again.",
        ja: "対戦前の値が変わりました。確認してから再度保存してください。",
    },
    "마지막 기록을 취소했습니다. 작성 중인 경기의 새 기준값을 확인하세요.": {
        ko: "마지막 기록을 취소했습니다. 작성 중인 경기의 새 기준값을 확인하세요.",
        en: "Latest match undone. Check the updated starting value in your draft.",
        ja: "最新の記録を取り消しました。入力中の対戦の新しい開始値を確認してください。",
    },
    "경기 전 상태를 확인하지 못해 저장하지 않았습니다. 다시 시도하세요.": {
        ko: "경기 전 상태를 확인하지 못해 저장하지 않았습니다. 다시 시도하세요.",
        en: "Couldn’t check the starting value. Nothing was saved. Please try again.",
        ja: "対戦前の値を確認できなかったため、保存しませんでした。もう一度お試しください。",
    },
    "저장하지 않은 수정 내용을 버릴까요?": {
        ko: "저장하지 않은 수정 내용을 버릴까요?",
        en: "Discard your unsaved edits?",
        ja: "未保存の変更を破棄しますか？",
    },
    "최신 기록에 수정 내용을 옮겼습니다. 확인 후 저장하세요.": {
        ko: "최신 기록에 수정 내용을 옮겼습니다. 확인 후 저장하세요.",
        en: "Your edits are now in the latest version. Review them before saving.",
        ja: "最新の記録に変更を反映しました。確認してから保存してください。",
    },
    "다른 기기에서 변경한 기록입니다. 아래 최신 기록과 작성 중인 내용을 비교하세요.": {
        ko: "다른 기기에서 변경한 기록입니다. 아래 최신 기록과 작성 중인 내용을 비교하세요.",
        en: "This match changed on another device. Compare the latest version below with your draft.",
        ja: "別の端末で記録が変更されました。以下の最新の記録と編集中の内容を比較してください。",
    },
    "수정 내용을 유지했습니다. 새로고침 후 최신 기록을 확인하세요. 삭제된 기록은 수정할 수 없습니다.": {
        ko: "수정 내용을 유지했습니다. 새로고침 후 최신 기록을 확인하세요. 삭제된 기록은 수정할 수 없습니다.",
        en: "Your edits are still here. Refresh to check the latest version. Deleted matches can’t be edited.",
        ja: "編集中の内容は残っています。更新して最新の記録を確認してください。削除された記録は編集できません。",
    },
    "내가 수정한 항목만 최신 기록에 옮기기": {
        ko: "내가 수정한 항목만 최신 기록에 옮기기",
        en: "Apply only my edits to the latest version",
        ja: "変更した項目だけを最新の記録に反映",
    },
    "최근 기록이 변경되어 취소하지 않았습니다. 다시 확인하세요.": {
        ko: "최근 기록이 변경되어 취소하지 않았습니다. 다시 확인하세요.",
        en: "The latest match changed. Nothing was removed. Please check again.",
        ja: "最新の記録が変更されたため、取り消しませんでした。もう一度確認してください。",
    },
    "취소할 기록이 없습니다.": {
        ko: "취소할 기록이 없습니다.",
        en: "No record to undo.",
        ja: "取り消せる記録がありません。",
    },
    "마지막 기록을 취소했습니다.": {
        ko: "마지막 기록을 취소했습니다.",
        en: "Last record undone.",
        ja: "直前の記録を取り消しました。",
    },
    "기록은 취소했습니다. 최신 상태를 새로고침하세요.": {
        ko: "기록은 취소했습니다. 최신 상태를 새로고침하세요.",
        en: "Record undone. Please refresh to load the latest state.",
        ja: "記録を取り消しました。最新状態を更新してください。",
    },
    "마지막 기록을 취소했습니다. 최신 상태 조회에 실패했습니다. 새로고침 후 다음 기록을 입력하세요.":
        {
            ko: "마지막 기록을 취소했습니다. 최신 상태 조회에 실패했습니다. 새로고침 후 다음 기록을 입력하세요.",
            en: "Last record undone, but failed to fetch the latest state. Please refresh before entering the next match.",
            ja: "直前の記録を取り消しましたが最新状態の取得に失敗しました。更新してから次の記録を入力してください。",
        },
    "마지막 기록 취소에 실패했습니다.": {
        ko: "마지막 기록 취소에 실패했습니다.",
        en: "Failed to undo the last record.",
        ja: "直前の記録の取り消しに失敗しました。",
    },
    "최신 기준값을 불러오면 상태 입력이 초기화됩니다. 계속할까요?": {
        ko: "최신 기준값을 불러오면 상태 입력이 초기화됩니다. 계속할까요?",
        en: "Loading the latest baseline will reset your current input. Continue?",
        ja: "最新の基準値を読み込むと入力内容が初期化されます。続行しますか？",
    },
    "최신 상태를 불러오지 못했습니다. 다시 시도하세요.": {
        ko: "최신 상태를 불러오지 못했습니다. 다시 시도하세요.",
        en: "Failed to load the latest state. Please try again.",
        ja: "最新状態を読み込めませんでした。もう一度お試しください。",
    },

    // 기록 화면 (RecordPage)
    "기록 화면을 불러오는 중...": {
        ko: "기록 화면을 불러오는 중...",
        en: "Loading record screen...",
        ja: "記録画面を読み込み中...",
    },
    "오늘 전적 {wins}승 {losses}패": {
        ko: "오늘 전적 {wins}승 {losses}패",
        en: "Today: {wins}W {losses}L",
        ja: "本日の戦績 {wins}勝 {losses}敗",
    },
    "오늘 전적을 확인하지 못했습니다.": {
        ko: "오늘 전적을 확인하지 못했습니다.",
        en: "Could not load today's record.",
        ja: "本日の戦績を確認できませんでした。",
    },
    "경기 모드": { ko: "경기 모드", en: "Game Mode", ja: "対戦モード" },
    "이번 듀얼의 결과를 기록하세요": {
        ko: "이번 듀얼의 결과를 기록하세요",
        en: "Record the result of this duel",
        ja: "今回のデュエル結果を記録してください",
    },
    "같은 요청 다시 확인": {
        ko: "같은 요청 다시 확인",
        en: "Verify Same Request",
        ja: "同じリクエストを再確認",
    },
    "마지막 기록 취소": {
        ko: "마지막 기록 취소",
        en: "Undo Last Record",
        ja: "直前の記録を取り消す",
    },

    // 기록 목록 화면 (HistoryPage)
    "기록 목록을 불러오지 못했습니다.": {
        ko: "기록 목록을 불러오지 못했습니다.",
        en: "Failed to load match history.",
        ja: "履歴を読み込めませんでした。",
    },
    "다른 기기의 변경이 있어 첫 페이지부터 다시 불러왔습니다.": {
        ko: "다른 기기의 변경이 있어 첫 페이지부터 다시 불러왔습니다.",
        en: "Reloaded from the first page due to changes from another device.",
        ja: "他の端末での変更があったため最初のページから再読み込みしました。",
    },
    "기록이 변경되었습니다. 최신 목록을 불러오지 못했으니 새로고침하세요.": {
        ko: "기록이 변경되었습니다. 최신 목록을 불러오지 못했으니 새로고침하세요.",
        en: "Records changed, and the latest list could not be loaded. Please refresh.",
        ja: "記録が変更されました。最新の履歴を読み込めなかったため更新してください。",
    },
    "다음 기록을 불러오지 못했습니다. 다시 시도하세요.": {
        ko: "다음 기록을 불러오지 못했습니다. 다시 시도하세요.",
        en: "Failed to load more records. Please try again.",
        ja: "次の記録を読み込めませんでした。もう一度お試しください。",
    },
    "기록을 수정했습니다.": {
        ko: "기록을 수정했습니다.",
        en: "Record updated.",
        ja: "記録を更新しました。",
    },
    "기록을 수정했습니다. 목록 갱신에 실패했습니다. 새로고침하세요.": {
        ko: "기록을 수정했습니다. 목록 갱신에 실패했습니다. 새로고침하세요.",
        en: "Record updated, but failed to refresh the list. Please refresh.",
        ja: "記録を更新しましたが一覧の更新に失敗しました。更新してください。",
    },
    "다른 기기에서 수정된 기록입니다. 새로고침 후 다시 수정하세요.": {
        ko: "다른 기기에서 수정된 기록입니다. 새로고침 후 다시 수정하세요.",
        en: "This record was modified on another device. Please refresh and try again.",
        ja: "他の端末で変更された記録です。更新してから再度編集してください。",
    },
    "기록 수정에 실패했습니다.": {
        ko: "기록 수정에 실패했습니다.",
        en: "Failed to update the record.",
        ja: "記録の更新に失敗しました。",
    },
    "이 기록을 삭제할까요?": {
        ko: "이 기록을 삭제할까요?",
        en: "Delete this record?",
        ja: "この記録を削除しますか？",
    },
    "기록을 삭제했습니다.": {
        ko: "기록을 삭제했습니다.",
        en: "Record deleted.",
        ja: "記録を削除しました。",
    },
    "기록을 삭제했습니다. 목록 갱신에 실패했습니다. 새로고침하세요.": {
        ko: "기록을 삭제했습니다. 목록 갱신에 실패했습니다. 새로고침하세요.",
        en: "Record deleted, but failed to refresh the list. Please refresh.",
        ja: "記録を削除しましたが一覧の更新に失敗しました。更新してください。",
    },
    "다른 기기에서 수정된 기록입니다. 새로고침 후 다시 확인하세요.": {
        ko: "다른 기기에서 수정된 기록입니다. 새로고침 후 다시 확인하세요.",
        en: "This record was modified on another device. Please refresh and check again.",
        ja: "他の端末で変更された記録です。更新してから再度確認してください。",
    },
    "기록 삭제에 실패했습니다.": {
        ko: "기록 삭제에 실패했습니다.",
        en: "Failed to delete the record.",
        ja: "記録の削除に失敗しました。",
    },
    "기록 목록을 불러오는 중...": {
        ko: "기록 목록을 불러오는 중...",
        en: "Loading match history...",
        ja: "履歴を読み込み中...",
    },
    "모드 필터": { ko: "모드 필터", en: "Mode Filter", ja: "モードフィルター" },
    "기록 수정": { ko: "기록 수정", en: "Edit Record", ja: "記録の編集" },
    "모드: {mode}": {
        ko: "모드: {mode}",
        en: "Mode: {mode}",
        ja: "モード: {mode}",
    },
    결과: { ko: "결과", en: "Result", ja: "結果" },
    "수정 저장": { ko: "수정 저장", en: "Save Changes", ja: "変更を保存" },
    "기록이 없습니다.": {
        ko: "기록이 없습니다.",
        en: "No records found.",
        ja: "記録がありません。",
    },
    시각: { ko: "시각", en: "Played At", ja: "日時" },
    모드: { ko: "모드", en: "Mode", ja: "モード" },
    진행: { ko: "진행", en: "Progress", ja: "進行" },
    "상태 변화": { ko: "상태 변화", en: "Standing Change", ja: "状態変化" },
    작업: { ko: "작업", en: "Actions", ja: "操作" },
    "더 보기": { ko: "더 보기", en: "Load More", ja: "さらに表示" },
    "{turns}턴": { ko: "{turns}턴", en: "{turns}T", ja: "{turns}ターン" },

    // 통계 화면 (StatsPage & SeriesChart)
    "통계를 불러오지 못했습니다.": {
        ko: "통계를 불러오지 못했습니다.",
        en: "Failed to load statistics.",
        ja: "統計を読み込めませんでした。",
    },
    "통계를 갱신하고 있습니다…": {
        ko: "통계를 갱신하고 있습니다…",
        en: "Refreshing statistics…",
        ja: "統計を更新しています…",
    },
    "최신 통계를 불러오지 못해 이전 결과를 표시합니다.": {
        ko: "최신 통계를 불러오지 못해 이전 결과를 표시합니다.",
        en: "Could not refresh statistics. Showing previous results.",
        ja: "統計を更新できなかったため、前回の結果を表示しています。",
    },
    "통계를 불러오는 중...": {
        ko: "통계를 불러오는 중...",
        en: "Loading statistics...",
        ja: "統計を読み込み中...",
    },
    승률: { ko: "승률", en: "Win Rate", ja: "勝率" },
    "선공 승률": {
        ko: "선공 승률",
        en: "Going First Win Rate",
        ja: "先攻勝率",
    },
    "후공 승률": {
        ko: "후공 승률",
        en: "Going Second Win Rate",
        ja: "後攻勝率",
    },
    "평균 턴": { ko: "평균 턴", en: "Avg. Turns", ja: "平均ターン" },
    시계열: { ko: "시계열", en: "Trend", ja: "推移" },
    "덱 매치업": { ko: "덱 매치업", en: "Deck Matchups", ja: "デッキ相性" },
    경기: { ko: "경기", en: "Games", ja: "試合" },
    "표시할 데이터가 부족합니다.": {
        ko: "표시할 데이터가 부족합니다.",
        en: "Not enough data to display chart.",
        ja: "表示するデータが不足しています。",
    },
    "시계열 차트: {summary}": {
        ko: "시계열 차트: {summary}",
        en: "Trend chart: {summary}",
        ja: "推移チャート: {summary}",
    },
    "{total}전 {wins}승 {losses}패": {
        ko: "{total}전 {wins}승 {losses}패",
        en: "{total}G {wins}W {losses}L",
        ja: "{total}戦 {wins}勝 {losses}敗",
    },

    // 설정 화면 (SettingsPage)
    "화면 및 접근성": {
        ko: "화면 및 접근성",
        en: "Display & Accessibility",
        ja: "表示とアクセシビリティ",
    },
    테마: { ko: "테마", en: "Theme", ja: "テーマ" },
    시스템: { ko: "시스템", en: "System", ja: "システム" },
    밝음: { ko: "밝음", en: "Light", ja: "ライト" },
    어두움: { ko: "어두움", en: "Dark", ja: "ダーク" },
    강조색: { ko: "강조색", en: "Accent Color", ja: "アクセントカラー" },
    파랑: { ko: "파랑", en: "Blue", ja: "ブルー" },
    인디고: { ko: "인디고", en: "Indigo", ja: "インディゴ" },
    청록: { ko: "청록", en: "Teal", ja: "ティール" },
    마젠타: { ko: "마젠타", en: "Magenta", ja: "マゼンタ" },
    호박: { ko: "호박", en: "Amber", ja: "アンバー" },
    "글자 크기": { ko: "글자 크기", en: "Font Size", ja: "文字サイズ" },
    "앱 설치": { ko: "앱 설치", en: "Install App", ja: "アプリのインストール" },
    "✓ 앱이 설치되어 독립 실행 모드로 동작 중입니다": {
        ko: "✓ 앱이 설치되어 독립 실행 모드로 동작 중입니다",
        en: "✓ App is installed and running in standalone mode",
        ja: "✓ アプリがインストールされ、スタンドアロンモードで動作中です",
    },
    "브라우저 주소창 없이 네이티브 앱 환경으로 실행 중입니다.": {
        ko: "브라우저 주소창 없이 네이티브 앱 환경으로 실행 중입니다.",
        en: "Running as an installed app without the browser address bar.",
        ja: "ブラウザのアドレスバーなしでアプリ環境として実行中です。",
    },
    "MDLogger를 홈 화면에 설치하여 브라우저 주소창 없이 빠르고 편리하게 사용할 수 있습니다.":
        {
            ko: "MDLogger를 홈 화면에 설치하여 브라우저 주소창 없이 빠르고 편리하게 사용할 수 있습니다.",
            en: "Install MDLogger on your home screen for quick, full-screen access.",
            ja: "MDLoggerをホーム画面にインストールして、アドレスバーなしで素早く便利に利用できます。",
        },
    "앱 설치하기": {
        ko: "앱 설치하기",
        en: "Install app",
        ja: "アプリをインストール",
    },
    "앱 설치 요청이 완료되었습니다.": {
        ko: "앱 설치 요청이 완료되었습니다.",
        en: "App installation request completed.",
        ja: "アプリのインストールリクエストが完了しました。",
    },
    "iPhone 또는 iPad에서 Safari의 공유 버튼을 누른 다음 ‘홈 화면에 추가’를 선택하세요.": {
        ko: "iPhone 또는 iPad에서 Safari의 공유 버튼을 누른 다음 ‘홈 화면에 추가’를 선택하세요.",
        en: "On iPhone or iPad, tap the Share button in Safari, then choose “Add to Home Screen”.",
        ja: "iPhoneまたはiPadのSafariで共有ボタンをタップし、「ホーム画面に追加」を選択してください。",
    },
    "브라우저 메뉴에서 ‘앱 설치’ 또는 ‘홈 화면에 추가’를 선택해 MDLogger를 설치하세요.": {
        ko: "브라우저 메뉴에서 ‘앱 설치’ 또는 ‘홈 화면에 추가’를 선택해 MDLogger를 설치하세요.",
        en: "To install MDLogger, open your browser menu and choose “Install app” or “Add to Home Screen”.",
        ja: "MDLoggerをインストールするには、ブラウザーのメニューから「アプリをインストール」または「ホーム画面に追加」を選択してください。",
    },
    "모드 목록을 불러오지 못했습니다.": {
        ko: "모드 목록을 불러오지 못했습니다.",
        en: "Failed to load mode list.",
        ja: "モード一覧を読み込めませんでした。",
    },
    "메모 사용": { ko: "메모 사용", en: "Enable Notes", ja: "メモを使用" },
    "끄면 새 경기의 메모 입력란을 숨깁니다. 기존 메모는 기록 수정 화면에서 확인할 수 있습니다.": {
        ko: "끄면 새 경기의 메모 입력란을 숨깁니다. 기존 메모는 기록 수정 화면에서 확인할 수 있습니다.",
        en: "Turn this off to hide the note field for new games. Existing notes remain available when you edit a game.",
        ja: "オフにすると新しい対戦のメモ入力欄を非表示にします。既存のメモは記録の編集画面で確認できます。",
    },
    "기본 모드": { ko: "기본 모드", en: "Default Mode", ja: "デフォルトモード" },
    "현재 목록에 없는 모드": {
        ko: "현재 목록에 없는 모드",
        en: "Mode not in the current list",
        ja: "現在の一覧にないモード",
    },
    "이전 모드 기억": {
        ko: "이전 모드 기억",
        en: "Remember Last Mode",
        ja: "前回のモードを記憶",
    },
    "점수/레이팅 입력 방식": {
        ko: "점수/레이팅 입력 방식",
        en: "Score/Rating Input Mode",
        ja: "ポイント/レート入力方式",
    },
    "변동폭 입력": {
        ko: "변동폭 입력",
        en: "Delta Input",
        ja: "増減値入力",
    },
    "직접 입력": {
        ko: "직접 입력",
        en: "Direct Input",
        ja: "直接入力",
    },
    "설정 동기화": {
        ko: "설정 동기화",
        en: "Settings Sync",
        ja: "設定の同期",
    },
    "취향 설정(테마·강조색·메모·기본 모드·입력 방식)만 수동으로 업로드하거나 다운로드할 수 있습니다. 언어와 글자 크기는 이 브라우저에만 저장됩니다.":
        {
            ko: "취향 설정(테마·강조색·메모·기본 모드·입력 방식)만 수동으로 업로드하거나 다운로드할 수 있습니다. 언어와 글자 크기는 이 브라우저에만 저장됩니다.",
            en: "You can manually sync your theme, accent color, note visibility, default mode and input mode. Your language and font size are stored only in this browser.",
            ja: "テーマ、アクセントカラー、メモの表示、既定のモード、入力方式のみ手動で同期できます。言語と文字サイズはこのブラウザーにのみ保存されます。",
        },
    "업로드 중...": {
        ko: "업로드 중...",
        en: "Uploading...",
        ja: "アップロード中...",
    },
    "서버에 업로드": {
        ko: "서버에 업로드",
        en: "Upload to Server",
        ja: "サーバーにアップロード",
    },
    "다운로드 중...": {
        ko: "다운로드 중...",
        en: "Downloading...",
        ja: "ダウンロード中...",
    },
    "서버에서 다운로드": {
        ko: "서버에서 다운로드",
        en: "Download from Server",
        ja: "サーバーからダウンロード",
    },
    "설정을 서버에 업로드했습니다.": {
        ko: "설정을 서버에 업로드했습니다.",
        en: "Settings uploaded to server.",
        ja: "設定をサーバーにアップロードしました。",
    },
    "설정 업로드에 실패했습니다.": {
        ko: "설정 업로드에 실패했습니다.",
        en: "Failed to upload settings.",
        ja: "設定のアップロードに失敗しました。",
    },
    "서버에 저장된 설정이 없습니다.": {
        ko: "서버에 저장된 설정이 없습니다.",
        en: "No settings saved on the server.",
        ja: "サーバーに保存された設定がありません。",
    },
    "서버 설정을 불러왔습니다.": {
        ko: "서버 설정을 불러왔습니다.",
        en: "Loaded settings from server.",
        ja: "サーバー設定を読み込みました。",
    },
    "설정 다운로드에 실패했습니다.": {
        ko: "설정 다운로드에 실패했습니다.",
        en: "Failed to download settings.",
        ja: "設定のダウンロードに失敗しました。",
    },
    "계정 및 데이터": {
        ko: "계정 및 데이터",
        en: "Account & Data",
        ja: "アカウントとデータ",
    },
    "계정을 삭제하면 서버에 저장된 개인 경기 기록도 삭제됩니다. 듀얼 환경 분석용으로 이미 보관된 관측 데이터는 삭제되지 않습니다.": {
        ko: "계정을 삭제하면 서버에 저장된 개인 경기 기록도 삭제됩니다. 듀얼 환경 분석용으로 이미 보관된 관측 데이터는 삭제되지 않습니다.",
        en: "Deleting your account also deletes your personal match records on the server. Data already retained for analysis of the Duel environment is not deleted.",
        ja: "アカウントを削除すると、サーバーに保存されている個人の対戦記録も削除されます。デュエル環境の分析用にすでに保存されている観測データは削除されません。",
    },
    "내보내는 중...": {
        ko: "내보내는 중...",
        en: "Exporting...",
        ja: "エクスポート中...",
    },
    "계정 데이터 내보내기": {
        ko: "계정 데이터 내보내기",
        en: "Export Account Data",
        ja: "アカウントデータをエクスポート",
    },
    "계정 데이터를 내보냈습니다.": {
        ko: "계정 데이터를 내보냈습니다.",
        en: "Account data exported.",
        ja: "アカウントデータをエクスポートしました。",
    },
    "계정 데이터 내보내기에 실패했습니다.": {
        ko: "계정 데이터 내보내기에 실패했습니다.",
        en: "Failed to export account data.",
        ja: "アカウントデータのエクスポートに失敗しました。",
    },
    "모든 기기 로그아웃": {
        ko: "모든 기기 로그아웃",
        en: "Log Out All Devices",
        ja: "すべての端末からログアウト",
    },
    "모든 기기 로그아웃에 실패했습니다.": {
        ko: "모든 기기 로그아웃에 실패했습니다.",
        en: "Failed to log out from all devices.",
        ja: "すべての端末からのログアウトに失敗しました。",
    },
    로그아웃: { ko: "로그아웃", en: "Log Out", ja: "ログアウト" },
    "삭제 중...": { ko: "삭제 중...", en: "Deleting...", ja: "削除中..." },
    "계정 삭제": {
        ko: "계정 삭제",
        en: "Delete Account",
        ja: "アカウント削除",
    },
    "계정과 서버에 저장된 개인 경기 기록을 삭제합니다. 이 작업은 되돌릴 수 없습니다. 계속할까요?": {
        ko: "계정과 서버에 저장된 개인 경기 기록을 삭제합니다. 이 작업은 되돌릴 수 없습니다. 계속할까요?",
        en: "Delete your account and your personal match records on the server? This cannot be undone.",
        ja: "アカウントとサーバーに保存されている個人の対戦記録を削除します。この操作は元に戻せません。続行しますか？",
    },
    "계정 삭제에 실패했습니다.": {
        ko: "계정 삭제에 실패했습니다.",
        en: "Failed to delete account.",
        ja: "アカウントの削除に失敗しました。",
    },
    "설정 초기화": {
        ko: "설정 초기화",
        en: "Reset Settings",
        ja: "設定を初期化",
    },
    "앱 설정만 기본값으로 되돌립니다. 경기 기록과 계정은 변경되지 않습니다.": {
        ko: "앱 설정만 기본값으로 되돌립니다. 경기 기록과 계정은 변경되지 않습니다.",
        en: "Resets only app settings to defaults. Match records and account are unchanged.",
        ja: "アプリ設定のみを初期値に戻します。対戦記録とアカウントは変更されません。",
    },
    "앱 설정을 기본값으로 되돌릴까요? 기록과 계정은 유지됩니다.": {
        ko: "앱 설정을 기본값으로 되돌릴까요? 기록과 계정은 유지됩니다.",
        en: "Reset app settings to defaults? Your records and account will be kept.",
        ja: "アプリ設定を初期値に戻しますか？記録とアカウントは維持されます。",
    },
    "설정을 초기화했습니다.": {
        ko: "설정을 초기화했습니다.",
        en: "Settings reset to defaults.",
        ja: "設定を初期化しました。",
    },
    "서비스 정보 및 법률 정책": {
        ko: "서비스 정보 및 법률 정책",
        en: "Service Info & Legal Policies",
        ja: "サービス情報と法的ポリシー",
    },
    "MDLogger는 GPL-3.0-or-later 라이선스로 배포되는 오픈소스 소프트웨어입니다.":
        {
            ko: "MDLogger는 GPL-3.0-or-later 라이선스로 배포되는 오픈소스 소프트웨어입니다.",
            en: "MDLogger is open-source software distributed under the GPL-3.0-or-later license.",
            ja: "MDLoggerはGPL-3.0-or-laterライセンスで配布されるオープンソースソフトウェアです。",
        },
    "웹 버전: {version}": {
        ko: "웹 버전: {version}",
        en: "Web Version: {version}",
        ja: "Webバージョン: {version}",
    },

    // 약관·개인정보 처리방침 페이지 내비게이션
    "← 서비스로 돌아가기": {
        ko: "← 서비스로 돌아가기",
        en: "← Back to App",
        ja: "← サービスに戻る",
    },
    "서비스 이용약관 보기": {
        ko: "서비스 이용약관 보기",
        en: "View Terms of Service",
        ja: "サービス利用規約を見る",
    },
    "개인정보 처리방침 보기": {
        ko: "개인정보 처리방침 보기",
        en: "View Privacy Policy",
        ja: "プライバシーポリシーを見る",
    },
    홈으로: { ko: "홈으로", en: "Home", ja: "ホームへ" },
};

const PLACEHOLDER_PATTERN = /\{([a-zA-Z_][a-zA-Z0-9_]*)\}/g;

export function extractPlaceholders(template: string): Set<string> {
    const names = new Set<string>();
    for (const match of template.matchAll(PLACEHOLDER_PATTERN)) {
        if (match[1]) {
            names.add(match[1]);
        }
    }
    return names;
}

function formatPlaceholders(
    template: string,
    params?: Readonly<Record<string, string | number>>,
): string | null {
    const placeholders = extractPlaceholders(template);
    if (!params) {
        return placeholders.size === 0 ? template : null;
    }
    let missing = false;
    const formatted = template.replace(
        PLACEHOLDER_PATTERN,
        (_full, name: string) => {
            if (!(name in params)) {
                missing = true;
                return `{${name}}`;
            }
            return String(params[name]);
        },
    );
    return missing ? null : formatted;
}

/** 한국어 원문 키를 활성 언어로 번역한다. 누락·오류 시 한국어 원문으로 폴백한다. */
export function translateMessage(
    sourceText: string,
    language: UiLanguage | string | undefined = "ko",
    params?: Readonly<Record<string, string | number>>,
): string {
    if (!sourceText) {
        return "";
    }
    const lang = parseUiLanguage(language);
    const entry = MESSAGE_CATALOG[sourceText];
    const candidate = entry?.[lang]?.trim() || entry?.ko || sourceText;
    const formatted = formatPlaceholders(candidate, params);
    if (formatted !== null) {
        return formatted;
    }
    return formatPlaceholders(sourceText, params) ?? sourceText;
}

function lookupDomain(
    table: Readonly<Record<string, MessageEntry>>,
    code: string | null | undefined,
    language: UiLanguage | string | undefined = "ko",
    fallback = "—",
): string {
    if (code === null || code === undefined) {
        return fallback;
    }
    const lang = parseUiLanguage(language);
    const entry = table[code];
    if (!entry) {
        return code;
    }
    return entry[lang]?.trim() || entry.ko || code;
}

export function resultLabel(
    code: string | null | undefined,
    language: UiLanguage | string | undefined = "ko",
): string {
    return lookupDomain(RESULT_TRANSLATIONS, code, language);
}

export function turnOrderLabel(
    code: string | null | undefined,
    language: UiLanguage | string | undefined = "ko",
): string {
    return lookupDomain(TURN_ORDER_TRANSLATIONS, code, language);
}

export function endReasonLabel(
    code: string | null | undefined,
    language: UiLanguage | string | undefined = "ko",
): string {
    return lookupDomain(END_REASON_TRANSLATIONS, code, language);
}

export function rankTierLabel(
    code: string | null | undefined,
    language: UiLanguage | string | undefined = "ko",
): string {
    return lookupDomain(RANK_TIER_TRANSLATIONS, code, language);
}
