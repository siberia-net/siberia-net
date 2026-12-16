import { lanHeaders } from "./api";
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

export function getDemoStatus(): Promise<DemoStatus> {
  return raw<DemoStatus>("/api/demo/status");
}
