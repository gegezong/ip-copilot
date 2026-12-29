<template>
  <div class="app-shell" :class="{ 'sidebar-hidden': sidebarHidden, 'is-mac': isMac }">
    <aside class="sidebar">
      <div class="brand">
        <router-link
          class="brand-link"
          to="/dashboard"
          title="返回概览"
          aria-label="返回概览"
        >
          <span class="brand-mark">
            <AppIcon name="leaf" :size="18" :stroke-width="1.8" />
          </span>
          <span class="brand-text">
            <span class="brand-name">folio</span>
            <span class="brand-sub">专利管理工作台</span>
          </span>
        </router-link>
      </div>

      <nav class="nav" aria-label="主导航">
        <div v-for="section in navSections" :key="section.label" class="nav-section">
          <span class="nav-section-label">{{ section.label }}</span>
          <router-link
            v-for="item in section.items"
            :key="item.path"
            :to="item.path"
            class="nav-item"
            :class="{ active: isActive(item.path) }"
          >
            <AppIcon :name="item.icon" :size="18" />
            <span>{{ item.label }}</span>
            <span v-if="item.badge" class="nav-badge">{{ item.badge }}</span>
          </router-link>
        </div>
      </nav>

      <div class="sidebar-foot">
        <div class="promo">
          <p class="promo-title">思路更清晰，<br />创新更有可依。</p>
          <p class="promo-text">让每一份创意，都沿着正确的方向前行。</p>
        </div>
        <a
          class="help"
          href="https://cponline.cnipa.gov.cn/"
          target="_blank"
          rel="noreferrer"
        >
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
          <template
            v-for="(item, index) in crumbs"
            :key="`${index}-${item.label}`"
          >
            <span v-if="index" class="crumb-sep" aria-hidden="true">/</span>
            <router-link
              v-if="item.to && index < crumbs.length - 1"
              class="crumb-link"
              :to="item.to"
              :title="item.label"
            >
              {{ item.label }}
            </router-link>
            <span
              v-else
              class="crumb-current"
              :title="item.label"
              aria-current="page"
            >
              {{ item.label }}
            </span>
          </template>
        </nav>

        <form class="search" @submit.prevent="submitSearch">
          <AppIcon name="search" :size="16" />
          <input
            v-model="keyword"
            type="search"
            placeholder="搜索案件、文档…"
          />
          <span class="search-kbd">⌘ K</span>
        </form>

        <div class="top-actions">
          <NotificationBell />
          <div class="user-wrap">
            <button
              class="user"
              type="button"
              @click="userMenuOpen = !userMenuOpen"
            >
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
                <span v-if="session.user.last_login_at" class="menu-login-line">
                  最近登录：{{ formatDateTime(session.user.last_login_at) }}
                </span>
                <span v-if="session.user.dingtalk_bound" class="menu-login-line">
                  钉钉：{{ session.user.dingtalk_nick || "已绑定" }}
                </span>
              </div>
              <button
                type="button"
                class="user-menu-item"
                @click="openPasswordDialog"
              >
                <AppIcon name="note" :size="14" />
                修改密码
              </button>
              <button
                type="button"
                class="user-menu-item"
                @click="openSessionsDialog"
              >
                <AppIcon name="globe" :size="14" />
                登录设备
              </button>
              <button
                v-if="dingtalkEnabled"
                type="button"
                class="user-menu-item"
                @click="toggleDingtalk"
              >
                <AppIcon name="link" :size="14" />
                {{ session.user.dingtalk_bound ? "解绑钉钉账号" : "绑定钉钉账号" }}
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
        <div v-if="session.loginNotice" class="login-notice" role="status">
          <AppIcon name="info" :size="14" />
          <span>
            上次登录：{{ formatDateTime(session.loginNotice.at) }}
            <template v-if="session.loginNotice.ip">
              · IP {{ session.loginNotice.ip }}
            </template>
            ，如非本人操作请立即修改密码。
          </span>
          <button
            class="notice-close"
            type="button"
            aria-label="关闭登录提示"
            @click="session.dismissLoginNotice()"
          >
            <AppIcon name="close" :size="12" />
          </button>
        </div>
        <router-view />
      </main>
    </div>

    <!-- 修改密码对话框（首次登录/密码被重置时为强制改密模式） -->
    <el-dialog
      v-model="pwdDialogVisible"
      :title="pwdForced ? '首次登录请修改密码' : '修改密码'"
      width="420px"
      :close-on-click-modal="false"
      :close-on-press-escape="!pwdForced"
      :show-close="!pwdForced"
      append-to-body
      @closed="resetPwdForm"
    >
      <div class="pwd-form">
        <div v-if="pwdForced" class="pwd-forced-tip">
          <AppIcon name="info" :size="14" />
          <span>
            首次登录或密码已被管理员重置，请先设置新密码后再继续使用系统。
          </span>
        </div>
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
          <div class="pwd-label-row">
            <label>新密码</label>
            <button class="pwd-gen-btn" type="button" @click="generatePassword">
              随机生成
            </button>
          </div>
          <el-input
            v-model="pwdForm.next"
            type="password"
            show-password
            placeholder="至少 8 位，需同时包含字母和数字"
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
          <p class="pwd-hint">
            新密码至少 8 位且需同时包含字母和数字；修改成功后，其它已登录的会话将全部失效。
          </p>
        </div>
      </div>
      <template #footer>
        <span class="dialog-footer">
          <button
            v-if="!pwdForced"
            class="btn btn-ghost"
            type="button"
            @click="pwdDialogVisible = false"
          >
            取消
          </button>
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

    <!-- 登录设备管理 -->
    <el-dialog
      v-model="sessionsDialogVisible"
      title="登录设备"
      width="580px"
      :close-on-click-modal="false"
      append-to-body
    >
      <div class="sessions-panel">
        <p class="sessions-tip">
          以下为当前账号的登录设备；如发现陌生设备，请立即下线并修改密码。
        </p>
        <div v-if="sessionsLoading" class="sessions-empty">加载中…</div>
        <div v-else-if="!sessions.length" class="sessions-empty">
          暂无登录设备记录
        </div>
        <template v-else>
          <div
            v-for="item in sessions"
            :key="item.id"
            class="session-item"
            :class="{ current: item.current, expired: !item.active }"
          >
            <div class="session-main">
              <div class="session-title">
                <span>{{ deviceLabel(item.user_agent) }}</span>
                <span v-if="item.current" class="session-tag current-tag">当前设备</span>
                <span v-else-if="!item.active" class="session-tag">已过期</span>
              </div>
              <div class="session-meta">
                <span>登录：{{ formatDateTime(item.created_at) }}</span>
                <span
                  >IP：<span :class="{ 'empty-dash': !item.client_ip }">{{
                    item.client_ip || "–"
                  }}</span></span
                >
                <span v-if="item.expires_at">
                  有效期至：{{ formatDateTime(item.expires_at) }}
                </span>
              </div>
              <div v-if="item.user_agent" class="session-ua" :title="item.user_agent">
                {{ item.user_agent }}
              </div>
            </div>
            <button
              v-if="!item.current && item.active"
              class="session-offline"
              type="button"
              :disabled="sessionRevoking === item.id"
              @click="revokeSession(item)"
            >
              {{ sessionRevoking === item.id ? "下线中…" : "下线" }}
            </button>
          </div>
        </template>
      </div>
      <template #footer>
        <span class="dialog-footer">
          <button
            class="btn btn-ghost"
            type="button"
            @click="sessionsDialogVisible = false"
          >
            关闭
          </button>
        </span>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import {
  computed,
  onBeforeUnmount,
  onMounted,
  reactive,
  ref,
  watch,
} from "vue";
import { useRoute, useRouter } from "vue-router";
import { ElMessage, ElMessageBox } from "element-plus";
import AppIcon from "./AppIcon.vue";
import NotificationBell from "./NotificationBell.vue";
import { api, authApi, type AuthSessionItem } from "@/api/client";
import { useSessionStore } from "@/stores/session";
import { breadcrumbTrail, type Crumb } from "@/utils/breadcrumb";
import { formatDateTime } from "@/utils/format";

const route = useRoute();
const router = useRouter();
const session = useSessionStore();
const keyword = ref("");
const weekDue = ref(0);
const openTodoCount = ref(0);
const userMenuOpen = ref(false);
const dingtalkEnabled = ref(false);

async function logout() {
  await session.logout();
  userMenuOpen.value = false;
  router.replace("/login");
}

// ---- 修改密码 ----
const pwdDialogVisible = ref(false);
const pwdSaving = ref(false);
const pwdForm = reactive({ old: "", next: "", confirm: "" });
const pwdForced = computed(() => session.user.must_change_password);

function openPasswordDialog() {
  userMenuOpen.value = false;
  pwdForm.old = "";
  pwdForm.next = "";
  pwdForm.confirm = "";
  pwdDialogVisible.value = true;
}

// 需要强制改密时（首次登录 / 被重置密码）自动弹出且不可关闭
watch(
  pwdForced,
  (forced) => {
    if (forced) openPasswordDialog();
  },
  { immediate: true },
);

function resetPwdForm() {
  pwdForm.old = "";
  pwdForm.next = "";
  pwdForm.confirm = "";
}

function generatePassword() {
  const upper = "ABCDEFGHJKLMNPQRSTUVWXYZ";
  const lower = "abcdefghijkmnpqrstuvwxyz";
  const digits = "23456789";
  const symbols = "!@#$%&*";
  const pool = upper + lower + digits + symbols;
  const randomIndex = (max: number) => {
    const buffer = new Uint32Array(1);
    crypto.getRandomValues(buffer);
    return buffer[0] % max;
  };
  const chars = [
    upper[randomIndex(upper.length)],
    lower[randomIndex(lower.length)],
    digits[randomIndex(digits.length)],
    symbols[randomIndex(symbols.length)],
  ];
  for (let i = chars.length; i < 12; i += 1) {
    chars.push(pool[randomIndex(pool.length)]);
  }
  for (let i = chars.length - 1; i > 0; i -= 1) {
    const j = randomIndex(i + 1);
    [chars[i], chars[j]] = [chars[j], chars[i]];
  }
  const generated = chars.join("");
  pwdForm.next = generated;
  pwdForm.confirm = generated;
  ElMessage.success("已生成随机密码，请妥善保存");
}

// ---- 登录设备 ----
const sessionsDialogVisible = ref(false);
const sessionsLoading = ref(false);
const sessionRevoking = ref<number | null>(null);
const sessions = ref<AuthSessionItem[]>([]);

async function loadSessions() {
  sessionsLoading.value = true;
  try {
    sessions.value = (await authApi.sessions()).items;
  } catch (exc) {
    ElMessage.error(exc instanceof Error ? exc.message : "加载登录设备失败");
  } finally {
    sessionsLoading.value = false;
  }
}

function openSessionsDialog() {
  userMenuOpen.value = false;
  sessionsDialogVisible.value = true;
  loadSessions();
}

function deviceLabel(ua: string): string {
  if (!ua) return "未知设备";
  const browser =
    /Edg\//.test(ua) ? "Edge"
      : /Chrome\//.test(ua) ? "Chrome"
      : /Firefox\//.test(ua) ? "Firefox"
      : /Safari\//.test(ua) ? "Safari"
      : /curl\//i.test(ua) ? "命令行客户端"
      : "";
  const os =
    /Windows/.test(ua) ? "Windows"
      : /Mac OS X|Macintosh/.test(ua) ? "macOS"
      : /Android/.test(ua) ? "Android"
      : /iPhone|iPad/.test(ua) ? "iOS"
      : /Linux/.test(ua) ? "Linux"
      : "";
  const label = [browser, os].filter(Boolean).join(" · ");
  return label || ua.slice(0, 42);
}

async function revokeSession(item: AuthSessionItem) {
  sessionRevoking.value = item.id;
  try {
    await authApi.revokeSession(item.id);
    ElMessage.success("该设备已下线");
    await loadSessions();
  } catch (exc) {
    ElMessage.error(exc instanceof Error ? exc.message : "下线失败");
  } finally {
    sessionRevoking.value = null;
  }
}

// ---- 钉钉绑定 ----
async function toggleDingtalk() {
  userMenuOpen.value = false;
  if (session.user.dingtalk_bound) {
    try {
      await ElMessageBox.confirm(
        "确认解绑当前钉钉账号？解绑后将无法使用钉钉扫码登录。",
        "解绑钉钉账号",
        { type: "warning", confirmButtonText: "确认解绑", cancelButtonText: "取消" },
      );
    } catch {
      return;
    }
    try {
      await authApi.unbindDingtalk();
      await session.refresh();
      ElMessage.success("已解绑钉钉账号");
    } catch (exc) {
      ElMessage.error(exc instanceof Error ? exc.message : "解绑失败");
    }
    return;
  }
  try {
    const res = await authApi.dingtalkBindUrl();
    window.location.href = res.url;
  } catch (exc) {
    ElMessage.error(exc instanceof Error ? exc.message : "绑定时暂不可用");
  }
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
  if (!/[A-Za-z]/.test(pwdForm.next) || !/\d/.test(pwdForm.next)) {
    ElMessage.warning("新密码需同时包含字母和数字");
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
    const wasForced = pwdForced.value;
    await api.changePassword(pwdForm.old, pwdForm.next);
    session.markPasswordChanged();
    pwdDialogVisible.value = false;
    ElMessage.success(
      wasForced
        ? "密码已修改，现在可以继续使用系统"
        : "密码已修改，请妥善保管新密码",
    );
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
  if (
    target &&
    (target.isContentEditable ||
      /^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName))
  )
    return;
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

const navSections = computed(() => {
  const sections = [
    {
      label: "工作台",
      items: [
        { path: "/dashboard", label: "概览", icon: "overview", page: "dashboard" },
        { path: "/todos", label: "待办中心", icon: "check", page: "todos", badge: openTodoCount.value },
        { path: "/activities", label: "操作留痕", icon: "list", page: "activities" },
      ],
    },
    {
      label: "案件管理",
      items: [
        { path: "/assets", label: "案件台账", icon: "cases", page: "assets" },
        { path: "/deadlines", label: "期限提醒", icon: "calendar", page: "deadlines", badge: weekDue.value },
        { path: "/fees", label: "费用台账", icon: "wallet", page: "fees" },
      ],
    },
    {
      label: "协作与设置",
      items: [
        { path: "/assistant", label: "AI 小助手", icon: "sparkle", page: "assistant" },
        { path: "/team", label: "人员管理", icon: "team", page: "team" },
        { path: "/settings", label: "系统设置", icon: "settings", page: "settings" },
      ],
    },
  ];
  return sections
    .map((section) => ({
      ...section,
      items: section.items.filter((item) => session.canPage(item.page)),
    }))
    .filter((section) => section.items.length);
});

function isActive(path: string) {
  if (path === "/dashboard") return route.path === "/dashboard";
  return route.path.startsWith(path);
}

/** 面包屑：直接展示用户实际点击走过的路径栈，末段是当前页（不可点击） */
const crumbs = computed<Crumb[]>(() => {
  const items = breadcrumbTrail.value;
  if (items.length) {
    return items.map((entry) => ({ label: entry.label, to: entry.to }));
  }
  // 路由尚未记录（首帧兜底）：按静态路由信息还原
  if (route.name === "dashboard") return [{ label: "概览" }];
  return [
    { label: "概览", to: "/dashboard" },
    ...((route.meta.trail as Crumb[] | undefined) ?? []),
    { label: (route.meta.title as string | undefined) ?? "概览" },
  ];
});

function submitSearch() {
  const value = keyword.value.trim();
  if (!value) return;
  router.push({ path: "/assets", query: { search: value } });
  keyword.value = "";
}

onMounted(async () => {
  // 钉钉绑定回跳提示并清理查询参数
  if (route.query.dingtalk === "bound") {
    ElMessage.success("钉钉账号已绑定，后续可使用钉钉扫码登录");
  } else if (route.query.dingtalk === "bind_conflict") {
    ElMessage.error("该钉钉账号已绑定其他成员，请先解绑后再试");
  }
  if (route.query.dingtalk) {
    const nextQuery = { ...route.query };
    delete nextQuery.dingtalk;
    router.replace({ path: route.path, query: nextQuery });
  }
  try {
    const providers = await authApi.providers();
    dingtalkEnabled.value = Boolean(providers.dingtalk);
  } catch {
    dingtalkEnabled.value = false;
  }
  try {
    const data = await api.overview();
    weekDue.value =
      data.metrics.find((item) => item.key === "week_due")?.value ?? 0;
    openTodoCount.value =
      data.metrics.find((item) => item.key === "open_todos")?.value ?? 0;
  } catch {
    weekDue.value = 0;
    openTodoCount.value = 0;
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
  transition:
    flex-basis 0.22s ease,
    padding 0.22s ease;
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
  gap: 18px;
}

.nav-section {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.nav-section-label {
  padding: 0 12px 4px;
  color: var(--muted);
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.12em;
  text-transform: uppercase;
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
  transition:
    background 0.16s ease,
    color 0.16s ease;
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
  transition: color 0.16s ease;
}

.help:hover {
  color: var(--primary);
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
  border-bottom: 1px solid var(--line);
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
  transition:
    border-color 0.16s ease,
    box-shadow 0.16s ease;
}

.search:focus-within {
  border-color: var(--primary);
  box-shadow: var(--focus-ring);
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
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

/* 非 macOS 不显示 ⌘ K 装饰提示，避免与侧栏 Ctrl B 快捷键不一致 */
.app-shell:not(.is-mac) .search-kbd {
  display: none;
}

.top-actions {
  display: flex;
  align-items: center;
  gap: 12px;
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
  transition:
    opacity 0.14s ease,
    transform 0.14s ease;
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
  transition:
    background 0.16s ease,
    color 0.16s ease;
}

.user-menu-item:hover {
  background: var(--surface-soft);
  color: var(--ink);
}

.user-menu-item:disabled {
  cursor: not-allowed;
  opacity: 0.5;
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
.pwd-forced-tip {
  display: flex;
  align-items: flex-start;
  gap: 7px;
  padding: 9px 11px;
  border: 1px solid var(--beige-ink);
  border-radius: 8px;
  background: var(--beige);
  color: var(--beige-ink-strong);
  font-size: 12px;
  line-height: 1.55;
}
.pwd-forced-tip :deep(svg) {
  flex: none;
  margin-top: 1px;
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
.pwd-label-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 6px;
}
.pwd-label-row label {
  margin-bottom: 0;
}
.pwd-gen-btn {
  padding: 0;
  border: 0;
  background: none;
  color: var(--primary);
  cursor: pointer;
  font-family: inherit;
  font-size: var(--fs-2xs);
  font-weight: 600;
}
.pwd-gen-btn:hover {
  text-decoration: underline;
  text-underline-offset: 2px;
}
.menu-login-line {
  color: var(--muted-strong);
  font-size: var(--fs-2xs) !important;
  line-height: 1.4;
}
.login-notice {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  margin-bottom: 16px;
  padding: 10px 12px;
  border: 1px solid #e2d6bd;
  border-radius: 10px;
  background: #fbf5e9;
  color: var(--beige-ink-strong);
  font-size: var(--fs-xs);
  line-height: 1.55;
}
.login-notice :deep(svg) {
  flex: none;
  margin-top: 2px;
}
.login-notice > span {
  flex: 1;
  min-width: 0;
}
.notice-close {
  display: grid;
  flex: none;
  width: 22px;
  height: 22px;
  border: 0;
  border-radius: 6px;
  background: transparent;
  color: inherit;
  cursor: pointer;
  place-items: center;
  opacity: 0.7;
}
.notice-close:hover {
  background: rgba(138, 99, 47, 0.12);
  opacity: 1;
}
.sessions-panel {
  display: flex;
  flex-direction: column;
  gap: 10px;
  max-height: 400px;
  overflow-y: auto;
}
.sessions-tip {
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  line-height: 1.6;
}
.sessions-empty {
  padding: 26px 0;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  text-align: center;
}
.session-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 11px 12px;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: var(--surface-soft);
}
.session-item.current {
  border-color: #cfe0d4;
  background: #f3f8f3;
}
.session-item.expired {
  opacity: 0.65;
}
.session-main {
  min-width: 0;
}
.session-title {
  display: flex;
  align-items: center;
  gap: 7px;
  color: var(--ink);
  font-size: var(--fs-xs);
  font-weight: 600;
}
.session-tag {
  padding: 1px 7px;
  border-radius: 999px;
  background: var(--gray);
  color: var(--gray-ink);
  font-size: var(--fs-2xs);
  font-weight: 500;
}
.session-tag.current-tag {
  background: var(--green);
  color: var(--primary);
}
.session-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 12px;
  margin-top: 5px;
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
  line-height: 1.5;
}
.session-ua {
  margin-top: 3px;
  overflow: hidden;
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
  line-height: 1.4;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.session-offline {
  flex: none;
  padding: 5px 10px;
  border: 1px solid #eed3ce;
  border-radius: 8px;
  background: var(--surface);
  color: var(--red-ink);
  cursor: pointer;
  font-family: inherit;
  font-size: var(--fs-xs);
}
.session-offline:hover:not(:disabled) {
  background: var(--red);
}
.session-offline:disabled {
  cursor: default;
  opacity: 0.6;
}
</style>
