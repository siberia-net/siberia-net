export type Detection = {
  class_name: string;
  confidence: number;
  x1: number;
  y1: number;
  x2: number;
  y2: number;
};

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
  annotation_url?: string | null;
  mask_url?: string | null;
  pdf_url?: string;
  json_url?: string;
};

export type ArchiveItem = {
  analysis_id: string;
  created_at: string;
  source_id: string;
  category: string;
  confidence: number | null;
  status: string;
  image_url: string;
  annotation_url: string | null;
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
