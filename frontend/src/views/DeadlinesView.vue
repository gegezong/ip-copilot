<template>
  <div class="page page-fit">
    <section class="page-head">
      <div>
        <h1 class="page-title">期限管理</h1>
        <p class="page-subtitle">重要日期提前掌握，让每一项申请都如期向前。</p>
      </div>
    </section>

    <section v-if="view === 'calendar'" class="grid-2">
      <div class="card">
        <div class="card-head">
          <div>
            <h2 class="card-title">{{ monthTitle }}</h2>
            <p class="card-subtitle">今天：{{ todayLabel }}，彩色标签为待办事项。</p>
          </div>
          <div class="calendar-actions">
            <button class="btn btn-ghost btn-small" type="button" @click="shiftMonth(-1)">
              <AppIcon name="chevron-left" :size="14" />
            </button>
            <button class="btn btn-ghost btn-small" type="button" @click="resetMonth">今天</button>
            <button class="btn btn-ghost btn-small" type="button" @click="shiftMonth(1)">
              <AppIcon name="chevron-right" :size="14" />
            </button>
          </div>
        </div>

        <div class="week-head">
          <span v-for="day in weekdays" :key="day">{{ day }}</span>
        </div>

        <div class="calendar">
          <div
            v-for="cell in calendarCells"
            :key="cell.key"
            class="day-cell"
            :class="{
              outside: !cell.inMonth,
              today: cell.date === todayKey,
              selected: cell.date === selectedDay,
              marked: cell.items.length > 0,
            }"
            @click="selectDay(cell)"
          >
            <span class="day-number">{{ cell.day }}</span>
            <span
              v-for="item in cell.items.slice(0, 2)"
              :key="item.id"
              class="day-tag"
              :class="(item.days_left ?? 99) <= 7 ? 'tag-beige' : 'tag-green'"
              :title="item.title"
            >
              {{ shorten(item.title) }}
            </span>
          </div>
        </div>

        <div class="scope-row">
          <button
            v-for="item in scopes"
            :key="item.value"
            class="chip"
            :class="{ 'is-active': scope === item.value }"
            type="button"
            @click="changeScope(item.value)"
          >
            {{ item.label }}
          </button>
          <span v-if="selectedDay" class="muted selected-tip">
            已筛选 {{ selectedDay }}（再次点击取消）
          </span>
          <button
            v-if="session.isAdmin"
            class="btn btn-primary btn-small add-deadline"
            type="button"
            @click="openCreateDialog"
          >
            <AppIcon name="plus" :size="13" />
            添加期限
          </button>
        </div>
      </div>

      <div class="card">
        <div class="card-head">
          <div>
            <h2 class="card-title">{{ scopeLabel }}安排</h2>
            <p class="card-subtitle">按截止日期排序 · 显示最近 6 条</p>
          </div>
          <span class="tag tag-beige">{{ allItems.length }} 项</span>
        </div>

        <div class="deadline-list">
          <router-link
            v-for="item in visibleItems"
            :key="item.id"
            class="deadline-row"
            :to="`/assets/${item.asset_id}`"
          >
            <span class="date-badge" :class="{ urgent: (item.days_left ?? 99) <= 7 }">
              <strong>{{ dayNumber(item.due_on) }}</strong>
              <small>{{ weekday(item.due_on) }}</small>
            </span>
            <div class="deadline-main">
              <div class="deadline-title">{{ item.title }}</div>
              <div class="deadline-meta">{{ item.asset_name }}</div>
              <div class="deadline-owner">
                <span class="status-chip" :class="statusTone(item)">{{ statusText(item) }}</span>
                {{ item.owner || "待分配" }}
              </div>
            </div>
            <span class="due-label" :class="{ urgent: (item.days_left ?? 99) <= 7 }">
              {{ item.due_label }}
            </span>
          </router-link>
          <div v-if="!visibleItems.length" class="empty">当前筛选下没有期限</div>
        </div>

        <router-link
          v-if="allItems.length > 6"
          class="more-link"
          :to="{ path: '/deadlines', query: { view: 'list', scope } }"
        >
          查看更多（共 {{ allItems.length }} 项）
          <AppIcon name="arrow-right" :size="14" />
        </router-link>
      </div>
    </section>

    <!-- 完整清单视图 -->
    <section v-else class="card list-card">
      <div class="card-head">
        <div>
          <h2 class="card-title">{{ scopeLabel }}清单</h2>
          <p class="card-subtitle">当前分类共 {{ allItems.length }} 条 · 点击任意条目查看案件详情</p>
        </div>
        <router-link class="btn btn-ghost btn-small" :to="{ path: '/deadlines', query: { scope } }">
          <AppIcon name="back" :size="14" />
          返回日历
        </router-link>
      </div>

      <div class="scope-row">
        <button
          v-for="item in scopes"
          :key="item.value"
          class="chip"
          :class="{ 'is-active': scope === item.value }"
          type="button"
            @click="changeScope(item.value, true)"
          >
            {{ item.label }}
          </button>
          <button
            v-if="session.isAdmin"
            class="btn btn-primary btn-small add-deadline"
            type="button"
            @click="openCreateDialog"
          >
            <AppIcon name="plus" :size="13" />
            添加期限
          </button>
        </div>

        <div class="list-table">
        <div class="list-table-head">
          <span>到期日</span>
          <span>期限事项</span>
          <span>关联案件</span>
          <span>负责人</span>
          <span>状态</span>
          <span>剩余</span>
        </div>
        <router-link
          v-for="item in allItems"
          :key="item.id"
          class="list-table-row"
          :to="`/assets/${item.asset_id}`"
        >
          <span class="cell-date" :class="{ urgent: (item.days_left ?? 99) <= 7 }">
            {{ item.due_on.slice(5) }}
          </span>
          <span class="cell-title">{{ item.title }}</span>
          <span class="cell-sub">{{ item.asset_name }}</span>
          <span class="cell-sub">{{ item.owner || "待分配" }}</span>
          <span class="status-chip" :class="statusTone(item)">{{ statusText(item) }}</span>
          <span class="cell-due" :class="{ urgent: (item.days_left ?? 99) <= 7 }">
            {{ item.due_label }}
          </span>
        </router-link>
        <div v-if="!allItems.length" class="empty">当前筛选下没有期限</div>
      </div>
    </section>

    <!-- 添加期限对话框 -->
    <el-dialog
      v-model="dialogVisible"
      title="添加期限"
      width="520px"
      :close-on-click-modal="false"
      append-to-body
    >
      <div class="form-grid">
        <div class="form-field span-2">
          <label>关联案件 <span class="req">*</span></label>
          <el-select
            v-model="form.asset_id"
            filterable
            remote
            clearable
            placeholder="输入案件名称 / 编号搜索"
            :remote-method="searchAssets"
            :loading="assetSearching"
            style="width: 100%"
          >
            <el-option
              v-for="item in assetOptions"
              :key="item.id"
              :label="`${item.name}（${item.case_no}）`"
              :value="item.id"
            />
          </el-select>
        </div>
        <div class="form-field span-2">
          <label>期限标题 <span class="req">*</span></label>
          <el-input
            v-model="form.title"
            placeholder="例如：第一次审查意见答复"
            maxlength="128"
          />
        </div>
        <div class="form-field">
          <label>期限类型</label>
          <el-select v-model="form.kind" style="width: 100%">
            <el-option v-for="item in kinds" :key="item" :label="item" :value="item" />
          </el-select>
        </div>
        <div class="form-field">
          <label>截止日期 <span class="req">*</span></label>
          <el-date-picker
            v-model="form.due_on"
            type="date"
            value-format="YYYY-MM-DD"
            placeholder="YYYY-MM-DD"
            style="width: 100%"
          />
        </div>
        <div class="form-field">
          <label>预计金额（元）</label>
          <el-input-number v-model="form.amount" :min="0" :step="100" style="width: 100%" />
        </div>
        <div class="form-field">
          <label>状态</label>
          <el-select v-model="form.status" style="width: 100%">
            <el-option label="待处理" value="待处理" />
            <el-option label="已完成" value="已完成" />
          </el-select>
        </div>
        <div class="form-field span-2">
          <label>备注</label>
          <el-input
            v-model="form.note"
            type="textarea"
            :rows="2"
            maxlength="256"
            placeholder="来源、核实情况或其他说明（可选）"
          />
        </div>
      </div>
      <template #footer>
        <span class="dialog-footer">
          <button class="btn btn-ghost" type="button" @click="dialogVisible = false">
            取消
          </button>
          <button class="btn btn-primary" type="button" :disabled="creating" @click="submitCreate">
            {{ creating ? "保存中…" : "保存期限" }}
          </button>
        </span>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { ElMessage } from "element-plus";
import AppIcon from "@/components/AppIcon.vue";
import { api } from "@/api/client";
import { useSessionStore } from "@/stores/session";
import type { AssetBrief, DeadlineItem } from "@/types/ip";
import { dayNumber, weekday } from "@/utils/format";

const route = useRoute();
const router = useRouter();
const session = useSessionStore();
const data = ref<{ items: DeadlineItem[] } | null>(null);
const weekdays = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"];
const scopes = [
  { label: "全部期限", value: "all" },
  { label: "本周到期", value: "week" },
  { label: "需要关注", value: "attention" },
  { label: "已完成", value: "done" },
];
const validScopes = scopes.map((item) => item.value);
const queryScope = typeof route.query.scope === "string" ? route.query.scope : "";
const scope = ref(validScopes.includes(queryScope) ? queryScope : "all");
const view = ref(route.query.view === "list" ? "list" : "calendar");
const selectedDay = ref("");
const scopeLabel = computed(
  () => scopes.find((item) => item.value === scope.value)?.label ?? "全部期限",
);
const viewDate = ref(new Date());

// ---- 添加期限 ----
const dialogVisible = ref(false);
const creating = ref(false);
const assetSearching = ref(false);
const assetOptions = ref<AssetBrief[]>([]);
const kinds = ["年费缴纳", "内部节点", "官费缴纳", "审查意见答复", "其他"];
const form = reactive({
  asset_id: null as number | null,
  title: "",
  kind: "内部节点",
  due_on: "",
  status: "待处理",
  amount: 0,
  note: "",
});

const today = new Date();
const todayKey = formatKey(today);

function formatKey(date: Date): string {
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(
    date.getDate(),
  ).padStart(2, "0")}`;
}

const todayLabel = computed(
  () => `${today.getFullYear()} 年 ${today.getMonth() + 1} 月 ${today.getDate()} 日，${weekday(todayKey)}`,
);
const monthTitle = computed(
  () => `${viewDate.value.getFullYear()} 年 ${viewDate.value.getMonth() + 1} 月`,
);

const byDay = computed(() => {
  const map = new Map<string, DeadlineItem[]>();
  (data.value?.items ?? []).forEach((item) => {
    const key = item.due_on.slice(0, 10);
    const list = map.get(key) ?? [];
    list.push(item);
    map.set(key, list);
  });
  return map;
});

const calendarCells = computed(() => {
  const year = viewDate.value.getFullYear();
  const month = viewDate.value.getMonth();
  const first = new Date(year, month, 1);
  const offset = (first.getDay() + 6) % 7;
  const start = new Date(year, month, 1 - offset);
  const cells = [];
  for (let index = 0; index < 42; index += 1) {
    const date = new Date(start.getFullYear(), start.getMonth(), start.getDate() + index);
    const key = formatKey(date);
    cells.push({
      key,
      date: key,
      day: date.getDate(),
      inMonth: date.getMonth() === month,
      items: byDay.value.get(key) ?? [],
    });
  }
  return cells;
});

const allItems = computed(() => data.value?.items ?? []);
const visibleItems = computed(() => {
  const items = allItems.value;
  const filtered = selectedDay.value
    ? items.filter((item) => item.due_on.slice(0, 10) === selectedDay.value)
    : items;
  return filtered.slice(0, 6);
});

function statusText(item: DeadlineItem): string {
  if (item.status === "已完成") return "已完成";
  if (item.verified) return "已核实";
  return "待处理";
}

function statusTone(item: DeadlineItem): string {
  if (item.status === "已完成" || item.verified) return "done";
  return (item.days_left ?? 99) <= 7 ? "urgent" : "pending";
}

function shorten(title: string): string {
  return title.replace("内部节点：", "").slice(0, 6);
}

async function load() {
  data.value = await api.deadlines(scope.value);
}

function openCreateDialog() {
  form.asset_id = null;
  form.title = "";
  form.kind = "内部节点";
  form.due_on = "";
  form.status = "待处理";
  form.amount = 0;
  form.note = "";
  if (!assetOptions.value.length) {
    void searchAssets("");
  }
  dialogVisible.value = true;
}

async function searchAssets(keyword: string) {
  assetSearching.value = true;
  try {
    const page = await api.assets({ search: keyword.trim(), page: 1, page_size: 20 });
    assetOptions.value = page.items;
  } catch {
    assetOptions.value = [];
  } finally {
    assetSearching.value = false;
  }
}

async function submitCreate() {
  if (!form.asset_id) {
    ElMessage.warning("请选择关联案件");
    return;
  }
  if (!form.title.trim()) {
    ElMessage.warning("请填写期限标题");
    return;
  }
  if (!form.due_on) {
    ElMessage.warning("请选择截止日期");
    return;
  }
  creating.value = true;
  try {
    const created = await api.createDeadline({
      asset_id: form.asset_id,
      title: form.title.trim(),
      kind: form.kind,
      due_on: form.due_on,
      status: form.status,
      amount: form.amount,
      note: form.note.trim(),
    });
    ElMessage.success(`期限已添加：${created.title}（${created.due_label}）`);
    dialogVisible.value = false;
    await load();
  } catch (exc) {
    ElMessage.error(exc instanceof Error ? exc.message : "添加失败");
  } finally {
    creating.value = false;
  }
}

function changeScope(value: string, keepListView = false) {
  scope.value = value;
  selectedDay.value = "";
  void router.replace({
    path: "/deadlines",
    query: keepListView ? { view: "list", scope: value } : { scope: value },
  });
  void load();
}

watch(
  () => route.query.view,
  (value) => {
    view.value = value === "list" ? "list" : "calendar";
  },
);

watch(
  () => route.query.scope,
  (value) => {
    const next = typeof value === "string" ? value : "";
    if (validScopes.includes(next) && next !== scope.value) {
      scope.value = next;
      void load();
    }
  },
);

function selectDay(cell: { inMonth: boolean; date: string; items: DeadlineItem[] }) {
  if (!cell.inMonth) return;
  selectedDay.value = selectedDay.value === cell.date ? "" : cell.date;
}

function shiftMonth(step: number) {
  viewDate.value = new Date(viewDate.value.getFullYear(), viewDate.value.getMonth() + step, 1);
}

function resetMonth() {
  viewDate.value = new Date();
  selectedDay.value = "";
}

onMounted(load);
</script>

<style scoped>
/* 一次滚动吸附：内容按"贴顶完整显示"的高度排布，
   页面额外预留标题区高度(约 82px)作为滚动余量，滚一次即精确停住 */
.page-fit {
  height: calc(100vh - 22px); /* 预留 104px 滚动量，一次滚轮后内容正好贴住顶栏 */
  height: calc(100dvh - 22px);
  gap: 16px;
}

/* 吸附点 A：页面顶部（显示标题）；吸附点 B：内容区紧贴顶栏、标题完全滚出 */
.page-head {
  scroll-snap-align: start;
  scroll-margin-top: 86px; /* 顶栏 64 + 内容区上内边距 22 */
}

.page-fit > .grid-2,
.page-fit > .list-card {
  flex: 1 1 auto;
  min-height: 0;
  scroll-snap-align: start;
  scroll-margin-top: 64px; /* 内容顶部对齐顶栏底边，不留标题残影 */
}

.page-fit > .grid-2 > .card {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
}

/* 日历 6 行平分剩余高度，格子不再写死 78px */
.page-fit .calendar {
  flex: 1 1 auto;
  min-height: 336px;
  grid-template-rows: repeat(6, minmax(56px, 1fr));
}

.page-fit .day-cell {
  min-height: 0;
}

/* 近期安排 6 条平分列表高度，"查看更多"始终贴在卡片底部 */
.page-fit .deadline-list {
  flex: 1 1 auto;
  min-height: 0;
  gap: 0;
}

.page-fit .deadline-row {
  flex: 1 1 0;
  min-height: 0;
  align-items: center;
  padding: 0;
}

/* 清单视图：表格内部滚动，页面本身不产生滚动条 */
.page-fit > .list-card {
  display: flex;
  flex-direction: column;
}

.page-fit .list-table {
  flex: 1 1 auto;
  min-height: 0;
  overflow-y: auto;
}

.page-fit .list-table-row {
  flex: 1 1 0;
  min-height: 34px;
}

/* 较矮视口：降低信息密度，避免日历标签与列表文字互相挤压 */
@media (max-height: 860px) {
  .page-fit .day-cell {
    overflow: hidden;
  }

  .page-fit .day-cell .day-tag + .day-tag {
    display: none;
  }

  .page-fit .deadline-main {
    line-height: 1.35;
  }

  .page-fit .deadline-title,
  .page-fit .deadline-meta,
  .page-fit .deadline-owner {
    margin-top: 0;
  }
}

/* 窗口过窄（两卡堆叠）或过矮时恢复自然高度，一次滚动即可看全 */
@media (max-width: 1100px), (max-height: 700px) {
  .page-fit {
    height: auto;
  }

  .page-fit .calendar {
    grid-template-rows: none;
  }

  .page-fit .day-cell {
    min-height: 72px;
  }

  .page-fit .deadline-list {
    gap: 16px;
  }

  .page-fit .deadline-row {
    flex: 0 0 auto;
    padding-bottom: 16px;
  }
}

.btn-small {
  height: 30px;
  padding: 0 10px;
}

.add-deadline {
  margin-left: auto;
}

.calendar-actions {
  display: flex;
  gap: 6px;
}

.week-head,
.calendar {
  display: grid;
  grid-template-columns: repeat(7, minmax(0, 1fr));
}

.week-head span {
  padding: 8px 0;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  text-align: center;
}

.calendar {
  border-top: 1px solid var(--line);
  border-left: 1px solid var(--line);
}

.day-cell {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-height: 78px;
  padding: 8px;
  border-right: 1px solid var(--line);
  border-bottom: 1px solid var(--line);
  cursor: pointer;
  transition: background 0.14s ease;
}

.day-cell:hover {
  background: var(--surface-soft);
}

.day-cell.outside {
  color: #c9ccc4;
  cursor: default;
}

.day-cell.selected {
  background: #f1f6ef;
}

.day-number {
  display: grid;
  width: 22px;
  height: 22px;
  border-radius: 50%;
  font-size: var(--fs-xs);
  place-items: center;
}

.day-cell.today .day-number {
  background: var(--primary);
  color: #fff;
}

.day-tag {
  overflow: hidden;
  padding: 2px 6px;
  border-radius: 5px;
  font-size: var(--fs-2xs);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.day-tag.tag-beige {
  background: var(--beige);
  color: var(--beige-ink);
}

.day-tag.tag-green {
  background: var(--green);
  color: var(--green-ink);
}

.scope-row {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 16px;
}

.selected-tip {
  font-size: var(--fs-xs);
}

.deadline-list {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.deadline-row {
  display: flex;
  gap: 12px;
  padding-bottom: 16px;
  border-bottom: 1px solid var(--line);
}

.deadline-row:last-child {
  padding-bottom: 0;
  border-bottom: 0;
}

.date-badge {
  display: grid;
  flex: 0 0 44px;
  height: 48px;
  border-radius: 10px;
  background: var(--surface-soft);
  color: var(--ink-2);
  text-align: center;
  place-content: center;
}

.date-badge.urgent {
  background: var(--beige);
  color: var(--beige-ink);
}

.date-badge strong {
  font-size: var(--fs-lg);
  line-height: 1;
}

.date-badge small {
  margin-top: 3px;
  font-size: var(--fs-2xs);
}

.deadline-main {
  flex: 1;
  min-width: 0;
}

.deadline-title {
  overflow: hidden;
  font-size: var(--fs-xs);
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.deadline-meta {
  margin-top: 3px;
  overflow: hidden;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.deadline-owner {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 5px;
  color: var(--ink-2);
  font-size: var(--fs-xs);
}

.status-chip {
  display: inline-flex;
  align-items: center;
  padding: 1px 7px;
  border-radius: 999px;
  font-size: var(--fs-2xs);
  font-weight: 600;
  white-space: nowrap;
}

.status-chip.urgent {
  background: var(--beige);
  color: var(--beige-ink);
}

.status-chip.done {
  background: var(--green);
  color: var(--green-ink);
}

.status-chip.pending {
  background: var(--surface-soft);
  color: var(--muted-strong);
}

.due-label {
  align-self: flex-start;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  white-space: nowrap;
}

.due-label.urgent {
  color: var(--red-ink);
}

.more-link {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  margin-top: 14px;
  padding: 9px 12px;
  border: 1px solid var(--line);
  border-radius: 9px;
  color: var(--primary);
  font-size: var(--fs-xs);
  font-weight: 600;
  text-decoration: none;
  transition:
    background 0.14s ease,
    border-color 0.14s ease;
}

.more-link:hover {
  border-color: var(--primary);
  background: var(--primary-soft);
}

.list-card .scope-row {
  margin-top: 0;
  margin-bottom: 14px;
}

.list-table {
  display: flex;
  flex-direction: column;
}

.list-table-head,
.list-table-row {
  display: grid;
  grid-template-columns: 78px minmax(180px, 1.7fr) minmax(140px, 1.2fr) 90px 80px 84px;
  align-items: center;
  gap: 12px;
  padding: 12px 10px;
}

.list-table-head {
  border-bottom: 1px solid var(--line);
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  font-weight: 600;
}

.list-table-row {
  border-bottom: 1px solid var(--line-soft, var(--line));
  font-size: var(--fs-xs);
  text-decoration: none;
  transition: background 0.14s ease;
}

.list-table-row:hover {
  background: var(--surface-soft);
}

.cell-title {
  overflow: hidden;
  color: var(--ink);
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.cell-sub {
  overflow: hidden;
  color: var(--muted-strong);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.cell-date,
.cell-due {
  font-weight: 600;
}

.cell-date.urgent,
.cell-due.urgent {
  color: var(--red-ink);
}

@media (max-width: 860px) {
  .list-table-head {
    display: none;
  }

  .list-table-row {
    grid-template-columns: 66px minmax(0, 1fr) auto;
    row-gap: 4px;
  }

  .list-table-row .cell-sub:nth-of-type(3) {
    display: none;
  }
}

.empty {
  padding: 26px 0;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  text-align: center;
}

/* 添加期限表单 */
.form-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px 16px;
}

.form-field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.form-field.span-2 {
  grid-column: span 2;
}

.form-field label {
  color: var(--ink-2);
  font-size: var(--fs-xs);
  font-weight: 600;
}

.form-field .req {
  color: var(--red-ink);
}

.dialog-footer {
  display: flex;
  gap: 10px;
}

@media (max-width: 640px) {
  .form-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .form-field.span-2 {
    grid-column: span 1;
  }
}
</style>
