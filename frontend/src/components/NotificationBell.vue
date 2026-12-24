<template>
  <div ref="rootRef" class="notice-wrap">
    <button
      ref="buttonRef"
      type="button"
      class="notice-btn"
      :class="{ open: open, 'has-unread': unreadCount > 0 }"
      :aria-label="buttonLabel"
      :title="buttonLabel"
      aria-haspopup="dialog"
      :aria-expanded="open"
      @click="togglePanel"
    >
      <AppIcon name="bell" :size="18" />
      <span v-if="unreadCount > 0" class="notice-badge" aria-hidden="true">
        {{ badgeLabel }}
      </span>
    </button>

    <div
      v-if="open"
      class="notice-panel"
      role="dialog"
      aria-label="消息提醒"
      @keydown.esc.stop="closePanel(true)"
    >
      <div class="panel-head">
        <div class="head-title">
          <h3>消息提醒</h3>
          <span class="head-sub" :class="{ unread: unreadCount > 0 }">
            {{ unreadSummary }}
          </span>
        </div>
        <button
          type="button"
          class="read-all"
          :disabled="unreadCount === 0"
          @click="markAllRead"
        >
          <AppIcon name="check" :size="12" />
          全部已读
        </button>
      </div>

      <div class="panel-tabs" role="tablist" aria-label="提醒范围">
        <button
          v-for="item in tabs"
          :key="item.key"
          type="button"
          role="tab"
          class="panel-tab"
          :class="{ active: tab === item.key }"
          :aria-selected="tab === item.key"
          @click="tab = item.key"
        >
          {{ item.label }}
          <span class="tab-n">{{ item.count }}</span>
        </button>
      </div>

      <div class="panel-body">
        <template v-if="showSkeleton">
          <div v-for="index in 3" :key="index" class="skeleton-row" aria-hidden="true">
            <span class="sk-icon" />
            <span class="sk-lines">
              <span class="sk-line short" />
              <span class="sk-line" />
              <span class="sk-line mid" />
            </span>
          </div>
          <span class="sr-only">正在加载消息提醒</span>
        </template>

        <div v-else-if="error && !notices.length" class="panel-state">
          <span class="state-icon">
            <AppIcon name="info" :size="20" />
          </span>
          <strong>消息加载失败</strong>
          <p>{{ error }}</p>
          <button type="button" class="state-btn" @click="refresh()">重新加载</button>
        </div>

        <div v-else-if="!visibleNotices.length" class="panel-state">
          <span class="state-icon">
            <AppIcon name="bell" :size="20" />
          </span>
          <strong>{{ emptyTitle }}</strong>
          <p>{{ emptyHint }}</p>
        </div>

        <template v-else>
          <button
            v-for="notice in visibleNotices"
            :key="notice.key"
            type="button"
            class="notice-item"
            :class="{ unread: !isRead(notice), overdue: notice.overdue }"
            :title="`${notice.title} · ${notice.timing}`"
            @click="openNotice(notice)"
          >
            <span class="item-icon" :class="notice.tone">
              <AppIcon :name="iconOf(notice.tone)" :size="15" />
            </span>
            <span class="item-body">
              <span class="item-top">
                <span class="item-tag" :class="notice.tone">{{ notice.tag }}</span>
                <span
                  class="item-timing"
                  :class="{ overdue: notice.overdue, today: notice.today }"
                >
                  {{ notice.timing }}
                </span>
              </span>
              <span class="item-title">{{ notice.title }}</span>
              <span class="item-meta">
                <span class="meta-text">{{ notice.meta }}</span>
                <span v-if="notice.dueOn" class="meta-due">
                  截止 {{ formatDate(notice.dueOn) }}
                </span>
              </span>
            </span>
          </button>
        </template>
      </div>

      <div class="panel-foot">
        <span class="foot-links">
          <button type="button" class="foot-link" @click="go('/deadlines', { view: 'list', scope: 'all' })">
            期限管理
          </button>
          <span class="foot-sep">·</span>
          <button type="button" class="foot-link" @click="go('/todos', { view: 'all' })">
            待办复核
          </button>
        </span>
        <span class="foot-note">逾期与 7 天内到期</span>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import AppIcon from "@/components/AppIcon.vue";
import { api, todoApi } from "@/api/client";
import { useSessionStore } from "@/stores/session";
import { formatDate } from "@/utils/format";
import {
  buildReminderNotices,
  loadReadNoticeKeys,
  NOTICE_REFRESH_EVENT,
  pruneReadNoticeKeys,
  saveReadNoticeKeys,
  OPEN_TODO_STATUSES,
  type NoticeScope,
  type NoticeTone,
  type ReminderNotice,
} from "@/utils/notifications";

const route = useRoute();
const router = useRouter();
const session = useSessionStore();

const rootRef = ref<HTMLElement | null>(null);
const buttonRef = ref<HTMLButtonElement | null>(null);
const open = ref(false);
const loading = ref(false);
const loaded = ref(false);
const error = ref("");
const notices = ref<ReminderNotice[]>([]);
const readKeys = ref<Set<string>>(new Set());
const tab = ref<"all" | "unread" | NoticeScope>("all");

let refreshSeq = 0;
let pollTimer: ReturnType<typeof setInterval> | undefined;

const unreadCount = computed(
  () => notices.value.filter((item) => !readKeys.value.has(item.key)).length,
);
const badgeLabel = computed(() => (unreadCount.value > 99 ? "99+" : String(unreadCount.value)));
const unreadSummary = computed(() => {
  if (unreadCount.value > 0) return `${unreadCount.value} 条未读`;
  return notices.value.length ? "已全部阅读" : "暂无新消息";
});
const buttonLabel = computed(() =>
  unreadCount.value > 0 ? `消息提醒，${unreadCount.value} 条未读` : "消息提醒",
);
const showSkeleton = computed(() => loading.value && !loaded.value);
const tabs = computed(() => {
  const deadlineCount = notices.value.filter((item) => item.scope === "deadline").length;
  return [
    { key: "all" as const, label: "全部", count: notices.value.length },
    { key: "unread" as const, label: "未读", count: unreadCount.value },
    { key: "deadline" as const, label: "期限", count: deadlineCount },
    { key: "todo" as const, label: "待办", count: notices.value.length - deadlineCount },
  ];
});
const visibleNotices = computed(() => {
  if (tab.value === "all") return notices.value;
  if (tab.value === "unread") return notices.value.filter((item) => !isRead(item));
  return notices.value.filter((item) => item.scope === tab.value);
});
const emptyTitle = computed(() => {
  if (tab.value === "unread") return "没有未读消息";
  if (tab.value === "deadline") return "暂无临期或逾期期限";
  if (tab.value === "todo") return "暂无待处理的复核或到期待办";
  return "暂无消息提醒";
});
const emptyHint = computed(() =>
  tab.value === "unread"
    ? "所有提醒都已阅读，新的临期、逾期或待复核事项会出现在这里。"
    : "逾期或 7 天内到期的期限与待办会出现在这里。",
);

function iconOf(tone: NoticeTone): string {
  if (tone === "fee") return "wallet";
  if (tone === "workflow") return "route";
  if (tone === "review") return "review";
  return "note";
}

function isRead(notice: ReminderNotice): boolean {
  return readKeys.value.has(notice.key);
}

function persistReadKeys(keys: Set<string>) {
  readKeys.value = keys;
  saveReadNoticeKeys(localStorage, session.username, keys);
}

function markRead(keys: string[]) {
  let changed = false;
  const next = new Set(readKeys.value);
  for (const key of keys) {
    if (!next.has(key)) {
      next.add(key);
      changed = true;
    }
  }
  if (changed) persistReadKeys(next);
}

function markAllRead() {
  markRead(notices.value.map((item) => item.key));
}

/** 拉取期限与待办，实时推导提醒列表；silent 用于后台轮询，不闪加载态。 */
async function refresh(silent = false) {
  const current = ++refreshSeq;
  if (!silent || !loaded.value) loading.value = true;
  try {
    const [deadlineData, todoData] = await Promise.all([
      api.deadlines("all"),
      todoApi.list({
        view: "all",
        status: OPEN_TODO_STATUSES.join(","),
        sort: "due_asc",
        page: 1,
        page_size: 100,
      }),
    ]);
    if (current !== refreshSeq) return;
    const next = buildReminderNotices(deadlineData.items ?? [], todoData.items ?? []);
    notices.value = next;
    error.value = "";
    loaded.value = true;
    // 已读记录只保留仍然存在的提醒，避免已完成 / 已删除事项长期占用
    const pruned = pruneReadNoticeKeys(
      readKeys.value,
      next.map((item) => item.key),
    );
    if (pruned.size !== readKeys.value.size) {
      persistReadKeys(pruned);
    }
  } catch (exc) {
    if (current !== refreshSeq) return;
    if (!notices.value.length) {
      error.value = exc instanceof Error ? exc.message : "消息加载失败";
    }
  } finally {
    if (current === refreshSeq) loading.value = false;
  }
}

function togglePanel() {
  open.value = !open.value;
  if (open.value) {
    tab.value = "all";
    void refresh(loaded.value);
  }
}

function closePanel(restoreFocus = false) {
  if (!open.value) return;
  open.value = false;
  if (restoreFocus) buttonRef.value?.focus();
}

function openNotice(notice: ReminderNotice) {
  markRead([notice.key]);
  open.value = false;
  void router.push({ path: notice.target.path, query: notice.target.query });
}

function go(path: string, query: Record<string, string>) {
  open.value = false;
  void router.push({ path, query });
}

function onDocumentClick(event: MouseEvent) {
  if (!open.value) return;
  const target = event.target as Node | null;
  if (target && rootRef.value && !rootRef.value.contains(target)) {
    open.value = false;
  }
}

function onKeydown(event: KeyboardEvent) {
  if (event.key === "Escape") closePanel(true);
}

function onVisibilityChange() {
  if (document.visibilityState === "visible") void refresh(true);
}

function onDataChanged() {
  void refresh(true);
}

onMounted(() => {
  readKeys.value = loadReadNoticeKeys(localStorage, session.username);
  void refresh();
  pollTimer = setInterval(() => {
    if (document.visibilityState === "visible") void refresh(true);
  }, 30000);
  document.addEventListener("click", onDocumentClick);
  document.addEventListener("keydown", onKeydown);
  document.addEventListener("visibilitychange", onVisibilityChange);
  window.addEventListener(NOTICE_REFRESH_EVENT, onDataChanged);
});

onBeforeUnmount(() => {
  refreshSeq += 1;
  if (pollTimer) clearInterval(pollTimer);
  document.removeEventListener("click", onDocumentClick);
  document.removeEventListener("keydown", onKeydown);
  document.removeEventListener("visibilitychange", onVisibilityChange);
  window.removeEventListener(NOTICE_REFRESH_EVENT, onDataChanged);
});

// 切换账号：按新用户重新加载已读记录
watch(
  () => session.username,
  (name) => {
    readKeys.value = loadReadNoticeKeys(localStorage, name);
    void refresh(true);
  },
);

// 页面切换后静默刷新，保证在新页面办理完期限 / 待办后角标及时更新
watch(
  () => route.fullPath,
  () => {
    if (open.value) open.value = false;
    void refresh(true);
  },
);
</script>

<style scoped>
.notice-wrap {
  position: relative;
}

.notice-btn {
  position: relative;
  display: grid;
  width: 34px;
  height: 34px;
  padding: 0;
  border: 0;
  border-radius: 9px;
  background: transparent;
  color: var(--ink-2);
  cursor: pointer;
  place-items: center;
  transition:
    background 0.14s ease,
    color 0.14s ease;
}

.notice-btn:hover,
.notice-btn.open {
  background: #ecece6;
  color: var(--ink);
}

.notice-btn:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: 1px;
}

.notice-badge {
  position: absolute;
  top: 1px;
  right: 0;
  min-width: 16px;
  height: 16px;
  padding: 0 4px;
  border-radius: var(--radius-pill);
  background: #c26b4f;
  box-shadow: 0 0 0 2px var(--bg);
  color: #fff;
  font-size: var(--fs-2xs);
  font-variant-numeric: tabular-nums;
  font-weight: 700;
  line-height: 16px;
  text-align: center;
  pointer-events: none;
}

.notice-panel {
  position: absolute;
  top: calc(100% + 12px);
  right: -8px;
  z-index: 60;
  display: flex;
  flex-direction: column;
  width: 392px;
  max-width: calc(100vw - 24px);
  max-height: min(536px, calc(100vh - 92px));
  border: 1px solid var(--line);
  border-radius: 14px;
  background: var(--surface);
  box-shadow:
    0 16px 40px rgba(29, 33, 30, 0.16),
    0 2px 6px rgba(29, 33, 30, 0.05);
  overflow: hidden;
  animation: noticeIn 0.15s ease;
}

@keyframes noticeIn {
  from {
    opacity: 0;
    transform: translateY(-5px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

.panel-head {
  display: flex;
  flex: none;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 14px 16px 10px;
}

.head-title {
  display: flex;
  align-items: baseline;
  gap: 8px;
  min-width: 0;
}

.head-title h3 {
  margin: 0;
  color: var(--ink);
  font-size: var(--fs-base);
  font-weight: 700;
}

.head-sub {
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  white-space: nowrap;
}

.head-sub.unread {
  color: #b0532f;
  font-weight: 600;
}

.read-all {
  display: inline-flex;
  flex: none;
  align-items: center;
  gap: 4px;
  height: 26px;
  padding: 0 9px;
  border: 1px solid var(--line);
  border-radius: 7px;
  background: var(--surface);
  color: var(--ink-2);
  font-family: inherit;
  font-size: var(--fs-xs);
  font-weight: 500;
  cursor: pointer;
  transition:
    border-color 0.14s ease,
    color 0.14s ease,
    background 0.14s ease;
}

.read-all:hover:not(:disabled) {
  border-color: var(--primary);
  background: var(--primary-soft);
  color: var(--primary);
}

.read-all:disabled {
  opacity: 0.45;
  cursor: default;
}

.read-all:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: 1px;
}

.panel-tabs {
  display: flex;
  flex: none;
  align-items: center;
  gap: 6px;
  padding: 0 16px 10px;
  border-bottom: 1px solid var(--line-soft);
}

.panel-tab {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 28px;
  padding: 0 10px;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: var(--muted-strong);
  font-family: inherit;
  font-size: var(--fs-xs);
  font-weight: 600;
  cursor: pointer;
  transition:
    background 0.14s ease,
    color 0.14s ease;
}

.panel-tab:hover {
  color: var(--primary);
}

.panel-tab.active {
  background: var(--primary-soft);
  color: var(--primary);
}

.panel-tab:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: 1px;
}

.tab-n {
  font-variant-numeric: tabular-nums;
  font-weight: 500;
  opacity: 0.75;
}

.panel-body {
  flex: 1 1 auto;
  min-height: 0;
  padding: 6px;
  overflow-y: auto;
  overscroll-behavior: contain;
}

.notice-item {
  position: relative;
  display: flex;
  align-items: flex-start;
  gap: 10px;
  width: 100%;
  padding: 10px;
  border: 0;
  border-radius: 10px;
  background: transparent;
  font-family: inherit;
  text-align: left;
  cursor: pointer;
  transition: background 0.12s ease;
}

.notice-item + .notice-item {
  margin-top: 1px;
}

.notice-item:hover {
  background: var(--surface-soft);
}

.notice-item.unread {
  background: #fbf8f1;
}

.notice-item.unread:hover {
  background: #f7f2e7;
}

.notice-item:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: -2px;
}

.item-icon {
  position: relative;
  display: grid;
  flex: none;
  width: 32px;
  height: 32px;
  border-radius: 9px;
  place-items: center;
}

.item-icon.fee {
  background: var(--amber);
  color: var(--amber-ink);
}

.item-icon.workflow {
  background: var(--green);
  color: var(--green-ink);
}

.item-icon.review {
  background: var(--blue);
  color: var(--blue-ink);
}

.item-icon.todo {
  background: var(--gray);
  color: var(--gray-ink);
}

.notice-item.unread .item-icon::after {
  content: "";
  position: absolute;
  top: -2px;
  right: -2px;
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #c26b4f;
  box-shadow: 0 0 0 2px var(--surface);
}

.item-body {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
}

.item-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.item-tag {
  flex: none;
  padding: 1px 6px;
  border-radius: 5px;
  font-size: var(--fs-2xs);
  font-weight: 600;
  line-height: 1.55;
  white-space: nowrap;
}

.item-tag.fee {
  background: var(--amber);
  color: var(--amber-ink);
}

.item-tag.workflow {
  background: var(--green);
  color: var(--green-ink);
}

.item-tag.review {
  background: var(--blue);
  color: var(--blue-ink);
}

.item-tag.todo {
  background: var(--gray);
  color: var(--gray-ink);
}

.item-timing {
  flex: none;
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
  font-weight: 600;
  white-space: nowrap;
}

.item-timing.overdue {
  color: var(--red-ink);
}

.item-timing.today {
  color: var(--amber-ink);
}

.item-title {
  overflow: hidden;
  color: var(--ink);
  font-size: var(--fs-sm);
  font-weight: 600;
  line-height: 1.45;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.notice-item:not(.unread) .item-title {
  color: var(--ink-2);
  font-weight: 500;
}

.item-meta {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
  line-height: 1.5;
}

.meta-text {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.meta-due {
  flex: none;
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}

/* 加载骨架 */
.skeleton-row {
  display: flex;
  gap: 10px;
  padding: 10px;
}

.sk-icon {
  flex: none;
  width: 32px;
  height: 32px;
  border-radius: 9px;
  background: var(--line-soft);
  animation: noticePulse 1.2s ease-in-out infinite;
}

.sk-lines {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 6px;
  padding-top: 2px;
}

.sk-line {
  height: 10px;
  border-radius: 5px;
  background: var(--line-soft);
  animation: noticePulse 1.2s ease-in-out infinite;
}

.sk-line.short {
  width: 32%;
}

.sk-line.mid {
  width: 58%;
}

@keyframes noticePulse {
  0%,
  100% {
    opacity: 1;
  }
  50% {
    opacity: 0.55;
  }
}

.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  margin: -1px;
  padding: 0;
  border: 0;
  overflow: hidden;
  clip: rect(0 0 0 0);
  white-space: nowrap;
}

.panel-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 7px;
  padding: 34px 22px 30px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  text-align: center;
}

.state-icon {
  display: grid;
  width: 44px;
  height: 44px;
  margin-bottom: 2px;
  border-radius: 50%;
  background: var(--surface-soft);
  color: var(--muted-strong);
  place-items: center;
}

.panel-state strong {
  color: var(--ink-2);
  font-size: var(--fs-sm);
  font-weight: 600;
}

.panel-state p {
  margin: 0;
  line-height: 1.6;
}

.state-btn {
  height: 28px;
  margin-top: 4px;
  padding: 0 11px;
  border: 1px solid var(--line);
  border-radius: 7px;
  background: var(--surface);
  color: var(--ink-2);
  font-family: inherit;
  font-size: var(--fs-xs);
  font-weight: 600;
  cursor: pointer;
}

.state-btn:hover {
  border-color: var(--primary);
  color: var(--primary);
}

.panel-foot {
  display: flex;
  flex: none;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 9px 14px;
  border-top: 1px solid var(--line-soft);
  background: var(--surface-soft);
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
}

.foot-links {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.foot-link {
  padding: 0;
  border: 0;
  background: none;
  color: var(--primary);
  font-family: inherit;
  font-size: var(--fs-2xs);
  font-weight: 600;
  cursor: pointer;
}

.foot-link:hover {
  text-decoration: underline;
}

.foot-link:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: 2px;
  border-radius: 3px;
}

.foot-sep {
  color: var(--muted);
}

.foot-note {
  white-space: nowrap;
}

@media (max-width: 520px) {
  .notice-panel {
    position: fixed;
    top: 58px;
    right: 10px;
    left: 10px;
    width: auto;
    max-width: none;
    max-height: calc(100vh - 76px);
  }
}
</style>
