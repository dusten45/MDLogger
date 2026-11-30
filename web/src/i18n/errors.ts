import type { UiLanguage } from "../settings/webSettings";
import { translateMessage } from "./messages";

type Copy = Readonly<Record<UiLanguage, string>>;

const FALLBACKS = {
    signIn: {
        ko: "로그인하지 못했습니다. 잠시 후 다시 시도해 주세요.",
        en: "Could not sign in. Please try again in a moment.",
        ja: "ログインできませんでした。しばらくしてからもう一度お試しください。",
    },
    signUp: {
        ko: "회원가입을 완료하지 못했습니다. 잠시 후 다시 시도해 주세요.",
        en: "Could not complete sign-up. Please try again in a moment.",
        ja: "新規登録を完了できませんでした。しばらくしてからもう一度お試しください。",
    },
    requestPasswordReset: {
        ko: "비밀번호 재설정 링크를 보내지 못했습니다. 잠시 후 다시 시도해 주세요.",
        en: "Could not send the password reset link. Please try again in a moment.",
        ja: "パスワード再設定リンクを送信できませんでした。しばらくしてからもう一度お試しください。",
    },
    updatePassword: {
        ko: "비밀번호를 변경하지 못했습니다. 잠시 후 다시 시도해 주세요.",
        en: "Could not update your password. Please try again in a moment.",
        ja: "パスワードを変更できませんでした。しばらくしてからもう一度お試しください。",
    },
    verifyEmail: {
        ko: "이메일 인증을 완료하지 못했습니다. 가입할 때 받은 최신 인증 링크를 다시 열어 주세요.",
        en: "Could not verify your email. Try opening the latest verification link from sign-up.",
        ja: "メールアドレスを確認できませんでした。新規登録時に届いた最新の確認リンクを開き直してください。",
    },
    openRecoveryLink: {
        ko: "재설정 링크를 확인하지 못했습니다. 새 링크를 요청하고 같은 브라우저에서 열어 주세요.",
        en: "Could not open the password reset link. Request a new link and open it in this browser.",
        ja: "パスワード再設定リンクを確認できませんでした。新しいリンクをリクエストし、このブラウザーで開いてください。",
    },
    createGame: "기록 저장에 실패했습니다.",
    confirmGameSave: "저장 결과를 확인하지 못했습니다. 같은 요청으로 다시 확인하세요. 확인 전 페이지를 닫지 마세요.",
    updateGame: "기록 수정에 실패했습니다.",
    deleteGame: "기록 삭제에 실패했습니다.",
    undoGame: {
        ko: "마지막 기록을 취소하지 못했습니다. 새로고침한 뒤 다시 시도해 주세요.",
        en: "Could not undo the last record. Refresh before trying again.",
        ja: "最後の記録を取り消せませんでした。最新の状態に更新してからもう一度お試しください。",
    },
    exportAccount: "계정 데이터 내보내기에 실패했습니다.",
    revokeSessions: "모든 기기 로그아웃에 실패했습니다.",
    deleteAccount: "계정 삭제에 실패했습니다.",
    signOut: {
        ko: "로그아웃하지 못했습니다. 잠시 후 다시 시도해 주세요.",
        en: "Could not sign out. Please try again in a moment.",
        ja: "ログアウトできませんでした。しばらくしてからもう一度お試しください。",
    },
    uploadSettings: "설정 업로드에 실패했습니다.",
    downloadSettings: "설정 다운로드에 실패했습니다.",
} satisfies Record<string, Copy | string>;

const DETAILS = {
    invalidCredentials: {
        ko: "이메일 또는 비밀번호가 올바르지 않습니다. 입력한 내용을 확인해 주세요.",
        en: "The email address or password is incorrect. Please check what you entered.",
        ja: "メールアドレスまたはパスワードが正しくありません。入力内容をご確認ください。",
    },
    emailNotConfirmed: {
        ko: "아직 이메일 인증이 완료되지 않았습니다. 받은 편지함이나 스팸함에서 인증 링크를 찾아 열어 주세요.",
        en: "Your email isn't verified yet. Check your inbox or spam folder and open the verification link.",
        ja: "メールアドレスが未確認です。受信トレイや迷惑メールフォルダーに届いた確認リンクを開いてください。",
    },
    emailAlreadyRegistered: {
        ko: "이미 가입한 이메일입니다. 로그인하거나 비밀번호를 재설정해 주세요.",
        en: "This email address is already registered. Sign in or reset your password.",
        ja: "このメールアドレスはすでに登録されています。ログインするか、パスワードを再設定してください。",
    },
    invalidEmail: {
        ko: "이 이메일 주소는 사용할 수 없습니다. 주소를 확인해 주세요.",
        en: "This email address cannot be used. Please check the address you entered.",
        ja: "このメールアドレスは使用できません。入力したアドレスをご確認ください。",
    },
    weakPassword: {
        ko: "보안 기준을 충족하지 않는 비밀번호입니다. 더 길고 다른 곳에서 사용하지 않는 비밀번호를 입력해 주세요.",
        en: "This password doesn't meet the security requirements. Choose a stronger, longer password you don't use elsewhere.",
        ja: "パスワードがセキュリティ要件を満たしていません。ほかで使用していない、より長く強力なパスワードを選んでください。",
    },
    samePassword: {
        ko: "현재 비밀번호와 다른 새 비밀번호를 입력해 주세요.",
        en: "Choose a new password that is different from your current password.",
        ja: "現在のパスワードとは異なる新しいパスワードを入力してください。",
    },
    signupDisabled: {
        ko: "현재 회원가입이 가능하지 않습니다. 나중에 다시 시도해 주세요.",
        en: "Sign-up is currently unavailable. Please try again later.",
        ja: "現在は新規登録できません。時間をおいてもう一度お試しください。",
    },
    verificationLinkExpired: {
        ko: "인증 링크가 만료되었거나 이미 사용되었습니다. 인증을 완료했다면 로그인해 주세요.",
        en: "The verification link has expired or already been used. If you already verified your email, sign in.",
        ja: "確認リンクの有効期限が切れているか、すでに使用されています。メールアドレスを確認済みの場合はログインしてください。",
    },
    recoveryLinkExpired: {
        ko: "비밀번호 재설정 링크가 만료되었거나 더 이상 유효하지 않습니다. 새 재설정 링크를 요청해 주세요.",
        en: "This password reset link is expired or no longer valid. Request a new reset link.",
        ja: "パスワード再設定リンクの有効期限が切れているか、無効です。新しい再設定リンクをリクエストしてください。",
    },
    emailRateLimit: {
        ko: "이메일 발송 요청이 너무 많습니다. 기존 이메일을 확인하고 잠시 후 다시 시도해 주세요.",
        en: "Too many email requests. Check for messages already sent and wait a while before trying again.",
        ja: "メールの送信リクエストが多すぎます。すでに届いたメールを確認し、しばらくしてからもう一度お試しください。",
    },
    rateLimit: {
        ko: "요청이 너무 많습니다. 잠시 기다린 뒤 다시 시도해 주세요.",
        en: "Too many requests. Please wait a while before trying again.",
        ja: "リクエストが多すぎます。しばらくしてからもう一度お試しください。",
    },
    network: {
        ko: "서버에 연결하지 못했습니다. 인터넷 연결을 확인한 뒤 다시 시도해 주세요.",
        en: "Could not reach the server. Check your internet connection before trying again.",
        ja: "サーバーに接続できませんでした。インターネット接続を確認してからもう一度お試しください。",
    },
    timeout: {
        ko: "서버 응답이 지연되었습니다. 잠시 후 다시 시도해 주세요.",
        en: "The server took too long to respond. Please try again in a moment.",
        ja: "サーバーの応答に時間がかかりすぎました。しばらくしてからもう一度お試しください。",
    },
    signInRequired: {
        ko: "로그인 상태를 확인할 수 없습니다. 다시 로그인해 주세요.",
        en: "Could not verify your session. Please sign in again.",
        ja: "ログイン状態を確認できませんでした。もう一度ログインしてください。",
    },
    forbidden: {
        ko: "현재 계정에는 이 작업을 수행할 권한이 없습니다.",
        en: "Your current account does not have permission to do this.",
        ja: "現在のアカウントにはこの操作を行う権限がありません。",
    },
    gameRejected: {
        ko: "서버가 기록 변경을 거부했습니다. 최신 목록과 입력 내용을 확인한 뒤 다시 시도해 주세요.",
        en: "The server rejected the record change. Refresh, check the record details, and try again.",
        ja: "サーバーが記録の変更を受け付けませんでした。最新の一覧と入力内容を確認してからもう一度お試しください。",
    },
    gameUnconfirmed: {
        ko: "기록 변경 결과를 확인하지 못했습니다. 새로고침하여 기록을 확인한 뒤 다시 시도해 주세요.",
        en: "Could not confirm the record change. Refresh and check the record before trying again.",
        ja: "記録の変更結果を確認できませんでした。最新の記録を確認してからもう一度お試しください。",
    },
} satisfies Record<string, Copy>;

export type ErrorOperation = keyof typeof FALLBACKS;
type Reason = keyof typeof DETAILS | "conflict" | "fallback";

export interface OperationError {
    readonly operation: ErrorOperation;
    readonly reason: Reason;
}

type ErrorMetadata = {
    code?: unknown;
    name?: unknown;
    status?: unknown;
    context?: { status?: unknown };
};

function errorReason(operation: ErrorOperation, error: ErrorMetadata): Reason {
    const { code, name } = error;
    // Edge Functions attach the HTTP response to `context`; RPC and Auth use `status`.
    const status = error.status ?? (name === "FunctionsHttpError" ? error.context?.status : undefined);
    if (code === "over_email_send_rate_limit") return "emailRateLimit";
    if (status === 429 || code === "over_request_rate_limit") return "rateLimit";
    if (status === 408 || code === "request_timeout") return "timeout";
    if (status === 0 || name === "AuthRetryableFetchError" || name === "FunctionsFetchError" || name === "FunctionsRelayError") {
        return "network";
    }

    switch (code) {
        case "invalid_credentials": return "invalidCredentials";
        case "email_not_confirmed": return "emailNotConfirmed";
        case "email_exists":
        case "user_already_exists": return "emailAlreadyRegistered";
        case "email_address_invalid":
        case "email_address_not_authorized": return "invalidEmail";
        case "weak_password": return "weakPassword";
        case "same_password": return "samePassword";
        case "signup_disabled":
        case "email_provider_disabled": return "signupDisabled";
        case "otp_expired":
        case "flow_state_expired":
        case "flow_state_not_found":
            return operation === "openRecoveryLink" || operation === "updatePassword"
                ? "recoveryLinkExpired" : "verificationLinkExpired";
        case "game_conflict": return "conflict";
        case "game_mutation_unconfirmed": return "gameUnconfirmed";
    }

    if (status === 401 || code === "bad_jwt" || code === "session_expired" || code === "session_not_found"
        || code === "reauthentication_needed" || code === "PGRST301" || code === "PGRST303"
        || (typeof code === "string" && /^28[A-Z0-9]{3}$/.test(code)) || name === "AuthSessionMissingError") {
        if (operation === "updatePassword" || operation === "openRecoveryLink") return "recoveryLinkExpired";
        if (operation !== "signIn" && operation !== "signUp" && operation !== "requestPasswordReset"
            && operation !== "verifyEmail") return "signInRequired";
    }

    if (code === "42501" || status === 403) return "forbidden";
    if ((operation === "createGame" || operation === "updateGame" || operation === "deleteGame" || operation === "undoGame")
        && typeof code === "string" && /^(22|23)/.test(code)) return "gameRejected";
    return "fallback";
}

export function classifyOperationError(operation: ErrorOperation, error: unknown): OperationError {
    const metadata = typeof error === "object" && error !== null ? error as ErrorMetadata : {};
    return { operation, reason: errorReason(operation, metadata) };
}

export function formatOperationError({ operation, reason }: OperationError, language: UiLanguage): string {
    const copy = FALLBACKS[operation];
    const fallback = typeof copy === "string" ? translateMessage(copy, language) : copy[language];
    const transient = reason === "network" || reason === "rateLimit" || reason === "timeout";
    // Transport advice must not replace the instruction to retry the exact same create request.
    if (operation === "confirmGameSave") {
        return transient ? `${DETAILS[reason][language]} ${fallback}` : fallback;
    }
    if (operation === "undoGame" && transient) return `${DETAILS[reason][language]} ${fallback}`;
    if (reason === "fallback") return fallback;
    if (reason === "conflict") {
        return translateMessage(
            operation === "updateGame"
                ? "다른 기기에서 수정된 기록입니다. 새로고침 후 다시 수정하세요."
                : "다른 기기에서 수정된 기록입니다. 새로고침 후 다시 확인하세요.",
            language,
        );
    }
    return DETAILS[reason][language];
}

export function classifyAuthLinkError(
    operation: "verifyEmail" | "openRecoveryLink",
    search: string,
    hash: string,
): OperationError | null {
    for (const fragment of [search, hash.slice(1)]) {
        const params = new URLSearchParams(fragment);
        if (params.has("error_code") || params.has("error") || params.has("error_description")) {
            return classifyOperationError(operation, { code: params.get("error_code") });
        }
    }
    return null;
}
