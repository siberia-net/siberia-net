import { invoke } from "@tauri-apps/api/core";

export const isDesktop = typeof window !== "undefined" && "__TAURI_INTERNALS__" in window;

export async function pickFolder(): Promise<string | null> {
  if (!isDesktop) return null;
  try {
    return (await invoke<string | null>("pick_folder")) || null;
  } catch {
    return null;
  }
}

export async function scanFolder(path: string): Promise<string[]> {
  if (!isDesktop) return [];
  try {
    return await invoke<string[]>("scan_folder", { path });
  } catch {
    return [];
  }
}

export async function hashFiles(paths: string[]): Promise<Array<{ path: string; sha256: string }>> {
  if (!isDesktop) return [];
  try {
    return await invoke<Array<{ path: string; sha256: string }>>("hash_files", { paths });
  } catch {
    return [];
  }
}

export async function desktopInfo(): Promise<Record<string, unknown> | null> {
  if (!isDesktop) return null;
  try {
    return await invoke<Record<string, unknown>>("desktop_info");
  } catch {
    return null;
  }
}
