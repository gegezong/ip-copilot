import { describe, expect, it } from "vitest";
import {
  DATE_PRESETS,
  decodeDateValue,
  effectiveConditions,
  encodeDateValue,
  matchViewFilter,
  parseSortRules,
  parseViewFilter,
  resolveDatePreset,
  serializeSortRules,
  serializeViewFilter,
  type ViewFilterState,
} from "./viewFilter";

const rows = [
  { name: "药品专利", owner: "张三", stage: "撰写中", filed_on: "2026-01-10" },
  { name: "芯片封装", owner: "李四", stage: "已授权", filed_on: "2026-03-20" },
  { name: "医疗器械", owner: "", stage: "已授权", filed_on: "" },
];

function state(conditions: ViewFilterState["conditions"], logic: "and" | "or" = "and"): ViewFilterState {
  return { logic, conditions };
}

describe("viewFilter", () => {
  it("无条件时全部通过", () => {
    expect(matchViewFilter(rows[0], state([]))).toBe(true);
    expect(serializeViewFilter(state([]))).toBe("");
  });

  it("支持包含 / 不包含 / 等于 / 不等于", () => {
    expect(rows.filter((r) => matchViewFilter(r, state([{ id: "1", field: "name", op: "contains", value: "专利" }])))).toHaveLength(1);
    expect(rows.filter((r) => matchViewFilter(r, state([{ id: "1", field: "name", op: "not_contains", value: "专" }])))).toHaveLength(2);
    expect(rows.filter((r) => matchViewFilter(r, state([{ id: "1", field: "stage", op: "eq", value: "已授权" }])))).toHaveLength(2);
    expect(rows.filter((r) => matchViewFilter(r, state([{ id: "1", field: "stage", op: "neq", value: "已授权" }])))).toHaveLength(1);
  });

  it("支持为空 / 不为空且无需值", () => {
    expect(rows.filter((r) => matchViewFilter(r, state([{ id: "1", field: "owner", op: "empty", value: "" }])))).toHaveLength(1);
    expect(rows.filter((r) => matchViewFilter(r, state([{ id: "1", field: "filed_on", op: "not_empty", value: "" }])))).toHaveLength(2);
  });

  it("支持日期与数值的大小比较，空值不参与", () => {
    expect(rows.filter((r) => matchViewFilter(r, state([{ id: "1", field: "filed_on", op: "gt", value: "2026-02-01" }])))).toHaveLength(1);
    expect(rows.filter((r) => matchViewFilter(r, state([{ id: "1", field: "filed_on", op: "lt", value: "2026-02-01" }])))).toHaveLength(1);
  });

  it("支持所有(AND) / 任一(OR) 组合逻辑", () => {
    const conds: ViewFilterState["conditions"] = [
      { id: "1", field: "stage", op: "eq", value: "已授权" },
      { id: "2", field: "owner", op: "empty", value: "" },
    ];
    expect(rows.filter((r) => matchViewFilter(r, state(conds, "and")))).toHaveLength(1);
    expect(rows.filter((r) => matchViewFilter(r, state(conds, "or")))).toHaveLength(2);
  });

  it("忽略未填写值的条件，并可序列化往返", () => {
    const s = state([
      { id: "1", field: "stage", op: "eq", value: "已授权" },
      { id: "2", field: "name", op: "contains", value: "  " },
    ]);
    expect(effectiveConditions(s)).toHaveLength(1);
    const parsed = parseViewFilter(serializeViewFilter(s));
    expect(parsed.conditions).toHaveLength(1);
    expect(parsed.conditions[0].field).toBe("stage");
    expect(matchViewFilter(rows[1], parsed)).toBe(true);
    expect(matchViewFilter(rows[0], parsed)).toBe(false);
  });

  it("损坏的本地存储回退为空条件", () => {
    expect(parseViewFilter("not json").conditions).toHaveLength(0);
  });

  it("日期预设与具体日期编解码一致", () => {
    expect(encodeDateValue("specific", "2026-12-18")).toBe("date:2026-12-18");
    expect(decodeDateValue("date:2026-12-18")).toEqual({ preset: "specific", day: "2026-12-18" });
    expect(decodeDateValue("preset:today")).toEqual({ preset: "today", day: "" });
    expect(DATE_PRESETS.map((p) => p.label)).not.toContain("今天");
    expect(DATE_PRESETS.map((p) => p.label)).not.toContain("明天");
    expect(DATE_PRESETS.map((p) => p.label)).not.toContain("昨天");
    expect(resolveDatePreset("today", new Date(2026, 11, 18))).toEqual(["2026-12-18", "2026-12-18"]);
    expect(resolveDatePreset("last_7_days", new Date(2026, 11, 18))).toEqual(["2026-12-12", "2026-12-18"]);
    expect(resolveDatePreset("this_week", new Date(2026, 11, 18))).toEqual(["2026-12-14", "2026-12-20"]);
  });

  it("日期预设在匹配与序列化中真实生效", () => {
    const base = new Date(2026, 11, 18);
    const now = new Date();
    const today = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
    const todayRows = [
      { filed_on: today },
      { filed_on: "2026-12-10" },
      { filed_on: "" },
    ];
    const cond: ViewFilterState["conditions"] = [
      { id: "1", field: "filed_on", op: "eq", value: encodeDateValue("specific", today) },
    ];
    expect(todayRows.filter((r) => matchViewFilter(r, state(cond)))).toHaveLength(1);
    const parsed = parseViewFilter(serializeViewFilter(state(cond)));
    expect(todayRows.filter((r) => matchViewFilter(r, parsed))).toHaveLength(1);
    expect(resolveDatePreset("last_month", base)).toEqual(["2026-11-01", "2026-11-30"]);
  });

  it("多条排序规则按数组顺序往返序列化", () => {
    const rules = [
      { field: "stage", dir: "asc" as const },
      { field: "filed_on", dir: "desc" as const },
    ];
    expect(parseSortRules(serializeSortRules(rules))).toEqual(rules);
    expect(parseSortRules("bad json")).toEqual([]);
    expect(parseSortRules(serializeSortRules([{ field: "", dir: "asc" }]))).toEqual([]);
  });
});
