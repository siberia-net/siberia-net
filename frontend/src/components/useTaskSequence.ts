import { useEffect, useRef, type RefObject } from "react";
import { gsap } from "gsap";

const stops = [0, .49, 1];

export function useTaskSequence(section: RefObject<HTMLElement | null>, setActive: (index: number) => void) {
  const sequence = useRef<gsap.core.Timeline | null>(null);
  const jump = useRef<gsap.core.Tween | null>(null);

  useEffect(() => {
    const root = section.current;
    if (!root) return;

    const motion = gsap.matchMedia(root);
    motion.add("(prefers-reduced-motion: no-preference) and (min-height: 700px)", () => {
      root.classList.add("is-cinematic");
      const [smoke, vegetation, objects] = root.querySelectorAll(".task-sequence-shot");
      const glint = root.querySelector(".task-sequence-glint");
      const figure = root.querySelector<HTMLElement>(".task-figure");
      const frame = root.querySelector<HTMLElement>(".task-sequence-frame");
      if (!figure || !frame) return;
      const shot = (panel: Element) => panel.querySelector(".task-sequence-camera");
      const closed = "inset(0% 0% 0% 0% round 20px)";
      const measureWideShot = () => {
        const viewportWidth = document.documentElement.clientWidth;
        const bounds = figure.getBoundingClientRect();
        const frameHeight = frame.offsetHeight;
        const shortLayout = viewportWidth <= 980;
        const top = 78 + bounds.top - root.getBoundingClientRect().top;
        const width = viewportWidth - (shortLayout ? 12 : 20);
        const height = shortLayout
          ? Math.min(window.innerHeight - top - 28, frameHeight * 1.34)
          : window.innerHeight - 112;
        const center = shortLayout ? top + height / 2 : 84 + height / 2;
        const scale = Math.max(width / bounds.width, height / frameHeight);
        const x = (viewportWidth - bounds.width) / 2 - bounds.left;
        const y = center - top - frameHeight / 2;
        const cropX = Math.max(0, 50 * (1 - width / (bounds.width * scale)));
        const cropY = Math.max(0, 50 * (1 - height / (frameHeight * scale)));
        return { x, y, scale, clipPath: `inset(${cropY}% ${cropX}% ${cropY}% ${cropX}% round 8px)` };
      };
      let wideShot = measureWideShot();
      const timeline = gsap.timeline({
        defaults: { ease: "sine.inOut" },
        onUpdate() {
          const progress = this.progress();
          setActive(progress < .26 ? 0 : progress < .74 ? 1 : 2);
        },
        scrollTrigger: {
          trigger: root,
          start: "top 78px",
          end: () => `+=${Math.round(window.innerHeight * 1.55)}`,
          pin: true,
          scrub: .46,
          anticipatePin: 1,
          onRefresh: ({ animation, progress }) => {
            wideShot = measureWideShot();
            animation?.invalidate().progress(progress, true);
          },
        },
      });

      timeline
        .fromTo(shot(smoke), { scale: 1, yPercent: 0 }, { scale: 1.25, yPercent: -6, duration: .78 }, 0)
        .fromTo(vegetation, { clipPath: "inset(0 100% 0 0)" }, { clipPath: "inset(0 0% 0 0)", duration: .70 }, .18)
        .fromTo(shot(vegetation), { scale: 1.22, xPercent: 6 }, { scale: 1, xPercent: 0, duration: .90 }, .18)
        .fromTo(glint, { xPercent: 0 }, { xPercent: 100, duration: .70 }, .18)
        .fromTo(glint, { opacity: 0 }, { opacity: .8, duration: .16 }, .18)
        .fromTo(glint, { opacity: .8 }, { opacity: 0, duration: .16, immediateRender: false }, .72)
        .fromTo(frame, { x: 0, y: 0, scale: 1, clipPath: closed }, {
          x: () => wideShot.x, y: () => wideShot.y, scale: () => wideShot.scale,
          clipPath: () => wideShot.clipPath, duration: .52,
        }, .72)
        .fromTo(root, { "--task-wide": 0 }, { "--task-wide": .96, duration: .42 }, .75)
        .fromTo(figure.querySelector("figcaption"), { opacity: 1 }, { opacity: 0, duration: .32 }, .75)
        .fromTo(objects, { clipPath: "inset(0 0 0 100%)" }, { clipPath: "inset(0 0 0 0%)", duration: .72 }, 1.12)
        .fromTo(shot(objects), { scale: 1.31, xPercent: 11 }, { scale: 1, xPercent: 0, duration: .88 }, 1.12)
        .to(frame, { x: 0, y: 0, scale: 1, clipPath: closed, duration: .44 }, 1.56)
        .fromTo(root, { "--task-wide": .96 }, { "--task-wide": 0, duration: .38, immediateRender: false }, 1.59)
        .fromTo(figure.querySelector("figcaption"), { opacity: 0 }, { opacity: 1, duration: .26, immediateRender: false }, 1.73);
      sequence.current = timeline;

      return () => {
        sequence.current = null;
        jump.current?.kill();
        root.classList.remove("is-cinematic");
      };
    });

    return () => motion.revert();
  }, [section, setActive]);

  return (index: number) => {
    const timeline = sequence.current;
    const trigger = timeline?.scrollTrigger;
    if (!timeline || !trigger?.isActive) {
      timeline?.progress(stops[index]);
      setActive(index);
      return;
    }
    jump.current?.kill();
    jump.current = gsap.to(window, {
      duration: .55,
      ease: "sine.inOut",
      scrollTo: { y: trigger.start + (trigger.end - trigger.start) * stops[index], autoKill: true },
    });
  };
}
