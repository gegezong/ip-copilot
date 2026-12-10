import { createRouter, createWebHistory } from "vue-router";
import AppLayout from "@/components/AppLayout.vue";
import { useSessionStore } from "@/stores/session";

// 只读用户不可访问的路由（菜单同步隐藏）
const ADMIN_ONLY_PREFIXES = ["/team", "/settings", "/assets/import", "/assets/new"];
function isAdminOnly(path: string): boolean {
  return ADMIN_ONLY_PREFIXES.some((p) => path === p || path.startsWith(`${p}/`)) ||
    /^\/assets\/\d+\/flow\/?$/.test(path);
}

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: "/login",
      name: "login",
      component: () => import("@/views/LoginView.vue"),
      meta: { title: "登录" },
    },
    {
      path: "/",
      component: AppLayout,
      children: [
        { path: "", redirect: "/dashboard" },
        {
          path: "dashboard",
          name: "dashboard",
          component: () => import("@/views/OverviewView.vue"),
          meta: { title: "概览" },
        },
        {
          path: "assets",
          name: "assets",
          component: () => import("@/views/AssetsView.vue"),
          meta: { title: "专利案件" },
        },
        {
          path: "assets/import",
          name: "asset-import",
          component: () => import("@/views/ImportView.vue"),
          meta: { title: "Excel 数据导入", trail: [{ label: "专利案件", to: "/assets" }] },
        },
        {
          path: "assets/new",
          name: "asset-create",
          component: () => import("@/views/AssetCreateView.vue"),
          meta: { title: "新建专利案件", trail: [{ label: "专利案件", to: "/assets" }] },
        },
        {
          path: "assets/:id",
          name: "asset-detail",
          component: () => import("@/views/AssetDetailView.vue"),
          meta: { title: "案件详情", trail: [{ label: "专利案件", to: "/assets" }] },
        },
        {
          path: "assets/:id/flow",
          name: "asset-flow",
          component: () => import("@/views/AssetFlowView.vue"),
          meta: { title: "状态与流程操作", trail: [{ label: "专利案件", to: "/assets" }] },
        },
        {
          path: "workflow",
          name: "workflow",
          component: () => import("@/views/WorkflowView.vue"),
          meta: { title: "流程管理" },
        },
        {
          path: "deadlines",
          name: "deadlines",
          component: () => import("@/views/DeadlinesView.vue"),
          meta: { title: "期限管理" },
        },
        {
          path: "team",
          name: "team",
          component: () => import("@/views/TeamView.vue"),
          meta: { title: "人员管理" },
        },
        {
          path: "reviews",
          name: "reviews",
          component: () => import("@/views/ReviewsView.vue"),
          meta: { title: "待办复核" },
        },
        {
          path: "assistant",
          name: "assistant",
          component: () => import("@/views/AssistantView.vue"),
          meta: { title: "AI 助手" },
        },
        {
          path: "settings",
          name: "settings",
          component: () => import("@/views/SettingsView.vue"),
          meta: { title: "系统设置" },
        },
      ],
    },
    { path: "/:pathMatch(.*)*", redirect: "/dashboard" },
  ],
});

router.beforeEach(async (to) => {
  const session = useSessionStore();
  if (!session.ready) await session.restore();

  if (to.path === "/login") {
    return session.isAuthenticated ? { path: "/dashboard" } : true;
  }
  if (!session.isAuthenticated) {
    return { path: "/login", query: { redirect: to.fullPath } };
  }
  if (!session.isAdmin && isAdminOnly(to.path)) {
    return { path: "/dashboard" };
  }
  return true;
});

export default router;
