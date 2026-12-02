import raw from "../data/gallery.json";

export type GalleryDetection = {
  class_name: string;
  confidence: number;
  x1: number;
  y1: number;
  x2: number;
  y2: number;
};

export type GalleryItem = {
  id: string;
  title: string;
  source: string;
  width: number;
  height: number;
  analysis_id: string;
  category: string;
  confidence: number;
  detections: GalleryDetection[];
  probabilities: Record<string, number>;
  vegetation: { fraction: number | null; status?: string };
  mask_available: boolean;
  frames_available: boolean;
  images: {
    original: string;
    frames?: string;
    vegetation?: string;
  };
};

const IMAGES: Record<string, GalleryItem["images"]> = {
  smoke: {
    original: "/media/gallery-smoke.webp",
    frames: "/media/gallery-smoke-annotated.webp",
    vegetation: "/media/gallery-smoke-mask.webp",
  },
  haze: {
    original: "/media/gallery-haze.webp",
    frames: "/media/gallery-haze-annotated.webp",
    vegetation: "/media/gallery-haze-mask.webp",
  },
  landscape: {
    original: "/media/gallery-landscape.webp",
    vegetation: "/media/gallery-landscape-mask.webp",
  },
};

const ORDER = ["smoke", "haze", "landscape"] as const;

export const GALLERY: GalleryItem[] = ORDER.map((id) => {
  const item = raw[id as keyof typeof raw] as Omit<GalleryItem, "images">;
  return { ...item, images: IMAGES[id] };
});

export function primaryDetection(item: GalleryItem): GalleryDetection | null {
  if (!item.detections.length) return null;
  return item.detections.reduce((best, next) =>
    next.confidence > best.confidence ? next : best,
  );
}

export const GALLERY_FRAME_ASPECT = 16 / 9;

export function detectionFocus(item: GalleryItem, detection: GalleryDetection) {
  const cx = (detection.x1 + detection.x2) / 2 / item.width;
  const cy = (detection.y1 + detection.y2) / 2 / item.height;
  const bw = (detection.x2 - detection.x1) / item.width;
  const bh = (detection.y2 - detection.y1) / item.height;
  const imageAspect = item.width / item.height;

  let contentW = 1;
  let contentH = 1;
  let offsetX = 0;
  let offsetY = 0;
  if (imageAspect > GALLERY_FRAME_ASPECT) {
    contentH = GALLERY_FRAME_ASPECT / imageAspect;
    offsetY = (1 - contentH) / 2;
  } else {
    contentW = imageAspect / GALLERY_FRAME_ASPECT;
    offsetX = (1 - contentW) / 2;
  }

  const zoom = Math.min(
    2.6,
    Math.max(1.55, Math.min(0.9 / (bw * contentW), 0.9 / (bh * contentH))),
  );

  return {
    originX: Math.min(92, Math.max(8, (offsetX + cx * contentW) * 100)),
    originY: Math.min(92, Math.max(8, (offsetY + cy * contentH) * 100)),
    zoom,
  };
}
