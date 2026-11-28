import demo from "../data/demo.json";

export type LayerMode = "original" | "frames" | "vegetation";

export const DEMO = demo;

export const DEMO_IMAGES = {
  original: "/media/sample-smoke.webp",
  frames: "/media/sample-smoke-annotated.webp",
  vegetation: "/media/sample-smoke-mask.webp",
} as const;

export const LAYER_LABELS: Record<LayerMode, string> = {
  original: "Оригинал",
  frames: "Рамки",
  vegetation: "Растительность",
};
