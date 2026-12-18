import { computed, ref } from "vue";
import type { RouteLocationNormalized } from "vue-router";

/** 面包屑中的一段路径，`to` 为空表示当前页（不可点击） */
export interface Crumb {
  label: string;
  to?: string;
}

export interface TrailEntry {
  label: string;
  to: string;
  path: string;
  routeName: string;
}

/** 顶层导航页面：进入时从「概览」重新开始一条路径 */
const TOP_LEVEL_ROUTES = new Set([
  "dashboard",
  "activities",
  "assets",
  "workflow",
  "deadlines",
  "team",
  "todos",
  "assistant",
  "settings",
]);

const OVERVIEW: TrailEntry = {
  label: "概览",
  to: "/dashboard",
  path: "/dashboard",
  routeName: "dashboard",
};

/** 用户实际点击走过的路径栈（AppLayout 渲染面包屑的数据来源） */
const trail = ref<TrailEntry[]>([]);

export { trail as breadcrumbTrail };

function pathOf(fullPath: string): string {
  return fullPath.split(/[?#]/)[0] ?? fullPath;
}

function entryOf(to: RouteLocationNormalized): TrailEntry {
  return {
    label: (to.meta.title as string | undefined) ?? "概览",
    to: to.fullPath,
    path: to.path,
    routeName: String(to.name ?? ""),
  };
}

/**
 * 路由跳转后更新访问路径栈：
 * - 顶层页面（概览/专利案件/待办复核…）重新开始一条路径
 * - 同页仅 query 变化（筛选、编辑态）只刷新地址，不新增层级
 * - 回到路径栈里已有的页面（面包屑回点 / 浏览器后退）则截断到该页
 * - 其余（详情、流程、新建等子页面）按点击顺序追加
 */
export function recordNavigation(
  to: RouteLocationNormalized,
  from?: RouteLocationNormalized,
) {
  const name = String(to.name ?? "");
  if (!name || name === "login") {
    trail.value = [];
    return;
  }

  const fullPath = to.fullPath;
  const path = to.path;
  const title = (to.meta.title as string | undefined) ?? "概览";

  // 同页仅 query / hash 变化：只更新当前项地址（保留动态标题，如案件名）
  if (from && from.path === path && String(from.name ?? "") === name) {
    const items = trail.value;
    if (items.length) {
      const last = items[items.length - 1];
      trail.value = [...items.slice(0, -1), { ...last, to: fullPath }];
    }
    return;
  }

  if (name === "dashboard") {
    trail.value = [{ ...OVERVIEW, to: fullPath }];
    return;
  }

  if (TOP_LEVEL_ROUTES.has(name)) {
    trail.value = [
      OVERVIEW,
      { label: title, to: fullPath, path, routeName: name },
    ];
    return;
  }

  // 回到路径栈里已有的页面：截断到该页（原路返回）
  const existingIndex = trail.value.findIndex((entry) => entry.path === path);
  if (existingIndex >= 0) {
    const kept = trail.value.slice(0, existingIndex + 1);
    kept[existingIndex] = { ...kept[existingIndex], to: fullPath };
    trail.value = kept;
    return;
  }

  // 首次进入（直接打开链接 / 刷新）：用路由 meta.trail 兜底还原上级
  if (!trail.value.length) {
    const seeded: TrailEntry[] = [OVERVIEW];
    const metaTrail = (to.meta.trail as Crumb[] | undefined) ?? [];
    for (const item of metaTrail) {
      if (!item.to) continue;
      seeded.push({
        label: item.label,
        to: item.to,
        path: pathOf(item.to),
        routeName: "",
      });
    }
    seeded.push(entryOf(to));
    trail.value = seeded;
    return;
  }

  // 同一路由类型的兄弟页（如案件 A → 案件 B）：替换最后一项
  const last = trail.value[trail.value.length - 1];
  if (last && last.routeName === name) {
    trail.value = [...trail.value.slice(0, -1), entryOf(to)];
    return;
  }

  // 普通下钻：追加到路径末尾
  trail.value = [...trail.value, entryOf(to)];
}

/** 当前页加载后更新其在面包屑中的显示名（如案件详情 → 案件名） */
export function setCurrentLabel(label: string, forPath?: string) {
  const items = trail.value;
  if (!items.length || !label) return;
  const last = items[items.length - 1];
  if (forPath && last.path !== forPath) return;
  if (last.label === label) return;
  trail.value = [...items.slice(0, -1), { ...last, label }];
}

/** 在当前页之前确保存在某一级（如直接打开流程页时补上所属案件） */
export function ensureParentCrumb(label: string, to: string) {
  const items = trail.value;
  if (!items.length) return;
  const parentPath = pathOf(to);
  if (items.some((entry) => entry.path === parentPath)) return;
  const current = items[items.length - 1];
  const parent: TrailEntry = {
    label,
    to,
    path: parentPath,
    routeName: "asset-detail",
  };
  trail.value = [...items.slice(0, -1), parent, current];
}

/** 上一页（点击路径的上一站），供「返回」链接使用 */
export function previousCrumb(): { label: string; to: string } | null {
  const items = trail.value;
  if (items.length < 2) return null;
  const prev = items[items.length - 2];
  return { label: prev.label, to: prev.to };
}

/** 「返回」链接：优先回到来路，没有来路时回退到兜底目标 */
export function useBackLink(fallback: { label: string; to: string }) {
  return computed(() => {
    const prev = previousCrumb();
    if (!prev) return fallback;
    if (prev.to.split("?")[0] === "/assets") {
      return { label: "返回案件列表", to: prev.to };
    }
    return { label: `返回${prev.label}`, to: prev.to };
  });
}
