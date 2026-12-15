import { lanHeaders } from "./api";

export type DemoMaterial = {
  id: string;
  title: string;
  category: string;
  path: string;
  sha256: string;
  bytes: number;
  license: string;
  license_url?: string;
  author: string;
  source: string;
  source_url?: string;
  description: string;
  educational: boolean;
  url?: string;
  role?: string;
  note?: string;
  true_class?: string;
  dataset_path?: string;
  model?: string;
  species?: string;
  plant?: number;
  day?: number;
  group?: string;
  captured_at?: string;
  kind?: string;
  description_extra?: string;
  [key: string]: unknown;
};

type DemoScenarioMaterial = { id: string; role: string; title: string; note?: string };
export type DemoScenario = {
  id: string;
  title: string;
  tagline: string;
  category: string;
  description: string;
  models: string[];
  materials: DemoScenarioMaterial[];
  capabilities: string[];
  offline: boolean;
  featured?: boolean;
  workspace?: string;
};
type DemoPresentationStep = {
  scenario: string;
  title: string;
  hint: string;
  tab?: string;
  material?: string;
  stage?: string;
};
type DemoPresentation = {
  id: string;
  title: string;
  minutes: number;
  description: string;
  steps: DemoPresentationStep[];
};
export type DemoSummary = {
  prepared_at?: string;
  pack_version?: string;
  profile?: { name?: string; id?: string; disclaimer?: string; isolation?: string };
  project_id?: string;
  fields?: Array<{ key: string; field_id: string; name: string; crop: string; area_ha: number }>;
  observation_ids?: Record<string, string>;
  observations?: Array<{
    material_id: string;
    observation_id: string;
    field: string;
    crop?: string;
    disease?: string;
    confidence?: number;
    review_action?: string;
  }>;
  series_ids?: string[];
  analysis_ids?: string[];
  object_analysis_ids?: string[];
  imagery?: Array<{ id: string; material_id: string; name?: string; source?: string }>;
  terrain?: { id: string; name?: string; format?: string; points?: number; bytes?: number };
  biolab?: { study_id: string; observations: number; groups: Record<string, string> };
  equipment_ids?: string[];
  plan_id?: string;
  task_ids?: string[];
  documents?: Array<{ id: string; title?: string; material_id?: string; text_chars?: number; engine?: string }>;
  report_id?: string | null;
  counts?: Record<string, number>;
  [key: string]: unknown;
};
export type DemoStatus = {
  visible: boolean;
  prepared: boolean;
  worker_running: boolean;
  phase: string;
  progress: number;
  message: string;
  error: string;
  profile_exists: boolean;
  profile_bytes: number;
  pack: {
    ok: boolean;
    reason: string;
    version: string;
    title?: string;
    materials: number;
    bytes: number;
    scenarios?: number;
    presentations?: number;
    dir?: string;
  };
  summary: DemoSummary;
  version: string;
};
export type DemoCatalog = {
  version: string;
  schema: string;
  title: string;
  created_at: string;
  profile: Record<string, unknown>;
  materials: DemoMaterial[];
  scenarios: DemoScenario[];
  presentations: DemoPresentation[];
  pack: DemoStatus["pack"];
  status: DemoStatus;
};

async function raw<T>(url: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers);
  for (const [key, value] of Object.entries(lanHeaders())) headers.set(key, value);
  const response = await fetch(url, { ...init, headers });
  if (!response.ok) {
    let message = `HTTP ${response.status}`;
    try {
      const body = (await response.json()) as { detail?: string; hint?: string };
      if (body.detail) message = body.detail;
      if (body.hint) message = `${message} ${body.hint}`;
    } catch {
      // keep status
    }
    throw new Error(message);
  }
  if (response.status === 204) return undefined as T;
  const contentType = response.headers.get("content-type") || "";
  if (contentType.includes("application/json")) return (await response.json()) as T;
  return (await response.arrayBuffer()) as T;
}

export function getDemoCatalog(): Promise<DemoCatalog> {
  return raw<DemoCatalog>("/api/demo/catalog");
}

export function getDemoStatus(): Promise<DemoStatus> {
  return raw<DemoStatus>("/api/demo/status");
}

export function prepareDemo(wait = false): Promise<DemoStatus> {
  return raw<DemoStatus>(`/api/demo/prepare${wait ? "?wait=true" : ""}`, { method: "POST" });
}

export function resetDemo(wait = false): Promise<DemoStatus> {
  return raw<DemoStatus>(`/api/demo/reset${wait ? "?wait=true" : ""}`, { method: "POST" });
}

export function deleteDemo(): Promise<DemoStatus> {
  return raw<DemoStatus>("/api/demo/delete", { method: "POST" });
}

export function setDemoVisibility(visible: boolean): Promise<DemoStatus> {
  return raw<DemoStatus>("/api/demo/visibility", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ visible }),
  });
}

export function demoMaterialUrl(id: string): string {
  return `/api/demo/materials/${encodeURIComponent(id)}`;
}

export function demoBackendUrl(path: string): string {
  const normalized = path.startsWith("/") ? path : `/${path}`;
  if (normalized.startsWith("/api/")) return `/api/demo/backend${normalized}`;
  return `/api/demo/backend/api${normalized}`;
}

/** Raw call to the isolated demo worker. Response JSON URLs are already rewritten by the proxy. */
export function demoBackend<T>(path: string, init?: RequestInit): Promise<T> {
  return raw<T>(demoBackendUrl(path), init);
}

async function fetchDemoMaterial(id: string): Promise<Blob> {
  const response = await fetch(demoMaterialUrl(id));
  if (!response.ok) throw new Error(`Не удалось открыть материал (${response.status})`);
  return response.blob();
}

export async function runDemoInference<T>(path: string, materialIds: string[], fields: Record<string, string> = {}): Promise<T> {
  const form = new FormData();
  for (const [key, value] of Object.entries(fields)) form.append(key, value);
  if (materialIds.length === 1) {
    const blob = await fetchDemoMaterial(materialIds[0]);
    const filename = materialIds[0].replace(/[^a-z0-9_-]/gi, "_") + guessExt(blob.type);
    form.append("file", blob, filename);
  } else {
    for (const id of materialIds) {
      const blob = await fetchDemoMaterial(id);
      const filename = id.replace(/[^a-z0-9_-]/gi, "_") + guessExt(blob.type);
      form.append("files", blob, filename);
    }
  }
  return demoBackend<T>(path, { method: "POST", body: form });
}

function guessExt(mime: string): string {
  if (mime.includes("png")) return ".png";
  if (mime.includes("webp")) return ".webp";
  if (mime.includes("pdf")) return ".pdf";
  return ".jpg";
}

export function notifyDemoVisibility(): void {
  window.dispatchEvent(new Event("kardon:demo-visibility"));
}
