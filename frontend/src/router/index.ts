import { createRouter, createWebHistory } from "vue-router";
import AppLayout from "@/components/AppLayout.vue";
import { useSessionStore } from "@/stores/session";
import { recordNavigation } from "@/utils/breadcrumb";

// 仅管理员可访问的路由（菜单同步隐藏）
const ADMIN_ONLY_PREFIXES = ["/settings"];
function isAdminOnly(path: string): boolean {
  return ADMIN_ONLY_PREFIXES.some((p) => path === p || path.startsWith(`${p}/`));
}

// 路由对应的页面权限 key（与后端 permission_service.PAGES 一致）
function requiredRoutePage(path: string): string | null {
  if (path === "/dashboard") return "dashboard";
  if (path === "/activities") return "activities";
  if (path === "/assets/new") return "asset_create";
  if (path === "/assets/import" || path.startsWith("/assets/import/")) return "asset_import";
  if (/^\/assets\/\d+\/flow\/?$/.test(path)) return "asset_flow";
  if (path === "/assets" || path.startsWith("/assets/")) return "assets";
  if (path === "/deadlines") return "deadlines";
  if (path === "/fees") return "fees";
  if (path === "/todos" || path === "/reviews") return "todos";
  if (path === "/assistant") return "assistant";
  if (path === "/team" || path.startsWith("/team/")) return "team";
  if (path === "/settings") return "settings";
  return null;
}

// 需要具体功能权限的路由：未开放对应功能时跳回概览
function requiredRouteFeature(path: string): string | null {
  if (path === "/assets/new") return "asset_create";
  if (path === "/assets/import" || path.startsWith("/assets/import/")) return "asset_import";
  if (/^\/assets\/\d+\/flow\/?$/.test(path)) return "workflow_ops";
  return null;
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
          path: "activities",
          name: "activities",
          component: () => import("@/views/ActivitiesView.vue"),
          meta: { title: "最近动态" },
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
          meta: { title: "新建案件", trail: [{ label: "专利案件", to: "/assets" }] },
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
          path: "deadlines",
          name: "deadlines",
          component: () => import("@/views/DeadlinesView.vue"),
          meta: { title: "期限管理" },
        },
        {
          path: "fees",
          name: "fees",
          component: () => import("@/views/FeesView.vue"),
          meta: { title: "费用管理" },
        },
        {
          path: "team",
          name: "team",
          component: () => import("@/views/TeamView.vue"),
          meta: { title: "人员管理" },
        },
        {
          path: "todos",
          name: "todos",
          component: () => import("@/views/TodosView.vue"),
          meta: { title: "待办复核" },
        },
        {
          path: "reviews",
          redirect: "/todos",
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
  const page = requiredRoutePage(to.path);
  if (page && !session.canPage(page) && to.path !== "/dashboard") {
    return { path: "/dashboard" };
  }
  const feature = requiredRouteFeature(to.path);
  if (feature && !session.can(feature)) {
    return { path: "/dashboard" };
  }
  return true;
});

// 每次跳转成功后记录访问路径，面包屑与「返回」都沿这条路径走
router.afterEach((to, from) => {
  recordNavigation(to, from);
});

export default router;
