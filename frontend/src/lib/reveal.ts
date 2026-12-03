import { flushSync } from "react-dom";

let active: ViewTransition | null = null;

export async function revealMedia(scene: "analysis" | "console", change: () => void) {
  if (!document.startViewTransition || window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    change();
    return;
  }

  active?.skipTransition();
  const { dataset } = document.documentElement;
  dataset.mediaReveal = scene;
  const transition = document.startViewTransition(() => {
    if (active === transition) flushSync(change);
  });
  active = transition;

  const clean = () => {
    if (active !== transition) return;
    active = null;
    delete dataset.mediaReveal;
  };
  void transition.ready.catch(() => undefined);
  void transition.finished.then(clean, clean);
  await transition.updateCallbackDone;
}
