import { useI18n } from "../i18n/useI18n";
import "./GitHubLink.css";

export function GitHubLink() {
    const { t } = useI18n();
    const label = t("MDLogger GitHub 저장소 (새 탭에서 열림)");
    return (
        <a
            className="github-link"
            href="https://github.com/dusten45/MDLogger"
            target="_blank"
            rel="noopener noreferrer"
            aria-label={label}
            title={label}
        >
            <img
                className="github-link__icon--light"
                src="/github-invertocat-black.svg"
                alt=""
                width="32"
                height="32"
            />
            <img
                className="github-link__icon--dark"
                src="/github-invertocat-white.svg"
                alt=""
                width="32"
                height="32"
            />
        </a>
    );
}
