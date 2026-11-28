import { useState } from "react";

type Props = {
  before: string;
  after: string;
  altBefore: string;
  altAfter: string;
  beforeLabel?: string;
  afterLabel?: string;
  initial?: number;
};

export function CompareSlider({
  before,
  after,
  altBefore,
  altAfter,
  beforeLabel = "Оригинал",
  afterLabel = "Аннотация",
  initial = 52,
}: Props) {
  const [position, setPosition] = useState(initial);

  return (
    <div className="compare">
      <div className="compare-media">
        <img src={before} alt={altBefore} loading="lazy" decoding="async" />
        <div
          className="compare-after"
          style={{ clipPath: `inset(0 0 0 ${position}%)` }}
        >
          <img src={after} alt={altAfter} loading="lazy" decoding="async" />
        </div>
        {position > 1 && <span className="compare-label before">{beforeLabel}</span>}
        {position < 99 && <span className="compare-label after">{afterLabel}</span>}
        <span
          className="compare-handle"
          style={{ left: `clamp(8px, ${position}%, calc(100% - 8px))` }}
          aria-hidden="true"
        />
        <input
          className="compare-range"
          type="range"
          min="0"
          max="100"
          value={position}
          aria-label="Сравнить оригинал и обработанный кадр"
          aria-valuetext={`${position}%: ${beforeLabel} / ${afterLabel}`}
          onChange={(event) => setPosition(Number(event.target.value))}
        />
      </div>
    </div>
  );
}
