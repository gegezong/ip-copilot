<template>
  <div class="app-shell" :class="{ 'sidebar-hidden': sidebarHidden }">
    <aside class="sidebar">
      <div class="brand">
        <router-link class="brand-link" to="/dashboard" title="返回概览" aria-label="返回概览">
          <span class="brand-mark">
            <AppIcon name="leaf" :size="18" :stroke-width="1.8" />
          </span>
          <span class="brand-text">
            <span class="brand-name">folio</span>
            <span class="brand-sub">专利管理工作台</span>
          </span>
        </router-link>
      </div>

      <nav class="nav">
        <router-link
          v-for="item in navItems"
          :key="item.path"
          :to="item.path"
          class="nav-item"
          :class="{ active: isActive(item.path) }"
        >
          <AppIcon :name="item.icon" :size="18" />
          <span>{{ item.label }}</span>
          <span v-if="item.badge" class="nav-badge">{{ item.badge }}</span>
        </router-link>
      </nav>

      <div class="sidebar-foot">
        <div class="promo">
          <p class="promo-title">思路更清晰，<br />创新更有可依。</p>
          <p class="promo-text">让每一份创意，都沿着正确的方向前行。</p>
        </div>
        <a class="help" href="https://cponline.cnipa.gov.cn/" target="_blank" rel="noreferrer">
          <AppIcon name="note" :size="16" />
          <span>帮助与资源</span>
        </a>
      </div>
    </aside>

    <div class="main">
      <header class="topbar">
        <button
          class="icon-btn sidebar-toggle"
          type="button"
          :aria-label="sidebarHidden ? '展开侧栏' : '收起侧栏'"
          :aria-pressed="!sidebarHidden"
          aria-keyshortcuts="Control+B"
          @click="toggleSidebar"
        >
          <AppIcon name="panel" :size="19" :stroke-width="1.6" />
          <span class="tip" aria-hidden="true">
            {{ sidebarHidden ? "展开侧栏" : "收起侧栏" }}
            <kbd>{{ shortcutLabel }}</kbd>
          </span>
        </button>
        <nav v-if="crumbs.length" class="crumb" aria-label="面包屑">
          <template v-for="(item, index) in crumbs" :key="`${index}-${item.label}`">
            <span v-if="index" class="crumb-sep" aria-hidden="true">/</span>
            <router-link
              v-if="item.to && index < crumbs.length - 1"
              class="crumb-link"
              :to="item.to"
              :title="item.label"
            >
              {{ item.label }}
            </router-link>
            <span v-else class="crumb-current" :title="item.label" aria-current="page">
              {{ item.label }}
            </span>
          </template>
        </nav>

        <form class="search" @submit.prevent="submitSearch">
          <AppIcon name="search" :size="16" />
          <input v-model="keyword" type="search" placeholder="搜索案件、文档…" />
          <span class="search-kbd">⌘ K</span>
        </form>

        <div class="top-actions">
          <button class="icon-btn" type="button" aria-label="通知">
            <AppIcon name="bell" :size="18" />
            <span v-if="weekDue" class="dot" />
          </button>
          <div class="user-wrap">
            <button class="user" type="button" @click="userMenuOpen = !userMenuOpen">
              <span class="avatar">{{ session.initials }}</span>
              <span class="user-meta">
                <span class="user-name">{{ session.displayName }}</span>
                <span class="user-role">{{ session.roleLabel }}</span>
              </span>
              <AppIcon name="chevron-down" :size="14" class="muted" />
            </button>
            <div v-if="userMenuOpen" class="user-menu">
              <div class="user-menu-head">
                <strong>{{ session.displayName }}</strong>
                <span>@{{ session.username }} · {{ session.roleLabel }}</span>
              </div>
              <button type="button" class="user-menu-item" @click="openPasswordDialog">
                <AppIcon name="note" :size="14" />
                修改密码
              </button>
              <button type="button" class="user-menu-item" @click="logout">
                <AppIcon name="back" :size="14" />
                退出登录
              </button>
            </div>
          </div>
        </div>
      </header>

      <main class="content">
        <router-view />
      </main>
    </div>

    <!-- 修改密码对话框 -->
    <el-dialog
      v-model="pwdDialogVisible"
      title="修改密码"
      width="420px"
      :close-on-click-modal="false"
      append-to-body
      @closed="resetPwdForm"
    >
      <div class="pwd-form">
        <div class="pwd-field">
          <label>当前密码</label>
          <el-input
            v-model="pwdForm.old"
            type="password"
            show-password
            placeholder="输入当前密码"
            maxlength="128"
          />
        </div>
        <div class="pwd-field">
          <label>新密码</label>
          <el-input
            v-model="pwdForm.next"
            type="password"
            show-password
            placeholder="至少 8 位"
            maxlength="128"
          />
        </div>
        <div class="pwd-field">
          <label>确认新密码</label>
          <el-input
            v-model="pwdForm.confirm"
            type="password"
            show-password
            placeholder="再次输入新密码"
            maxlength="128"
          />
          <p class="pwd-hint">修改成功后，其它已登录的会话将全部失效。</p>
        </div>
      </div>
      <template #footer>
        <span class="dialog-footer">
          <button class="btn btn-ghost" type="button" @click="pwdDialogVisible = false">取消</button>
          <button
            class="btn btn-primary"
            type="button"
            :disabled="pwdSaving"
            @click="submitPassword"
          >
            {{ pwdSaving ? "提交中…" : "确认修改" }}
          </button>
        </span>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { ElMessage } from "element-plus";
import AppIcon from "./AppIcon.vue";
import { api } from "@/api/client";
import { useSessionStore } from "@/stores/session";
import { breadcrumbOverride, clearBreadcrumb, type Crumb } from "@/utils/breadcrumb";

const route = useRoute();
const router = useRouter();
const session = useSessionStore();
const keyword = ref("");
const weekDue = ref(0);
const userMenuOpen = ref(false);

async function logout() {
  await session.logout();
  userMenuOpen.value = false;
  router.replace("/login");
}

// ---- 修改密码 ----
const pwdDialogVisible = ref(false);
const pwdSaving = ref(false);
const pwdForm = reactive({ old: "", next: "", confirm: "" });

function openPasswordDialog() {
  userMenuOpen.value = false;
  pwdForm.old = "";
  pwdForm.next = "";
  pwdForm.confirm = "";
  pwdDialogVisible.value = true;
}

function resetPwdForm() {
  pwdForm.old = "";
  pwdForm.next = "";
  pwdForm.confirm = "";
}

async function submitPassword() {
  if (!pwdForm.old || !pwdForm.next || !pwdForm.confirm) {
    ElMessage.warning("请填写完整密码字段");
    return;
  }
  if (pwdForm.next.length < 8) {
    ElMessage.warning("新密码长度至少 8 位");
    return;
  }
  if (pwdForm.next === pwdForm.old) {
    ElMessage.warning("新密码不能与当前密码相同");
    return;
  }
  if (pwdForm.next !== pwdForm.confirm) {
    ElMessage.warning("两次输入的新密码不一致");
    return;
  }
  pwdSaving.value = true;
  try {
    await api.changePassword(pwdForm.old, pwdForm.next);
    pwdDialogVisible.value = false;
    ElMessage.success("密码已修改，请妥善保管新密码");
  } catch (exc) {
    ElMessage.error(exc instanceof Error ? exc.message : "修改失败");
  } finally {
    pwdSaving.value = false;
  }
}

function onDocumentClick(event: MouseEvent) {
  const target = event.target as HTMLElement | null;
  if (target && !target.closest(".user-wrap")) userMenuOpen.value = false;
}

const SIDEBAR_KEY = "folio.sidebar.hidden";
const sidebarHidden = ref(localStorage.getItem(SIDEBAR_KEY) === "1");

function toggleSidebar() {
  sidebarHidden.value = !sidebarHidden.value;
}

const isMac = /Mac|iPhone|iPad/.test(navigator.userAgent);
const shortcutLabel = isMac ? "⌘ B" : "Ctrl B";

function onGlobalKeydown(event: KeyboardEvent) {
  if (!(isMac ? event.metaKey : event.ctrlKey)) return;
  if (event.key.toLowerCase() !== "b") return;
  const target = event.target as HTMLElement | null;
  if (target && (target.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName))) return;
  event.preventDefault();
  toggleSidebar();
}

onMounted(() => {
  window.addEventListener("keydown", onGlobalKeydown);
  document.addEventListener("click", onDocumentClick);
});
onBeforeUnmount(() => {
  window.removeEventListener("keydown", onGlobalKeydown);
  document.removeEventListener("click", onDocumentClick);
});

watch(sidebarHidden, (value) => {
  localStorage.setItem(SIDEBAR_KEY, value ? "1" : "0");
});

const navItems = computed(() => [
  { path: "/dashboard", label: "概览", icon: "overview" },
  { path: "/assets", label: "专利案件", icon: "cases" },
  { path: "/workflow", label: "流程管理", icon: "workflow" },
  { path: "/deadlines", label: "期限管理", icon: "calendar", badge: weekDue.value },
  { path: "/assistant", label: "AI 小助手", icon: "sparkle" },
  { path: "/reviews", label: "待办复核", icon: "review" },
  ...(session.isAdmin
    ? [
        { path: "/team", label: "人员管理", icon: "team" },
        { path: "/settings", label: "系统设置", icon: "settings" },
      ]
    : []),
]);

function isActive(path: string) {
  if (path === "/dashboard") return route.path === "/dashboard";
  return route.path.startsWith(path);
}

/** 面包屑路径：首段固定为「概览」，末段是当前页（不可点击） */
const crumbs = computed<Crumb[]>(() => {
  const trail = breadcrumbOverride.value?.length
    ? breadcrumbOverride.value
    : [
        ...((route.meta.trail as Crumb[] | undefined) ?? []),
        { label: (route.meta.title as string | undefined) ?? "概览" },
      ];
  if (route.name === "dashboard") return trail;
  return [{ label: "概览", to: "/dashboard" }, ...trail];
});

// 换页时丢掉上一页的临时路径（如案件名）；同一页面内改 query 不清，
// 否则详情页用 ?edit=1 自动进编辑态时会把案件名冲掉
watch(
  () => route.name,
  () => clearBreadcrumb(),
);

function submitSearch() {
  const value = keyword.value.trim();
  if (!value) return;
  router.push({ path: "/assets", query: { search: value } });
  keyword.value = "";
}

onMounted(async () => {
  try {
    const data = await api.overview();
    weekDue.value = data.metrics.find((item) => item.key === "week_due")?.value ?? 0;
  } catch {
    weekDue.value = 0;
  }
});
</script>

<style scoped>
.app-shell {
  display: flex;
  min-height: 100vh;
  background: var(--bg);
}

.sidebar {
  position: sticky;
  top: 0;
  align-self: flex-start;
  display: flex;
  flex: 0 0 232px;
  flex-direction: column;
  height: 100vh;
  min-width: 0;
  padding: 22px 18px 18px;
  border-right: 1px solid var(--line);
  background: var(--bg);
  overflow-x: hidden;
  overflow-y: auto;
  transition: flex-basis 0.22s ease, padding 0.22s ease;
}

.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 0 0 26px 8px;
}

.brand-text {
  display: block;
  min-width: 0;
}

/* 图标 + folio 大字整体可点，回到概览 */
.brand-link {
  display: flex;
  flex: 0 1 auto;
  align-items: center;
  gap: 10px;
  min-width: 0;
  color: inherit;
  text-decoration: none;
}

.brand-link:hover .brand-name {
  color: var(--primary);
}

.brand-link:focus-visible {
  border-radius: 10px;
  outline: 2px solid var(--primary);
  outline-offset: 3px;
}

/* 侧边栏隐藏：收起宽度并淡出内容 */
.app-shell.sidebar-hidden .sidebar {
  flex-basis: 0;
  padding-right: 0;
  padding-left: 0;
  border-right-color: transparent;
  overflow: hidden;
}

.app-shell.sidebar-hidden .sidebar > * {
  opacity: 0;
  pointer-events: none;
}

.sidebar > * {
  transition: opacity 0.16s ease;
}

.brand-mark {
  display: grid;
  width: 34px;
  height: 34px;
  border-radius: 10px;
  background: var(--primary);
  color: #fff;
  place-items: center;
}

.brand-name {
  display: block;
  font-size: var(--fs-xl);
  font-weight: 700;
  letter-spacing: -0.4px;
  transition: color 0.15s ease;
}

.brand-sub {
  display: block;
  margin-top: 2px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  letter-spacing: 0.6px;
}

.nav {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.nav-item {
  display: flex;
  align-items: center;
  gap: 11px;
  height: 40px;
  padding: 0 12px;
  border-radius: 10px;
  color: var(--ink-2);
  font-size: var(--fs-sm);
  transition: background 0.16s ease, color 0.16s ease;
}

.nav-item:hover {
  background: #eeefe9;
}

.nav-item.active {
  background: var(--primary-soft);
  color: var(--primary);
  font-weight: 600;
}

.nav-badge {
  margin-left: auto;
  padding: 1px 7px;
  border-radius: 999px;
  background: var(--beige);
  color: var(--beige-ink);
  font-size: var(--fs-xs);
}

.sidebar-foot {
  display: flex;
  flex-direction: column;
  gap: 14px;
  margin-top: auto;
}

.promo {
  padding: 16px;
  border-radius: 14px;
  background: #e9efe6;
}

.promo-title {
  color: var(--primary);
  font-size: var(--fs-sm);
  font-weight: 600;
  line-height: 1.5;
}

.promo-text {
  margin-top: 6px;
  color: #7b857c;
  font-size: var(--fs-xs);
  line-height: 1.6;
}

.help {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 0 8px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.main {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-width: 0;
}

.topbar {
  position: sticky;
  top: 0;
  z-index: 30;
  display: flex;
  align-items: center;
  gap: 24px;
  height: 64px;
  padding: 0 30px;
  background: var(--bg);
}

.crumb {
  display: flex;
  align-items: center;
  flex: 0 1 auto;
  gap: 7px;
  /* 预留一个最小宽度，让右侧搜索框在换页时不左右跳 */
  min-width: 260px;
  /* 和左侧侧栏开关贴近一点：字形到文字约 19px（原来 32px） */
  margin-left: -13px;
  font-size: var(--fs-xs);
}

.crumb-link {
  display: inline-block;
  max-width: 200px;
  overflow: hidden;
  color: var(--muted-strong);
  text-decoration: none;
  text-overflow: ellipsis;
  white-space: nowrap;
  vertical-align: bottom;
  transition: color 0.15s ease;
}

.crumb-link:hover {
  color: var(--primary);
  text-decoration: underline;
  text-underline-offset: 3px;
}

.crumb-sep {
  flex: 0 0 auto;
  color: #c6c9c1;
  user-select: none;
}

.crumb-current {
  min-width: 0;
  max-width: 320px;
  overflow: hidden;
  color: var(--ink);
  font-weight: 500;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.search {
  display: flex;
  flex: 1;
  align-items: center;
  gap: 8px;
  max-width: 420px;
  height: 36px;
  margin: 0 auto;
  padding: 0 12px;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: var(--surface);
  color: var(--muted-strong);
}

.search input {
  flex: 1;
  min-width: 0;
  border: 0;
  outline: 0;
  background: transparent;
  color: var(--ink);
  font-size: var(--fs-sm);
}

.search-kbd {
  padding: 2px 6px;
  border: 1px solid var(--line);
  border-radius: 5px;
  color: #a5a9a2;
  font-size: var(--fs-xs);
}

.top-actions {
  display: flex;
  align-items: center;
  gap: 18px;
  min-width: 220px;
  justify-content: flex-end;
}

.icon-btn {
  position: relative;
  display: grid;
  width: 34px;
  height: 34px;
  border: 0;
  border-radius: 9px;
  background: transparent;
  color: var(--ink-2);
  cursor: pointer;
  place-items: center;
}

.icon-btn:hover {
  background: #ecece6;
}

.sidebar-toggle {
  flex: 0 0 auto;
  margin-left: -8px;
  color: var(--ink-2);
}

.sidebar-toggle:hover {
  color: var(--ink);
}

/* 悬浮提示：深色胶囊，左对齐避免超出视口 */
.tip {
  position: absolute;
  top: calc(100% + 7px);
  left: -2px;
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 6px 10px;
  border-radius: 8px;
  background: #1c1e1c;
  color: #f6f6f2;
  font-size: var(--fs-xs);
  font-weight: 400;
  line-height: 1.4;
  white-space: nowrap;
  opacity: 0;
  transform: translateY(-2px);
  pointer-events: none;
  transition: opacity 0.14s ease, transform 0.14s ease;
  z-index: 80;
}

.sidebar-toggle:hover .tip,
.sidebar-toggle:focus-visible .tip {
  opacity: 1;
  transform: translateY(0);
}

.tip kbd {
  color: #a9aea6;
  font-family: inherit;
  font-size: var(--fs-xs);
}

.dot {
  position: absolute;
  top: 7px;
  right: 8px;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #c26b4f;
}

.user-wrap {
  position: relative;
}

.user {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 0;
  border: 0;
  background: none;
  color: inherit;
  cursor: pointer;
  font-family: inherit;
}

.user-menu {
  position: absolute;
  top: calc(100% + 10px);
  right: 0;
  z-index: 50;
  min-width: 190px;
  padding: 6px;
  border: 1px solid var(--line);
  border-radius: 12px;
  background: var(--surface);
  box-shadow: 0 12px 32px rgba(29, 33, 30, 0.14);
}

.user-menu-head {
  display: flex;
  flex-direction: column;
  gap: 3px;
  padding: 8px 10px 11px;
  border-bottom: 1px solid var(--line);
  margin-bottom: 5px;
}

.user-menu-head strong {
  color: var(--ink);
  font-size: var(--fs-sm);
}

.user-menu-head span {
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.user-menu-item {
  display: flex;
  width: 100%;
  align-items: center;
  gap: 7px;
  padding: 9px 10px;
  border: 0;
  border-radius: 8px;
  background: none;
  color: var(--ink-2);
  cursor: pointer;
  font-family: inherit;
  font-size: var(--fs-xs);
  text-align: left;
}

.user-menu-item:hover {
  background: var(--surface-soft);
  color: var(--ink);
}

.avatar {
  display: grid;
  width: 34px;
  height: 34px;
  border-radius: 50%;
  background: var(--primary-soft);
  color: var(--primary);
  font-size: var(--fs-xs);
  font-weight: 600;
  place-items: center;
}

.user-meta {
  display: flex;
  flex-direction: column;
}

.user-name {
  font-size: var(--fs-xs);
  font-weight: 600;
}

.user-role {
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.content {
  flex: 1;
  padding: 22px 30px 20px;
}

@media (max-width: 1100px) {
  .sidebar {
    flex-basis: 78px;
    padding: 18px 10px;
  }

  .app-shell.sidebar-hidden .sidebar {
    flex-basis: 0;
    padding-right: 0;
    padding-left: 0;
  }

  .brand-sub,
  .nav-item span,
  .promo,
  .help span,
  .brand-name {
    display: none;
  }

  .nav-item {
    justify-content: center;
  }

  .nav-badge {
    display: none;
  }

  .topbar {
    padding: 0 18px;
  }

  .content {
    padding: 18px;
  }

  .user-meta,
  .search-kbd {
    display: none;
  }
}

@media (max-width: 900px) {
  /* 窄屏只留当前页，避免把搜索框挤没 */
  .crumb {
    min-width: 0;
  }

  .crumb > *:not(:last-child) {
    display: none;
  }

  .crumb-current {
    max-width: 150px;
  }
}

@media (max-width: 520px) {
  .topbar {
    gap: 10px;
    padding: 0 12px;
  }

  .top-actions {
    min-width: 0;
    gap: 10px;
  }

  .search {
    min-width: 0;
  }

  .content {
    padding: 14px;
  }
}

/* 修改密码对话框 */
.pwd-form {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.pwd-field label {
  display: block;
  margin-bottom: 6px;
  color: var(--ink-2);
  font-size: var(--fs-xs);
  font-weight: 600;
}
.pwd-hint {
  margin: 6px 0 0;
  color: var(--muted-strong);
  font-size: 12px;
  line-height: 1.5;
}
</style>
