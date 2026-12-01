// 색상 계산 헬퍼 (데스크톱 `ui/theme.py`의 `_shade`/`_mix`와 동일한 알고리즘).

/** `#RRGGBB`의 각 채널을 `factor`배로 어둡게/밝게 만든다. */
export function shade(hex: string, factor: number): string {
  const value = hex.replace("#", "");
  if (value.length !== 6) {
    return hex;
  }
  const channel = (index: number): number =>
    Math.min(255, Math.round(parseInt(value.slice(index, index + 2), 16) * factor));
  return `#${toHex(channel(0))}${toHex(channel(2))}${toHex(channel(4))}`;
}

/** `foreground`를 `ratio` 비율로 `background`에 섞는다. */
export function mix(foreground: string, background: string, ratio: number): string {
  const fg = foreground.replace("#", "");
  const bg = background.replace("#", "");
  if (fg.length !== 6 || bg.length !== 6) {
    return foreground;
  }
  const channel = (index: number): number => {
    const f = parseInt(fg.slice(index, index + 2), 16);
    const b = parseInt(bg.slice(index, index + 2), 16);
    return Math.min(255, Math.round(f * ratio + b * (1 - ratio)));
  };
  return `#${toHex(channel(0))}${toHex(channel(2))}${toHex(channel(4))}`;
}

function toHex(channel: number): string {
  return channel.toString(16).padStart(2, "0");
}
