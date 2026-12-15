import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import type { Enterprise, HealthState } from "../../lib/platformApi";

export type PlatformSectionId = "farm" | "equipment" | "land" | "production" | "memory" | "integrations" | "settings" | "box";

export type PlatformCtx = {
  enterpriseId: string;
  enterprise: Enterprise | null;
  enterprises: Enterprise[];
  section: PlatformSectionId;
  tab: string;
  item: string;
  setEnterpriseId: (id: string) => void;
  reloadBoot: () => Promise<void>;
  openDemo: () => Promise<void>;
  go: (section: PlatformSectionId, params?: { tab?: string; item?: string; enterprise?: string }) => void;
  bump: () => void;
  version: number;
};

export function StatePill({ state, label }: { state: string; label?: string }) {
  return <span className={`pf-state is-${state}`}><i aria-hidden="true" />{label || state}</span>;
}

export function KindPill({ kind, label }: { kind: string; label?: string }) {
  return <span className={`pf-kind is-${kind}`}>{label || kind}</span>;
}

export function useLoad<T>(loader: () => Promise<T>, deps: unknown[]) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [nonce, setNonce] = useState(0);
  const mounted = useRef(true);
  useEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; };
  }, []);
  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError("");
    loader()
      .then((value) => { if (!cancelled) setData(value); })
      .catch((exc) => { if (!cancelled) setError(exc instanceof Error ? exc.message : String(exc)); })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, nonce]);
  const reload = useCallback(() => setNonce((value) => value + 1), []);
  return { data, error, loading, reload, setData };
}

export function Rub({ value }: { value: number | null | undefined }) {
  if (value === null || value === undefined || !Number.isFinite(value)) return <>—</>;
  return <>{Math.round(value).toLocaleString("ru-RU")} ₽</>;
}

export function FieldLabel({ label, children }: { label: string; children: ReactNode }) {
  return <label className="pf-field"><span>{label}</span>{children}</label>;
}

export function healthTone(state: HealthState | string | undefined): string {
  return state || "insufficient_data";
}
