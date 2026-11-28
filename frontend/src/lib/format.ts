export const CATEGORY_RU: Record<string, string> = {
  wildfire: "Пожар",
  fire: "Огонь",
  smoke: "Дым",
  fire_and_smoke: "Огонь и дым",
  uncertain: "Нужна проверка",
  clear: "Без признаков",
  unavailable: "Модель недоступна",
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

export function shortDate(value: string): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value.slice(0, 16).replace("T", " ");
  return new Intl.DateTimeFormat("ru-RU", {
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  }).format(date);
}

export function confidenceTone(category: string): string {
  if (category === "fire" || category === "fire_and_smoke" || category === "wildfire") {
    return "var(--clay)";
  }
  if (category === "smoke" || category === "uncertain") return "var(--ochre)";
  if (category === "clear") return "var(--moss)";
  return "var(--muted)";
}
