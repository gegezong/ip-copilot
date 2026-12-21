<template>
  <div class="page todo-page">
    <section class="page-head">
      <div>
        <h1 class="page-title">待办复核</h1>
        <p class="page-subtitle">
          案件驱动的待办与复核中心：复核任务需在右侧选择「通过复核 / 退回修改」推进流程；普通事项勾选完成只关闭该事项，不改变案件阶段。
        </p>
      </div>
      <div class="head-stats">
        <span class="head-stat"><b>{{ store.counts.priority }}</b> 优先处理</span>
        <span class="head-stat"><b>{{ store.counts.assigned }}</b> 待我处理</span>
        <span class="head-stat overdue"><b>{{ store.overdueCount }}</b> 已逾期</span>
      </div>
    </section>

    <div class="todo-layout">
      <div class="layout-side">
        <TodoSidebar
          :counts="store.counts"
          :active="store.view"
          :overdue="store.overdueCount"
          @change="store.setView"
        />
      </div>
      <div class="layout-main">
        <TodoToolbar
          :keyword="store.keyword"
          :sort="store.sort"
          :source-types="store.facets.source_types"
          :tags="store.tags"
          :active-tag="store.filters.tag"
          :active-due="store.filters.due_range"
          :active-source="store.filters.source_type"
          :selected-ids="store.selectedIds"
          :is-admin="session.can('todo_manage')"
          :batch-mode="batchMode"
          @search="store.setKeyword"
          @clear-keyword="store.setKeyword('')"
          @toggle-batch="toggleBatch"
          @sort="store.setSort"
          @filter="onFilter"
          @reset="store.resetFilters"
          @refresh="store.refresh"
          @create="createOpen = true"
          @batch="onBatch"
          @manage-tags="tagOpen = true"
        />
        <TodoList
          :items="store.items"
          :loading="store.loading"
          :error="store.error"
          :total="store.total"
          :page="store.page"
          :page-size="store.pageSize"
          :current-id="store.currentId"
          :selected-ids="store.selectedIds"
          :readonly="!session.can('todo_manage')"
          :filtered="isFiltered"
          :selection-mode="batchMode"
          @select="onSelect"
          @toggle="onToggle"
          @pick="store.toggleSelected"
          @handle="openHandle"
          @decide="onDecide"
          @open-asset="openAsset"
          @edit="onEdit"
          @delete="onDelete"
          @page="store.setPage"
          @page-size="store.setPageSize"
        />
      </div>
      <div class="layout-detail">
        <TodoDetailPanel
          :detail="store.detail"
          :readonly="!session.can('todo_manage')"
          :submitting="store.submitting"
          @decide="onDecideSubmit"
        />
      </div>
    </div>

    <TodoEditDialog
      v-model="editOpen"
      :detail="editDetail"
      :tags="store.tags"
      :submitting="store.submitting"
      @close="editOpen = false"
      @submit="onEditSubmit"
    />
    <TodoCreateDialog
      v-model="createOpen"
      :tags="store.tags"
      :submitting="store.submitting"
      @close="createOpen = false"
      @submit="onCreate"
    />
    <TodoTagManager
      v-model="tagOpen"
      :tags="store.tags"
      @close="tagOpen = false"
      @saved="store.loadTags"
    />

    <!-- 规则待办的业务办理入口：在待办页内完成真正的闭环 -->
    <DeadlineHandleDialog
      :model-value="deadlineOpen"
      :item="deadlineTarget"
      @close="deadlineOpen = false"
      @submitted="onBusinessHandled"
    />
    <AssetOverdueDialog
      :model-value="overdueOpen"
      :asset="overdueTarget"
      @close="overdueOpen = false"
      @submitted="onBusinessHandled"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { ElMessage, ElMessageBox } from "element-plus";
import TodoSidebar from "@/components/todos/TodoSidebar.vue";
import TodoToolbar from "@/components/todos/TodoToolbar.vue";
import TodoList from "@/components/todos/TodoList.vue";
import TodoDetailPanel from "@/components/todos/TodoDetailPanel.vue";
import TodoCreateDialog from "@/components/todos/TodoCreateDialog.vue";
import TodoEditDialog from "@/components/todos/TodoEditDialog.vue";
import TodoTagManager from "@/components/todos/TodoTagManager.vue";
import DeadlineHandleDialog from "@/components/DeadlineHandleDialog.vue";
import AssetOverdueDialog from "@/components/AssetOverdueDialog.vue";
import { api, todoApi } from "@/api/client";
import { useSessionStore } from "@/stores/session";
import { useTodosStore } from "@/stores/todos";
import type { DeadlineHandleItem } from "@/types/ip";
import type { AssetDetail } from "@/types/ip";
import type { TodoCreateInput, TodoDecision, TodoDetail, TodoItem, TodoPatch } from "@/types/todo";

const route = useRoute();
const router = useRouter();
const session = useSessionStore();
const store = useTodosStore();

const createOpen = ref(false);
const tagOpen = ref(false);
const editOpen = ref(false);
const editDetail = ref<TodoDetail | null>(null);
const batchMode = ref(false);

// 规则待办的业务办理弹窗状态
const deadlineOpen = ref(false);
const deadlineTarget = ref<DeadlineHandleItem | null>(null);
const overdueOpen = ref(false);
const overdueTarget = ref<AssetDetail | null>(null);

const isFiltered = computed(
  () => !!store.keyword || !!store.filters.source_type || !!store.filters.tag || !!store.filters.due_range,
);

onMounted(async () => {
  const query = route.query;
  if (typeof query.view === "string") store.view = query.view as typeof store.view;
  if (typeof query.asset_id === "string") store.filters.asset_id = Number(query.asset_id);
  if (typeof query.keyword === "string") store.keyword = query.keyword;
  await store.refresh();
  if (typeof query.id === "string") {
    const id = Number(query.id);
    if (store.items.some((item) => item.id === id)) store.setCurrent(id);
  }
});

function onFilter(patch: Record<string, string>) {
  store.setFilter(patch);
}

function onSelect(id: number) {
  // 批量模式下点卡片只是切换选中，不打开详情
  if (batchMode.value) {
    store.toggleSelected(id);
    return;
  }
  store.toggleCurrent(id);
}

function toggleBatch() {
  batchMode.value = !batchMode.value;
  store.clearSelected();
}

/** 该待办是否由业务规则自动生成、且背后有真正需要办理的业务对象。 */
function businessOf(item: TodoItem): "deadline" | "overdue" | null {
  if (item.rule_key === "deadline_warning" && item.source_id) return "deadline";
  if (item.rule_key === "asset_overdue" && item.asset_id) return "overdue";
  return null;
}

const BUSINESS_HINT: Record<string, string> = {
  deadline: "这条待办由「期限」自动生成，关闭提醒并不会办结期限本身",
  overdue: "这条待办由「案件逾期」自动生成，关闭提醒并不会处理案件逾期",
};

/** 打开对应业务办理弹窗，让用户在待办页内走完闭环。 */
async function openHandle(id: number) {
  const item = store.items.find((it) => it.id === id);
  if (!item) return;
  const kind = businessOf(item);
  if (kind === "deadline" && item.source_id) {
    try {
      const page = await api.deadlines("all");
      const target = page.items.find((d) => d.id === item.source_id);
      if (!target) {
        ElMessage.warning("对应期限已不存在，这条提醒可以删除");
        return;
      }
      deadlineTarget.value = target;
      deadlineOpen.value = true;
    } catch (exc) {
      ElMessage.error(exc instanceof Error ? exc.message : "期限信息加载失败");
    }
    return;
  }
  if (kind === "overdue" && item.asset_id) {
    try {
      overdueTarget.value = await api.asset(item.asset_id);
      overdueOpen.value = true;
    } catch (exc) {
      ElMessage.error(exc instanceof Error ? exc.message : "案件信息加载失败");
    }
  }
}

async function onBusinessHandled() {
  deadlineOpen.value = false;
  overdueOpen.value = false;
  await Promise.all([store.load({ autoSelect: false }), store.loadSummary()]);
}

/** 规则待办勾选/删除时，给用户一条「改为办理业务」的明确出路。 */
async function confirmRuleAction(item: TodoItem, mode: "complete" | "delete", extra = "") {
  const kind = businessOf(item);
  const hint = kind ? BUSINESS_HINT[kind] : "";
  const isDelete = mode === "delete";
  const message = isDelete
    ? (kind
        ? `确定删除待办「${item.title}」吗？${hint}；删除后每日扫描仍会按规则重新生成。`
        : `确定删除待办「${item.title}」吗？删除后不可恢复${extra}；已产生的动态记录会保留。`)
    : (kind
        ? `${hint}；勾选只关闭这条提醒，业务本身仍待处理，之后也可能重新生成提醒。`
        : "仅将这条待办标记为已完成，不会推进案件所处阶段；如需推进流程，请到案件详情或流程页做状态流转。");
  try {
    const action = await ElMessageBox.confirm(
      message,
      isDelete ? "删除待办" : "标记为已完成？",
      {
        confirmButtonText: isDelete ? (kind ? "仍要删除" : "删除") : (kind ? "只关提醒" : "标记完成"),
        cancelButtonText: kind ? "改为办理" : "取消",
        distinguishCancelAndClose: true,
        type: "warning",
      },
    );
    return action === "confirm";
  } catch (action) {
    // 取消按钮 = 改为办理；右上角关闭 = 放弃
    if (action === "cancel" && kind) void openHandle(item.id);
    return false;
  }
}

async function onToggle(id: number, status: string) {
  const item = store.items.find((it) => it.id === id);
  if (!item) return;
  // 待复核的复核任务：勾选不能代替复核决策，否则只会关掉事项而不推进流程
  if (item.source_type === "review" && item.status === "待复核") {
    store.setCurrent(id);
    ElMessage.info(
      "这是复核任务，请在右侧完成复核要点后选择「通过复核」或「退回修改」",
    );
    return;
  }
  const done = ["已完成", "已取消"].includes(status);
  if (done) {
    store.patch(id, { status: "待处理" }, "已恢复为待处理");
    return;
  }
  if (!(await confirmRuleAction(item, "complete"))) return;
  store.patch(id, { status: "已完成" }, "已标记完成（案件阶段未变）");
}

function onBatch(op: string) {
  store.batch(store.selectedIds, op as Parameters<typeof store.batch>[1]);
}

function onDecide(id: number) {
  store.setCurrent(id);
}

function onDecideSubmit(payload: TodoDecision) {
  if (store.currentId) store.decide(store.currentId, payload);
}

async function onEditSubmit(payload: TodoPatch) {
  const target = editDetail.value;
  if (!target) return;
  const ok = await store.update(target.id, payload);
  if (ok) editOpen.value = false;
}

async function onEdit(id: number) {
  // 编辑弹窗使用独立的数据源，不改变当前选中项与右侧详情面板
  try {
    const detail = await todoApi.detail(id).catch(() => null);
    if (!detail || detail.id !== id) {
      ElMessage.error("待办详情加载失败，请重试");
      return;
    }
    editDetail.value = detail;
    editOpen.value = true;
  } catch {
    ElMessage.error("待办详情加载失败，请重试");
  }
}

async function onDelete(id: number) {
  const item = store.items.find((it) => it.id === id);
  if (!item) return;
  let detail: TodoDetail | null = null;
  try {
    detail = await todoApi.detail(id);
  } catch {
    ElMessage.error("待办详情加载失败，请重试");
    return;
  }
  const extra =
    detail.source_type === "review" && detail.status === "待复核"
      ? "，关联的待复核记录也会一并移除"
      : "";
  if (!(await confirmRuleAction(item, "delete", extra))) return;
  await store.remove(detail.id);
}

async function onCreate(payload: TodoCreateInput) {
  const id = await store.create(payload);
  if (!id) return;
  createOpen.value = false;
  // 新建的普通待办不在「优先处理」等视图里，直接切到「我创建的」并选中，避免"创建成功却看不到"
  if (store.view !== "created") await store.setView("created");
  store.setCurrent(id);
  ElMessage.info("已切换到「我创建的」查看新建待办");
}

function openAsset(assetId: number | null) {
  if (assetId) router.push(`/assets/${assetId}`);
}
</script>

<style scoped>
.todo-page {
  height: calc(100vh - 106px);
  min-height: 0;
  overflow: hidden;
  padding-bottom: 0;
}
.head-stats {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}
.head-stat {
  display: inline-flex;
  align-items: baseline;
  gap: 5px;
  padding: 6px 13px;
  border: 1px solid var(--line);
  border-radius: 999px;
  background: var(--surface);
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
  white-space: nowrap;
}
.head-stat b {
  color: var(--primary);
  font-size: var(--fs-sm);
}
.head-stat.overdue b {
  color: var(--red-ink);
}
.todo-layout {
  flex: 1;
  min-height: 0;
  display: grid;
  grid-template-columns: 208px minmax(0, 1fr) 384px;
  gap: 18px;
  align-items: stretch;
}
.layout-side {
  min-height: 0;
  padding: 12px 10px;
  border: 1px solid var(--line);
  border-radius: 12px;
  background: var(--surface);
  overflow-y: auto;
  scrollbar-width: thin;
}
.layout-main {
  display: flex;
  flex-direction: column;
  min-width: 0;
  min-height: 0;
}
.layout-main > :deep(.list-wrap) {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding-right: 4px;
  scrollbar-width: thin;
  scrollbar-color: var(--line) transparent;
}
.layout-detail {
  display: flex;
  min-height: 0;
  overflow: hidden;
}
.layout-detail :deep(.panel) {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  scrollbar-width: thin;
  scrollbar-color: var(--line) transparent;
}
@media (max-width: 1440px) {
  .todo-layout {
    grid-template-columns: 184px minmax(0, 1fr) 348px;
    gap: 14px;
  }
}
@media (max-width: 1180px) {
  .todo-page {
    height: auto;
    overflow: visible;
  }
  .todo-layout {
    grid-template-columns: 176px minmax(0, 1fr);
  }
  .layout-main > :deep(.list-wrap) {
    overflow: visible;
  }
  .layout-detail {
    grid-column: 1 / -1;
    overflow: visible;
  }
  .layout-detail :deep(.panel) {
    overflow: visible;
  }
}
@media (max-width: 900px) {
  .todo-layout {
    grid-template-columns: minmax(0, 1fr);
  }
  .layout-side {
    overflow: visible;
  }
}
</style>
