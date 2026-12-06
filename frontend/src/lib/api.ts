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
  summary?: ArchiveItem | null;
  reviews?: Reviews;
};

export type Series = {
  id: string;
  project_id: string;
  name: string;
  captured_at: string;
  created_at: string;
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
};

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, init);
  if (!response.ok) {
    let message = `HTTP ${response.status}`;
    try {
      const body = (await response.json()) as { detail?: string };
      if (body.detail) message = body.detail;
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
): Promise<Series> {
  return request<Series>(`/api/projects/${encodeURIComponent(projectId)}/series`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name, captured_at: capturedAt }),
  });
}

export async function uploadSeriesBatch(
  seriesId: string,
  files: File[],
): Promise<{ series: Series; accepted: number }> {
  const form = new FormData();
  for (const file of files) form.append("files", file);
  return request<{ series: Series; accepted: number }>(
    `/api/series/${encodeURIComponent(seriesId)}/batch`,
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
