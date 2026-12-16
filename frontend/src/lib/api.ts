type Detection = {
  class_name: string;
  confidence: number;
  x1: number;
  y1: number;
  x2: number;
  y2: number;
};

export type ReviewDecision = "confirm" | "error" | "defer";

export type Review = {
  analysis_id: string;
  finding_index: number;
  decision: ReviewDecision;
  note: string;
  updated_at: string;
};

type Reviews = Record<string, Review>;

export type Analysis = {
  analysis_id: string;
  created_at: string;
  source_id: string;
  image_path: string;
  image_sha256: string;
  width: number;
  height: number;
  category: string;
  confidence: number | null;
  status: string;
  model: {
    model_id: string;
    version: string;
    fingerprint: string;
    architecture: string;
    license: string;
    task: string;
    localization: string;
    threshold: number | null;
    runtime: string;
  };
  detections: Detection[];
  vegetation: Record<string, unknown>;
  quality: Record<string, unknown>;
  uncertainty: Record<string, unknown>;
  components: Record<string, unknown>;
  annotation_path: string | null;
  lat: number | null;
  lon: number | null;
  limitations: string[];
  warnings: string[];
  image_url?: string;
  thumb_url?: string;
  annotation_url?: string | null;
  mask_url?: string | null;
  pdf_url?: string;
  json_url?: string;
  degraded?: string;
  degraded_note?: string;
  reviews?: Reviews;
};

export type ArchiveItem = {
  analysis_id: string;
  created_at: string;
  source_id: string;
  category: string;
  confidence: number | null;
  status: string;
  image_url: string;
  thumb_url?: string;
  annotation_url: string | null;
  findings?: number;
  classes?: Record<string, number>;
};

export type Health = {
  ok: boolean;
  app: string;
  version: string;
  db: string;
  models_present: boolean;
  demo_available: boolean;
  objects_model_present?: boolean;
  objects_demo_available?: boolean;
  degraded?: string[];
};

export type Diagnostics = {
  app: { name: string; version: string; uptime_s: number; pid: number; data_dir: string };
  system: {
    count: number | null;
    platform: string;
    machine: string;
    python: string;
    percent?: number;
    memory_total_mb?: number;
    memory_available_mb?: number;
    memory_percent?: number;
  };
  gpu: { available: boolean; devices: Array<{ name: string; memory_total_mb: number; memory_used_mb: number; driver: string }>; source: string };
  disk: { path: string; total_gb?: number; free_gb?: number; used_percent?: number; low?: boolean; error?: string };
  database: {
    path: string;
    exists: boolean;
    size_mb?: number;
    quick_check?: string;
    analyses?: number;
    projects?: number;
    items?: number;
    items_by_status?: Record<string, number>;
    audit_entries?: number;
    error?: string;
  };
  models: { dir: string; present: string[]; missing: string[]; bytes_mb: number; objects_available: boolean; degraded: boolean };
  recovery: { jobs: Array<Record<string, unknown>>; interrupted: number };
  recent_errors: Array<{ line: string; context: string }>;
  backups: Array<{ name: string; size_mb: number; created_at: string }>;
  checked_at: string;
};

type ProjectStats = {
  photos: number;
  ready: number;
  waiting: number;
  errors: number;
  findings: number;
  reviewed: number;
  pending_review: number;
};

type SeriesItem = {
  id: string;
  series_id: string;
  series_name?: string;
  analysis_id: string | null;
  source_name: string;
  source_path: string;
  image_sha256: string;
  status: "pending" | "processing" | "ready" | "error";
  error: string;
  created_at: string;
  updated_at: string;
  job_id?: string;
  width?: number | null;
  height?: number | null;
  taken_at?: string;
  lat?: number | null;
  lon?: number | null;
  quality_json?: string;
  phash?: string;
  meta_json?: string;
  summary?: ArchiveItem | null;
  reviews?: Reviews;
};

export type Series = {
  id: string;
  project_id: string;
  name: string;
  captured_at: string;
  created_at: string;
  mode?: "objects" | "fire" | "vegetation";
  location?: string;
  source?: string;
  photos: number;
  ready: number;
  waiting: number;
  errors: number;
  items: SeriesItem[];
};

export type Project = {
  id: string;
  name: string;
  description: string;
  created_at: string;
  stats: ProjectStats;
  series_count: number;
  series: Series[];
  is_demo?: boolean;
  is_copy?: boolean;
};

export function lanHeaders(): Record<string, string> {
  try {
    const fromUrl = new URLSearchParams(window.location.search).get("lan_token");
    if (fromUrl) window.localStorage.setItem("kardon:lan-token", fromUrl);
    const token = fromUrl || window.localStorage.getItem("kardon:lan-token");
    return token ? { "X-Kardon-Token": token } : {};
  } catch {
    // storage can be blocked in private mode
    return {};
  }
}

let apiProfile: "real" | "demo" = "real";

/** Prefix local API URLs when an embedded demo module works against the isolated demo profile. */
export function apiUrl(url: string): string {
  if (!url || apiProfile !== "demo") return url;
  if (!url.startsWith("/api/")) return url;
  if (url.startsWith("/api/demo/")) return url;
  return `/api/demo/backend${url}`;
}

export async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers);
  for (const [key, value] of Object.entries(lanHeaders())) headers.set(key, value);
  const response = await fetch(apiUrl(url), { ...init, headers });
  if (!response.ok) {
    let message = `HTTP ${response.status}`;
    try {
      const body = (await response.json()) as { detail?: string; hint?: string; code?: string };
      if (body.detail) message = body.detail;
      if (body.hint) message = `${message} ${body.hint}`;
    } catch {
      // keep the status message
    }
    throw new Error(message);
  }
  return (await response.json()) as T;
}

export function getHealth(): Promise<Health> {
  return request<Health>("/api/health");
}

export function getAnalysis(id: string): Promise<Analysis> {
  return request<Analysis>(`/api/analysis/${encodeURIComponent(id)}`);
}

export function copyDemoProject(
  key: string,
  kind: "objects" | "vegetation" = "objects",
): Promise<Project & { is_copy: boolean }> {
  const prefix = kind === "vegetation" ? "/api/demo-project/vegetation" : "/api/demo-project";
  return request<Project & { is_copy: boolean }>(`${prefix}/copy`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ key }),
  });
}

export function selectModel(modelKey: string): Promise<{ selected: string; task: string }> {
  return request<{ selected: string; task: string }>("/api/models/select", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ model_key: modelKey }),
  });
}

export function saveReview(
  analysisId: string,
  index: number,
  decision: ReviewDecision,
  note = "",
): Promise<Review> {
  return request<Review>(`/api/analysis/${encodeURIComponent(analysisId)}/reviews`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ index, decision, note }),
  });
}

export function getProjectGeoJson(projectId: string): Promise<Record<string, unknown>> {
  return request<Record<string, unknown>>(`/api/projects/${encodeURIComponent(projectId)}/geojson`);
}

export function getProjectCoverage(projectId: string): Promise<{
  points: number;
  series: number;
  bbox: number[] | null;
  center?: number[];
}> {
  return request(`/api/projects/${encodeURIComponent(projectId)}/coverage`);
}

export function getMapPacks(): Promise<{ items: Array<Record<string, unknown>>; offline: boolean }> {
  return request("/api/map-packs");
}

export type TerrainModel = {
  id: string;
  name: string;
  filename: string;
  format: string;
  kind: "lidar" | "pointcloud" | "model" | string;
  size: number;
  sha256: string;
  imported_at: string;
  source: string;
  is_demo: boolean;
  points?: number | null;
  bbox?: { min: number[]; max: number[] } | null;
  has_preview?: boolean;
  las_version?: string;
  point_format?: number;
  has_faces?: boolean;
};

export type TerrainLibrary = {
  items: TerrainModel[];
  formats: string[];
  max_mb: number;
  max_points: number;
};

export function getTerrainModels(): Promise<TerrainLibrary> {
  return request<TerrainLibrary>("/api/terrain/models");
}

export function uploadTerrainModel(
  file: File,
  meta: { name?: string; source?: string },
  onProgress?: (percent: number) => void,
): Promise<TerrainModel> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", apiUrl("/api/terrain/models"));
    for (const [key, value] of Object.entries(lanHeaders())) xhr.setRequestHeader(key, value);
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) onProgress?.(Math.round((event.loaded / event.total) * 100));
    };
    xhr.onload = () => {
      let body: { detail?: string } & Partial<TerrainModel> = {};
      try {
        body = JSON.parse(xhr.responseText) as typeof body;
      } catch {
        // ответ не JSON — оставим статус
      }
      if (xhr.status >= 200 && xhr.status < 300) resolve(body as TerrainModel);
      else reject(new Error(body.detail || `HTTP ${xhr.status}`));
    };
    xhr.onerror = () => reject(new Error("Сеть недоступна: не удалось загрузить файл."));
    xhr.onabort = () => reject(new Error("Загрузка отменена."));
    const form = new FormData();
    form.append("file", file);
    if (meta.name) form.append("name", meta.name);
    if (meta.source) form.append("source", meta.source);
    xhr.send(form);
  });
}

export async function deleteTerrainModel(id: string): Promise<void> {
  await request(`/api/terrain/models/${encodeURIComponent(id)}`, { method: "DELETE" });
}

export async function fetchTerrainBinary(path: string): Promise<ArrayBuffer> {
  const response = await fetch(apiUrl(path), { headers: lanHeaders() });
  if (!response.ok) {
    let message = `HTTP ${response.status}`;
    try {
      const body = (await response.json()) as { detail?: string };
      if (body.detail) message = body.detail;
    } catch {
      // оставим статус
    }
    throw new Error(message);
  }
  return response.arrayBuffer();
}

export function setSeriesLocation(
  seriesId: string,
  lat: number | null,
  lon: number | null,
  location = "",
): Promise<unknown> {
  return request(`/api/series/${encodeURIComponent(seriesId)}/location`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ lat, lon, location }),
  });
}

// --- documents, hybrid search, interop, reports, models ----------------------

type DocumentPage = {
  page: number;
  text: string;
  engine: string;
  confidence: number | null;
  status: "text" | "pending" | "done" | "empty" | string;
  width: number;
  height: number;
};

export type KardonDocument = {
  id: string;
  title: string;
  filename: string;
  sha256: string;
  kind: "pdf" | "image" | string;
  pages: number;
  ocr_pages: number;
  text_chars: number;
  engine: string;
  meta: {
    fields?: Record<string, string[]>;
    pending_pages?: number;
    original?: string;
    organization?: string;
    [key: string]: unknown;
  };
  created_at: string;
  updated_at: string;
  content?: DocumentPage[];
  text?: string;
};

export function uploadDocument(file: File, title = "", ocr = false): Promise<KardonDocument> {
  const body = new FormData();
  body.append("file", file);
  body.append("title", title || file.name);
  body.append("ocr", ocr ? "true" : "false");
  return request("/api/documents", { method: "POST", body });
}

type ModelCatalogItem = {
  id: string;
  architecture: string;
  task: string;
  version?: string;
  file: string;
  exists: boolean;
  size_mb: number;
  license: string;
  runtime?: string;
  input_shape?: number[];
  integrity: string;
  sha256_expected?: string;
  sha256_actual?: string;
  vram_estimate_mb?: number;
  fits_gpu?: boolean;
  verified?: string;
  limitations?: string[];
};

export type ModelKit = {
  id: string;
  title: string;
  models: string[];
  total_mb: number;
  present: number;
  missing: string[];
  missing_mb: number;
  fits_gpu: boolean;
  fits_disk: boolean;
  recommended: boolean;
  total: number;
};

export type ModelCatalog = {
  models: ModelCatalogItem[];
  extra: Array<{ id: string; file: string; folder: string; size_mb: number; integrity?: string }>;
  hardware: { ram_mb?: number; gpu?: { name: string; vram_mb: number; free_mb: number } | null };
  checked_at?: string;
  counts: { tracked: number; present: number; ok: number; mismatch: number };
  system?: {
    ram_mb?: number | null;
    gpu?: { name: string; vram_mb: number; free_mb: number } | null;
    disk_free_gb?: number;
    models_dir?: string;
  };
  kits?: ModelKit[];
};

export type ModelJob = {
  model_id: string;
  state: string;
  downloaded?: number;
  total?: number;
  percent?: number;
  message?: string;
};

export function getModelCatalog(verify = false): Promise<ModelCatalog> {
  return request<ModelCatalog>(`/api/models/catalog${verify ? "?verify=true" : ""}`);
}

export function startModelDownload(modelId: string): Promise<ModelJob> {
  return request<ModelJob>("/api/models/download", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ model_id: modelId }),
  });
}

export function getModelDownload(modelId: string): Promise<ModelJob> {
  const path = modelId.split("/").map(encodeURIComponent).join("/");
  return request<ModelJob>(`/api/models/download/${path}`);
}

export function cancelModelDownload(modelId: string): Promise<ModelJob> {
  const path = modelId.split("/").map(encodeURIComponent).join("/");
  return request<ModelJob>(`/api/models/download/${path}`, { method: "DELETE" });
}

type SetupCheck = {
  id: string;
  label: string;
  ok: boolean;
  detail: string;
  required: boolean;
};

type SetupBundle = {
  ready: boolean;
  mode: "ready" | "wizard";
  pack: {
    ok: boolean;
    reason: string;
    manifest?: { pack_version?: string; generated_at?: string; total_bytes?: number; components?: number } | null;
    missing: string[];
    mismatches: string[];
    total_bytes: number;
    verified_bytes: number;
    models_dir?: string;
  };
  checks: SetupCheck[];
  system: {
    ram_mb?: number | null;
    gpu?: { name: string; vram_mb: number; free_mb: number } | null;
    provider: string;
    provider_label: string;
    provider_details: string[];
  };
  checked_at: string;
};

export type SetupState = {
  completed: boolean;
  skipped: boolean;
  completed_at: string;
  counts: { tracked: number; present: number; ok: number; mismatch: number };
  missing: number;
  needs_setup: boolean;
  mode?: "ready" | "wizard";
  bundle?: SetupBundle | null;
};

export type SetupResult = {
  completed: boolean;
  skipped: boolean;
  completed_at: string;
  needs_setup: boolean;
};

export function getSetupState(): Promise<SetupState> {
  return request<SetupState>("/api/setup/state");
}

export function completeSetup(skipped = false): Promise<SetupResult> {
  return request<SetupResult>("/api/setup/complete", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ skipped }),
  });
}

export type ImageryItem = {
  id: string;
  project_id: string;
  name: string;
  filename: string;
  format: string;
  media_type: string;
  size: number;
  sha256: string;
  width: number;
  height: number;
  bounds: number[] | null;
  source: string;
  imported_at: string;
  url: string;
};

export function getProjectImagery(projectId: string): Promise<{ items: ImageryItem[] }> {
  return request<{ items: ImageryItem[] }>(`/api/projects/${encodeURIComponent(projectId)}/imagery`);
}

export function uploadImagery(
  file: File,
  meta: { projectId: string; name?: string; bounds?: number[] | null; source?: string },
  onProgress?: (percent: number) => void,
): Promise<ImageryItem> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", apiUrl("/api/imagery"));
    for (const [key, value] of Object.entries(lanHeaders())) xhr.setRequestHeader(key, value);
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) onProgress?.(Math.round((event.loaded / event.total) * 100));
    };
    xhr.onload = () => {
      let body: { detail?: string } & Partial<ImageryItem> = {};
      try {
        body = JSON.parse(xhr.responseText) as typeof body;
      } catch {
        // ответ не JSON
      }
      if (xhr.status >= 200 && xhr.status < 300) resolve(body as ImageryItem);
      else reject(new Error(body.detail || `HTTP ${xhr.status}`));
    };
    xhr.onerror = () => reject(new Error("Сеть недоступна: не удалось загрузить снимок."));
    const form = new FormData();
    form.append("file", file);
    form.append("project_id", meta.projectId);
    if (meta.name) form.append("name", meta.name);
    if (meta.source) form.append("source", meta.source);
    if (meta.bounds && meta.bounds.length === 4) {
      form.append("south", String(meta.bounds[0]));
      form.append("west", String(meta.bounds[1]));
      form.append("north", String(meta.bounds[2]));
      form.append("east", String(meta.bounds[3]));
    }
    xhr.send(form);
  });
}

export function updateImagery(
  imageId: string,
  patch: { name?: string; bounds?: number[] | null },
): Promise<ImageryItem> {
  return request<ImageryItem>(`/api/imagery/${encodeURIComponent(imageId)}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(patch),
  });
}

export function deleteImagery(imageId: string): Promise<{ ok: boolean }> {
  return request<{ ok: boolean }>(`/api/imagery/${encodeURIComponent(imageId)}`, { method: "DELETE" });
}
