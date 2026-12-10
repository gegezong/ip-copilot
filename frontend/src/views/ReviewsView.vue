<template>
  <div class="page">
    <section class="page-head">
      <div>
        <h1 class="page-title">待办复核</h1>
        <p class="page-subtitle">
          集中核对待处理材料，记录复核意见并完成交接。
        </p>
      </div>
    </section>

    <section class="review-block">
      <div class="block-head">
        <span class="block-index">01</span>
        <div class="block-heading">
          <h2 class="block-title">复核任务</h2>
          <p class="block-desc">
            系统按案件阶段自动派发，来自「审核中 / 待提交」案件
          </p>
        </div>
        <div class="block-stats">
          <span class="stat-pill pending">待复核 {{ counts.pending }}</span>
          <span class="stat-pill">已通过 {{ counts.approved }}</span>
          <span class="stat-pill">已退回 {{ counts.returned }}</span>
        </div>
      </div>

      <div class="review-grid">
        <div class="card queue-card">
          <div class="tabs">
            <button
              class="tab"
              :class="{ 'is-active': tab === 'pending' }"
              type="button"
              @click="switchTab('pending')"
            >
              待我复核 <span class="tab-count">{{ tabItems.length }}</span>
            </button>
            <button
              class="tab"
              :class="{ 'is-active': tab === 'done' }"
              type="button"
              @click="switchTab('done')"
            >
              我已处理 <span class="tab-count">{{ doneItems.length }}</span>
            </button>
          </div>

          <div class="queue">
            <button
              v-for="item in items"
              :key="item.id"
              class="queue-item"
              :class="{ active: current?.id === item.id }"
              type="button"
              @click="selectItem(item)"
            >
              <span class="queue-top">
                <span class="queue-title">{{ item.title }}</span>
                <span class="queue-stage">{{ stageOf(item.asset_id) }}</span>
              </span>
              <span class="queue-meta"
                >{{ item.asset_name }} · {{ item.case_no }}</span
              >
              <span class="queue-foot">
                <span>负责人 {{ item.owner || "待分配" }}</span>
                <span>期限 {{ formatDate(dueOf(item.asset_id)) || "—" }}</span>
              </span>
            </button>
            <div v-if="!items.length" class="empty">当前没有复核事项</div>
          </div>
        </div>

        <div class="card detail-card">
          <template v-if="current">
            <div class="card-head detail-head">
              <div>
                <div class="detail-title-row">
                  <h2 class="card-title">{{ current.title }}</h2>
                  <StatusTag :status="current.status" />
                </div>
                <p class="card-subtitle">
                  {{ current.asset_name }} / {{ current.case_no }}
                </p>
              </div>
              <router-link class="chip" :to="`/assets/${current.asset_id}`">
                查看关联案件
                <AppIcon name="arrow-right" :size="13" />
              </router-link>
            </div>

            <div class="section">
              <div class="section-label-row">
                <h3 class="section-title">关联案件信息</h3>
                <span class="section-hint"
                  >取自案件台账 · 负责人 {{ current.owner || "待分配" }}</span
                >
              </div>
              <div class="case-facts">
                <div class="fact">
                  <span class="fact-label">当前阶段</span>
                  <span class="fact-value">{{
                    stageOf(current.asset_id)
                  }}</span>
                </div>
                <div class="fact">
                  <span class="fact-label">案件期限</span>
                  <span class="fact-value">{{
                    formatDate(dueOf(current.asset_id))
                  }}</span>
                </div>
                <div class="fact">
                  <span class="fact-label">申请类型</span>
                  <span class="fact-value">{{
                    ipTypeOf(current.asset_id)
                  }}</span>
                </div>
                <div class="fact">
                  <span class="fact-label">材料份数</span>
                  <span class="fact-value"
                    >{{ docCountOf(current.asset_id) }} 份</span
                  >
                </div>
              </div>
            </div>

            <div class="section">
              <div class="section-label-row">
                <h3 class="section-title">复核要点</h3>
                <span class="section-hint">按复核类型预设的标准检查项</span>
              </div>
              <label
                v-for="(text, index) in current.checklist"
                :key="text"
                class="check-row"
              >
                <input
                  v-model="checked[index]"
                  type="checkbox"
                  :disabled="!session.isAdmin"
                />
                <span>{{ text }}</span>
              </label>
            </div>

            <div v-if="session.isAdmin" class="section">
              <h3 class="section-title">复核意见</h3>
              <el-input
                v-model="note"
                type="textarea"
                :rows="3"
                placeholder="填写修改建议；退回时请说明原因"
              />
            </div>

            <div
              v-if="current.status === '待复核' && session.isAdmin"
              class="detail-actions"
            >
              <button
                class="btn btn-ghost"
                type="button"
                :disabled="submitting"
                @click="decide('退回修改')"
              >
                退回修改
              </button>
              <button
                class="btn btn-primary"
                type="button"
                :disabled="submitting"
                @click="decide('通过复核')"
              >
                {{ submitting ? "提交中…" : "通过复核" }}
              </button>
            </div>
            <div v-else-if="current.status === '待复核'" class="decided">
              <span class="muted">只读账号不可处理复核事项</span>
            </div>
            <div v-else class="decided">
              <span class="muted">{{ current.note || "已处理" }}</span>
            </div>
          </template>
          <div v-else class="empty">请选择左侧的复核事项</div>
        </div>
      </div>
    </section>

    <div class="block-label todo-block-label">
      <span class="block-index">02</span>
      <div>
        <h2 class="block-title">我的 ToDo</h2>
        <p class="block-desc">
          个人备忘事项，勾选标记完成并保留记录，与复核任务相互独立
        </p>
      </div>
      <span class="todo-count"
        >共 {{ todos.length }} 项 · 待办 {{ pendingCount }}</span
      >
    </div>

    <section class="card todo-card">
      <div class="todo-add">
        <input
          v-model="todoDraft"
          class="todo-input"
          type="text"
          maxlength="120"
          placeholder="输入待办事项，回车添加…"
          @keyup.enter="addTodo"
        />
        <button
          class="todo-add-btn"
          type="button"
          :disabled="!todoDraft.trim()"
          @click="addTodo"
        >
          <AppIcon name="plus" :size="13" />
          添加
        </button>
      </div>

      <div v-if="!todos.length" class="todo-empty">
        清单是空的，添加一条待办开始吧
      </div>

      <div v-else class="todo-list">
        <div
          v-for="todo in todos"
          :key="todo.id"
          class="todo-item"
          :class="{ done: todo.done }"
        >
          <label
            class="todo-check"
            :title="todo.done ? '取消完成' : '标记完成'"
          >
            <input
              type="checkbox"
              :checked="!!todo.done"
              @change="toggleTodo(todo)"
            />
            <span class="todo-box"><AppIcon name="check" :size="11" /></span>
          </label>
          <span class="todo-text">{{ todo.text }}</span>
          <span class="todo-time mono">{{
            formatTodoTime(todo.createdAt)
          }}</span>
          <button
            class="todo-remove"
            type="button"
            title="删除这条记录"
            @click="removeTodo(todo.id)"
          >
            <AppIcon name="trash" :size="13" />
          </button>
        </div>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { ElMessage } from "element-plus";
import AppIcon from "@/components/AppIcon.vue";
import StatusTag from "@/components/StatusTag.vue";
import { api } from "@/api/client";
import { useSessionStore } from "@/stores/session";
import type { AssetBrief, ReviewPayload } from "@/types/ip";
import { formatDate } from "@/utils/format";

type ReviewItem = ReviewPayload["items"][number];

const session = useSessionStore();
const tab = ref<"pending" | "done">("pending");
const items = ref<ReviewItem[]>([]);
const current = ref<ReviewItem | null>(null);
const checked = ref<boolean[]>([]);
const note = ref("");
const submitting = ref(false);
const assetMap = ref<Record<number, AssetBrief>>({});

function assetOf(assetId: number): AssetBrief | null {
  return assetMap.value[assetId] ?? null;
}

function dueOf(assetId: number): string | null {
  const fromReview =
    current.value?.asset_id === assetId ? current.value.due_on : null;
  return fromReview || assetMap.value[assetId]?.due_on || null;
}

function stageOf(assetId: number): string {
  if (current.value?.asset_id === assetId && current.value.stage)
    return current.value.stage;
  return assetMap.value[assetId]?.stage || "—";
}

function ipTypeOf(assetId: number): string {
  if (current.value?.asset_id === assetId && current.value.ip_type)
    return current.value.ip_type;
  return assetMap.value[assetId]?.ip_type || "—";
}

function docCountOf(assetId: number): number {
  if (current.value?.asset_id === assetId)
    return current.value.document_count ?? 0;
  return assetMap.value[assetId]?.document_count ?? 0;
}

const pendingItems = ref<ReviewItem[]>([]);
const approvedItems = ref<ReviewItem[]>([]);
const returnedItems = ref<ReviewItem[]>([]);
const counts = computed(() => ({
  pending: pendingItems.value.length,
  approved: approvedItems.value.length,
  returned: returnedItems.value.length,
}));
const tabItems = computed(() =>
  tab.value === "pending"
    ? pendingItems.value
    : [...approvedItems.value, ...returnedItems.value],
);
const doneItems = computed(() => [
  ...approvedItems.value,
  ...returnedItems.value,
]);

async function load() {
  const previousId = current.value?.id;
  const [pending, approved, returned] = await Promise.all([
    api.reviews("待复核"),
    api.reviews("通过复核"),
    api.reviews("退回修改"),
  ]);
  pendingItems.value = pending.items;
  approvedItems.value = approved.items;
  returnedItems.value = returned.items;
  items.value =
    tab.value === "pending"
      ? pending.items
      : [...approved.items, ...returned.items];
  current.value =
    items.value.find((item) => item.id === previousId) ??
    items.value[0] ??
    null;
  syncCurrent();
}

function syncCurrent() {
  checked.value = (current.value?.checklist ?? []).map(() => false);
  note.value = "";
}

function selectItem(item: ReviewItem) {
  current.value = item;
  syncCurrent();
}

async function switchTab(value: "pending" | "done") {
  tab.value = value;
  await load();
}

async function decide(decision: string) {
  if (!current.value) return;
  submitting.value = true;
  try {
    await api.decideReview(current.value.id, { decision, note: note.value });
    ElMessage.success(decision === "通过复核" ? "已通过复核" : "已退回修改");
    await load();
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "操作失败");
  } finally {
    submitting.value = false;
  }
}

// ---- 自定义待办清单（本地记事本）----
interface Todo {
  id: number;
  text: string;
  done: boolean;
  createdAt: string; // ISO 时间戳
}

const TODO_KEY = "ip-copilot.todos";
const todoDraft = ref("");
const todos = ref<Todo[]>([]);
let todoSeq = 1;

const pendingCount = computed(
  () => todos.value.filter((item) => !item.done).length,
);

function todoNow(): string {
  const d = new Date();
  const p = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`;
}

function formatTodoTime(value: string): string {
  if (!value) return "";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return value;
  const p = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`;
}

function addTodo() {
  const text = todoDraft.value.trim();
  if (!text) return;
  todos.value.push({ id: todoSeq++, text, done: false, createdAt: todoNow() });
  todoDraft.value = "";
}

// 勾选仅切换完成状态，保留记录
function toggleTodo(todo: Todo) {
  todo.done = !todo.done;
}

function removeTodo(id: number) {
  const index = todos.value.findIndex((item) => item.id === id);
  if (index >= 0) todos.value.splice(index, 1);
}

function loadTodos() {
  try {
    const raw = localStorage.getItem(TODO_KEY);
    if (!raw) return;
    const parsed = JSON.parse(raw) as Todo[];
    if (!Array.isArray(parsed)) return;
    todos.value = parsed
      .filter((item) => item && typeof item.text === "string")
      .map((item) => ({
        id: Number(item.id) || todoSeq++,
        text: item.text,
        done: !!item.done,
        createdAt: item.createdAt || todoNow(),
      }));
    todoSeq = Math.max(todoSeq, ...todos.value.map((item) => item.id + 1));
  } catch {
    todos.value = [];
  }
}

watch(
  todos,
  () => {
    try {
      localStorage.setItem(TODO_KEY, JSON.stringify(todos.value));
    } catch {
      /* 本地存储不可用时静默忽略 */
    }
  },
  { deep: true },
);

onMounted(async () => {
  loadTodos();
  try {
    const assets = await api.assets({ page_size: 100 });
    assets.items.forEach((item) => {
      assetMap.value[item.id] = item;
    });
  } catch {
    /* 案件台账加载失败时仍展示复核任务自带信息 */
  }
  await load();
});
</script>

<style scoped>
/* 分区标签 */
.review-block {
  margin-top: 4px;
}

.block-head {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 14px;
}

.todo-block-label {
  display: flex;
  align-items: center;
  gap: 12px;
  margin: 32px 0 14px;
  padding-top: 24px;
  border-top: 1px solid var(--line);
}

.block-stats {
  display: flex;
  gap: 8px;
  margin-left: auto;
}

.stat-pill {
  padding: 4px 10px;
  border: 1px solid var(--line);
  border-radius: 999px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  white-space: nowrap;
}

.stat-pill.pending {
  border-color: #cfe0d1;
  background: var(--primary-soft);
  color: var(--primary);
  font-weight: 600;
}

.block-index {
  display: flex;
  flex: none;
  width: 32px;
  height: 32px;
  align-items: center;
  justify-content: center;
  border-radius: 9px;
  background: var(--primary-soft);
  color: var(--primary);
  font-size: var(--fs-xs);
  font-weight: 600;
}

.block-title {
  margin: 0;
  font-size: var(--fs-base);
  font-weight: 600;
  line-height: 1.3;
}

.block-desc {
  margin: 3px 0 0;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.review-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1.6fr);
  gap: 20px;
  align-items: stretch;
}

.queue-card {
  display: flex;
  flex-direction: column;
}

.tabs {
  display: flex;
  gap: 8px;
  margin-bottom: 14px;
}

.tab {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 30px;
  padding: 0 13px;
  border: 1px solid var(--line);
  border-radius: 999px;
  background: var(--surface);
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  cursor: pointer;
}

.tab.is-active {
  border-color: #cfe0d1;
  background: var(--primary-soft);
  color: var(--primary);
  font-weight: 600;
}

.tab-count {
  padding: 0 6px;
  border-radius: 8px;
  background: var(--surface-soft);
  font-size: var(--fs-2xs);
}

.tab.is-active .tab-count {
  background: var(--surface);
}

.queue {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 10px;
}

.queue-item {
  display: flex;
  flex-direction: column;
  gap: 7px;
  padding: 14px 15px;
  border: 1px solid var(--line);
  border-left: 3px solid transparent;
  border-radius: 10px;
  background: var(--surface);
  text-align: left;
  cursor: pointer;
  transition:
    border-color 0.14s ease,
    background 0.14s ease;
}

.queue-item:hover {
  border-color: #cfd8cb;
  background: var(--surface-soft);
}

.queue-item.active {
  border-color: #c9dbca;
  border-left-color: var(--primary);
  background: var(--primary-soft);
}

.queue-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.queue-title {
  overflow: hidden;
  color: var(--ink);
  font-size: var(--fs-sm);
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.queue-stage {
  flex: none;
  padding: 2px 7px;
  border-radius: 6px;
  background: var(--beige);
  color: var(--beige-ink);
  font-size: var(--fs-2xs);
}

.queue-meta {
  overflow: hidden;
  color: var(--ink-2);
  font-size: var(--fs-xs);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.queue-foot {
  display: flex;
  justify-content: space-between;
  gap: 10px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.detail-card {
  display: flex;
  flex-direction: column;
}

.detail-head {
  padding-bottom: 14px;
  border-bottom: 1px solid var(--line);
}

.detail-title-row {
  display: flex;
  align-items: center;
  gap: 10px;
}

.section {
  margin-top: 20px;
}

.section-title {
  margin-bottom: 10px;
  font-size: var(--fs-sm);
  font-weight: 600;
}

.section-label-row {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 10px;
}

.section-label-row .section-title {
  margin-bottom: 0;
}

.section-hint {
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.case-facts {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
}

.fact {
  display: flex;
  flex-direction: column;
  gap: 5px;
  padding: 11px 13px;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: var(--surface-soft);
}

.fact-label {
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.fact-value {
  color: var(--ink);
  font-size: var(--fs-xs);
  font-weight: 600;
}

@media (max-width: 760px) {
  .case-facts {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

.check-row {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 8px 0;
  color: var(--ink-2);
  font-size: var(--fs-xs);
  cursor: pointer;
}

.check-row input {
  width: 14px;
  height: 14px;
  accent-color: var(--primary);
}

.detail-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  margin-top: auto;
  padding-top: 20px;
  border-top: 1px solid var(--line);
}

.decided {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: auto;
  padding-top: 20px;
  border-top: 1px solid var(--line);
  font-size: var(--fs-xs);
}

.empty {
  padding: 40px 0;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  text-align: center;
}

/* 自定义待办清单 */
.todo-count {
  margin-left: auto;
  padding: 5px 12px;
  border-radius: 999px;
  background: var(--primary-soft);
  color: var(--primary);
  font-size: var(--fs-xs);
  font-weight: 600;
  white-space: nowrap;
}

.todo-add {
  display: flex;
  gap: 9px;
  margin-top: 16px;
}

.todo-input {
  flex: 1;
  min-width: 0;
  height: 36px;
  padding: 0 13px;
  border: 1px solid var(--line);
  border-radius: 9px;
  background: var(--surface-soft);
  color: var(--ink);
  font-size: var(--fs-xs);
  outline: none;
  transition:
    border-color 0.15s ease,
    background 0.15s ease;
}

.todo-input::placeholder {
  color: var(--muted-strong);
}

.todo-input:focus {
  border-color: #c9dbca;
  background: var(--surface);
}

.todo-add-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  height: 36px;
  padding: 0 15px;
  border: 1px solid var(--primary);
  border-radius: 9px;
  background: var(--primary);
  color: #fff;
  font-size: var(--fs-xs);
  font-weight: 600;
  cursor: pointer;
  transition:
    background 0.15s ease,
    opacity 0.15s ease;
}

.todo-add-btn:hover:not(:disabled) {
  background: var(--primary-dark);
}

.todo-add-btn:disabled {
  border-color: var(--line);
  background: var(--surface-soft);
  color: var(--muted-strong);
  cursor: not-allowed;
}

.todo-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-top: 14px;
}

.todo-item {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 12px 14px;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: var(--surface);
  overflow: hidden;
}

.todo-check {
  position: relative;
  display: flex;
  flex: none;
  align-items: center;
  cursor: pointer;
}

.todo-check input {
  position: absolute;
  width: 17px;
  height: 17px;
  margin: 0;
  opacity: 0;
  cursor: pointer;
}

.todo-box {
  display: flex;
  width: 17px;
  height: 17px;
  align-items: center;
  justify-content: center;
  border: 1.5px solid #c9d2c9;
  border-radius: 5px;
  color: transparent;
  transition:
    background 0.15s ease,
    border-color 0.15s ease,
    color 0.15s ease;
}

.todo-check:hover .todo-box {
  border-color: var(--primary);
}

.todo-check input:checked + .todo-box {
  border-color: var(--primary);
  background: var(--primary);
  color: #fff;
}

.todo-text {
  flex: 1;
  min-width: 0;
  padding-right: 10px;
  color: var(--ink-2);
  font-size: var(--fs-sm);
  line-height: 1.6;
  word-break: break-all;
  transition:
    color 0.2s ease,
    opacity 0.2s ease;
}

.todo-time {
  flex: none;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  white-space: nowrap;
  margin-left: auto;
}

.todo-remove {
  display: flex;
  flex: none;
  align-items: center;
  border: 0;
  background: none;
  color: var(--muted-strong);
  cursor: pointer;
  opacity: 0;
  transition:
    opacity 0.15s ease,
    color 0.15s ease;
}

.todo-item:hover .todo-remove {
  opacity: 1;
}

.todo-remove:hover {
  color: var(--red-ink);
}

/* 勾选完成：保留记录，仅文字划线变淡 */
.todo-item.done {
  background: var(--surface-soft);
}

.todo-item.done .todo-text {
  color: var(--muted-strong);
  text-decoration: line-through;
  text-decoration-color: var(--muted);
}

.todo-empty {
  padding: 28px 0 8px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  text-align: center;
}

@media (max-width: 1100px) {
  .review-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
