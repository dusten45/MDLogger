import { useI18n } from "../i18n/useI18n";
import "./UnofficialNotice.css";

export function UnofficialNotice() {
    const { t } = useI18n();
    return (
        <div
            className="unofficial-notice"
            role="note"
            aria-label={t("비공식 도구 및 권리 관계 안내")}
        >
            <p>{t("MDLogger는 Yu-Gi-Oh! MASTER DUEL을 위한 비공식 전적 기록 및 통계 도구이며, KONAMI 또는 관련 권리자와 제휴·후원·승인 관계가 없습니다. Yu-Gi-Oh! MASTER DUEL 및 관련 명칭, 표장, 게임 자산에 관한 권리는 각 권리자에게 있습니다.")}</p>
        </div>
    );
}
