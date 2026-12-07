import { getVersion } from "@tauri-apps/api/app";
import { invoke } from "@tauri-apps/api/core";
import { check, type Update } from "@tauri-apps/plugin-updater";
import { relaunch } from "@tauri-apps/plugin-process";
import { createDeltaBackup } from "./api";
import { isDesktop } from "./desktop";

export type UpdateInfo = {
  available: boolean;
  current: string;
  version?: string;
  notes?: string;
  date?: string;
};

export type InstallProgress = {
  phase: "idle" | "backup" | "download" | "install" | "ready" | "error";
  downloaded: number;
  total: number;
  percent: number;
  message: string;
};

const CHECK_KEY = "kardon:update-check";
const REMIND_KEY = "kardon:update-remind";
const DAY = 24 * 60 * 60 * 1000;

let pending: Update | null = null;

export function updaterSupported(): boolean {
  return isDesktop;
}

export async function currentVersion(): Promise<string> {
  try {
    return await getVersion();
  } catch {
    return "";
  }
}

export async function checkForUpdates(): Promise<UpdateInfo> {
  const current = (await currentVersion()) || "1.3.0";
  if (!updaterSupported()) {
    return { available: false, current, notes: "desktop-only" };
  }
  const update = await check();
  pending = update;
  try {
    window.localStorage.setItem(CHECK_KEY, new Date().toISOString());
  } catch {
    // приватный режим
  }
  if (!update) return { available: false, current };
  return {
    available: true,
    current,
    version: update.version,
    notes: update.body || "",
    date: update.date || "",
  };
}

export function remindedRecently(): boolean {
  try {
    const value = Number(window.localStorage.getItem(REMIND_KEY) || 0);
    return Number.isFinite(value) && Date.now() - value < DAY;
  } catch {
    return false;
  }
}

export function remindLater(): void {
  try {
    window.localStorage.setItem(REMIND_KEY, String(Date.now()));
  } catch {
    // приватный режим
  }
}

export function lastCheck(): string {
  try {
    return window.localStorage.getItem(CHECK_KEY) || "";
  } catch {
    return "";
  }
}

export async function installUpdate(onProgress: (progress: InstallProgress) => void): Promise<void> {
  const update = pending ?? (await check());
  if (!update) throw new Error("Обновление не найдено.");
  pending = update;
  onProgress({ phase: "backup", downloaded: 0, total: 0, percent: 0, message: "Создаём резервную копию…" });
  await createDeltaBackup("Перед обновлением приложения");
  onProgress({ phase: "install", downloaded: 0, total: 0, percent: 0, message: "Останавливаем локальные службы…" });
  try {
    await invoke("prepare_update");
  } catch {
    // В браузерной версии команды нет; установка доступна только в приложении.
  }
  let total = 0;
  let downloaded = 0;
  onProgress({ phase: "download", downloaded: 0, total: 0, percent: 0, message: "Скачиваем обновление…" });
  await update.downloadAndInstall((event) => {
    if (event.event === "Started") {
      total = event.data.contentLength || 0;
      onProgress({ phase: "download", downloaded: 0, total, percent: 0, message: "Скачиваем обновление…" });
    } else if (event.event === "Progress") {
      downloaded += event.data.chunkLength || 0;
      onProgress({
        phase: "download",
        downloaded,
        total,
        percent: total ? Math.min(99, Math.round((downloaded / total) * 100)) : 0,
        message: "Скачиваем обновление…",
      });
    } else if (event.event === "Finished") {
      onProgress({ phase: "install", downloaded: total, total, percent: 99, message: "Устанавливаем…" });
    }
  });
  onProgress({ phase: "ready", downloaded: total, total, percent: 100, message: "Обновление установлено. Перезапустите приложение." });
}

export async function restartApplication(): Promise<void> {
  await relaunch();
}

export function autoCheckDue(): boolean {
  try {
    const stamp = window.localStorage.getItem(CHECK_KEY);
    if (!stamp) return true;
    const checked = Date.parse(stamp);
    return !Number.isFinite(checked) || Date.now() - checked > DAY;
  } catch {
    return true;
  }
}
