import { useRef } from "react";
import { LAYER_LABELS, type LayerMode } from "../lib/layers";

type Props = {
  value: LayerMode;
  onChange: (value: LayerMode) => void;
  label?: string;
  disabledModes?: LayerMode[];
};

const MODES: LayerMode[] = ["original", "frames", "vegetation"];

export function LayerToggle({ value, onChange, label = "Слои снимка", disabledModes = [] }: Props) {
  const refs = useRef<Array<HTMLButtonElement | null>>([]);

  const select = (index: number) => {
    let bounded = (index + MODES.length) % MODES.length;
    if (disabledModes.length >= MODES.length) return;
    while (disabledModes.includes(MODES[bounded])) {
      bounded = (bounded + 1) % MODES.length;
    }
    onChange(MODES[bounded]);
    refs.current[bounded]?.focus();
  };

  return (
    <div className="layer-toggle" role="tablist" aria-label={label}>
      {MODES.map((mode, index) => (
        <button
          key={mode}
          ref={(element) => {
            refs.current[index] = element;
          }}
          type="button"
          role="tab"
          aria-selected={value === mode}
          aria-disabled={disabledModes.includes(mode) || undefined}
          disabled={disabledModes.includes(mode)}
          tabIndex={value === mode ? 0 : -1}
          className={value === mode ? "is-active" : ""}
          onClick={() => onChange(mode)}
          onKeyDown={(event) => {
            if (event.key === "ArrowRight" || event.key === "ArrowDown") {
              event.preventDefault();
              select(index + 1);
            } else if (event.key === "ArrowLeft" || event.key === "ArrowUp") {
              event.preventDefault();
              select(index - 1);
            } else if (event.key === "Home") {
              event.preventDefault();
              select(0);
            } else if (event.key === "End") {
              event.preventDefault();
              select(MODES.length - 1);
            }
          }}
        >
          {LAYER_LABELS[mode]}
        </button>
      ))}
    </div>
  );
}
