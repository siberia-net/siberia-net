export type Detection = {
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

export type Reviews = Record<string, Review>;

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

export type ArchiveResponse = {
  items: ArchiveItem[];
  total: number;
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

export type SearchResponse = {
  query: string;
  filters: Record<string, unknown>;
  frames: Array<{
    analysis_id: string;
    source_id: string;
    source_name?: string;
    project_id?: string;
    project_name?: string;
    series_id?: string;
    category: string;
    confidence: number | null;
    created_at: string;
    findings: number;
    thumb_url: string;
  }>;
  projects: Array<{ id: string; name: string; description: string; stats: Record<string, unknown> }>;
  templates: Array<{ id: string; name: string }>;
  documents?: Array<{
    doc_id: string;
    kind: string;
    title: string;
    project_id: string;
    url: string;
    updated_at: string;
    snippet: string;
    score: number;
  }>;
  total: number;
  note: string;
};

export type CullingItem = {
  id: string;
  analysis_id: string;
  source_name: string;
  status: string;
  decision: "keep" | "review" | "reject";
  flags: string[];
  duplicate_of: string | null;
  score: number | null;
  sharpness: number | null;
  mean: number | null;
  advice: string;
  thumb_url: string;
};

export type CullingResponse = {
  series_id: string;
  total: number;
  counts: { keep: number; review: number; reject: number };
  keep_ratio: number;
  items: CullingItem[];
  note: string;
};

export type CompareResponse = {
  analysis_id: string;
  source_id: string;
  thumb_url: string;
  runs: Array<{
    key: string;
    title: string;
    ok: boolean;
    ms?: number;
    category?: string;
    confidence?: number | null;
    detections?: Array<Record<string, unknown>>;
    model_id?: string;
    degraded?: string;
    reason?: string;
  }>;
  note: string;
};

export type ProjectStats = {
  photos: number;
  ready: number;
  waiting: number;
  errors: number;
  findings: number;
  reviewed: number;
  pending_review: number;
};

export type SeriesItem = {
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

export type SavedFilter = {
  id: string;
  project_id: string;
  name: string;
  payload: Record<string, string>;
  created_at: string;
};

export type ReportTemplate = {
  id: string;
  name: string;
  description: string;
  payload: {
    title?: string;
    sections?: string[];
    comparison?: boolean;
  };
};

export type ModelEntry = {
  key: string;
  task?: string;
  title: string;
  model_id: string;
  license: string;
  classes: string[];
  present: boolean;
  verified: boolean;
  runtime: string;
  device: string;
  threshold: number | null;
  latency_ms?: number | null;
  sha256?: string;
  note?: string;
};

export type QueueItem = SeriesItem & {
  series_name: string;
  project_id: string;
  project_name: string;
};

export type ReportResult = {
  report_id: string;
  title: string;
  frames: number;
  findings: number;
  pdf_url: string;
  csv_url: string;
  json_url: string;
  zip_url: string;
  signature_url?: string | null;
  verify_url?: string;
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

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers);
  for (const [key, value] of Object.entries(lanHeaders())) headers.set(key, value);
  const response = await fetch(url, { ...init, headers });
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

export function getDiagnostics(deep = false): Promise<Diagnostics> {
  return request<Diagnostics>(`/api/diagnostics${deep ? "?deep=1" : ""}`);
}

export function searchAll(query: string, limit = 40): Promise<SearchResponse> {
  const params = new URLSearchParams({ q: query, limit: String(limit) });
  return request<SearchResponse>(`/api/search?${params.toString()}`);
}

export function getSeriesCulling(seriesId: string): Promise<CullingResponse> {
  return request<CullingResponse>(`/api/series/${encodeURIComponent(seriesId)}/culling`);
}

export function compareModels(analysisId: string): Promise<CompareResponse> {
  return request<CompareResponse>("/api/models/compare", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ analysis_id: analysisId }),
  });
}

export function createBackup(note = ""): Promise<{ path: string; name: string; size_mb: number; created_at: string }> {
  return request("/api/backup", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ note }),
  });
}

export function getHealth(): Promise<Health> {
  return request<Health>("/api/health");
}

export function getArchive(search = "", category = "all"): Promise<ArchiveResponse> {
  const params = new URLSearchParams();
  if (search.trim()) params.set("search", search.trim());
  if (category && category !== "all") params.set("category", category);
  const query = params.toString();
  return request<ArchiveResponse>(`/api/archive${query ? `?${query}` : ""}`);
}

export function getAnalysis(id: string): Promise<Analysis> {
  return request<Analysis>(`/api/analysis/${encodeURIComponent(id)}`);
}

export async function analyzeFile(file: File): Promise<Analysis> {
  const form = new FormData();
  form.append("file", file);
  return request<Analysis>("/api/analyze", { method: "POST", body: form });
}

export function analyzeDemo(): Promise<Analysis> {
  return request<Analysis>("/api/analyze/demo", { method: "POST" });
}

export async function analyzeObjectsFile(file: File): Promise<Analysis> {
  const form = new FormData();
  form.append("file", file);
  return request<Analysis>("/api/analyze/objects", { method: "POST", body: form });
}

export function analyzeObjectsDemo(): Promise<Analysis> {
  return request<Analysis>("/api/analyze/objects/demo", { method: "POST" });
}

export function getProjects(): Promise<{ items: Project[] }> {
  return request<{ items: Project[] }>("/api/projects");
}

export function createProject(name: string, description = ""): Promise<Project> {
  return request<Project>("/api/projects", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name, description }),
  });
}

export function getProject(id: string): Promise<Project> {
  return request<Project>(`/api/projects/${encodeURIComponent(id)}`);
}

export function getDemoPreview(
  kind: "objects" | "vegetation" = "objects",
): Promise<Project & { is_copy: boolean }> {
  const prefix = kind === "vegetation" ? "/api/demo-project/vegetation" : "/api/demo-project";
  return request<Project & { is_copy: boolean }>(`${prefix}/preview`);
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

export function getSavedFilters(projectId: string): Promise<{ items: SavedFilter[] }> {
  return request<{ items: SavedFilter[] }>(
    `/api/projects/${encodeURIComponent(projectId)}/filters`,
  );
}

export function saveFilter(
  projectId: string,
  name: string,
  payload: Record<string, string>,
): Promise<SavedFilter> {
  return request<SavedFilter>(`/api/projects/${encodeURIComponent(projectId)}/filters`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name, payload }),
  });
}

export function deleteFilter(filterId: string): Promise<{ deleted: boolean }> {
  return request<{ deleted: boolean }>(`/api/filters/${encodeURIComponent(filterId)}`, {
    method: "DELETE",
  });
}

export function getReportTemplates(): Promise<{ items: ReportTemplate[] }> {
  return request<{ items: ReportTemplate[] }>("/api/report-templates");
}

export function getModels(): Promise<{ selected: string; selected_vegetation?: string; items: ModelEntry[] }> {
  return request<{ selected: string; selected_vegetation?: string; items: ModelEntry[] }>("/api/models");
}

export function selectModel(modelKey: string): Promise<{ selected: string; task: string }> {
  return request<{ selected: string; task: string }>("/api/models/select", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ model_key: modelKey }),
  });
}

export function undoReview(
  analysisId: string,
  index: number,
): Promise<{ restored: Review | null; history_left: number }> {
  return request<{ restored: Review | null; history_left: number }>(
    `/api/analysis/${encodeURIComponent(analysisId)}/reviews/${index}`,
    { method: "DELETE" },
  );
}

export function getDemoProject(): Promise<Project> {
  return request<Project>("/api/demo-project");
}

export function createSeries(
  projectId: string,
  name: string,
  capturedAt = "",
  mode: "objects" | "fire" | "vegetation" = "objects",
  location = "",
  source = "",
): Promise<Series> {
  return request<Series>(`/api/projects/${encodeURIComponent(projectId)}/series`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      name,
      captured_at: capturedAt,
      mode,
      location,
      source,
    }),
  });
}

export async function uploadSeriesBatch(
  seriesId: string,
  files: File[],
): Promise<{ series: Series; accepted: number; job?: ImportJobResult | null }> {
  const form = new FormData();
  for (const file of files) form.append("files", file);
  return request<{ series: Series; accepted: number; job?: ImportJobResult | null }>(
    `/api/series/${encodeURIComponent(seriesId)}/batch?background=1`,
    { method: "POST", body: form },
  );
}

export function retrySeriesItem(itemId: string): Promise<{ item: SeriesItem; queued: boolean }> {
  return request<{ item: SeriesItem; queued: boolean }>(
    `/api/series/items/${encodeURIComponent(itemId)}/retry`,
    { method: "POST" },
  );
}

export function getQueue(projectId?: string): Promise<{ items: QueueItem[] }> {
  const query = projectId ? `?project_id=${encodeURIComponent(projectId)}` : "";
  return request<{ items: QueueItem[] }>(`/api/queue${query}`);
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

export function createReport(payload: {
  analysis_ids: string[];
  title: string;
  project_id?: string;
  note?: string;
  template_id?: string | null;
  frame_order?: string[];
  comparisons?: string[][];
}): Promise<ReportResult> {
  return request<ReportResult>("/api/reports", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

// --- studio / app features ------------------------------------------------

export type ImportJob = {
  id: string;
  series_id: string;
  mode: string;
  source: string;
  status: "running" | "paused" | "done" | "cancelled" | "error";
  control: "run" | "pause" | "cancel";
  total: number;
  done: number;
  failed: number;
  message: string;
  created_at: string;
  updated_at: string;
};

export type ImportJobResult = {
  job: ImportJob;
  accepted: number;
  ready: number;
  failed: number;
  waiting: number;
  total: number;
};

export type QualityItem = {
  score: number;
  status: string;
  advice: string;
  usable: boolean;
  sharpness?: number;
  contrast?: number;
  mean?: number;
};

export type QualityResponse = {
  series_id: string;
  summary: {
    ready: boolean;
    count: number;
    usable: number;
    average: number | null;
    suitable: boolean;
    advice: string[];
  };
  items: Array<{
    id: string;
    source_name: string;
    status: string;
    width?: number | null;
    height?: number | null;
    taken_at?: string;
    lat?: number | null;
    lon?: number | null;
    quality: QualityItem | Record<string, never>;
  }>;
};

export type Passport = {
  schema: string;
  analysis_id: string;
  created_at: string;
  source_id: string;
  image_sha256: string;
  category: string;
  confidence: number | null;
  model: Analysis["model"];
  quality: Record<string, unknown>;
  reviews: Reviews;
  limitations: string[];
  warnings: string[];
  audit: Array<{ action: string; created_at: string; actor: string; hash: string }>;
  audit_chain: { ok: boolean; entries: number };
};

export type SimilarItem = {
  analysis_id: string;
  distance: number;
  source_id: string;
  category: string;
  confidence: number | null;
  thumb_url: string;
};

export type DatasetVersion = {
  id: string;
  project_id: string;
  name: string;
  format: string;
  count_images: number;
  count_findings: number;
  path: string;
  created_at: string;
};

export type AssistantStatus = {
  available: boolean;
  models: string[];
  model: string;
  url: string;
  error?: string;
};

export type PluginEntry = {
  id: string;
  name: string;
  type: string;
  version: string;
  api_version?: number;
  description?: string;
  path: string;
  author?: string;
  enabled?: boolean;
  valid?: boolean;
  runnable?: boolean;
  permissions?: string[];
  errors?: string[];
};

export type AnnotationShape =
  | {
      id: string;
      type: "rect";
      x: number;
      y: number;
      w: number;
      h: number;
      color: string;
      width: number;
    }
  | {
      id: string;
      type: "line";
      x1: number;
      y1: number;
      x2: number;
      y2: number;
      color: string;
      width: number;
    }
  | {
      id: string;
      type: "text";
      x: number;
      y: number;
      text: string;
      color: string;
      font: number;
    };

export type AnnotationPayload = {
  version: number;
  width: number;
  height: number;
  shapes: AnnotationShape[];
};

export type AnnotationDocument = {
  analysis_id: string;
  source_id: string;
  width: number;
  height: number;
  image_url: string;
  exists: boolean;
  updated_at: string | null;
  payload: AnnotationPayload;
  note?: string;
};

export type AnnotationVersion = {
  id: string;
  analysis_id: string;
  name: string;
  note: string;
  created_at: string;
  shapes: number;
  texts: string[];
};

export type OrganizationProfile = {
  name: string;
  unit: string;
  footer: string;
  logo: string;
  logo_url?: string | null;
};

export type ReportHistoryItem = {
  report_id: string;
  title: string;
  project: string;
  generated_at: string;
  frames: number;
  findings: number;
  frame_ids: string[];
  signed: boolean;
  pdf_url: string;
  json_url: string;
  zip_url: string;
  verify_url: string;
};

export function scanImport(
  seriesId: string,
  payload: { folder?: string; paths?: string[]; mode?: string },
): Promise<ImportJobResult> {
  return request<ImportJobResult>("/api/import/scan", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ series_id: seriesId, ...payload }),
  });
}

export function getImportJobs(seriesId?: string): Promise<{ items: ImportJob[] }> {
  const query = seriesId ? `?series_id=${encodeURIComponent(seriesId)}` : "";
  return request<{ items: ImportJob[] }>(`/api/import/jobs${query}`);
}

export function getImportJob(jobId: string): Promise<ImportJobResult> {
  return request<ImportJobResult>(`/api/import/jobs/${encodeURIComponent(jobId)}`);
}

export function controlImportJob(
  jobId: string,
  action: "pause" | "resume" | "cancel",
): Promise<ImportJobResult> {
  return request<ImportJobResult>(
    `/api/import/jobs/${encodeURIComponent(jobId)}/${action}`,
    { method: "POST" },
  );
}

export function getSeriesQuality(seriesId: string): Promise<QualityResponse> {
  return request<QualityResponse>(`/api/series/${encodeURIComponent(seriesId)}/quality`);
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
    xhr.open("POST", "/api/terrain/models");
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
  const response = await fetch(path, { headers: lanHeaders() });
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

export function getPassport(analysisId: string): Promise<Passport> {
  return request<Passport>(`/api/analysis/${encodeURIComponent(analysisId)}/passport`);
}

export function getSimilar(analysisId: string): Promise<{
  analysis_id: string;
  phash: string;
  items: SimilarItem[];
}> {
  return request(`/api/analysis/${encodeURIComponent(analysisId)}/similar`);
}

export function getAudit(entity?: string): Promise<{
  items: Array<{ action: string; entity: string; created_at: string; hash: string }>;
  verify: { ok: boolean; entries: number; broken_at?: number };
}> {
  const query = entity ? `?entity=${encodeURIComponent(entity)}` : "";
  return request(`/api/audit${query}`);
}

export function signReport(reportId: string): Promise<Record<string, unknown>> {
  return request(`/api/reports/${encodeURIComponent(reportId)}/sign`, { method: "POST" });
}

export function verifyReport(reportId: string): Promise<{
  ok: boolean;
  report_id: string;
  sha256?: string;
  reason?: string;
  public_key?: string;
}> {
  return request(`/api/reports/${encodeURIComponent(reportId)}/verify`);
}

export function createDataset(payload: {
  project_id: string;
  format: "coco" | "yolo" | "kardon";
  name: string;
  include_unreviewed?: boolean;
}): Promise<{
  version: string;
  format: string;
  images: number;
  findings: number;
  classes: string[];
  zip: string;
}> {
  return request("/api/learning/datasets", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function getDatasets(projectId: string): Promise<{ items: DatasetVersion[] }> {
  return request(`/api/learning/datasets?project_id=${encodeURIComponent(projectId)}`);
}

export function getAssistantStatus(): Promise<AssistantStatus> {
  return request<AssistantStatus>("/api/assistant/status");
}

export function askAssistant(
  question: string,
  context = "",
  model?: string,
): Promise<{ ok: boolean; answer: string; source: string; model?: string }> {
  return request("/api/assistant/ask", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, context, model }),
  });
}

export function explainAnalysis(analysisId: string): Promise<{ ok: boolean; answer: string; source: string }> {
  return request(`/api/analysis/${encodeURIComponent(analysisId)}/explain`);
}

export function getPlugins(): Promise<{ items: PluginEntry[] }> {
  return request("/api/plugins");
}

export function runPlugin(
  pluginId: string,
  projectId: string,
  text = "",
): Promise<{ filename: string; content_type: string; content: string; rows?: number; sha256?: string; sandbox?: string; input_bytes?: number; output_bytes?: number }> {
  return request(`/api/plugins/${encodeURIComponent(pluginId)}/run`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ project_id: projectId, text }),
  });
}

export function togglePlugin(pluginId: string, enabled: boolean): Promise<PluginEntry> {
  return request(`/api/plugins/${encodeURIComponent(pluginId)}/toggle`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ enabled }),
  });
}

export function deletePlugin(pluginId: string): Promise<{ deleted: string }> {
  return request(`/api/plugins/${encodeURIComponent(pluginId)}`, { method: "DELETE" });
}

export function installPlugin(manifest: Record<string, unknown>): Promise<PluginEntry> {
  return request("/api/plugins/install", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ manifest }),
  });
}

export function getAnnotation(analysisId: string): Promise<AnnotationDocument> {
  return request(`/api/annotation-studio/${encodeURIComponent(analysisId)}`);
}

export function saveAnnotation(
  analysisId: string,
  payload: AnnotationPayload,
  note = "",
  name = "",
): Promise<AnnotationDocument> {
  return request(`/api/annotation-studio/${encodeURIComponent(analysisId)}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ payload, note, name }),
  });
}

export function getAnnotationVersions(
  analysisId: string,
): Promise<{ items: AnnotationVersion[]; current: AnnotationDocument | null }> {
  return request(`/api/annotation-studio/${encodeURIComponent(analysisId)}/versions`);
}

export function restoreAnnotationVersion(versionId: string): Promise<AnnotationDocument> {
  return request(`/api/annotation-studio/versions/${encodeURIComponent(versionId)}/restore`, {
    method: "POST",
  });
}

export function getOrganization(): Promise<OrganizationProfile> {
  return request("/api/organization");
}

export function saveOrganization(payload: {
  name: string;
  unit: string;
  footer: string;
  logo_data_url?: string | null;
}): Promise<OrganizationProfile> {
  return request("/api/organization", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function createSupportBundle(): Promise<{
  name: string;
  size_mb: number;
  created_at: string;
  download_url: string;
}> {
  return request("/api/support-bundle", { method: "POST" });
}

export function getReports(): Promise<{ items: ReportHistoryItem[]; total: number }> {
  return request("/api/reports");
}

export function compareReports(a: string, b: string): Promise<{
  left: ReportHistoryItem;
  right: ReportHistoryItem;
  changes: Array<{ kind: string; label: string; from?: unknown; to?: unknown; value?: string }>;
  note: string;
}> {
  const params = new URLSearchParams({ a, b });
  return request(`/api/reports/compare?${params.toString()}`);
}

export type VisualDiffPage = {
  page: number;
  changed_ratio: number;
  changed: boolean;
  added_page: boolean;
  removed_page: boolean;
  text_added: string;
  text_removed: string;
  boxes: Array<{ x: number; y: number; w: number; h: number; ratio: number }>;
  left_url: string;
  right_url: string;
  diff_url: string;
};

export type VisualDiff = {
  id: string;
  left_id: string;
  right_id: string;
  left_pages: number;
  right_pages: number;
  pages: VisualDiffPage[];
  changed_pages: number;
  unchanged_pages: number;
  added_pages: number[];
  removed_pages: number[];
  note: string;
};

export function compareReportsVisual(a: string, b: string): Promise<VisualDiff> {
  const params = new URLSearchParams({ a, b });
  return request(`/api/reports/visual-diff?${params.toString()}`);
}

export type DeltaSnapshot = {
  id: string;
  created_at: string;
  note: string;
  documents: number;
  reused: number;
  size_bytes: number;
  size_mb: number;
  restorable: boolean;
};

export function getDeltaBackups(): Promise<{ items: DeltaSnapshot[]; dir: string }> {
  return request("/api/backups/delta");
}

export function createDeltaBackup(note = ""): Promise<DeltaSnapshot> {
  return request("/api/backups/delta", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ note }),
  });
}

export function restoreDeltaBackup(id: string): Promise<{
  id: string;
  restored_files: number;
  safety_copy: string;
  integrity: string;
}> {
  return request(`/api/backups/delta/${encodeURIComponent(id)}/restore`, { method: "POST" });
}

export function getLanInfo(): Promise<{
  enabled: boolean;
  url?: string;
  token?: string;
  reason?: string;
  note?: string;
}> {
  return request("/api/lan/info");
}

export function saveReportTemplate(payload: {
  name: string;
  description?: string;
  payload: Record<string, unknown>;
  template_id?: string;
}): Promise<ReportTemplate> {
  return request("/api/report-templates", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function deleteReportTemplate(templateId: string): Promise<{ removed: boolean }> {
  return request(`/api/report-templates/${encodeURIComponent(templateId)}`, { method: "DELETE" });
}

export function getBenchmarkInfo(): Promise<Record<string, unknown>> {
  return request("/api/models/benchmark");
}

export function runBenchmark(analysisIds: string[] = [], limit = 5): Promise<{
  model_key: string;
  frames: number;
  avg_ms: number;
  detections: number;
  runtime: string[];
  runs: Array<{ threshold: number; frames: number; avg_ms: number; detections: number }>;
}> {
  return request("/api/models/benchmark", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ analysis_ids: analysisIds, limit, thresholds: [0.5, 0.85] }),
  });
}

// --- documents, hybrid search, interop, reports, models ----------------------

export type DocumentPage = {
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

export type SearchHit = {
  doc_id: string;
  kind: string;
  title: string;
  snippet?: string;
  url?: string;
  score?: number;
  fused_score?: number;
  page?: number;
  source?: string;
};

export type HybridSearchResponse = {
  query: string;
  mode: "hybrid" | "lexical" | "semantic";
  degraded: string;
  lexical: number;
  semantic: number;
  results: SearchHit[];
};

export type Capabilities = {
  documents: number;
  ocr: { engine: string; model: string; available: boolean };
  search: { ollama: boolean; model: string; model_present: boolean; sqlite_vec: string };
  models: { tracked: number; present: number; ok: number; mismatch: number };
  interop: string[];
  report_engine: { typst: boolean; templates: number };
  hardware: { ram_mb: number; gpu: { name: string; vram_mb: number; free_mb: number } | null };
};

export type ReportRender = {
  id: string;
  engine: string;
  bytes: number;
  pdf: string;
  typst: string;
};

export type AnnotationExport = {
  format: string;
  image: string;
  files: Record<string, string>;
  summary: { shapes: number; rects: number; lines: number; texts: number };
};

export function getCapabilities(): Promise<Capabilities> {
  return request("/api/capabilities");
}

export function listDocuments(): Promise<{ documents: KardonDocument[] }> {
  return request("/api/documents");
}

export function getDocument(id: string): Promise<KardonDocument> {
  return request(`/api/documents/${encodeURIComponent(id)}`);
}

export function uploadDocument(file: File, title = "", ocr = false): Promise<KardonDocument> {
  const body = new FormData();
  body.append("file", file);
  body.append("title", title || file.name);
  body.append("ocr", ocr ? "true" : "false");
  return request("/api/documents", { method: "POST", body });
}

export function runDocumentOcr(
  id: string,
  pages: number[] | null = null,
  limit = 3,
): Promise<{
  document_id: string;
  processed: number;
  engine: string;
  model: string;
  remaining: number;
  results: Array<{ page: number; status: string; chars?: number; reason?: string }>;
}> {
  return request(`/api/documents/${encodeURIComponent(id)}/ocr`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ pages, limit, engine: "auto" }),
  });
}

export function deleteDocument(id: string): Promise<{ deleted: string }> {
  return request(`/api/documents/${encodeURIComponent(id)}`, { method: "DELETE" });
}

export function renderDocumentReport(id: string, templateId = "doc-standard"): Promise<ReportRender> {
  return request(`/api/documents/${encodeURIComponent(id)}/report?template_id=${encodeURIComponent(templateId)}`, {
    method: "POST",
  });
}

export function searchHybrid(query: string, limit = 20): Promise<HybridSearchResponse> {
  return request(`/api/search/hybrid?q=${encodeURIComponent(query)}&limit=${limit}`);
}

export function reindexSemantic(limit = 200): Promise<Record<string, unknown>> {
  return request("/api/search/semantic/reindex", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ limit }),
  });
}

export function getInteropFormats(): Promise<{ formats: Array<{ id: string; name: string }> }> {
  return request("/api/interop/formats");
}

export function exportAnnotation(analysisId: string, format: string): Promise<AnnotationExport> {
  return request(`/api/interop/export/${encodeURIComponent(analysisId)}?fmt=${encodeURIComponent(format)}`);
}

export function importAnnotation(
  format: string,
  data: string,
  width = 0,
  height = 0,
): Promise<{ payload: AnnotationPayload; format: string; notes: string[]; rects: number; texts: number }> {
  return request("/api/interop/import", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ format, data, width, height }),
  });
}

export function getEngineTemplates(): Promise<{
  templates: Array<{ id: string; name: string; description: string; blocks: string[]; source?: string }>;
  typst: boolean;
}> {
  return request("/api/report-engine/templates");
}

export function renderReport(templateId: string, context: Record<string, unknown>): Promise<ReportRender> {
  return request("/api/report-engine/render", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ template_id: templateId, context }),
  });
}

export type ModelCatalogItem = {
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

export function importModelFile(
  modelId: string,
  file: File,
  onProgress?: (percent: number) => void,
): Promise<{ ok: boolean; model_id: string; sha256: string; size_mb: number }> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", "/api/models/import");
    for (const [key, value] of Object.entries(lanHeaders())) xhr.setRequestHeader(key, value);
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) onProgress?.(Math.round((event.loaded / event.total) * 100));
    };
    xhr.onload = () => {
      let body: { detail?: string } & Record<string, unknown> = {};
      try {
        body = JSON.parse(xhr.responseText) as typeof body;
      } catch {
        // ответ не JSON
      }
      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(body as { ok: boolean; model_id: string; sha256: string; size_mb: number });
      } else {
        reject(new Error(String(body.detail || `HTTP ${xhr.status}`)));
      }
    };
    xhr.onerror = () => reject(new Error("Сеть недоступна: не удалось загрузить файл."));
    const form = new FormData();
    form.append("model_id", modelId);
    form.append("file", file);
    xhr.send(form);
  });
}

export function deleteModelFile(modelId: string): Promise<{ ok: boolean }> {
  return request<{ ok: boolean }>("/api/models/delete", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ model_id: modelId }),
  });
}

export type SetupState = {
  completed: boolean;
  skipped: boolean;
  completed_at: string;
  counts: { tracked: number; present: number; ok: number; mismatch: number };
  missing: number;
  needs_setup: boolean;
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

export function resetSetup(): Promise<{ ok: boolean }> {
  return request<{ ok: boolean }>("/api/setup/reset", { method: "POST" });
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
    xhr.open("POST", "/api/imagery");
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

export async function fetchImageryBlob(url: string): Promise<Blob> {
  const response = await fetch(url, { headers: lanHeaders() });
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return response.blob();
}

export function verifyModel(modelId: string): Promise<{
  id: string;
  status: string;
  ok: boolean;
  sha256_expected?: string;
  sha256_actual?: string;
  size_mb?: number;
}> {
  return request("/api/models/verify", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ model_id: modelId }),
  });
}

export function planModel(modelId: string, vramMb = 0): Promise<{
  id: string;
  provider: string;
  ok: boolean;
  reason: string;
  vram_mb?: number;
  available_mb?: number;
}> {
  return request(`/api/models/plan?model_id=${encodeURIComponent(modelId)}&vram_mb=${vramMb}`);
}

export type AgroSector = {
  sector_id: string;
  lat: number;
  lon: number;
  crop: string;
  area_ha: number;
  wind_ms: number;
  moisture: number;
  history: number;
};

export type AgroDrone = {
  drone_id: string;
  status: string;
  role: string;
  tank_l: number;
  tank_capacity_l: number;
  battery_pct: number;
  max_wind_ms: number;
  is_anomaly: boolean;
  anomaly_score: number;
  available: boolean;
  can_scout: boolean;
  can_treat: boolean;
};

export type AgroTask = {
  task_id: string;
  sector_id: string;
  drone_id: string;
  kind: "scout" | "treat";
  risk: number;
  volume_l: number;
  reason: string;
};

export type AgroPlan = {
  plan_id: string;
  state: string;
  approved_by: string;
  model: string;
  seed: number;
  tasks: AgroTask[];
  scout_count: number;
  treat_count: number;
  liters: number;
  skipped: Record<string, string>;
  drained_l: Record<string, number>;
  pheromone: Record<string, number>;
};

export type AgroComparison = {
  name: string;
  selected: number;
  positive: number;
  liters: number;
  expected: number;
};

export type AgroField = {
  id: string;
  title: string;
  synthetic: boolean;
  area_ha: number;
  candidates: number;
  problem_sectors: number;
  sectors: AgroSector[];
  fleet: AgroDrone[];
};

export type AgroPlanResponse = {
  field: AgroField;
  plan: AgroPlan;
  comparison: AgroComparison[];
};

export function getAgroField(): Promise<{ field: AgroField; comparison: AgroComparison[] }> {
  return request("/api/agro/field");
}

export function buildAgroPlan(body: {
  budget_l?: number | null;
  wind_ms?: number | null;
  seed?: number;
}): Promise<AgroPlanResponse> {
  return request("/api/agro/plan", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

export function approveAgroPlan(planId: string, operator: string): Promise<{ plan: AgroPlan }> {
  return request(`/api/agro/plans/${encodeURIComponent(planId)}/approve`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ operator }),
  });
}

export function agroExportUrl(planId: string, format: "csv" | "json" | "xml"): string {
  return `/api/agro/plans/${encodeURIComponent(planId)}/export?format=${format}`;
}

export function agroReportUrl(planId: string): string {
  return `/api/agro/plans/${encodeURIComponent(planId)}/report.pdf`;
}

export type AgroExchangePreview = {
  plan_id: string;
  valid: boolean;
  issues: string[];
  warnings: string[];
  rows: number;
  liters: number;
  scouts: number;
  sha256: string;
  schema_version: string;
};

export type AgroExchangeRecord = {
  id: string;
  plan_id: string;
  created_at: string;
  format: string;
  sha256: string;
  rows: number;
  liters: number;
  status: string;
  message: string;
};

export function previewAgroExchange(planId: string): Promise<AgroExchangePreview> {
  return request(`/api/agro/plans/${encodeURIComponent(planId)}/exchange/preview`);
}

export function agroExchangeUrl(planId: string, format: "xml" | "csv"): string {
  return `/api/agro/plans/${encodeURIComponent(planId)}/exchange?format=${format}`;
}

export function agroServiceReportUrl(equipmentId: string): string {
  return `/api/agro/equipment/${encodeURIComponent(equipmentId)}/service.pdf`;
}

export function agroSummaryUrl(): string {
  return "/api/agro/summary.pdf";
}

export function getAgroExchanges(limit = 8): Promise<{ items: AgroExchangeRecord[] }> {
  return request(`/api/agro/exchanges?limit=${limit}`);
}

export type AgroEconomics = {
  service_cost_total: number;
  service_hours_total: number;
  service_records: number;
  service_by_kind: Record<string, number>;
  equipment_count: number;
  area_ha: number;
  service_cost_per_ha: number | null;
};

export function getAgroEconomics(): Promise<AgroEconomics> {
  return request("/api/agro/economics");
}

export type AgroEquipment = {
  equipment_id: string;
  name: string;
  kind: string;
  serial: string;
  year: number;
  hours: number;
  status: "OK" | "WARN" | "CRITICAL";
  next_service: string;
  notes: string;
  created_at: string;
  updated_at: string;
  anomalies?: number;
  service_days_left?: number | null;
};

export function getAgroEquipment(): Promise<{ items: AgroEquipment[] }> {
  return request("/api/agro/equipment");
}

export function createAgroEquipment(body: {
  name: string;
  kind: string;
  serial?: string;
  year?: number;
  hours?: number;
  status?: "OK" | "WARN" | "CRITICAL";
  next_service?: string;
  notes?: string;
}): Promise<{ equipment: AgroEquipment }> {
  return request("/api/agro/equipment", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

export type AgroServiceEntry = {
  id: string;
  equipment_id: string;
  kind: "maintenance" | "repair" | "inspection";
  description: string;
  hours: number;
  cost: number;
  performed_at: string;
  created_at: string;
};

export function getAgroService(equipmentId: string): Promise<{ items: AgroServiceEntry[] }> {
  return request(`/api/agro/equipment/${encodeURIComponent(equipmentId)}/service`);
}

export function addAgroService(
  equipmentId: string,
  body: {
    kind: AgroServiceEntry["kind"];
    description: string;
    hours?: number;
    cost?: number;
    performed_at?: string;
  },
): Promise<{ service_id: string; items: AgroServiceEntry[] }> {
  return request(`/api/agro/equipment/${encodeURIComponent(equipmentId)}/service`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

export type AgroModelItem = {
  id: string;
  path: string;
  size_mb: number;
  classes: number;
  metrics: {
    dataset?: string;
    license?: string;
    architecture?: string;
    classes?: number;
    test_accuracy?: number;
    test_macro_f1?: number;
    train_images?: number;
    test_images?: number;
  } | null;
};

export type AgroModelInfo = {
  available: boolean;
  model: string;
  path: string;
  items?: AgroModelItem[];
  metrics: {
    dataset?: string;
    license?: string;
    architecture?: string;
    classes?: number;
    train_images?: number;
    test_images?: number;
    test_accuracy?: number;
    test_macro_f1?: number;
    gpu_peak_mb?: number;
  } | null;
  note: string;
};

export type AgroDiagnosis = {
  crop: string;
  disease: string;
  confidence: number;
  alternatives: { label: string; confidence: number }[];
  needs_review: boolean;
  model: string;
};

export function getAgroModel(): Promise<AgroModelInfo> {
  return request("/api/agro/model");
}

export function selectAgroModel(model: string): Promise<{ active: string; items: AgroModelItem[] }> {
  return request("/api/agro/models/select", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ model }),
  });
}

export function diagnoseLeaf(
  file: File,
  fieldId?: string,
): Promise<{ file: string; diagnosis: AgroDiagnosis; note: string }> {
  const form = new FormData();
  form.append("file", file);
  if (fieldId) form.append("field_id", fieldId);
  return request("/api/agro/diagnose", { method: "POST", body: form });
}

export type AgroBatchItem = {
  file: string;
  observation_id?: string;
  diagnosis?: AgroDiagnosis;
  note?: string;
  error?: string;
};

export function diagnoseBatch(
  files: File[],
  fieldId?: string,
): Promise<{ items: AgroBatchItem[]; total: number; errors: number }> {
  const form = new FormData();
  files.forEach((file) => form.append("files", file));
  if (fieldId) form.append("field_id", fieldId);
  return request("/api/agro/diagnose/batch", { method: "POST", body: form });
}

export function reviewObservation(
  id: string,
  decision: "confirm" | "correct" | "reject",
  options?: { crop?: string; disease?: string; reviewer?: string },
): Promise<{ observation: AgroObservation }> {
  return request(`/api/agro/observations/${encodeURIComponent(id)}/review`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ decision, ...options }),
  });
}

export function agroTrainingExportUrl(format: "jsonl" | "csv"): string {
  return `/api/agro/training/export?format=${format}`;
}

export type OneCStatus = {
  configured: boolean;
  base_url: string;
  organization: string;
  warehouse: string;
  has_credentials: boolean;
  timeout: number;
  schema_version: string;
  dry_run_default: boolean;
  note: string;
};

export function getOneCStatus(): Promise<OneCStatus> {
  return request("/api/agro/1c/status");
}

export function previewOneC(planId: string): Promise<{ payload: Record<string, unknown>; issues?: string[] }> {
  return request(`/api/agro/plans/${encodeURIComponent(planId)}/1c/preview`);
}

export type AgroObservation = {
  id: string;
  created_at: string;
  sector_id: string;
  crop: string;
  disease: string;
  confidence: number;
  needs_review: boolean;
  model: string;
  source: string;
  image_sha256: string;
  image_path?: string;
  review_status?: string;
  corrected_crop?: string;
  corrected_disease?: string;
  reviewer?: string;
  reviewed_at?: string;
};

export function getAgroHistory(
  limit = 8,
  fieldId?: string,
): Promise<{ items: AgroObservation[] }> {
  const query = new URLSearchParams({ limit: String(limit) });
  if (fieldId) query.set("field_id", fieldId);
  return request(`/api/agro/history?${query.toString()}`);
}

export function searchAgroHistory(
  text: string,
  limit = 20,
): Promise<{ query: string; items: AgroObservation[] }> {
  const query = new URLSearchParams({ q: text, limit: String(limit) });
  return request(`/api/agro/search?${query.toString()}`);
}

export type AgroAnswerReference = {
  type: string;
  id: string;
  label: string;
  detail: string;
};

export type AgroAnswer = {
  query: string;
  answer: string;
  references: AgroAnswerReference[];
  counts: { observations: number; fields: number; equipment: number };
};

export function askAgro(question: string, limit = 5): Promise<AgroAnswer> {
  const query = new URLSearchParams({ q: question, limit: String(limit) });
  return request(`/api/agro/ask?${query.toString()}`);
}

export type AgroFieldRecord = {
  field_id: string;
  name: string;
  crop: string;
  season: string;
  area_ha: number;
  soil: string;
  notes: string;
  created_at: string;
  updated_at: string;
};

export function getAgroFields(): Promise<{ items: AgroFieldRecord[] }> {
  return request("/api/agro/fields");
}

export function createAgroField(body: {
  name: string;
  crop?: string;
  season?: string;
  area_ha: number;
  soil?: string;
  notes?: string;
}): Promise<{ field: AgroFieldRecord }> {
  return request("/api/agro/fields", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

export type AgroPlanSummary = {
  plan_id: string;
  created_at: string;
  state: string;
  approved_by: string;
  treat_count: number;
  liters: number;
};

export function getAgroPlans(limit = 6): Promise<{ items: AgroPlanSummary[] }> {
  return request(`/api/agro/plans?limit=${limit}`);
}

export function getAgroPlan(planId: string): Promise<{ plan: AgroPlan }> {
  return request(`/api/agro/plans/${encodeURIComponent(planId)}`);
}

export type AgroRole = "viewer" | "operator" | "expert";

export function getAgroRole(): Promise<{ role: AgroRole }> {
  return request("/api/agro/role");
}

export function setAgroRole(role: AgroRole): Promise<{ role: AgroRole }> {
  return request("/api/agro/role", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ role }),
  });
}
