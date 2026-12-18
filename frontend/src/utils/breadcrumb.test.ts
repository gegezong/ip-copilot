import { beforeEach, describe, expect, it } from "vitest";
import type { RouteLocationNormalized } from "vue-router";
import {
  breadcrumbTrail,
  ensureParentCrumb,
  previousCrumb,
  recordNavigation,
  setCurrentLabel,
  useBackLink,
} from "./breadcrumb";

/** 构造一个最小可用的路由对象（只用到 name/path/fullPath/meta） */
function route(
  name: string,
  fullPath: string,
  meta: Record<string, unknown> = {},
): RouteLocationNormalized {
  const path = fullPath.split(/[?#]/)[0];
  return { name, path, fullPath, meta } as unknown as RouteLocationNormalized;
}

const titles: Record<string, Record<string, unknown>> = {
  dashboard: { title: "概览" },
  assets: { title: "专利案件" },
  todos: { title: "待办复核" },
  "asset-detail": { title: "案件详情", trail: [{ label: "专利案件", to: "/assets" }] },
  "asset-flow": { title: "状态与流程操作", trail: [{ label: "专利案件", to: "/assets" }] },
};

function go(name: string, fullPath: string, from?: RouteLocationNormalized) {
  recordNavigation(route(name, fullPath, titles[name] ?? {}), from);
}

describe("breadcrumb 访问路径栈", () => {
  beforeEach(() => {
    breadcrumbTrail.value = [];
  });

  it("从概览点「去处理」进入详情：路径为 概览 → 案件详情，返回回概览", () => {
    go("dashboard", "/dashboard");
    go("asset-detail", "/assets/5", route("dashboard", "/dashboard"));

    expect(breadcrumbTrail.value.map((e) => e.label)).toEqual(["概览", "案件详情"]);
    setCurrentLabel("一种测试案件", "/assets/5");
    expect(breadcrumbTrail.value.map((e) => e.label)).toEqual(["概览", "一种测试案件"]);
    expect(previousCrumb()).toEqual({ label: "概览", to: "/dashboard" });

    const back = useBackLink({ label: "返回案件列表", to: "/assets" });
    expect(back.value).toEqual({ label: "返回概览", to: "/dashboard" });
  });

  it("从案件列表进入详情：路径为 概览 → 专利案件 → 案件详情，返回回列表", () => {
    go("dashboard", "/dashboard");
    go("assets", "/assets", route("dashboard", "/dashboard"));
    go("asset-detail", "/assets/5", route("assets", "/assets"));

    expect(breadcrumbTrail.value.map((e) => e.label)).toEqual([
      "概览",
      "专利案件",
      "案件详情",
    ]);
    const back = useBackLink({ label: "返回案件列表", to: "/assets" });
    expect(back.value).toEqual({ label: "返回案件列表", to: "/assets" });
  });

  it("直接打开详情（刷新/外链）：按路由 meta.trail 兜底还原上级", () => {
    go("asset-detail", "/assets/5");
    expect(breadcrumbTrail.value.map((e) => e.label)).toEqual([
      "概览",
      "专利案件",
      "案件详情",
    ]);
    expect(previousCrumb()).toEqual({ label: "专利案件", to: "/assets" });
  });

  it("从待办复核进入详情：返回回待办复核", () => {
    go("todos", "/todos?status=open");
    go("asset-detail", "/assets/5", route("todos", "/todos?status=open"));
    expect(breadcrumbTrail.value.map((e) => e.label)).toEqual([
      "概览",
      "待办复核",
      "案件详情",
    ]);
    const back = useBackLink({ label: "返回案件列表", to: "/assets" });
    expect(back.value).toEqual({ label: "返回待办复核", to: "/todos?status=open" });
  });

  it("详情进入流程页：路径为 案件详情 → 状态与流程操作", () => {
    go("assets", "/assets");
    go("asset-detail", "/assets/5", route("assets", "/assets"));
    setCurrentLabel("一种测试案件", "/assets/5");
    go("asset-flow", "/assets/5/flow", route("asset-detail", "/assets/5"));
    setCurrentLabel("状态与流程操作", "/assets/5/flow");
    ensureParentCrumb("一种测试案件", "/assets/5");

    expect(breadcrumbTrail.value.map((e) => e.label)).toEqual([
      "概览",
      "专利案件",
      "一种测试案件",
      "状态与流程操作",
    ]);
    expect(previousCrumb()).toEqual({ label: "一种测试案件", to: "/assets/5" });
  });

  it("直接打开流程页：自动补上所属案件这一级", () => {
    go("asset-flow", "/assets/7/flow");
    ensureParentCrumb("某案件", "/assets/7");
    expect(breadcrumbTrail.value.map((e) => e.label)).toEqual([
      "概览",
      "专利案件",
      "某案件",
      "状态与流程操作",
    ]);
  });

  it("同页仅 query 变化不新增层级，且保留动态标题", () => {
    go("asset-detail", "/assets/5");
    setCurrentLabel("一种测试案件", "/assets/5");
    go("asset-detail", "/assets/5?edit=1", route("asset-detail", "/assets/5"));
    expect(breadcrumbTrail.value.map((e) => e.label)).toEqual(["概览", "专利案件", "一种测试案件"]);
    expect(breadcrumbTrail.value.at(-1)?.to).toBe("/assets/5?edit=1");
  });

  it("面包屑回点已有页面时截断路径（原路返回）", () => {
    go("assets", "/assets");
    go("asset-detail", "/assets/5", route("assets", "/assets"));
    go("assets", "/assets", route("asset-detail", "/assets/5"));
    expect(breadcrumbTrail.value.map((e) => e.label)).toEqual(["概览", "专利案件"]);
  });

  it("同类型兄弟页替换末项（案件 A → 案件 B）", () => {
    go("assets", "/assets");
    go("asset-detail", "/assets/5", route("assets", "/assets"));
    go("asset-detail", "/assets/6", route("asset-detail", "/assets/5"));
    expect(breadcrumbTrail.value.map((e) => e.label)).toEqual([
      "概览",
      "专利案件",
      "案件详情",
    ]);
    expect(breadcrumbTrail.value.at(-1)?.to).toBe("/assets/6");
  });
});
