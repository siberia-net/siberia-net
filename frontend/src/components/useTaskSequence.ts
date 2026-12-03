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
      const shot = (panel: Element) => panel.querySelector(".task-sequence-camera");
      const timeline = gsap.timeline({
        defaults: { ease: "sine.inOut" },
        onUpdate() {
          const progress = this.progress();
          setActive(progress < .26 ? 0 : progress < .74 ? 1 : 2);
        },
        scrollTrigger: {
          trigger: root,
          start: "top 78px",
          end: () => `+=${Math.round(window.innerHeight * 1.30)}`,
          pin: true,
          scrub: .46,
          anticipatePin: 1,
          invalidateOnRefresh: true,
        },
      });

      timeline
        .to(shot(smoke), { scale: 1.17, yPercent: -4, duration: .78 }, 0)
        .fromTo(vegetation, { clipPath: "inset(0 100% 0 0)" }, { clipPath: "inset(0 0% 0 0)", duration: .70 }, .18)
        .fromTo(shot(vegetation), { scale: 1.22, xPercent: 6 }, { scale: 1, xPercent: 0, duration: .90 }, .18)
        .fromTo(glint, { xPercent: 0 }, { xPercent: 100, duration: .70 }, .18)
        .fromTo(glint, { opacity: 0 }, { opacity: .8, duration: .16 }, .18)
        .to(glint, { opacity: 0, duration: .16 }, .72)
        .fromTo(objects, { clipPath: "inset(0 0 0 100%)" }, { clipPath: "inset(0 0 0 0%)", duration: .72 }, 1.12)
        .fromTo(shot(objects), { scale: 1.26, xPercent: 11 }, { scale: 1, xPercent: 0, duration: .88 }, 1.12);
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
