import { useCallback, useEffect, useMemo, useState } from "react";

export type QualitySetting = "auto" | "high" | "medium" | "low";
export type QualityLevel = "high" | "medium" | "low";

const KEY = "kardon:graphics";

export function supportsWebGL(): boolean {
  try {
    const canvas = document.createElement("canvas");
    return Boolean(
      window.WebGLRenderingContext &&
        (canvas.getContext("webgl2") || canvas.getContext("webgl")),
    );
  } catch {
    return false;
  }
}

function autoLevel(): QualityLevel {
  if (typeof window === "undefined") return "medium";
  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const cores = navigator.hardwareConcurrency || 4;
  const memory = (navigator as Navigator & { deviceMemory?: number }).deviceMemory || 8;
  const mobile = window.matchMedia("(max-width: 820px)").matches;
  if (reduced) return "low";
  if (mobile || cores <= 4 || memory <= 4) return "medium";
  return "high";
}

export function useGraphicsQuality() {
  const [setting, setSetting] = useState<QualitySetting>(() => {
    const saved = localStorage.getItem(KEY);
    return saved === "high" || saved === "medium" || saved === "low" || saved === "auto"
      ? saved
      : "auto";
  });
  const [degraded, setDegraded] = useState(false);
  const [webgl] = useState(() => supportsWebGL());

  useEffect(() => {
    localStorage.setItem(KEY, setting);
  }, [setting]);

  const level: QualityLevel = useMemo(() => {
    if (!webgl) return "low";
    if (setting !== "auto") return setting;
    if (degraded) return "low";
    return autoLevel();
  }, [setting, degraded, webgl]);

  const onSlowFrame = useCallback(() => {
    setDegraded((current) => (current ? current : true));
  }, []);

  return { setting, setSetting, level, webgl, onSlowFrame, degraded };
}
