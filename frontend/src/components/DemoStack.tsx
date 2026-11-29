import { DEMO, DEMO_IMAGES, type LayerMode } from "../lib/layers";

type Props = {
  active: LayerMode;
  sceneLive?: boolean;
};

export function DemoStack({ active, sceneLive = false }: Props) {
  return (
    <figure
      className={`demo-stack is-${active} ${sceneLive ? "is-live" : ""}`}
      aria-hidden={sceneLive || undefined}
    >
      <div className="demo-stack-frame">
        <img
          className="demo-layer layer-original"
          src={DEMO_IMAGES.original}
          alt="Демонстрационный кадр лесного пожара с дымом"
          loading="eager"
          fetchPriority="high"
          decoding="async"
          width={1280}
          height={960}
        />
        {active !== "original" && (
          <img
            className="demo-layer layer-frames"
            src={DEMO_IMAGES.frames}
            alt="Тот же кадр с рамкой дыма, найденной детектором"
            loading="eager"
            fetchPriority="high"
            decoding="async"
            width={1280}
            height={960}
          />
        )}
        {active === "vegetation" && (
          <img
            className="demo-layer layer-vegetation"
            src={DEMO_IMAGES.vegetation}
            alt="Слой растительности по RGB-индексам для того же кадра"
            loading="eager"
            decoding="async"
            width={1280}
            height={960}
          />
        )}
      </div>
      <figcaption>
        D-Fire · {DEMO.source.replace("D-Fire ", "")} · локальный прогон
      </figcaption>
    </figure>
  );
}
