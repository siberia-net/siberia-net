import { request, type Analysis, type Project } from "../lib/api";

type EvidenceState =
  | "confirmed"
  | "model_assumption"
  | "insufficient_data"
  | "stale"
  | "open"
  | "rejected"
  | "observation";

export type Evidence = {
  state: EvidenceState;
  label: string;
  reasons: string[];
  age_days: number;
  source_quality: {
    level: "good" | "fair" | "poor" | "unknown";
    note: string;
    score?: number | null;
    status?: string | null;
  };
  model: {
    id: string;
    version?: string;
    confidence: number | null;
    alternatives?: Array<{ label: string; confidence: number }>;
    note: string;
  };
  source: {
    sha256: string;
    created_at: string;
    source?: string;
    sector_id?: string;
  };
  review: Record<string, unknown>;
  assessment?: {
    state: string;
    label: string;
    reasons: string[];
    recommended_action: string;
    confidence: {
      value: number | null;
      raw: number | null;
      calibrated: boolean;
      guidance: {
        band: string;
        title: string;
        summary: string;
        empirical?: { accuracy?: number | null; images?: number; coverage?: number };
      } | null;
      threshold_note: string;
    };
    quality: { status: string; score?: number | null; usable?: boolean | null; advice: string };
    applicability: {
      status: "applicable" | "limited";
      label: string;
      domain: { kind: string; label: string; dataset: string; clean_protocol: boolean; intended: string; not_intended: string };
      reasons: string[];
      note: string;
    };
    provenance: {
      model_id: string;
      dataset?: string | null;
      manifest?: string | null;
      manifest_digest?: string | null;
      algorithm_version: string;
      image_sha256: string;
      source: string;
      created_at: string;
    };
    review: {
      status: string;
      reviewer: string;
      reviewed_at: string;
      note: string;
      corrected?: { crop: string; disease: string } | null;
      history_entries: number;
    };
    specialist_review_required: boolean;
  };
};

export type Priority = {
  tier: "high" | "medium" | "low";
  score: number;
  factors: Array<{ label: string; weight: number }>;
  explanation: string;
};

type ReviewComment = {
  id: string;
  source_kind: string;
  source_id: string;
  note: string;
  author: string;
  created_at: string;
};

export type QueueItem = {
  id: string;
  kind: "plant_observation" | "frame_finding";
  title: string;
  subtitle: string;
  field_id: string;
  field_name: string;
  project_id: string;
  series_id?: string;
  analysis_id?: string;
  finding_index?: number;
  observation_id?: string;
  created_at: string;
  age_days: number;
  image_url: string | null;
  image_full_url?: string;
  confidence: number | null;
  model: string;
  status: string;
  evidence: Evidence;
  priority: Priority;
  comments: ReviewComment[];
  review_note: string;
  corrected?: { crop: string; disease: string };
  detection?: { class_name: string; confidence: number; x1: number; y1: number; x2: number; y2: number };
  history?: Array<{
    id: number;
    decision: string;
    crop: string;
    disease: string;
    note: string;
    reviewer: string;
    created_at: string;
  }>;
  is_demo?: boolean;
};

export type QueueResponse = {
  items: QueueItem[];
  total: number;
  counts: { high: number; medium: number; low: number };
};

export type FieldCard = {
  kind: "field" | "project";
  id: string;
  field_id: string;
  project_id: string;
  name: string;
  crop: string;
  season: string;
  area_ha: number | null;
  soil: string;
  notes: string;
  is_demo: boolean;
  observations_total: number;
  confirmed_problems: number;
  pending_review: number;
  latest_observation: {
    id: string;
    created_at: string;
    crop: string;
    disease: string;
    review_status: string;
    evidence: Evidence;
    image_url: string | null;
  } | null;
  photos: number;
  series_count: number;
  project_is_demo: boolean;
  project_stats: {
    photos: number;
    ready: number;
    waiting: number;
    errors: number;
    findings: number;
    reviewed: number;
    pending_review: number;
  } | null;
  updated_at: string;
};

export type OverviewData = {
  organization: { name: string; unit: string; footer: string; logo: string };
  counts: {
    fields: number;
    real_fields: number;
    projects: number;
    demo_projects: number;
    area_ha: number;
    observations: number;
    confirmed: number;
    pending_review: number;
    queue_high: number;
    reports: number;
    tasks_open: number;
  };
  fields: FieldCard[];
  demo: FieldCard[];
  attention: QueueItem[];
  queue_counts: { high: number; medium: number; low: number };
  recent_observations: Array<{
    id: string;
    created_at: string;
    crop: string;
    disease: string;
    field_id: string;
    field_name: string;
    review_status: string;
    confidence: number;
    evidence: Evidence;
    image_url: string | null;
  }>;
  recent_reports: Array<{
    report_id: string;
    title: string;
    generated_at: string;
    frames: number;
    findings: number;
    pdf_url: string;
    signed: boolean;
  }>;
  tasks: FieldTask[];
};

export type ObservationDetail = {
  id: string;
  created_at: string;
  sector_id: string;
  field_id: string;
  crop: string;
  disease: string;
  confidence: number;
  needs_review: boolean;
  model: string;
  source: string;
  image_sha256: string;
  image_path: string;
  review_status: string;
  corrected_crop: string;
  corrected_disease: string;
  reviewer: string;
  reviewed_at: string;
  review_note: string;
  payload: { alternatives?: Array<{ label: string; confidence: number }>; [key: string]: unknown };
  history: Array<{
    id: number;
    decision: string;
    crop: string;
    disease: string;
    note: string;
    reviewer: string;
    created_at: string;
  }>;
  evidence: Evidence;
  image_url: string | null;
};

type EconomicsScenario = {
  id: string;
  label: string;
  note: string;
  loss_pct: number;
  potential_loss_rub: number;
  prevented_loss_rub: number;
  response_effectiveness_pct: number;
};

export type EconomicsData = {
  field: {
    field_id: string;
    name: string;
    crop: string;
    season: string;
    area_ha: number;
    project_id: string;
  };
  measured: {
    area_ha: number;
    surveys: number;
    observations_total: number;
    observations_confirmed: number;
    observations_pending: number;
    observations_corrected: number;
    observations_rejected: number;
    service_cost_total: number;
    service_hours_total: number;
    service_records: number;
    equipment_count: number;
  };
  assumptions: Record<string, number>;
  assumption_labels: Record<string, string>;
  survey_cost: {
    field_labor_rub?: number;
    travel_labor_rub?: number;
    labor_rub: number;
    travel_rub: number;
    processing_rub: number;
    kardon_rub: number;
    total_rub: number;
    per_ha_rub: number | null;
    per_survey_rub: number | null;
  };
  baseline: {
    manual_processing_hours_per_survey: number;
    manual_processing_cost_rub: number;
    total_rub: number;
    per_ha_rub: number | null;
  };
  efficiency: {
    manual_hours_total: number;
    kardon_hours_total: number;
    saved_hours: number;
    saved_hours_per_survey: number;
    saved_rub: number;
    saved_per_ha_rub: number | null;
    known_savings: boolean;
  };
  plan_vs_actual: {
    planned_cost_rub: number;
    actual_cost_rub: number;
    delta_rub: number | null;
    available: boolean;
  };
  loss_scenarios: EconomicsScenario[];
  limitations: string[];
};

export type EconomicsSensitivity = {
  field_id: string;
  x: { key: string; label: string; values: number[] };
  y: { key: string; label: string; values: number[] };
  metric: { key: string; label: string; values: number[][] };
  min: number;
  max: number;
  base: { x: number; y: number };
  note: string;
  limitations: string[];
};

export type FarmEconomics = {
  fields: EconomicsData[];
  totals: {
    fields: number;
    area_ha: number;
    survey_cost_rub: number;
    baseline_cost_rub: number;
    cost_per_ha_rub: number | null;
    saved_hours: number;
    saved_rub: number;
    service_cost_rub: number;
  };
  loss_scenarios: Array<{ id: string; label: string; potential_loss_rub: number; prevented_loss_rub: number }>;
  assumptions: Record<string, number>;
  limitations: string[];
};

export type FieldDetail = {
  field: {
    field_id: string;
    name: string;
    crop: string;
    season: string;
    area_ha: number;
    soil: string;
    notes: string;
    project_id: string;
    created_at: string;
    updated_at: string;
  };
  is_demo: boolean;
  observations: ObservationDetail[];
  stats: {
    observations_total: number;
    confirmed: number;
    pending: number;
    corrected: number;
    rejected: number;
    series: number;
    photos: number;
  };
  latest_confirmed: {
    id: string;
    crop: string;
    disease: string;
    reviewed_at: string;
    reviewer: string;
  } | null;
  project_id: string;
  project: Project | null;
  tasks: FieldTask[];
  economics: EconomicsData;
  queue: QueueResponse;
  timeline?: FieldTimeline;
  reports: Record<string, string>;
};

type FieldTimeline = {
  observations: Array<{
    id: string;
    date: string;
    created_at: string;
    crop: string;
    disease: string;
    review_status: string;
    confirmed: boolean;
    confidence: number | null;
    evidence_label: string | null;
  }>;
  confirmed_changes: Array<{ date: string; kind: string; text: string }>;
  series: Array<{
    series_id: string;
    name: string;
    date: string;
    location: string;
    frames: number;
    means: Record<string, number | null>;
    quality: Record<string, number | null>;
    change_from_previous?: {
      series_id: string;
      date: string;
      deltas: Record<string, number | null>;
      comparable: boolean;
      warnings: string[];
    };
  }>;
  notes: string[];
};

export type FieldTask = {
  id: string;
  field_id: string;
  project_id: string;
  title: string;
  description: string;
  kind: "review" | "survey" | "treatment" | "other";
  status: "open" | "done";
  priority: number;
  source_kind: string;
  source_id: string;
  created_at: string;
  updated_at: string;
  completed_at: string;
};

export type LearningSummary = {
  counts: {
    total: number;
    confirmed: number;
    corrected: number;
    rejected: number;
    pending: number;
    deferred: number;
    exportable: number;
    low_confidence_pending: number;
    duplicate_groups: number;
  };
  by_status: Record<string, number>;
  recent_corrected: Array<Record<string, unknown>>;
  duplicates: Array<{ sha256: string; observations: string[] }>;
  exports: { jsonl: string; csv: string };
  split_policy: string;
  reference: string;
};

type BiolabTraitStat = {
  n: number;
  raw_n?: number;
  mean: number;
  sd: number;
  median: number;
  ci95_low?: number | null;
  ci95_high?: number | null;
  min: number;
  max: number;
  cv_pct: number | null;
  unit_values?: Record<string, number>;
};

export type BiolabObservation = {
  id: string;
  study_id: string;
  group_id: string;
  plant_label: string;
  captured_at: string;
  day_index: number;
  filename: string;
  image_sha256: string;
  width: number;
  height: number;
  calibration_px_per_cm: number | null;
  algorithm_version?: string;
  measurement_history?: Array<{
    at: string;
    from_version: string;
    to_version: string;
    changed_traits: string[];
    changed_count: number;
    quality_changed: boolean;
  }>;
  created_at: string;
  image_url: string;
  metrics: Record<string, number | null | number[]>;
  quality: { usable?: boolean; flags?: string[] };
};

type BiolabGroup = {
  id: string;
  study_id: string;
  name: string;
  treatment: string;
  n: number;
  units?: number;
  repeated_plants?: number;
  replicates?: Array<{ plant_label: string; photos: number }>;
  traits: Record<string, BiolabTraitStat>;
};

type BiolabAnalytics = {
  correlations: {
    traits: Array<{ key: string; label: string }>;
    matrix: Array<Array<number | null>>;
    counts: number[][];
    n_units: number;
    min_pair_n: number;
    note: string;
  };
  pca: {
    available: boolean;
    reason?: string;
    n_units: number;
    traits: string[];
    explained?: number[];
    coordinates?: Array<{ group_id: string; group_name: string; plant_label: string; pc: number[] }>;
    loadings?: Array<{ trait: string; label: string; pc: number[] }>;
    note: string;
  };
};

type BiolabComparison = {
  group_a: string;
  group_a_name: string;
  group_b: string;
  group_b_name: string;
  trait: string;
  label: string;
  n_a: number;
  n_b: number;
  raw_n_a?: number;
  raw_n_b?: number;
  repeated_plants_a?: number;
  repeated_plants_b?: number;
  unit?: string;
  repeated_measures?: boolean;
  available: boolean;
  reason?: string;
  mean_a?: number;
  mean_b?: number;
  diff?: number;
  diff_ci95_low?: number;
  diff_ci95_high?: number;
  t?: number;
  df?: number;
  p_value?: number;
  p_holm?: number | null;
  holm_family?: string;
  alpha?: number;
  cohens_d?: number;
  hedges_g?: number;
  verdict?: string;
  mann_whitney?: {
    available: boolean;
    reason?: string;
    u?: number;
    z?: number;
    p_value?: number;
    rank_biserial?: number;
  };
};

export type BiolabStudy = {
  study: {
    id: string;
    name: string;
    crop: string;
    hypothesis: string;
    notes: string;
    conditions?: string;
    design?: Record<string, string>;
    created_at: string;
    updated_at: string;
  };
  groups: BiolabGroup[];
  observations: BiolabObservation[];
  comparisons: BiolabComparison[];
  dynamics: Array<{
    group_id: string;
    group_name: string;
    points: Array<{
      day_index: number;
      captured_at: string;
      n: number;
      n_plants?: number;
      means: Record<string, number>;
      units?: Record<string, number>;
      ci?: Record<string, [number, number]>;
    }>;
  }>;
  correlations?: BiolabAnalytics["correlations"];
  pca?: BiolabAnalytics["pca"];
  calibrated: boolean;
  calibration_summary?: {
    total_photos: number;
    calibrated_photos: number;
    uncalibrated_photos: number;
    values_px_per_cm: number[];
    consistent: boolean;
    status: "none" | "consistent" | "mixed";
    note: string;
  };
  design_labels?: Record<string, string>;
  limitations: string[];
  trait_labels: Record<string, string>;
  method?: {
    algorithm_version: string;
    stats_version: string;
    description: string;
    parameters: Record<string, number>;
    independent_unit: string;
    tests: string;
    holm_alpha: number;
    study_conditions: string;
  };
  reanalysis_history?: Array<{
    observation_id: string;
    at: string;
    from_version: string;
    to_version: string;
    changed_traits: string[];
    changed_count: number;
    quality_changed: boolean;
  }>;
};

export type BiolabStudySummary = {
  id: string;
  name: string;
  crop: string;
  hypothesis: string;
  notes: string;
  created_at: string;
  updated_at: string;
  groups_count: number;
  observations_count: number;
  units_count?: number;
};

export async function importProjectArchive(file: File): Promise<{
  ok: boolean;
  project_id: string;
  project_name: string;
  inserted: Record<string, number>;
  skipped: Record<string, number>;
  files_restored: number;
  files_skipped: number;
  errors: string[];
  note: string;
}> {
  const form = new FormData();
  form.append("file", file);
  return request("/api/intelligence/projects/import", { method: "POST", body: form });
}

export function agroModelLabel(id: string | undefined | null): string {
  if (!id) return "—";
  if (id.includes("plantdoc") && id.includes("clean")) return "Полевая модель · PlantDoc Clean";
  if (id.includes("plantdoc") && id.includes("v2")) return "Полевая модель · PlantDoc v2 (историческая)";
  if (id.includes("plantdoc")) return "Полевая модель · PlantDoc";
  if (id.includes("plantvillage")) return "Лабораторная модель · PlantVillage";
  return id;
}

export function getOverview(): Promise<OverviewData> {
  return request<OverviewData>("/api/intelligence/overview?limit=10");
}

export function getQueue(limit = 150, fieldId?: string): Promise<QueueResponse> {
  const query = new URLSearchParams({ limit: String(limit) });
  if (fieldId) query.set("field_id", fieldId);
  return request<QueueResponse>(`/api/intelligence/queue?${query.toString()}`);
}

export function queueAction(
  itemId: string,
  body: {
    action: "confirm" | "correct" | "reject" | "defer" | "needs_survey" | "comment";
    crop?: string;
    disease?: string;
    note?: string;
    reviewer?: string;
  },
): Promise<{ ok: boolean }> {
  return request(`/api/intelligence/queue/${itemId.split("/").map(encodeURIComponent).join("/")}/action`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

export function getFieldCards(): Promise<{ items: FieldCard[] }> {
  return request<{ items: FieldCard[] }>("/api/intelligence/fields");
}

export function getFieldDetail(fieldId: string): Promise<FieldDetail> {
  return request<FieldDetail>(`/api/intelligence/fields/${encodeURIComponent(fieldId)}`);
}

export function getObservationDetail(observationId: string): Promise<ObservationDetail> {
  return request<ObservationDetail>(`/api/agro/observations/${encodeURIComponent(observationId)}`);
}

export function getAnalysisEvidence(analysisId: string): Promise<{ analysis_id: string; evidence: Evidence; reviews: Record<string, { decision: string; note: string }> }> {
  return request(`/api/intelligence/analysis/${encodeURIComponent(analysisId)}`);
}

export function getEconomics(fieldId: string): Promise<EconomicsData> {
  return request<EconomicsData>(`/api/intelligence/economics/${encodeURIComponent(fieldId)}`);
}

export function getEconomicsSensitivity(
  fieldId: string,
  params: { x: string; y: string; metric: string; steps?: number },
): Promise<EconomicsSensitivity> {
  const query = new URLSearchParams({
    x: params.x,
    y: params.y,
    metric: params.metric,
    steps: String(params.steps ?? 13),
  });
  return request<EconomicsSensitivity>(
    `/api/intelligence/economics/${encodeURIComponent(fieldId)}/sensitivity?${query.toString()}`,
  );
}

export function getFarmEconomics(): Promise<FarmEconomics> {
  return request<FarmEconomics>("/api/intelligence/economics");
}

export function saveEconomicsAssumptions(fieldId: string, values: Record<string, number>): Promise<EconomicsData> {
  return request<EconomicsData>(`/api/intelligence/economics/${encodeURIComponent(fieldId)}/assumptions`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ values }),
  });
}

export function getLearningSummary(): Promise<LearningSummary> {
  return request<LearningSummary>("/api/intelligence/learning");
}

export function listTasks(params?: { status?: string; fieldId?: string; projectId?: string }): Promise<{ items: FieldTask[] }> {
  const query = new URLSearchParams();
  if (params?.status) query.set("status", params.status);
  if (params?.fieldId) query.set("field_id", params.fieldId);
  if (params?.projectId) query.set("project_id", params.projectId);
  const suffix = query.toString() ? `?${query.toString()}` : "";
  return request<{ items: FieldTask[] }>(`/api/tasks${suffix}`);
}

export function createTask(body: {
  title: string;
  description?: string;
  kind?: FieldTask["kind"];
  field_id?: string;
  project_id?: string;
  priority?: number;
}): Promise<{ task: FieldTask }> {
  return request<{ task: FieldTask }>("/api/tasks", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

export function updateTask(taskId: string, body: Partial<Pick<FieldTask, "status" | "title" | "description" | "priority">>): Promise<{ task: FieldTask }> {
  return request<{ task: FieldTask }>(`/api/tasks/${encodeURIComponent(taskId)}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

export function deleteTask(taskId: string): Promise<{ deleted: string }> {
  return request<{ deleted: string }>(`/api/tasks/${encodeURIComponent(taskId)}`, { method: "DELETE" });
}

export function getBiolabStudies(): Promise<{ items: BiolabStudySummary[] }> {
  return request<{ items: BiolabStudySummary[] }>("/api/biolab/studies");
}

export function createBiolabStudy(body: {
  name: string;
  crop?: string;
  hypothesis?: string;
  notes?: string;
  conditions?: string;
  design?: Record<string, string>;
}): Promise<{ study: BiolabStudySummary }> {
  return request<{ study: BiolabStudySummary }>("/api/biolab/studies", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

export function updateBiolabStudy(studyId: string, body: {
  name?: string;
  crop?: string;
  hypothesis?: string;
  notes?: string;
  conditions?: string;
  design?: Record<string, string>;
}): Promise<{ study: BiolabStudySummary }> {
  return request<{ study: BiolabStudySummary }>(`/api/biolab/studies/${encodeURIComponent(studyId)}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

export function getBiolabStudy(studyId: string): Promise<BiolabStudy> {
  return request<BiolabStudy>(`/api/biolab/studies/${encodeURIComponent(studyId)}`);
}

export function createBiolabGroup(studyId: string, body: { name: string; treatment?: string }): Promise<{ group: { id: string } }> {
  return request(`/api/biolab/studies/${encodeURIComponent(studyId)}/groups`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

export async function uploadBiolabObservation(
  studyId: string,
  body: {
    file: File;
    groupId: string;
    plantLabel?: string;
    capturedAt?: string;
    dayIndex?: number;
    calibrationPxPerCm?: string;
  },
): Promise<{ observation: BiolabObservation }> {
  const form = new FormData();
  form.append("file", body.file);
  form.append("group_id", body.groupId);
  form.append("plant_label", body.plantLabel || "");
  form.append("captured_at", body.capturedAt || "");
  form.append("day_index", String(body.dayIndex ?? 0));
  form.append("calibration_px_per_cm", body.calibrationPxPerCm || "");
  return request(`/api/biolab/studies/${encodeURIComponent(studyId)}/observations`, {
    method: "POST",
    body: form,
  });
}

export function deleteBiolabObservation(observationId: string): Promise<{ deleted: string }> {
  return request<{ deleted: string }>(`/api/biolab/observations/${encodeURIComponent(observationId)}`, { method: "DELETE" });
}

export function reanalyzeBiolabStudy(studyId: string): Promise<{ result: { processed: number; changed: number; unchanged: number; missing_files: number; algorithm_version: string } }> {
  return request(`/api/biolab/studies/${encodeURIComponent(studyId)}/reanalyze`, { method: "POST" });
}

export function getAnalysisById(id: string): Promise<Analysis> {
  return request<Analysis>(`/api/analysis/${encodeURIComponent(id)}`);
}

export function observationQueueItem(
  observation: ObservationDetail,
  fieldName: string,
  isDemo = false,
): QueueItem {
  return {
    id: `agro:${observation.id}`,
    kind: "plant_observation",
    title: observation.disease,
    subtitle: `${observation.crop || "Культура не указана"} · ${fieldName}`,
    field_id: observation.field_id,
    field_name: fieldName,
    project_id: "",
    observation_id: observation.id,
    created_at: observation.created_at,
    age_days: observation.evidence.age_days,
    image_url: observation.image_url,
    confidence: observation.confidence,
    model: observation.model,
    status: observation.review_status,
    evidence: observation.evidence,
    priority: {
      tier: "low",
      score: 0,
      factors: [],
      explanation: "Решение специалиста сохраняется в истории наблюдения.",
    },
    comments: [],
    review_note: observation.review_note || "",
    corrected: { crop: observation.corrected_crop || "", disease: observation.corrected_disease || "" },
    history: observation.history,
    is_demo: isDemo,
  };
}
