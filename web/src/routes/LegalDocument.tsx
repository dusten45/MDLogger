import { useEffect, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { useI18n } from "../i18n/useI18n";
import type { UiLanguage } from "../settings/webSettings";
import "./legal.css";

type Localized<T> = Readonly<Record<UiLanguage, T>>;
type LegalText = (translations: Localized<ReactNode>) => ReactNode;

const effectiveDate: Localized<string> = {
    ko: "2026년 8월 22일",
    en: "August 22, 2026",
    ja: "2026年8月22日",
};

const wordingRevisionDate: Localized<string> = {
    ko: "2026년 10월 26일",
    en: "October 26, 2026",
    ja: "2026年10月26日",
};

const revisionMeta: Localized<string> = {
    ko: `기존 시행일: ${effectiveDate.ko} · 문구 정비일: ${wordingRevisionDate.ko}`,
    en: `Original effective date: ${effectiveDate.en} · Wording revised: ${wordingRevisionDate.en}`,
    ja: `従来の施行日：${effectiveDate.ja} ／ 文言整理日：${wordingRevisionDate.ja}`,
};

export function LegalDocument({
    title,
    relatedPage,
    children,
}: {
    title: Localized<string>;
    relatedPage: "terms" | "privacy";
    children: (text: LegalText) => ReactNode;
}) {
    const { language, t } = useI18n();
    const heading = title[language];

    useEffect(() => {
        const previousTitle = document.title;
        const legalTitle = `${heading} | MDLogger`;
        document.title = legalTitle;
        return () => {
            if (document.title === legalTitle) {
                document.title = previousTitle;
            }
        };
    }, [heading]);

    return (
        <div className="legal-page" lang={language}>
            <header className="legal-header">
                <Link to="/" className="legal-nav-back">
                    {t("← 서비스로 돌아가기")}
                </Link>
                <h1 className="legal-title" id="legal-title">{heading}</h1>
                <p className="legal-meta">{revisionMeta[language]}</p>
            </header>

            <main className="legal-content" aria-labelledby="legal-title">
                {children((translations) => translations[language])}
                <footer className="legal-footer-links">
                    <Link to={`/${relatedPage}`}>
                        {t(relatedPage === "terms" ? "서비스 이용약관 보기" : "개인정보 처리방침 보기")}
                    </Link>
                    <Link to="/">{t("홈으로")}</Link>
                </footer>
            </main>
        </div>
    );
}

export function LegalRevisionNotice({
    text,
    includeHistory = false,
}: {
    text: LegalText;
    includeHistory?: boolean;
}) {
    return (
        <p>
            {text({
                ko: <>기존 시행일은 <strong>{effectiveDate.ko}</strong>입니다. <strong>{wordingRevisionDate.ko}</strong>에 현재 구현에 맞게 문구를 정비했습니다. 문구 정비일은 새 시행일이나 사전 공지·배포 완료를 뜻하지 않습니다.</>,
                en: <>The original effective date is <strong>{effectiveDate.en}</strong>. The wording was revised on <strong>{wordingRevisionDate.en}</strong> to reflect the current implementation. That revision date is not a new effective date and does not indicate that advance notice or distribution has been completed.</>,
                ja: <>従来の施行日は<strong>{effectiveDate.ja}</strong>です。<strong>{wordingRevisionDate.ja}</strong>に、現行の実装に合わせて文言を整理しました。文言整理日は、新たな施行日を示すものでも、事前告知や配布が完了したことを示すものでもありません。</>,
            })}
            {includeHistory && text({
                ko: " 문서 변경 이력은 저장소에서 확인할 수 있습니다.",
                en: " You can view this document's change history in the repository.",
                ja: "本書の変更履歴は、リポジトリで確認できます。",
            })}
        </p>
    );
}
