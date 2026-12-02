import { useEffect, useRef, useState } from "react";
import { gsap } from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { GALLERY } from "../lib/gallery";
import type { LayerMode } from "../lib/layers";
import { LayerToggle } from "./LayerToggle";

const example = GALLERY.find((item) => item.id === "haze");
const PAUSES: Record<LayerMode, number> = { original: .07, frames: .5, vegetation: .93 };
const EXPLANATIONS: Record<LayerMode, string> = {
  original: "Классификатор оценивает весь снимок.",
  frames: "Детектор отметил область как дым. Этот кадр требует проверки человеком.",
  vegetation: "Маска оценивает растительность по цвету RGB.",
};

export function ResultStudy() {
  const [layer, setLayer] = useState<LayerMode>("original");
  const section = useRef<HTMLElement>(null);
  const surface = useRef<HTMLDivElement>(null);
  const motion = useRef<ScrollTrigger | null>(null);

  useEffect(() => {
    const chapter = section.current;
    const plate = surface.current;
    if (!chapter || !plate) return;
    const media = gsap.matchMedia();
    media.add("(min-width: 1000px) and (min-height: 700px) and (prefers-reduced-motion: no-preference)", () => {
      chapter.dataset.cinematic = "true";
      const smooth = (start: number, end: number, value: number) => {
        const t = gsap.utils.clamp(0, 1, (value - start) / (end - start));
        return t * t * (3 - 2 * t);
      };
      const playhead = { progress: 0 };
      const update = () => {
        const { progress } = playhead;
        const frames = smooth(.18, .43, progress);
        const mask = smooth(.56, .83, progress);
        const eased = smooth(0, 1, progress);
        const arc = Math.sin(eased * Math.PI);
        const turn = Math.sin(eased * 2 * Math.PI);
        plate.style.setProperty("--study-frame", String(frames * (1 - mask)));
        plate.style.setProperty("--study-mask", String(mask));
        plate.style.setProperty("--study-yaw", `${-15 * (1 - eased) + 15 * arc + 7 * turn}deg`);
        plate.style.setProperty("--study-pitch", `${10 * arc - 3 * turn}deg`);
        plate.style.setProperty("--study-scale", String(.93 + .07 * eased + .075 * arc));
        plate.style.setProperty("--study-light", `${8 + 84 * eased}%`);
        plate.style.setProperty("--study-glow", String(arc));
        setLayer(progress < .31 ? "original" : progress < .695 ? "frames" : "vegetation");
      };

      const tween = gsap.to(playhead, {
        progress: 1,
        ease: "none",
        onUpdate: update,
        scrollTrigger: {
          trigger: chapter,
          start: "top top+=98",
          end: "bottom bottom",
          scrub: .6,
        },
      });
      motion.current = tween.scrollTrigger ?? null;
      update();

      return () => {
        motion.current = null;
        delete chapter.dataset.cinematic;
        plate.removeAttribute("style");
      };
    });
    return () => media.revert();
  }, []);

  if (!example) return null;
  const selectLayer = (next: LayerMode) => {
    const trigger = motion.current;
    if (!trigger) {
      setLayer(next);
      return;
    }
    const position = trigger.start + (trigger.end - trigger.start) * PAUSES[next];
    window.scrollTo({ top: position, behavior: "smooth" });
  };

  return (
    <section className="scene-section shell study-chapter" id="matter" ref={section}>
      <div className="matter-grid study-stage">
        <div className="matter-copy">
          <h2 className="display display-xl">Как читать <em>результат</em></h2>
          <LayerToggle value={layer} onChange={selectLayer} label="Как читать разметку" />
          <p className="body-copy optical-explanation" aria-live="polite">{EXPLANATIONS[layer]}</p>
        </div>

        <figure className="study-example">
          <div className="study-print" ref={surface}>
            <img src={example.images.original} alt={example.title} loading="lazy" decoding="async" />
            {example.images.frames && <img className={`study-layer study-frames${layer === "frames" ? " is-visible" : ""}`} src={example.images.frames} alt="" loading="lazy" decoding="async" />}
            {example.images.vegetation && <img className={`study-layer study-mask${layer === "vegetation" ? " is-visible" : ""}`} src={example.images.vegetation} alt="" loading="lazy" decoding="async" />}
          </div>
          <figcaption>{example.source.replace(" PublicDataset", " · ")}</figcaption>
        </figure>
      </div>
    </section>
  );
}
