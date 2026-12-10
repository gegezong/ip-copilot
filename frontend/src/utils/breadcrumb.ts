import { ref } from "vue";

/** 面包屑中的一段路径，`to` 为空表示当前页（不可点击） */
export interface Crumb {
  label: string;
  to?: string;
}

/**
 * 页面内动态覆盖的路径（例如案件详情要把「案件详情」换成案件名）。
 * 为 null 时回落到路由 meta.trail + meta.title。
 */
const override = ref<Crumb[] | null>(null);

export { override as breadcrumbOverride };

export function setBreadcrumb(trail: Crumb[]) {
  override.value = trail;
}

export function clearBreadcrumb() {
  override.value = null;
}
