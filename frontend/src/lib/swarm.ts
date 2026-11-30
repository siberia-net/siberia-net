export type DroneStatus = "active" | "charging" | "failed" | "compromised";

export type SwarmMetrics = {
  tick: number;
  coverage: number;
  active: number;
  total_drones: number;
  avg_battery: number;
  incidents: number;
  findings: number;
  audit_valid: boolean;
};

export type SwarmDrone = {
  drone_id: string;
  status: DroneStatus;
  battery: number;
  lat: number;
  lon: number;
  remaining_points: number;
  route: [number, number][];
};

export type SwarmFinding = {
  tick: number;
  drone_id: string;
  lat: number;
  lon: number;
  label: string;
  confidence: number;
  source: string;
};

export type SwarmState = {
  metrics: SwarmMetrics;
  config: { n_drones: number; mode: string };
  zone: [number, number][];
  drones: SwarmDrone[];
  findings: SwarmFinding[];
  audit_log: { tick: number; event: string; data: Record<string, unknown> }[];
};

export type StatusMeta = { label: string; tone: "green" | "amber" | "red" };

const BASE = "/api/swarm";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${BASE}${path}`, {
    cache: "no-store",
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
  });
  if (!response.ok) {
    throw new Error(`Пульт ответил ${response.status}`);
  }
  return (await response.json()) as T;
}

export function getSwarmState() {
  return request<SwarmState>("/state");
}

export function stepSwarm(steps = 1) {
  return request<SwarmState>("/step", {
    method: "POST",
    body: JSON.stringify({ steps }),
  });
}

export function presetSwarm(preset: "patrol" | "failure" | "attack") {
  return request<SwarmState>("/preset", {
    method: "POST",
    body: JSON.stringify({ preset }),
  });
}

export function resetSwarm() {
  return request<SwarmState>("/reset", {
    method: "POST",
    body: JSON.stringify({ n_drones: 5 }),
  });
}

export function triggerIncident(
  kind: "failure" | "spoof" | "geofence" | "tamper",
  droneId?: string,
) {
  return request<SwarmState>(`/incidents/${kind}`, {
    method: "POST",
    body: JSON.stringify(droneId ? { drone_id: droneId } : {}),
  });
}

export function reportUrl() {
  return `${BASE}/report`;
}

export function statusMeta(status: DroneStatus): StatusMeta {
  switch (status) {
    case "active":
      return { label: "В работе", tone: "green" };
    case "charging":
      return { label: "На зарядке", tone: "amber" };
    case "failed":
      return { label: "Отказ", tone: "red" };
    default:
      return { label: "Сигнал потерян", tone: "red" };
  }
}

export function findingTone(label: string): "amber" | "red" | "bone" {
  if (/задымл|огон|пожар/i.test(label)) return "red";
  if (/сухостой|вырубк|ветровал/i.test(label)) return "amber";
  return "bone";
}

export function isCivilFinding(label: string) {
  return !/техник|человек|транспорт/i.test(label);
}

export function batteryTone(value: number): "green" | "amber" | "red" {
  if (value <= 20) return "red";
  if (value <= 45) return "amber";
  return "green";
}
