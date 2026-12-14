export const CATEGORY_RU: Record<string, string> = {
  wildfire: "Пожар",
  fire: "Огонь",
  smoke: "Дым",
  fire_and_smoke: "Огонь и дым",
  uncertain: "Нужна проверка",
  clear: "Без признаков",
  unavailable: "Модель недоступна",
  objects: "Люди и транспорт",
  vegetation: "Растительность",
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

export function friendlyError(exc: unknown): string {
  const raw = errorMessage(exc);
  if (/failed to fetch|networkerror|load failed|fetch/i.test(raw)) {
    return "Нет связи с локальным сервером KARDON. Проверьте, что приложение запущено, и повторите действие.";
  }
  if (/HTTP 5\d\d|internal server error|traceback/i.test(raw)) {
    return "Операция не завершилась из-за внутренней ошибки. Данные не потеряны — попробуйте ещё раз или откройте «Настройки → Расширенные».";
  }
  if (/HTTP 413|too large|больше \d+ (МБ|мб)/i.test(raw)) {
    return raw.replace(/^HTTP \d+:\s*/, "");
  }
  if (/^\s*[\[{]/.test(raw) || raw.includes('{"detail"')) {
    return "Сервер вернул ошибку в неожиданном формате. Попробуйте повторить действие.";
  }
  return raw.replace(/^HTTP \d+:\s*/, "");
}

export function formatDate(value: string | null | undefined, withTime = false): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value.slice(0, 16).replace("T", " ");
  return new Intl.DateTimeFormat("ru-RU", {
    day: "2-digit",
    month: "short",
    year: date.getFullYear() === new Date().getFullYear() ? undefined : "numeric",
    ...(withTime ? { hour: "2-digit", minute: "2-digit" } : {}),
  }).format(date);
}

export function formatRub(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return "—";
  return `${Math.round(value).toLocaleString("ru-RU")} ₽`;
}

export function pluralRu(count: number, one: string, few: string, many: string): string {
  const mod10 = Math.abs(count) % 10;
  const mod100 = Math.abs(count) % 100;
  if (mod10 === 1 && mod100 !== 11) return one;
  if (mod10 >= 2 && mod10 <= 4 && (mod100 < 12 || mod100 > 14)) return few;
  return many;
}
