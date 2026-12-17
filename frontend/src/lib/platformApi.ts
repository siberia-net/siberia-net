import { request as apiRequest, type TerrainModel } from "./api";

async function request<T = unknown>(path: string, init: RequestInit = {}): Promise<T> {
  const token = window.localStorage.getItem("kardon:session") || "";
  const headers = new Headers(init.headers || {});
  if (token) headers.set("Authorization", `Bearer ${token}`);
  return apiRequest<T>(path, { ...init, headers });
}

export type Enterprise = {
  id: string;
  name: string;
  description: string;
  region: string;
  profile?: string;
  is_demo: number | boolean;
  created_at: string;
};
export type BootInfo = {
  enterprises: Enterprise[];
  default_enterprise_id: string;
  demo_enterprise_id: string;
  backend: string;
  box_mode: boolean;
  profiles?: Record<string, { id: string; label: string; description: string; departments: string[]; sections: string[] }>;
  demo_scenarios?: Array<{ id: string; label: string; profile: string; description: string }>;
  auth?: { enabled: boolean; users_count: number; roles: Record<string, string> };
};
export type Department = { id: string; name: string; kind: string; head: string; notes: string };
export type Field = {
  id: string;
  enterprise_id: string;
  department_id: string;
  parcel_id: string;
  name: string;
  crop: string;
  area_ha: number;
  soil: string;
  notes: string;
  department_name?: string;
  parcel_name?: string;
};
export type Parcel = {
  id: string;
  enterprise_id: string;
  name: string;
  area_ha: number;
  status: string;
  purpose: string;
  description: string;
  history_notes: string;
  soil: Record<string, unknown>;
  climate: Record<string, unknown>;
  geo: Record<string, unknown>;
  cost_assumptions: Record<string, unknown>;
  economics?: Record<string, unknown>;
  created_at?: string;
  known: string[];
  missing: string[];
  assets: string[];
  total_cost?: number;
};
export type HealthState = "operational" | "attention" | "check" | "fault" | "retired" | "insufficient_data";
export type Equipment = {
  id: string;
  enterprise_id: string;
  department_id: string;
  department_name?: string;
  name: string;
  category: string;
  category_label: string;
  manufacturer: string;
  model: string;
  serial: string;
  inventory_no: string;
  acquired_at: string;
  responsible: string;
  location: string;
  status_override: string;
  retired_at: string;
  notes: string;
  source: string;
  external_id: string;
  health_state?: HealthState;
  health_label?: string;
  health_reasons?: string[];
  health?: HealthDetail;
  maintenance?: MaintenanceRecord[];
  metrics?: MetricRecord[];
  documents?: PlatformDocument[];
  memory?: MemoryEntry[];
  operation?: DemoOperation | null;
};
export type HealthDetail = {
  state: HealthState;
  label: string;
  previous_state?: string;
  reasons: string[];
  metrics: Array<{ metric: string; label: string; value: number; unit: string; recorded_at: string; source: string; attention_limit?: number | null; check_limit?: number | null; direction?: string }>;
  incidents: Incident[];
  open_incidents: Incident[];
  history: StateHistory[];
  method_note: string;
  evaluated_at: string;
};
export type MetricRecord = { id: string; equipment_id: string; recorded_at: string; metric: string; value: number; unit: string; source: string };
export type MaintenanceRecord = { id: string; equipment_id: string; date: string; kind: string; description: string; cost: number; hours: number; responsible: string; document_id?: string };
export type Incident = {
  id: string;
  equipment_id: string;
  equipment_name?: string;
  date: string;
  title: string;
  description: string;
  source: string;
  severity: string;
  verification_status: string;
  responsible: string;
  conclusion: string;
  health_state?: string;
};
export type StateHistory = { id: string; equipment_id: string; changed_at: string; previous_state: string; new_state: string; reason: string; source: string; incident_id: string };
export type DemoOperation = { id: string; equipment_id: string; name: string; state: string; reason: string; responsible: string; confirmed_by: string; confirmed_at: string; log: Array<{ at: string; state: string; reason: string; actor: string }> };
export type MemoryEntry = {
  id: string;
  enterprise_id: string;
  kind: string;
  kind_label: string;
  category: string;
  category_label: string;
  title: string;
  body: string;
  author: string;
  observed_at: string;
  context?: Record<string, any>;
  outcome?: Record<string, any>;
  status: string;
  tags: string[];
  linked: Array<{ entity_type: string; entity_id: string }>;
  links?: Array<{ entity_type: string; entity_id: string }>;
  source_document_id?: string;
  history?: Array<{ id: string; action: string; changed_at: string; actor: string; note: string }>;
  document?: PlatformDocument | null;
  created_at: string;
  updated_at: string;
};
export type PlatformDocument = {
  id: string;
  title: string;
  filename: string;
  source: string;
  doc_date: string;
  ocr_text: string;
  engine: string;
  status: string;
  linked: Array<{ entity_type: string; entity_id: string }>;
  created_at: string;
};
export type ProductionRecord = {
  id: string;
  enterprise_id: string;
  department_id: string;
  department_name?: string;
  field_id: string;
  field_name?: string;
  kind: string;
  title: string;
  record_date: string;
  quantity: number;
  unit: string;
  value_rub: number;
  description: string;
  source: string;
  responsible: string;
  external_id: string;
  meta?: Record<string, unknown>;
};
export type Observation = {
  id: string;
  enterprise_id: string;
  department_id: string;
  field_id: string;
  parcel_id: string;
  kind: string;
  title: string;
  body: string;
  observed_at: string;
  author: string;
  evidence_type: string;
  payload: Record<string, any>;
  review_status: string;
  reviewer?: string;
  review_note?: string;
  source?: string;
  image_url?: string;
  memory_id?: string;
};
export type Overview = {
  enterprise: Enterprise;
  departments: Department[];
  fields: Field[];
  parcels: Parcel[];
  equipment: Equipment[];
  equipment_state_counts: Record<string, number>;
  incidents: Incident[];
  production_records: ProductionRecord[];
  production_series: ProductionRecord[];
  expenses: { total: number; by_category: Record<string, number>; count: number };
  memory: MemoryEntry[];
  observations: Observation[];
  documents: PlatformDocument[];
  documents_count: number;
  notifications: Array<{ id: string; title: string; body: string; target: string; read: boolean; created_at: string }>;
  storage: { backend: string; edition: string };
};
export type PlantModelInfo = {
  active: string;
  available: boolean;
  models: Array<{ id: string; classes: number; size_mb: number }>;
  metrics: Record<string, unknown>;
};
export type BoxStatus = {
  edition: string;
  version: string;
  concept_note: string;
  services: Array<{ id: string; label: string; ok: boolean; detail: string }>;
  storage: { data_dir: string; bytes: number; media_dir: string };
  counts: Record<string, number>;
  backups: string[];
  backend: string;
  pack: { ok: boolean; components: number; bytes: number };
};

export const STATE_LABELS: Record<string, string> = {
  operational: "Исправно",
  attention: "Требуется внимание",
  check: "Требуется проверка",
  fault: "Зарегистрирована неисправность",
  retired: "Выведено из эксплуатации",
  insufficient_data: "Недостаточно данных",
};
export const CATEGORY_LABELS: Record<string, string> = {
  agri_drone: "Сельскохозяйственный беспилотник",
  ground_machinery: "Наземная сельскохозяйственная техника",
  livestock_equipment: "Оборудование животноводческого комплекса",
  poultry_equipment: "Оборудование птицефабрики",
  feeding: "Система кормления",
  cleaning: "Оборудование уборки помещений",
  stationary_sensor: "Стационарный датчик",
  other: "Прочее производственное оборудование",
};
export const MEMORY_KIND_LABELS: Record<string, string> = {
  observation: "Наблюдение",
  assumption: "Предположение",
  confirmed_fact: "Подтверждённый факт",
  decision: "Принятое решение",
  recommendation: "Рекомендация",
};
export const MEMORY_CATEGORY_LABELS: Record<string, string> = {
  field: "Поле и земля",
  equipment: "Оборудование",
  crop: "Растениеводство",
  livestock: "Животноводство",
  poultry: "Птицеводство",
  economics: "Экономика",
  documents: "Документы",
  general: "Общее",
};

export function qs(params: Record<string, string | number | boolean | undefined>): string {
  const s = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== "") s.set(key, String(value));
  }
  const text = s.toString();
  return text ? `?${text}` : "";
}

export const pl = {
  boot: () => request<BootInfo>("/api/platform/boot"),
  createEnterprise: (body: Record<string, unknown>) => request<Enterprise>("/api/platform/enterprises", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  updateEnterprise: (id: string, body: Record<string, unknown>) => request<Enterprise>(`/api/platform/enterprises/${encodeURIComponent(id)}`, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  overview: (enterpriseId: string) => request<Overview>(`/api/platform/overview${qs({ enterprise_id: enterpriseId })}`),
  seedDemo: (scenario = "mixed", force = true) => request<{ enterprise_id: string; synthetic?: boolean; seeded?: boolean; scenario?: string }>("/api/platform/demo/seed", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ scenario, force }) }),
  resetDemo: () => request<{ enterprise_id: string }>("/api/platform/demo/reset", { method: "POST" }),
  removeDemo: () => request<{ ok: boolean; removed: number }>("/api/platform/demo/remove", { method: "POST" }),
  demoScenarios: () => request<{ items: Array<{ id: string; label: string; profile: string; description: string }>; default: string }>("/api/platform/demo/scenarios"),
  createDepartment: (enterpriseId: string, body: Record<string, unknown>) => request(`/api/platform/departments${qs({ enterprise_id: enterpriseId })}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  fields: (enterpriseId: string) => request<{ items: Field[] }>(`/api/platform/fields${qs({ enterprise_id: enterpriseId })}`),
  fieldDetail: (id: string) => request<Field & { observations: Observation[]; memory: MemoryEntry[]; documents: PlatformDocument[]; production: ProductionRecord[]; parcel?: Parcel; timeline?: ContextEvent[] }>(`/api/platform/fields/${encodeURIComponent(id)}`),
  createField: (enterpriseId: string, body: Record<string, unknown>) => request(`/api/platform/fields${qs({ enterprise_id: enterpriseId })}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  parcels: (enterpriseId: string) => request<{ items: Parcel[] }>(`/api/platform/parcels${qs({ enterprise_id: enterpriseId })}`),
  globalSearch: (enterpriseId: string, query: string) => request<{ items: SearchHit[]; total: number; groups: Record<string, number> }>(`/api/platform/search${qs({ enterprise_id: enterpriseId, query })}`),
  context: (entityType: string, entityId: string) => request<{ timeline: ContextEvent[]; counts: Record<string, number>; total: number }>(`/api/platform/knowledge/context/${entityType}/${encodeURIComponent(entityId)}`),
  handover: (enterpriseId: string, departmentId = "") => request<Record<string, any>>(`/api/platform/knowledge/handover${qs({ enterprise_id: enterpriseId, department_id: departmentId })}`),
  handoverPdfUrl: (enterpriseId: string, departmentId = "") => `/api/platform/knowledge/handover.pdf${qs({ enterprise_id: enterpriseId, department_id: departmentId })}`,
  entityLinks: (enterpriseId: string) => request<Record<string, any>>(`/api/platform/knowledge/entity-links${qs({ enterprise_id: enterpriseId })}`),
  confirmEntityLink: (body: Record<string, unknown>) => request<Record<string, any>>("/api/platform/knowledge/entity-links/confirm", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  enterprisePassport: (enterpriseId: string) => request<Record<string, any>>(`/api/platform/enterprise/passport${qs({ enterprise_id: enterpriseId })}`),
  enterprisePassportUrl: (enterpriseId: string) => `/api/platform/enterprise/passport${qs({ enterprise_id: enterpriseId })}`,
  enterprisePassportPdfUrl: (enterpriseId: string) => `/api/platform/reports/enterprise-passport.pdf${qs({ enterprise_id: enterpriseId })}`,
  adaptersExportUrl: (enterpriseId: string, entity = "equipment", format = "json") => `/api/platform/adapters/export${qs({ enterprise_id: enterpriseId, entity, format })}`,
  duplicates: (enterpriseId: string) => request<{ items: Array<Record<string, any>>; count: number }>(`/api/platform/knowledge/duplicates${qs({ enterprise_id: enterpriseId })}`),
  knowledgeInsights: (enterpriseId: string) => request<{ items: Array<{ id: string; kind: string; title: string; statement: string; evidence: Array<Record<string, any>>; route?: { section: string; tab?: string; item?: string }; priority: number; requires_review: boolean }>; count: number; summary: Record<string, number>; note: string }>(`/api/platform/knowledge/insights${qs({ enterprise_id: enterpriseId })}`),
  landEconomics: (parcelId: string) => request<Record<string, any>>(`/api/platform/land/economics/${encodeURIComponent(parcelId)}`),
  landEconomicsCompare: (enterpriseId: string) => request<Record<string, any>>(`/api/platform/land/economics${qs({ enterprise_id: enterpriseId })}`),
  fieldEconomics: (fieldId: string) => request<Record<string, any>>(`/api/intelligence/economics/${encodeURIComponent(fieldId)}`),
  saveFieldEconomics: (fieldId: string, values: Record<string, number>) =>
    request<Record<string, any>>(`/api/intelligence/economics/${encodeURIComponent(fieldId)}/assumptions`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ values }),
    }),
  fieldEconomicsPdfUrl: (fieldId: string) => `/api/intelligence/reports/economics/${encodeURIComponent(fieldId)}.pdf`,
  fieldEconomicsCsvUrl: (fieldId: string) => `/api/intelligence/reports/economics/${encodeURIComponent(fieldId)}.csv`,
  exportBundleUrl: (enterpriseId: string) => `/api/platform/export/bundle${qs({ enterprise_id: enterpriseId })}`,
  batchPreview: (enterpriseId: string, files: File[], mode: string, ocr: boolean) => {
    const form = new FormData();
    for (const file of files) form.append("files", file);
    form.append("enterprise_id", enterpriseId);
    form.append("mode", mode);
    form.append("ocr", String(ocr));
    return request<Record<string, any>>("/api/platform/import/batch/preview", { method: "POST", body: form });
  },
  batchConfirm: (enterpriseId: string, files: File[], mode: string, ocr: boolean) => {
    const form = new FormData();
    for (const file of files) form.append("files", file);
    form.append("enterprise_id", enterpriseId);
    form.append("mode", mode);
    form.append("ocr", String(ocr));
    return request<Record<string, any>>("/api/platform/import/batch/confirm", { method: "POST", body: form });
  },
  importJobs: (enterpriseId: string) => request<{ items: Array<Record<string, any>> }>(`/api/platform/import/jobs${qs({ enterprise_id: enterpriseId })}`),
  cancelImportJob: (enterpriseId: string, jobId: string) => request<Record<string, any>>(`/api/platform/import/jobs/${encodeURIComponent(jobId)}/cancel`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ enterprise_id: enterpriseId }) }),
  adapters: () => request<{ items: Array<Record<string, any>>; contract: Record<string, any>; boundary: string }>("/api/platform/adapters"),
  registerAdapter: (body: Record<string, unknown>) => request<Record<string, any>>("/api/platform/adapters/register", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  deleteAdapter: (id: string) => request<Record<string, any>>(`/api/platform/adapters/${encodeURIComponent(id)}`, { method: "DELETE" }),
  previewAdapter: (id: string, enterpriseId: string, file: File) => {
    const form = new FormData();
    form.append("file", file);
    form.append("enterprise_id", enterpriseId);
    return request<Record<string, any>>(`/api/platform/adapters/${encodeURIComponent(id)}/preview`, { method: "POST", body: form });
  },
  applyAdapter: (id: string, enterpriseId: string, file: File, mapping: Record<string, string>) => {
    const form = new FormData();
    form.append("file", file);
    form.append("enterprise_id", enterpriseId);
    form.append("mapping", JSON.stringify(mapping || {}));
    return request<Record<string, any>>(`/api/platform/adapters/${encodeURIComponent(id)}/apply`, { method: "POST", body: form });
  },
  authLogin: (enterpriseId: string, username: string, password: string) => request<Record<string, any>>("/api/platform/auth/login", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ enterprise_id: enterpriseId, username, password }) }),
  authLogout: (token: string) => request<Record<string, any>>("/api/platform/auth/logout", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ token }) }),
  authMode: (enabled: boolean) => request<Record<string, any>>("/api/platform/auth/mode", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ enabled }) }),
  users: (enterpriseId: string) => request<{ items: Array<Record<string, any>>; roles: Record<string, string> }>(`/api/platform/users${qs({ enterprise_id: enterpriseId })}`),
  createUser: (body: Record<string, unknown>) => request<Record<string, any>>("/api/platform/users", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  updateUser: (id: string, body: Record<string, unknown>) => request<Record<string, any>>(`/api/platform/users/${encodeURIComponent(id)}`, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  deleteUser: (id: string) => request<Record<string, any>>(`/api/platform/users/${encodeURIComponent(id)}`, { method: "DELETE" }),
  parcelDetail: (id: string) => request<Parcel & { documents: PlatformDocument[]; memory: MemoryEntry[]; observations: Observation[]; fields: Field[]; total_cost: number }>(`/api/platform/parcels/${encodeURIComponent(id)}`),
  createParcel: (enterpriseId: string, body: Record<string, unknown>) => request<Parcel>(`/api/platform/parcels${qs({ enterprise_id: enterpriseId })}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  updateParcel: (id: string, body: Record<string, unknown>) => request<Parcel>(`/api/platform/parcels/${encodeURIComponent(id)}`, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  equipment: (enterpriseId: string, category = "") => request<{ items: Equipment[]; categories: Record<string, string>; states: Record<string, string> }>(`/api/platform/equipment${qs({ enterprise_id: enterpriseId, category })}`),
  equipmentDetail: (id: string) => request<Equipment & { timeline?: ContextEvent[] }>(`/api/platform/equipment/${encodeURIComponent(id)}`),
  createEquipment: (enterpriseId: string, body: Record<string, unknown>) => request<Equipment>(`/api/platform/equipment${qs({ enterprise_id: enterpriseId })}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  updateEquipment: (id: string, body: Record<string, unknown>) => request<Equipment>(`/api/platform/equipment/${encodeURIComponent(id)}`, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  addMaintenance: (id: string, body: Record<string, unknown>) => request(`/api/platform/equipment/${encodeURIComponent(id)}/maintenance`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  addMetric: (id: string, body: Record<string, unknown>) => request(`/api/platform/equipment/${encodeURIComponent(id)}/metrics`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  createIncident: (id: string, body: Record<string, unknown>) => request<Incident>(`/api/platform/equipment/${encodeURIComponent(id)}/incidents`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  incidents: (enterpriseId: string) => request<{ items: Incident[] }>(`/api/platform/incidents${qs({ enterprise_id: enterpriseId })}`),
  updateIncident: (id: string, body: Record<string, unknown>) => request<Incident>(`/api/platform/incidents/${encodeURIComponent(id)}`, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  notifications: (enterpriseId: string) => request<{ items: Overview["notifications"] }>(`/api/platform/notifications${qs({ enterprise_id: enterpriseId })}`),
  safetyStart: (equipmentId: string) => request<DemoOperation>("/api/platform/safety/demo/start", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ equipment_id: equipmentId }) }),
  safetyFault: (equipmentId: string) => request<{ incident: Incident; operation: DemoOperation; health: HealthDetail }>("/api/platform/safety/demo/fault", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ equipment_id: equipmentId }) }),
  safetyResume: (equipmentId: string, confirmedBy: string, conclusion: string) => request<{ operation: DemoOperation; health: HealthDetail }>("/api/platform/safety/demo/confirm-resume", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ equipment_id: equipmentId, confirmed_by: confirmedBy, conclusion, confirm: true }) }),
  safetyReset: (equipmentId: string) => request("/api/platform/safety/demo/reset", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ equipment_id: equipmentId }) }),
  memory: (params: Record<string, string | number | undefined>) => request<{ items: MemoryEntry[]; total: number; mode: string; backend: string }>(`/api/platform/memory${qs(params)}`),
  memoryCreate: (body: Record<string, unknown>) => request<MemoryEntry>("/api/platform/memory", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  memoryDetail: (id: string) => request<MemoryEntry>(`/api/platform/memory/${encodeURIComponent(id)}`),
  memoryUpdate: (id: string, body: Record<string, unknown>) => request<MemoryEntry>(`/api/platform/memory/${encodeURIComponent(id)}`, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  memoryArchive: (id: string) => request(`/api/platform/memory/${encodeURIComponent(id)}/archive`, { method: "POST" }),
  memoryRestore: (id: string) => request(`/api/platform/memory/${encodeURIComponent(id)}/restore`, { method: "POST" }),
  memoryExport: (enterpriseId: string, format: string) => `/api/platform/memory/export${qs({ enterprise_id: enterpriseId, format })}`,
  documents: (enterpriseId: string, query = "") => request<{ items: PlatformDocument[] }>(`/api/platform/documents${qs({ enterprise_id: enterpriseId, query })}`),
  uploadDocument: (enterpriseId: string, file: File, meta: { title?: string; source?: string; doc_date?: string; ocr?: boolean; entity_type?: string; entity_id?: string }) => {
    const form = new FormData();
    form.append("file", file);
    form.append("enterprise_id", enterpriseId);
    form.append("title", meta.title || file.name);
    form.append("source", meta.source || "upload");
    form.append("doc_date", meta.doc_date || "");
    form.append("ocr", String(meta.ocr ?? true));
    form.append("entity_type", meta.entity_type || "");
    form.append("entity_id", meta.entity_id || "");
    return request<PlatformDocument>("/api/platform/documents/upload", { method: "POST", body: form });
  },
  documentToMemory: (id: string, body: Record<string, unknown> = {}) => request<MemoryEntry>(`/api/platform/documents/${encodeURIComponent(id)}/to-memory`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  production: (enterpriseId: string, filters: Record<string, string | undefined> = {}) => request<{ items: ProductionRecord[] }>(`/api/platform/performance${qs({ enterprise_id: enterpriseId, ...filters })}`),
  createProduction: (body: Record<string, unknown>) => request<ProductionRecord>("/api/platform/production", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  observations: (enterpriseId: string, filters: Record<string, string | undefined> = {}) => request<{ items: Observation[] }>(`/api/platform/observations${qs({ enterprise_id: enterpriseId, ...filters })}`),
  reviewObservation: (id: string, body: Record<string, unknown>) => request<Observation>(`/api/platform/observations/${encodeURIComponent(id)}/review`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  plantModel: () => request<PlantModelInfo>("/api/platform/plants/model"),
  selectPlantModel: (model: string) => request<PlantModelInfo>("/api/platform/plants/select", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ model }) }),
  diagnosePlant: (enterpriseId: string, file: Blob, filename: string, meta: { field_id?: string; department_id?: string; observed_at?: string; author?: string; model?: string }) => {
    const form = new FormData();
    form.append("file", file, filename);
    form.append("enterprise_id", enterpriseId);
    for (const [key, value] of Object.entries(meta)) if (value) form.append(key, value);
    return request<Observation>("/api/platform/plants/diagnose", { method: "POST", body: form });
  },
  diagnosePlantBatch: (enterpriseId: string, files: File[], meta: { field_id?: string; department_id?: string; observed_at?: string; author?: string; model?: string }) => {
    const form = new FormData();
    for (const item of files) form.append("files", item, item.name);
    form.append("enterprise_id", enterpriseId);
    for (const [key, value] of Object.entries(meta)) if (value) form.append(key, value);
    return request<{
      items: Array<{ file: string; ok: boolean; observation?: Observation; error?: string; duplicate?: boolean }>;
      total: number;
      created: number;
      duplicates: number;
      errors: number;
    }>("/api/platform/plants/diagnose-batch", { method: "POST", body: form });
  },
  demoAssetUrl: (path: string) => `/api/platform/demo-asset/${path.split("/").map(encodeURIComponent).join("/")}`,
  previewTableImport: (enterpriseId: string, entity: string, file: File) => {
    const form = new FormData();
    form.append("file", file);
    form.append("enterprise_id", enterpriseId);
    form.append("entity", entity);
    return request<{ entity: string; filename: string; columns: string[]; suggested_mapping: Record<string, string>; field_labels: Record<string, string>; preview: Array<Record<string, unknown>>; total_rows: number; source_hash: string; warning: string }>("/api/platform/import/table/preview", { method: "POST", body: form });
  },
  confirmTableImport: (enterpriseId: string, entity: string, file: File, mapping: Record<string, string>) => {
    const form = new FormData();
    form.append("file", file);
    form.append("enterprise_id", enterpriseId);
    form.append("entity", entity);
    form.append("mapping", JSON.stringify(mapping));
    return request<Record<string, unknown>>("/api/platform/import/table/confirm", { method: "POST", body: form });
  },
  exportUrl: (enterpriseId: string, format = "json") => `/api/platform/export${qs({ enterprise_id: enterpriseId, format })}`,
  reportEnterpriseUrl: (enterpriseId: string) => `/api/platform/reports/enterprise.pdf${qs({ enterprise_id: enterpriseId })}`,
  reportFieldUrl: (id: string) => `/api/platform/reports/field/${id}.pdf`,
  reportFieldCsvUrl: (id: string) => `/api/platform/reports/field/${id}.csv`,
  parcelMaterials: (parcelId: string) => request<{ parcel_id: string; items: TerrainModel[]; assets: string[]; documents: PlatformDocument[]; total_assets: number }>(`/api/platform/parcels/${parcelId}/materials`),
  uploadParcelMaterial: (parcelId: string, file: File, meta: { name?: string; source?: string }) => {
    const form = new FormData();
    form.append("file", file);
    if (meta.name) form.append("name", meta.name);
    if (meta.source) form.append("source", meta.source);
    return request<TerrainModel>(`/api/platform/parcels/${parcelId}/materials`, { method: "POST", body: form });
  },
  unlinkParcelMaterial: (parcelId: string, modelId: string) => request<{ ok: boolean }>(`/api/platform/parcels/${parcelId}/materials/${modelId}`, { method: "DELETE" }),
  reportParcelUrl: (id: string) => `/api/platform/reports/parcel/${id}.pdf`,
  reportEquipmentUrl: (id: string) => `/api/platform/reports/equipment/${id}.pdf`,
  pgStatus: () => request<Record<string, any>>("/api/platform/integrations/postgres"),
  pgTest: (body: Record<string, unknown>) => request<{ ok: boolean; error?: string; version?: string; detail?: string }>("/api/platform/integrations/postgres/test", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  pgSave: (body: Record<string, unknown>) => request<Record<string, any>>("/api/platform/integrations/postgres/save", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  pgSwitch: (mode: string) => request<Record<string, any>>("/api/platform/integrations/postgres/switch", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ mode }) }),
  pgMigrate: (preview = false) => request<Record<string, any>>(`/api/platform/integrations/postgres/migrate${qs({ preview })}`, { method: "POST" }),
  pgBackup: () => request<Record<string, any>>("/api/platform/integrations/postgres/backup", { method: "POST" }),
  oneCStatus: (enterpriseId: string) => request<Record<string, any>>(`/api/platform/integrations/1c${qs({ enterprise_id: enterpriseId })}`),
  oneCConfig: (body: Record<string, unknown>) => request<Record<string, any>>("/api/platform/integrations/1c/config", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  oneCTest: (enterpriseId: string) => request<{ ok: boolean; detail: string }>("/api/platform/integrations/1c/test", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ enterprise_id: enterpriseId }) }),
  oneCStandSeed: (enterpriseId: string) => request<{ ok: boolean; rows: number; note: string }>("/api/platform/integrations/1c/stand/seed", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ enterprise_id: enterpriseId }) }),
  oneCExport: (enterpriseId: string, entity: string, format: string, confirm: boolean, profileId = "", selectedIds = "") => request<Record<string, any>>(`/api/platform/integrations/1c/export${qs({ enterprise_id: enterpriseId, entity, format, confirm, profile_id: profileId, selected_ids: selectedIds })}`),
  oneCImportPreview: (enterpriseId: string, entity: string, profileId = "") => request<Record<string, any>>("/api/platform/integrations/1c/import/preview", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ enterprise_id: enterpriseId, entity, profile_id: profileId }) }),
  oneCImportConfirm: (enterpriseId: string, previewId: string) => request<Record<string, any>>("/api/platform/integrations/1c/import/confirm", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ enterprise_id: enterpriseId, preview_id: previewId }) }),
  oneCProfileSave: (body: Record<string, unknown>) => request<Record<string, any>>("/api/platform/integrations/1c/profiles", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  oneCProfileDelete: (id: string, enterpriseId: string) => request<Record<string, any>>(`/api/platform/integrations/1c/profiles/${encodeURIComponent(id)}${qs({ enterprise_id: enterpriseId })}`, { method: "DELETE" }),
  journal: (enterpriseId: string) => request<{ items: Array<Record<string, any>> }>(`/api/platform/integrations/journal${qs({ enterprise_id: enterpriseId })}`),
  boxStatus: () => request<BoxStatus>("/api/platform/box/status"),
  boxBackup: (note = "") => request<{ name: string; bytes: number; path: string; sha256?: string }>("/api/platform/box/backup", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ note }) }),
  boxEvents: (enterpriseId = "") => request<{ items: Array<Record<string, any>> }>(`/api/platform/box/events${qs({ enterprise_id: enterpriseId })}`),
  boxSchedule: (body: Record<string, unknown>) => request<Record<string, any>>("/api/platform/box/schedule", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  boxVerify: (name: string) => request<Record<string, any>>("/api/platform/box/backups/verify", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name }) }),
  boxRestore: (name: string, newName: string) => request<Record<string, any>>("/api/platform/box/backups/restore", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name, new_name: newName }) }),
};

export type SearchHit = { type: string; type_label: string; id: string; title: string; subtitle: string; date: string; section: string; tab: string; item: string };
export type ContextEvent = { date: string; kind: string; kind_label: string; title: string; detail: string; source_id: string; route?: { section: string; tab: string; item: string } };
