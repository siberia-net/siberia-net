import { useEffect, type RefObject } from "react";
import { gsap } from "gsap";

export function useLandingScroll(root: RefObject<HTMLElement | null>) {
  useEffect(() => {
    const page = root.current;
    if (!page) return;

    const motion = gsap.matchMedia(page);
    motion.add({
      animate: "(prefers-reduced-motion: no-preference)",
      wide: "(min-width: 981px)",
    }, ({ conditions }) => {
      if (!conditions?.animate) return;
      const wide = conditions.wide;

      const scene = (section: Element) => gsap.timeline({
        defaults: { ease: "sine.out" },
        scrollTrigger: {
          trigger: section,
          start: "top 94%",
          end: "top 25%",
          scrub: wide ? .62 : .34,
        },
      });

      for (const spread of page.querySelectorAll(".industry-spread")) {
        scene(spread)
          .fromTo(spread.querySelector(".industry-camera"), { scale: wide ? 1.16 : 1.10, yPercent: 3 }, { scale: 1, yPercent: 0 }, 0)
          .fromTo(spread.querySelector(".industry-copy"), { y: wide ? 34 : 18 }, { y: 0 }, 0);
      }

      const gallery = page.querySelector("#gallery .section-head");
      if (gallery) {
        scene(gallery)
          .fromTo(gallery, { y: wide ? 30 : 16 }, { y: 0 }, 0)
          .fromTo(gallery, { "--gallery-line": 0.14 }, { "--gallery-line": 1 }, 0);
      }

      const visits = page.querySelector(".two-visits-grid");
      if (visits) {
        const [earlier, later] = visits.querySelectorAll("figure");
        scene(visits)
          .fromTo(earlier, { y: wide ? 60 : 22, rotation: wide ? -2.2 : 0 }, { y: 0, rotation: 0 }, 0);
        if (wide) {
          scene(visits).fromTo(later, { y: 20, rotation: 2.2 }, { y: 0, rotation: 0 }, 0);
        } else {
          scene(later).fromTo(later, { y: 22 }, { y: 0 }, 0);
        }
      }

      const proof = page.querySelector(".deliverables-proof");
      if (proof) {
        scene(proof)
          .fromTo(proof.querySelector(".deliverable-pdf"),
            { y: wide ? 68 : 24, rotationY: wide ? -7 : 0, transformPerspective: 1400, transformOrigin: "center center" },
            { y: 0, rotationY: 0 }, 0)
          .fromTo(proof.querySelector(".deliverable-table"), { y: wide ? 26 : 12 }, { y: 0 }, 0);
      }

      gsap.fromTo(page.querySelector(".landing-scroll-progress"), { scaleX: 0 }, {
        scaleX: 1,
        ease: "none",
        scrollTrigger: { trigger: page, start: "top top", end: "bottom bottom", scrub: true },
      });
    });

    return () => motion.revert();
  }, [root]);
}
