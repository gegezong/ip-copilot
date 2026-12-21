/** 多维表格式视图筛选：条件模型、匹配逻辑与序列化（前后端共用同一套语义） */

export type FilterOp =
  | "contains"
  | "not_contains"
  | "eq"
  | "neq"
  | "gt"
  | "lt"
  | "empty"
  | "not_empty";

export interface ViewFilterCondition {
  id: string;
  field: string;
  op: FilterOp;
  value: string;
}

export interface ViewFilterState {
  logic: "and" | "or";
  conditions: ViewFilterCondition[];
}

export interface FilterFieldDef {
  value: string;
  label: string;
  /** 可选：给定则值输入渲染为下拉；否则为文本/日期输入 */
  options?: string[];
  /** 可选：日期类字段使用 date 输入 */
  kind?: "text" | "date";
}

/** 排序字段与方向芯片类型（与多维表格排序面板一致） */
export interface SortFieldDef {
  value: string;
  label: string;
  kind?: "text" | "number" | "date" | "option";
  icon?: string;
}

/** 多条排序规则：数组顺序即排序优先级，可由拖拽把手调整 */
export interface SortRule {
  field: string;
  dir: "asc" | "desc";
}

export function parseSortRules(raw: string | null): SortRule[] {
  if (!raw) return [];
  try {
    const parsed: unknown = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    return parsed
      .filter((r): r is Record<string, unknown> => Boolean(r && typeof r === "object"))
      .map((r): SortRule => ({ field: String(r.field ?? ""), dir: r.dir === "asc" ? "asc" : "desc" }))
      .filter((r) => Boolean(r.field));
  } catch {
    return [];
  }
}

export function serializeSortRules(rules: SortRule[]): string {
  return JSON.stringify(rules.filter((r) => Boolean(r.field)).map((r) => ({ field: r.field, dir: r.dir })));
}

export const FILTER_OPS: { value: FilterOp; label: string; noValue?: boolean }[] = [
  { value: "contains", label: "包含" },
  { value: "not_contains", label: "不包含" },
  { value: "eq", label: "等于" },
  { value: "neq", label: "不等于" },
  { value: "gt", label: "大于" },
  { value: "lt", label: "小于" },
  { value: "empty", label: "为空", noValue: true },
  { value: "not_empty", label: "不为空", noValue: true },
];

export const NO_VALUE_OPS = new Set<FilterOp>(["empty", "not_empty"]);

/** 多维表格式日期预设：与参考界面保持一致 */
export const DATE_PRESETS = [
  { value: "specific", label: "具体日期" },
  { value: "this_week", label: "本周" },
  { value: "last_week", label: "上周" },
  { value: "this_month", label: "本月" },
  { value: "last_month", label: "上月" },
  { value: "last_7_days", label: "过去 7 天内" },
  { value: "next_7_days", label: "未来 7 天内" },
  { value: "last_30_days", label: "过去 30 天内" },
  { value: "next_30_days", label: "未来 30 天内" },
] as const;

export type DatePresetValue = (typeof DATE_PRESETS)[number]["value"];

/** 条件值编码：date:YYYY-MM-DD 为具体日期，preset:key 为相对日期预设 */
export function encodeDateValue(preset: string, day: string): string {
  return preset === "specific" ? `date:${day}` : `preset:${preset}`;
}

export function decodeDateValue(value: string): { preset: string; day: string } {
  if (value.startsWith("preset:")) return { preset: value.slice(7), day: "" };
  const day = (value.startsWith("date:") ? value.slice(5) : value).slice(0, 10);
  return { preset: "specific", day };
}

function toIsoDate(d: Date): string {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

function addDays(d: Date, n: number): Date {
  const out = new Date(d.getFullYear(), d.getMonth(), d.getDate());
  out.setDate(out.getDate() + n);
  return out;
}

/** 解析日期预设为闭区间 [YYYY-MM-DD, YYYY-MM-DD]；未知预设返回 null */
export function resolveDatePreset(preset: string, base: Date = new Date()): [string, string] | null {
  const today = new Date(base.getFullYear(), base.getMonth(), base.getDate());
  const weekDay = (today.getDay() + 6) % 7; // 周一=0
  switch (preset) {
    // 兼容历史已保存的「今天/明天/昨天」条件，界面不再提供这三项
    case "today":
      return [toIsoDate(today), toIsoDate(today)];
    case "tomorrow":
      return [toIsoDate(addDays(today, 1)), toIsoDate(addDays(today, 1))];
    case "yesterday":
      return [toIsoDate(addDays(today, -1)), toIsoDate(addDays(today, -1))];
    case "this_week":
      return [toIsoDate(addDays(today, -weekDay)), toIsoDate(addDays(today, 6 - weekDay))];
    case "last_week":
      return [toIsoDate(addDays(today, -weekDay - 7)), toIsoDate(addDays(today, -weekDay - 1))];
    case "this_month":
      return [
        toIsoDate(new Date(today.getFullYear(), today.getMonth(), 1)),
        toIsoDate(new Date(today.getFullYear(), today.getMonth() + 1, 0)),
      ];
    case "last_month":
      return [
        toIsoDate(new Date(today.getFullYear(), today.getMonth() - 1, 1)),
        toIsoDate(new Date(today.getFullYear(), today.getMonth(), 0)),
      ];
    case "last_7_days":
      return [toIsoDate(addDays(today, -6)), toIsoDate(today)];
    case "next_7_days":
      return [toIsoDate(today), toIsoDate(addDays(today, 6))];
    case "last_30_days":
      return [toIsoDate(addDays(today, -29)), toIsoDate(today)];
    case "next_30_days":
      return [toIsoDate(today), toIsoDate(addDays(today, 29))];
    default:
      return null;
  }
}

export function emptyViewFilter(): ViewFilterState {
  return { logic: "and", conditions: [] };
}

/** 比较日期或数值；无法解析时按中文字符串比较 */
function compareValues(a: string, b: string): number {
  if (/^\d{4}-\d{2}-\d{2}/.test(a) && /^\d{4}-\d{2}-\d{2}/.test(b)) {
    return a.localeCompare(b);
  }
  const na = Number(a);
  const nb = Number(b);
  if (a !== "" && b !== "" && Number.isFinite(na) && Number.isFinite(nb)) {
    return na - nb;
  }
  return a.localeCompare(b, "zh-CN");
}

export function matchCondition(row: Record<string, unknown>, cond: ViewFilterCondition): boolean {
  const raw = String(row[cond.field] ?? "").trim();
  const target = String(cond.value ?? "").trim();
  if (target.startsWith("preset:") && /^\d{4}-\d{2}-\d{2}/.test(raw)) {
    const range = resolveDatePreset(target.slice(7));
    if (!range) return true;
    const inRange = raw.slice(0, 10) >= range[0] && raw.slice(0, 10) <= range[1];
    return cond.op === "neq" ? !inRange : inRange;
  }
  const normalized = target.startsWith("date:") ? decodeDateValue(target).day : target;
  switch (cond.op) {
    case "contains":
      return raw.toLowerCase().includes(normalized.toLowerCase());
    case "not_contains":
      return !raw.toLowerCase().includes(normalized.toLowerCase());
    case "eq":
      return raw === normalized;
    case "neq":
      return raw !== normalized;
    case "gt":
      return Boolean(raw && normalized) && compareValues(raw, normalized) > 0;
    case "lt":
      return Boolean(raw && normalized) && compareValues(raw, normalized) < 0;
    case "empty":
      return raw === "";
    case "not_empty":
      return raw !== "";
    default:
      return true;
  }
}

/** 只有字段已选且（无需值或值非空）的条件才生效 */
export function effectiveConditions(state: ViewFilterState): ViewFilterCondition[] {
  return state.conditions.filter(
    (c) => c.field && (NO_VALUE_OPS.has(c.op) || String(c.value ?? "").trim() !== ""),
  );
}

export function matchViewFilter(row: Record<string, unknown>, state: ViewFilterState): boolean {
  const list = effectiveConditions(state);
  if (!list.length) return true;
  const results = list.map((c) => matchCondition(row, c));
  return state.logic === "or" ? results.some(Boolean) : results.every(Boolean);
}

/** 序列化为后端可解析的 JSON 字符串；无条件时返回空串 */
export function serializeViewFilter(state: ViewFilterState): string {
  const list = effectiveConditions(state);
  if (!list.length) return "";
  return JSON.stringify({
    logic: state.logic,
    conditions: list.map(({ field, op, value }) => ({ field, op, value: value.trim() })),
  });
}

/** 解析 localStorage 中的筛选状态并做基本校验 */
export function parseViewFilter(raw: string | null): ViewFilterState {
  if (!raw) return emptyViewFilter();
  try {
    const data = JSON.parse(raw) as Partial<ViewFilterState>;
    const ops = new Set<string>(FILTER_OPS.map((o) => o.value));
    const conditions = Array.isArray(data.conditions)
      ? data.conditions
          .filter(
            (c): c is ViewFilterCondition =>
              Boolean(c) &&
              typeof c.field === "string" &&
              typeof c.op === "string" &&
              ops.has(c.op) &&
              typeof c.value === "string",
          )
          .map((c) => ({
            id: typeof c.id === "string" ? c.id : `f${Math.random().toString(36).slice(2, 9)}`,
            field: c.field,
            op: c.op,
            value: c.value,
          }))
      : [];
    return { logic: data.logic === "or" ? "or" : "and", conditions };
  } catch {
    return emptyViewFilter();
  }
}
