export type OfflineDocument = {
  url: string;
  title: string;
  saved_at: string;
};

const KEY = "kardon:offline-docs.v1";
const CACHE = "kardon-docs-v1";

function read(): OfflineDocument[] {
  try {
    const value = JSON.parse(window.localStorage.getItem(KEY) || "[]") as OfflineDocument[];
    return Array.isArray(value) ? value : [];
  } catch {
    return [];
  }
}

function write(items: OfflineDocument[]): void {
  try {
    window.localStorage.setItem(KEY, JSON.stringify(items.slice(0, 40)));
  } catch {
    // приватный режим
  }
}

export function listOfflineDocuments(): OfflineDocument[] {
  return read();
}

export async function saveOfflineDocument(url: string, title: string): Promise<OfflineDocument> {
  if (!("caches" in window)) throw new Error("Офлайн-хранилище недоступно в этом браузере.");
  const absolute = new URL(url, window.location.origin).href;
  const response = await fetch(absolute);
  if (!response.ok) throw new Error(`Не удалось сохранить документ: HTTP ${response.status}`);
  const cache = await caches.open(CACHE);
  await cache.put(absolute, response.clone());
  const item: OfflineDocument = { url: absolute, title, saved_at: new Date().toISOString() };
  write([item, ...read().filter((entry) => entry.url !== absolute)]);
  return item;
}

export async function removeOfflineDocument(url: string): Promise<void> {
  if ("caches" in window) {
    const cache = await caches.open(CACHE);
    await cache.delete(url);
  }
  write(read().filter((entry) => entry.url !== url));
}
