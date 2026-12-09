import { useEffect, useRef } from "react";

/** Лёгкое «магнитное» притяжение элемента к курсору. Отключается на touch. */
export function useMagnetic<T extends HTMLElement>(strength = 0.18) {
  const ref = useRef<T | null>(null);

  useEffect(() => {
    const element = ref.current;
    if (!element) return;
    if (window.matchMedia("(pointer: coarse)").matches) return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;

    let frame = 0;
    const move = (event: PointerEvent) => {
      if (event.pointerType !== "mouse") return;
      const rect = element.getBoundingClientRect();
      const dx = (event.clientX - (rect.left + rect.width / 2)) * strength;
      const dy = (event.clientY - (rect.top + rect.height / 2)) * strength;
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => {
        element.style.transform = `translate3d(${dx.toFixed(1)}px, ${dy.toFixed(1)}px, 0)`;
      });
    };
    const reset = () => {
      cancelAnimationFrame(frame);
      element.style.transform = "";
    };

    element.addEventListener("pointermove", move);
    element.addEventListener("pointerleave", reset);
    element.addEventListener("blur", reset);
    return () => {
      cancelAnimationFrame(frame);
      element.removeEventListener("pointermove", move);
      element.removeEventListener("pointerleave", reset);
      element.removeEventListener("blur", reset);
    };
  }, [strength]);

  return ref;
}

/**
 * Тёплое световое пятно и мелкое зерно поверх страницы.
 * Слой декоративный, не перехватывает события и отключается при reduced motion.
 */
export function ExperienceLayer() {
  const spot = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const element = spot.current;
    if (!element) return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    if (window.matchMedia("(pointer: coarse)").matches) return;

    let frame = 0;
    let x = window.innerWidth / 2;
    let y = window.innerHeight * 0.28;

    const place = () => {
      frame = 0;
      element.style.transform = `translate3d(${x - 280}px, ${y - 280}px, 0)`;
    };
    const move = (event: PointerEvent) => {
      if (event.pointerType !== "mouse") return;
      x = event.clientX;
      y = event.clientY;
      document.documentElement.style.setProperty("--pointer-x", (x / window.innerWidth).toFixed(4));
      document.documentElement.style.setProperty("--pointer-y", (y / window.innerHeight).toFixed(4));
      element.classList.add("is-visible");
      if (!frame) frame = requestAnimationFrame(place);
    };
    const leave = () => element.classList.remove("is-visible");

    window.addEventListener("pointermove", move, { passive: true });
    document.addEventListener("pointerleave", leave);
    window.addEventListener("blur", leave);
    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener("pointermove", move);
      document.removeEventListener("pointerleave", leave);
      window.removeEventListener("blur", leave);
    };
  }, []);

  return (
    <>
      <div ref={spot} className="ambient-spot" aria-hidden="true" />
      <div className="ambient-grain" aria-hidden="true" />
    </>
  );
}
