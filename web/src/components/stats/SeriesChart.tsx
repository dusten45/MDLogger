// 경량 SVG 시계열 차트 (외부 차트 라이브러리 없음, spec §8.2).
// 색상만으로 의미를 전달하지 않고 첫/마지막 라벨과 접근성 요약을 함께 표시한다.

import { memo } from "react";
import { useI18n } from "../../i18n/useI18n";

export interface SeriesChartProps {
    values: number[];
    firstLabel: string;
    lastLabel: string;
    step?: boolean;
}

const WIDTH = 320;
const HEIGHT = 160;
const PADDING = 24;

export const SeriesChart = memo(function SeriesChart({ values, firstLabel, lastLabel, step = false }: SeriesChartProps) {
    const { t } = useI18n();
    if (values.length < 2) {
        return <p className="chart-empty">{t("표시할 데이터가 부족합니다.")}</p>;
    }

    let min = values[0], max = values[0];
    for (const value of values) {
        min = Math.min(min, value);
        max = Math.max(max, value);
    }
    const range = max - min || 1;

    const x = (index: number) =>
        PADDING + (index / (values.length - 1)) * (WIDTH - PADDING * 2);
    const y = (value: number) =>
        HEIGHT - PADDING - ((value - min) / range) * (HEIGHT - PADDING * 2);

    // Zero-length round strokes preserve every dot in a single SVG element.
    const dots: string[] = [];
    const path = values.map((value, index) => {
        const px = x(index).toFixed(2), py = y(value).toFixed(2);
        dots.push(`M${px} ${py}h0`);
        if (!index) return `M${px} ${py}`;
        return step ? `H${px}V${py}` : `L${px} ${py}`;
    }).join("");

    const summary = `${firstLabel} → ${lastLabel}`;

    return (
        <figure className="series-chart">
            <svg
                viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
                role="img"
                aria-label={t("시계열 차트: {summary}", { summary })}
                preserveAspectRatio="none"
            >
                <line
                    x1={PADDING}
                    y1={HEIGHT - PADDING}
                    x2={WIDTH - PADDING}
                    y2={HEIGHT - PADDING}
                    className="series-chart__axis"
                />
                <path d={path} className="series-chart__line" fill="none" />
                <path d={dots.join("")} className="series-chart__dots" fill="none" />
            </svg>
            <figcaption className="series-chart__caption">
                <span>{firstLabel}</span>
                <span>{lastLabel}</span>
            </figcaption>
        </figure>
    );
});
