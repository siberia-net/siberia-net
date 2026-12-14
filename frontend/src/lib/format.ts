export const CATEGORY_RU: Record<string, string> = {
  wildfire: "Пожар",
  fire: "Огонь",
  smoke: "Дым",
  fire_and_smoke: "Огонь и дым",
  uncertain: "Нужна проверка",
  clear: "Без признаков",
  unavailable: "Модель недоступна",
  objects: "Люди и транспорт",
};

export const OBJECT_CLASS_RU: Record<string, string> = {
  person: "Человек",
  car: "Автомобиль",
  truck: "Грузовик",
  bus: "Автобус",
  motorcycle: "Мотоцикл",
  bicycle: "Велосипед",
};

export const OBJECT_CLASS_COLOR: Record<string, string> = {
  person: "#a8c39a",
  car: "#e0b563",
  truck: "#d98a75",
  bus: "#8fb3cb",
  motorcycle: "#c9a46a",
  bicycle: "#b79cc9",
};

export const STATUS_RU: Record<string, string> = {
  complete: "Полный результат",
  partial: "Частичный результат",
  failed: "Ошибка",
};

export function percent(value: number | null | undefined, digits = 0): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  return `${(value * 100).toFixed(digits)}%`;
}

export function shortDate(value: string, lang = "ru"): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value.slice(0, 16).replace("T", " ");
  return new Intl.DateTimeFormat(lang === "en" ? "en-GB" : "ru-RU", {
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  }).format(date);
}


export function formatBytes(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes <= 0) return "0 Б";
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} КБ`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} МБ`;
}

export function formatMb(mb: number | undefined): string {
  if (!mb || !Number.isFinite(mb) || mb <= 0) return "0 МБ";
  if (mb >= 1024) return `${(mb / 1024).toFixed(2)} ГБ`;
  return `${mb.toFixed(1)} МБ`;
}

export function formatCount(value: number | null | undefined): string {
  return value == null ? "—" : value.toLocaleString("ru-RU");
}

export function errorMessage(exc: unknown): string {
  return exc instanceof Error ? exc.message : String(exc);
}
