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
