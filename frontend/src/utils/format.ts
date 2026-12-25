/** 后端日期时间统一为 UTC 且不带时区，补 Z 后按本地时区解析。 */
export function parseServerDateTime(value?: string | null): Date | null {
  if (!value) return null;
  const text = value.trim().replace(" ", "T");
  const hasTime = /\d{1,2}:\d{2}/.test(text);
  const hasZone = /([zZ]|[+-]\d{2}:?\d{2})$/.test(text);
  const date = new Date(hasTime && !hasZone ? `${text}Z` : text);
  return Number.isNaN(date.getTime()) ? null : date;
}

export function formatDate(value?: string | null): string {
  if (!value) return "–";
  return value.slice(0, 10).replace(/-/g, ".");
}

export function formatShortDate(value?: string | null): string {
  if (!value) return "–";
  const text = value.slice(0, 10);
  return text.slice(5).replace("-", "月") + "日";
}

/** 日期时间统一展示为「YYYY-MM-DD HH:mm」（本地时区，24 小时制）。 */
export function formatDateTime(value?: string | null): string {
  if (!value) return "–";
  const date = parseServerDateTime(value);
  if (!date) return value;
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

/** 按本地时区取日期部分，用于对 UTC 时间戳展示日期。 */
export function formatLocalDate(value?: string | null): string {
  const date = parseServerDateTime(value);
  if (!date) return formatDate(value);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${date.getFullYear()}.${pad(date.getMonth() + 1)}.${pad(date.getDate())}`;
}

/** 本地时区的「YYYY-MM-DD」当日字符串，供表单默认值使用。 */
export function localDateString(date = new Date()): string {
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

export function dayNumber(value?: string | null): string {
  if (!value) return "–";
  return String(Number(value.slice(8, 10)));
}

export function weekday(value?: string | null): string {
  if (!value) return "";
  const date = new Date(`${value.slice(0, 10)}T00:00:00`);
  return ["周日", "周一", "周二", "周三", "周四", "周五", "周六"][date.getDay()] ?? "";
}

export function isUrgent(value?: string | null): boolean {
  if (!value) return false;
  const diff = new Date(`${value.slice(0, 10)}T00:00:00`).getTime() - Date.now();
  return diff <= 7 * 24 * 3600 * 1000;
}

export function formatMoney(value?: number | string | null): string {
  if (typeof value === "string" && value.trim() && !/^-?\d+(\.\d+)?$/.test(value.trim())) {
    return value;
  }
  const amount = Number(value ?? 0);
  if (!Number.isFinite(amount)) return "0.00";
  return amount.toLocaleString("zh-CN", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

export function initials(name: string): string {
  const value = name.trim();
  if (!value) return "–";
  const parts = value.split(/\s+/);
  if (parts.length > 1) {
    return (parts[0][0] + parts[1][0]).toUpperCase();
  }
  return value.slice(0, 2);
}

export function formatSize(bytes?: number | null): string {
  if (!bytes || bytes <= 0) return "–";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

/** 发明人内部分隔符（顿号/逗号/分号等历史写法）统一视为分隔。 */
const INVENTOR_SEPARATORS = /[、,，;；/]+/;

/** 将任意分隔写法的发明人串规范为「单空格分隔」。 */
export function formatInventors(value?: string | null): string {
  return (value ?? "")
    .split(INVENTOR_SEPARATORS)
    .map((part) => part.replace(/\s+/g, " ").trim())
    .filter(Boolean)
    .join(" ");
}

/** 发明人串 → 名字数组（标签输入与展示拆分用）。 */
export function splitInventors(value?: string | null): string[] {
  const normalized = formatInventors(value);
  return normalized ? normalized.split(" ") : [];
}
