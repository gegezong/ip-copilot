<template>
  <div class="page page-fit">
    <section class="page-head">
      <div class="head-top">
        <div>
          <h1 class="page-title">期限管理</h1>
          <p class="page-subtitle">
            所有期限由用户手动登记；保存后自动在「待办复核」同步一条提醒，办结期限时提醒同步关闭。
          </p>
        </div>
        <div class="view-switch" role="tablist" aria-label="视图切换">
          <button
            type="button"
            role="tab"
            :aria-selected="view === 'calendar'"
            :class="{ active: view === 'calendar' }"
            @click="switchView('calendar')"
          >
            <AppIcon name="calendar" :size="14" />
            <span>日历</span>
          </button>
          <button
            type="button"
            role="tab"
            :aria-selected="view === 'list'"
            :class="{ active: view === 'list' }"
            @click="switchView('list')"
          >
            <AppIcon name="list" :size="14" />
            <span>清单</span>
          </button>
        </div>
      </div>
      <div class="category-bar" role="tablist" aria-label="期限业务类别">
        <button
          v-for="item in categoryTabs"
          :key="item.value"
          class="category-tab"
          :class="[item.value, { active: category === item.value }]"
          type="button"
          role="tab"
          :aria-selected="category === item.value"
          @click="changeCategory(item.value)"
        >
          <AppIcon :name="item.icon" :size="16" />
          <span class="category-text">
            <strong class="category-name">{{ item.label }}</strong>
            <small class="category-desc">{{ item.desc }}</small>
          </span>
          <span class="category-count">{{ categoryCounts[item.value] }}</span>
        </button>
      </div>
    </section>

    <section v-if="view === 'calendar'" class="grid-2">
      <div class="card">
        <div class="card-head">
          <div>
            <h2 class="card-title">{{ monthTitle }}</h2>
            <p class="card-subtitle">今天：{{ todayLabel }}，绿色标签为流程期限、橙色为缴费期限，灰色划线为已完成。</p>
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
              :class="[
                item.status === '已完成'
                  ? 'tag-done'
                  : item.category === 'fee'
                    ? 'tag-fee'
                    : 'tag-workflow',
                {
                  'is-urgent':
                    item.status !== '已完成' && (item.days_left ?? 99) <= 7,
                },
              ]"
              :title="item.status === '已完成' ? `${item.title}（已完成）` : item.title"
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
            v-if="session.can('deadline_manage')"
            class="btn btn-primary btn-small add-deadline"
            type="button"
            @click="openCreateDialog"
          >
            <AppIcon name="plus" :size="13" />
            {{ addButtonLabel }}
          </button>
        </div>
      </div>

      <div class="card">
        <div class="card-head">
          <div>
            <h2 class="card-title">{{ categoryLabel }}安排</h2>
            <p class="card-subtitle">{{ recentSubtitle }}</p>
          </div>
          <span class="tag tag-beige">{{ allItems.length }} 项</span>
        </div>

        <div class="deadline-list">
          <div
            v-for="item in visibleItems"
            :key="item.id"
            class="deadline-row"
            :class="{ 'is-done': item.status === '已完成', 'is-new': highlightId === item.id }"
            :data-deadline-id="item.id"
            role="link"
            tabindex="0"
            @click="openAsset(item)"
            @keydown.enter.self="openAsset(item)"
          >
            <span class="date-badge" :class="{ urgent: (item.days_left ?? 99) <= 7 && item.status !== '已完成' }">
              <strong>{{ dayNumber(item.due_on) }}</strong>
              <small>{{ weekday(item.due_on) }}</small>
            </span>
            <div class="deadline-main">
              <div class="deadline-title">{{ item.title }}</div>
              <div class="deadline-meta">{{ item.asset_name }}</div>
              <div class="deadline-owner">
                <span class="status-chip" :class="statusTone(item)">{{ statusText(item) }}</span>
                <span v-if="dueChip(item)" class="due-chip" :class="{ late: item.overdue }">
                  {{ dueChip(item) }}
                </span>
                <span class="owner-name">{{ item.owner || "待分配" }}</span>
              </div>
            </div>
            <div class="deadline-side">
              <el-dropdown
                v-if="session.can('deadline_manage')"
                trigger="click"
                placement="bottom-end"
                popper-class="deadline-menu-popper"
                @command="(command: string) => handleRowCommand(command, item)"
              >
                <button class="dots-btn" type="button" title="更多操作" @click.stop>
                  <svg class="dots-icon" width="16" height="16" viewBox="0 0 16 16" aria-hidden="true">
                    <circle cx="3" cy="8" r="1.35" />
                    <circle cx="8" cy="8" r="1.35" />
                    <circle cx="13" cy="8" r="1.35" />
                  </svg>
                </button>
                <template #dropdown>
                  <el-dropdown-menu>
                    <el-dropdown-item v-if="item.status !== '已完成'" command="handle">办理期限</el-dropdown-item>
                    <el-dropdown-item v-if="item.category === 'fee'" command="fee">查看费用</el-dropdown-item>
                    <el-dropdown-item command="edit">编辑</el-dropdown-item>
                    <el-dropdown-item command="delete" class="danger-item">删除</el-dropdown-item>
                  </el-dropdown-menu>
                </template>
              </el-dropdown>
            </div>
          </div>
          <div v-if="!visibleItems.length" class="empty">
            <span>当前筛选下没有{{ categoryLabel }}</span>
            <button
              v-if="session.can('deadline_manage')"
              class="btn btn-ghost btn-small empty-add"
              type="button"
              @click="openCreateDialog"
            >
              <AppIcon name="plus" :size="12" />
              {{ addButtonLabel }}
            </button>
          </div>
        </div>

        <router-link
          v-if="allItems.length > 6"
          class="more-link"
          :to="{ path: '/deadlines', query: { view: 'list', scope, category } }"
        >
          查看更多（共 {{ allItems.length }} 项）
          <AppIcon name="arrow-right" :size="14" />
        </router-link>
      </div>
    </section>

    <!-- 完整清单视图 -->
    <section v-else class="card list-card">
      <div class="card-head list-head">
        <div>
          <h2 class="card-title">{{ categoryLabel }}清单</h2>
          <p class="card-subtitle">
            共 {{ listItems.length }} 条{{ listKeyword.trim() ? `（筛选自 ${allItems.length} 条）` : "" }} · 点击条目查看案件，使用右侧操作办理、编辑或删除
          </p>
        </div>
        <button
          v-if="session.can('deadline_manage')"
          class="btn btn-primary btn-small"
          type="button"
          @click="openCreateDialog"
        >
          <AppIcon name="plus" :size="13" />
          {{ addButtonLabel }}
        </button>
      </div>

      <div class="list-tools">
        <div class="scope-chips">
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
        </div>
        <div class="list-filter">
          <div class="search-box">
            <AppIcon name="search" :size="14" />
            <input
              v-model="listKeyword"
              type="search"
              :placeholder="`搜索${categoryLabel}标题 / 案件 / 负责人`"
            />
            <button
              v-if="listKeyword"
              class="search-clear"
              type="button"
              title="清除搜索"
              @click="listKeyword = ''"
            >
              <AppIcon name="close" :size="11" />
            </button>
          </div>
          <el-dropdown trigger="click" @command="onListSort">
            <button class="sort-btn" type="button" title="切换排序">
              <AppIcon name="sort" :size="14" />
              <span>{{ listSortLabel }}</span>
              <AppIcon name="chevron-down" :size="11" />
            </button>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="due_asc">到期日近 → 远</el-dropdown-item>
                <el-dropdown-item command="due_desc">到期日远 → 近</el-dropdown-item>
                <el-dropdown-item v-if="category === 'fee'" command="amount_desc">金额高 → 低</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </div>

      <div
        class="list-table"
        :class="{ 'admin-cols': session.can('deadline_manage'), 'fee-cols': category === 'fee' }"
      >
        <div class="list-table-head">
          <span>到期日</span>
          <span>期限事项</span>
          <span>关联案件</span>
          <span>负责人</span>
          <span v-if="category === 'fee'">预计金额</span>
          <span>状态</span>
          <span>剩余</span>
          <span v-if="session.can('deadline_manage')">操作</span>
        </div>
        <div
          v-for="item in pagedListItems"
          :key="item.id"
          class="list-table-row"
          :class="{
            'is-done': item.status === '已完成',
            'is-new': highlightId === item.id,
            'is-overdue': item.overdue && item.status !== '已完成',
          }"
          :data-deadline-id="item.id"
          role="link"
          tabindex="0"
          @click="openAsset(item)"
          @keydown.enter.self="openAsset(item)"
        >
          <span
            class="cell-date"
            :class="{ urgent: (item.days_left ?? 99) <= 7 && item.status !== '已完成' }"
          >
            {{ item.due_on.slice(5) }}
          </span>
          <span class="cell-title-wrap">
            <span class="kind-chip">{{ item.kind }}</span>
            <span class="cell-title" :title="item.title">{{ item.title }}</span>
          </span>
          <span class="cell-sub" :title="item.asset_name">{{ item.asset_name }}</span>
          <span class="cell-sub">{{ item.owner || "待分配" }}</span>
          <span v-if="category === 'fee'" class="cell-amount">
            {{ item.amount ? `¥${formatMoney(item.amount)}` : "—" }}
          </span>
          <span class="status-chip" :class="statusTone(item)">{{ statusText(item) }}</span>
          <span
            class="cell-due"
            :class="{ urgent: (item.days_left ?? 99) <= 7 && item.status !== '已完成' }"
          >
            {{ item.status === "已完成" ? "—" : item.due_label }}
          </span>
          <span v-if="session.can('deadline_manage')" class="cell-ops" @click.stop>
            <button
              v-if="item.status !== '已完成'"
              class="row-act"
              type="button"
              @click="handleRowCommand('handle', item)"
            >
              办理
            </button>
            <el-dropdown
              trigger="click"
              placement="bottom-end"
              popper-class="deadline-menu-popper"
              @command="(command: string) => handleRowCommand(command, item)"
            >
              <button class="dots-btn" type="button" title="更多操作" @click.stop>
                <svg class="dots-icon" width="16" height="16" viewBox="0 0 16 16" aria-hidden="true">
                  <circle cx="3" cy="8" r="1.35" />
                  <circle cx="8" cy="8" r="1.35" />
                  <circle cx="13" cy="8" r="1.35" />
                </svg>
              </button>
              <template #dropdown>
                <el-dropdown-menu>
                  <el-dropdown-item v-if="item.status !== '已完成'" command="handle">办理期限</el-dropdown-item>
                  <el-dropdown-item v-if="item.category === 'fee'" command="fee">查看费用</el-dropdown-item>
                  <el-dropdown-item command="edit">编辑</el-dropdown-item>
                  <el-dropdown-item command="delete" class="danger-item">删除</el-dropdown-item>
                </el-dropdown-menu>
              </template>
            </el-dropdown>
          </span>
        </div>
        <div v-if="!pagedListItems.length" class="empty list-empty">
          <span>{{ listKeyword.trim() ? "没有匹配搜索条件的期限" : "当前筛选下没有期限" }}</span>
          <button
            v-if="listKeyword.trim()"
            class="btn btn-ghost btn-small"
            type="button"
            @click="listKeyword = ''"
          >
            清除搜索
          </button>
        </div>
      </div>
      <div v-if="listItems.length" class="list-pager">
        <span>第 {{ listPage }} / {{ listTotalPages }} 页 · 共 {{ listItems.length }} 条</span>
        <TablePager
          :page="listPage"
          :page-size="listPageSize"
          :total="listItems.length"
          @page-change="onListPageChange"
          @size-change="onListPageSizeChange"
        />
      </div>
    </section>

    <!-- 添加 / 编辑期限对话框 -->
    <el-dialog
      v-model="dialogVisible"
      :title="dialogTitle"
      width="520px"
      :close-on-click-modal="false"
      append-to-body
    >
      <div class="form-grid">
        <div class="form-field span-2">
          <div class="form-category-hint" :class="form.category">
            <AppIcon :name="form.category === 'fee' ? 'wallet' : 'route'" :size="14" />
            <span>
              {{
                form.category === "fee"
                  ? "缴费期限：登记年费 / 官费缴纳节点与预计金额"
                  : "案件流程：登记流程节点、审查答复与内部办理节点"
              }}
            </span>
          </div>
        </div>
        <div class="form-field span-2">
          <label>关联案件 <span class="req">*</span></label>
          <div v-if="editingId" class="asset-readonly">{{ editingAssetLabel }}</div>
          <el-select
            v-else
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
          <label>{{ form.category === "fee" ? "费用事项" : "流程事项" }} <span class="req">*</span></label>
          <el-input
            v-model="form.title"
            :placeholder="form.category === 'fee' ? '例如：第 3 年年费缴纳' : '例如：第一次审查意见答复'"
            maxlength="128"
          />
        </div>
        <div class="form-field">
          <label>{{ form.category === "fee" ? "费用类别" : "流程节点类型" }}</label>
          <el-select v-model="form.kind" style="width: 100%">
            <el-option v-for="item in formKinds" :key="item" :label="item" :value="item" />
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
        <div v-if="form.category === 'fee'" class="form-field">
          <label>预计金额（元） <span class="req">*</span></label>
          <div class="amount-field">
            <span class="amount-prefix">¥</span>
            <el-input-number
              v-model="form.amount"
              :min="0"
              :step="100"
              :precision="2"
              :controls="false"
              class="amount-number"
            />
          </div>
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
        <div class="form-field span-2">
          <div class="form-effect-hint" :class="form.category">
            <AppIcon name="info" :size="14" />
            <span>{{ formEffectHint }}</span>
          </div>
        </div>
      </div>
      <template #footer>
        <span class="dialog-footer">
          <button class="btn btn-ghost" type="button" @click="dialogVisible = false">
            取消
          </button>
          <button class="btn btn-primary" type="button" :disabled="creating" @click="submitCreate">
            {{ creating ? "保存中…" : editingId ? "保存修改" : "保存期限" }}
          </button>
        </span>
      </template>
    </el-dialog>

    <!-- 期限办理对话框 -->
    <DeadlineHandleDialog
      :model-value="overdueOpen"
      :item="overdueTarget"
      :owners="owners"
      @close="closeHandleDialog"
      @submitted="onHandleSubmitted"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { ElMessage, ElMessageBox } from "element-plus";
import AppIcon from "@/components/AppIcon.vue";
import TablePager from "@/components/TablePager.vue";
import DeadlineHandleDialog from "@/components/DeadlineHandleDialog.vue";
import { api } from "@/api/client";
import { useSessionStore } from "@/stores/session";
import type { AssetBrief, DeadlineItem } from "@/types/ip";
import { dayNumber, formatMoney, weekday } from "@/utils/format";
import { requestNoticeRefresh } from "@/utils/notifications";

const route = useRoute();
const router = useRouter();
const session = useSessionStore();
const data = ref<{
  items: DeadlineItem[];
  category_counts?: { workflow: number; fee: number };
} | null>(null);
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
const highlightId = ref<number | null>(null);
let highlightTimer: ReturnType<typeof setTimeout> | undefined;
function flashHighlight(id: number) {
  highlightId.value = id;
  if (highlightTimer) clearTimeout(highlightTimer);
  highlightTimer = setTimeout(() => {
    if (highlightId.value === id) highlightId.value = null;
  }, 4500);
}
const scopeLabel = computed(
  () => scopes.find((item) => item.value === scope.value)?.label ?? "全部期限",
);
const viewDate = ref(new Date());

// 两类业务解耦：案件流程 / 缴费期限
type DeadlineCategory = "workflow" | "fee";
const categoryTabs: {
  value: DeadlineCategory;
  label: string;
  desc: string;
  icon: string;
}[] = [
  { value: "workflow", label: "案件流程", desc: "流程节点 · 审查答复", icon: "route" },
  { value: "fee", label: "缴费期限", desc: "年费 · 官费缴纳", icon: "wallet" },
];
const FEE_KINDS = ["年费缴纳", "官费缴纳"];
const WORKFLOW_KINDS = ["审查意见答复", "内部节点", "其他"];
function categoryFromKind(kind?: string): DeadlineCategory {
  return kind && FEE_KINDS.includes(kind) ? "fee" : "workflow";
}
// 兼容概览页旧链接 query.kind=年费缴纳
const kindFilter = computed(() =>
  typeof route.query.kind === "string" ? route.query.kind : "",
);
const queryCategory = typeof route.query.category === "string" ? route.query.category : "";
const category = ref<DeadlineCategory>(
  queryCategory === "fee" || queryCategory === "workflow"
    ? queryCategory
    : kindFilter.value
      ? categoryFromKind(kindFilter.value)
      : "workflow",
);
const categoryLabel = computed(
  () => categoryTabs.find((item) => item.value === category.value)?.label ?? "案件流程",
);
const categoryCounts = computed(
  () => data.value?.category_counts ?? { workflow: 0, fee: 0 },
);
const addButtonLabel = computed(() =>
  category.value === "fee" ? "添加缴费期限" : "添加流程期限",
);
function buildQuery(forceListView = false): Record<string, string> {
  const query: Record<string, string> = {
    scope: scope.value,
    category: category.value,
  };
  if (forceListView || view.value === "list") query.view = "list";
  return query;
}
function switchView(next: "calendar" | "list") {
  if (view.value === next) return;
  view.value = next;
  void router.replace({ path: "/deadlines", query: buildQuery() });
}

function changeCategory(next: DeadlineCategory) {
  if (category.value === next) return;
  category.value = next;
  selectedDay.value = "";
  listPage.value = 1;
  void router.replace({ path: "/deadlines", query: buildQuery() });
  void load();
}

// ---- 添加 / 编辑期限 ----
const dialogVisible = ref(false);
const creating = ref(false);
const editingId = ref<number | null>(null);
const editingAssetLabel = ref("");
const dialogTitle = computed(() =>
  editingId.value
    ? "编辑期限"
    : category.value === "fee"
      ? "添加缴费期限"
      : "添加流程期限",
);
const assetSearching = ref(false);
const assetOptions = ref<AssetBrief[]>([]);
const formKinds = computed(() =>
  form.category === "fee" ? FEE_KINDS : WORKFLOW_KINDS,
);
const formEffectHint = computed(() => {
  if (form.category === "fee") {
    return form.status === "已完成"
      ? "保存为已完成：不会生成提醒待办，费用管理会记录为已缴费。"
      : "保存后会同步生成一条「缴费提醒」待办，并在「费用管理」登记对应待缴费用；办结期限时两处同步完成。";
  }
  return form.status === "已完成"
    ? "保存为已完成：不会生成提醒待办。"
    : "保存后会同步生成一条「流程提醒」待办；勾选完成提醒会同步办结该期限。";
});
const form = reactive({
  asset_id: null as number | null,
  title: "",
  kind: "内部节点",
  category: "workflow" as DeadlineCategory,
  due_on: "",
  status: "待处理",
  amount: 0,
  note: "",
});

// ---- 逾期处理 ----
const overdueOpen = ref(false);
const overdueTarget = ref<DeadlineItem | null>(null);
const owners = ref<string[]>([]);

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

// 后端已按业务类别过滤，前端不再二次按 kind 过滤
const allItems = computed(() => data.value?.items ?? []);
const listKeyword = ref("");
const listSort = ref<"due_asc" | "due_desc" | "amount_desc">("due_asc");
const listSortLabel = computed(() => {
  if (listSort.value === "due_desc") return "到期日远 → 近";
  if (listSort.value === "amount_desc") return "金额高 → 低";
  return "到期日近 → 远";
});
function onListSort(command: string) {
  if (command === "due_desc" || command === "amount_desc" || command === "due_asc") {
    listSort.value = command;
  }
}
const listItems = computed(() => {
  const keyword = listKeyword.value.trim().toLowerCase();
  const rows = keyword
    ? allItems.value.filter((item) =>
        [item.title, item.asset_name, item.case_no, item.owner, item.kind, item.note ?? ""]
          .join(" ")
          .toLowerCase()
          .includes(keyword),
      )
    : [...allItems.value];
  const doneRank = (item: DeadlineItem) => (item.status === "已完成" ? 1 : 0);
  rows.sort((a, b) => {
    const doneDiff = doneRank(a) - doneRank(b);
    if (doneDiff !== 0) return doneDiff;
    if (listSort.value === "amount_desc") {
      const diff = (b.amount ?? 0) - (a.amount ?? 0);
      if (diff !== 0) return diff;
    }
    const dueDiff =
      listSort.value === "due_desc"
        ? b.due_on.localeCompare(a.due_on)
        : a.due_on.localeCompare(b.due_on);
    return dueDiff !== 0 ? dueDiff : a.id - b.id;
  });
  return rows;
});
const listPageSizeOptions = [10, 20, 50, 100];
const savedListPageSize = Number(localStorage.getItem("ipc_deadlines_page_size"));
const listPageSize = ref(listPageSizeOptions.includes(savedListPageSize) ? savedListPageSize : 10);
const listPage = ref(1);
const listTotalPages = computed(() => Math.max(1, Math.ceil(listItems.value.length / listPageSize.value)));
const pagedListItems = computed(() => {
  const start = (listPage.value - 1) * listPageSize.value;
  return listItems.value.slice(start, start + listPageSize.value);
});
function onListPageChange(next: number) {
  listPage.value = Math.min(listTotalPages.value, Math.max(1, next));
}
function onListPageSizeChange(size: number) {
  listPageSize.value = size;
  localStorage.setItem("ipc_deadlines_page_size", String(size));
  listPage.value = 1;
}
watch(listTotalPages, (value) => {
  if (listPage.value > value) listPage.value = value;
});
watch([scope, category, listKeyword, listSort], () => {
  listPage.value = 1;
});
const recentSubtitle = computed(() =>
  selectedDay.value
    ? `已筛选 ${selectedDay.value} · 最多显示 6 条`
    : `按截止日期排序 · 显示最近 6 条${allItems.value.length > 6 ? `（共 ${allItems.value.length} 条）` : ""}`,
);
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
  if (item.status === "已完成") return "finished";
  if (item.verified) return "done";
  return (item.days_left ?? 99) <= 7 ? "urgent" : "pending";
}

// 到期状态与「已核实」并排展示：只在逾期或临近到期时提示，避免与日期徽标重复
function dueChip(item: DeadlineItem): string {
  if (item.status === "已完成") return "";
  if (item.overdue) return "已逾期";
  if ((item.days_left ?? 99) <= 7) return item.due_label;
  return "";
}

function handleRowCommand(command: string, item: DeadlineItem) {
  if (command === "handle") {
    void openHandleDialog(item);
  } else if (command === "edit") {
    void openEditDialog(item);
  } else if (command === "delete") {
    void removeItem(item);
  } else if (command === "fee") {
    void openFee(item);
  }
}

function openFee(item: DeadlineItem) {
  void router.push({
    path: "/fees",
    query: { keyword: item.title, year: item.due_on.slice(0, 4) },
  });
}

function shorten(title: string): string {
  return title.replace("内部节点：", "").slice(0, 6);
}

async function load() {
  data.value = await api.deadlines(scope.value, category.value);
  // 期限变化后通知铃铛立即刷新未读角标与提醒列表
  requestNoticeRefresh();
}

function openAsset(item: DeadlineItem) {
  void router.push(`/assets/${item.asset_id}`);
}

function resetForm() {
  editingId.value = null;
  editingAssetLabel.value = "";
  form.asset_id = null;
  form.title = "";
  form.category = category.value;
  form.kind = category.value === "fee" ? "年费缴纳" : "内部节点";
  form.due_on = "";
  form.status = "待处理";
  form.amount = 0;
  form.note = "";
}

function openCreateDialog() {
  resetForm();
  form.due_on = view.value === "calendar" ? selectedDay.value : "";
  if (!assetOptions.value.length) {
    void searchAssets("");
  }
  dialogVisible.value = true;
}

function openEditDialog(item: DeadlineItem) {
  editingId.value = item.id;
  editingAssetLabel.value = `${item.asset_name}${
    item.case_no ? `（${item.case_no}）` : ""
  }`;
  form.asset_id = item.asset_id;
  form.title = item.title;
  form.category = item.category ?? categoryFromKind(item.kind);
  form.kind = item.kind;
  form.due_on = item.due_on.slice(0, 10);
  form.status = item.status;
  form.amount = item.amount ?? 0;
  form.note = item.note ?? "";
  // 编辑历史数据时若类别与当前标签不一致，自动校正可选类型
  if (!formKinds.value.includes(form.kind)) {
    form.kind = form.category === "fee" ? "年费缴纳" : "内部节点";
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
  if (!editingId.value && !form.asset_id) {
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
  if (!formKinds.value.includes(form.kind)) {
    ElMessage.warning(`请选择${form.category === "fee" ? "费用类别" : "流程节点类型"}`);
    return;
  }
  if (form.category === "fee" && !(form.amount > 0)) {
    ElMessage.warning("请填写预计金额");
    return;
  }
  creating.value = true;
  try {
    let saved: DeadlineItem;
    if (editingId.value) {
      saved = await api.updateDeadline(editingId.value, {
        title: form.title.trim(),
        kind: form.kind,
        category: form.category,
        due_on: form.due_on,
        status: form.status,
        amount: form.category === "fee" ? form.amount : 0,
        note: form.note.trim(),
      });
      ElMessage.success(`期限已更新：${saved.title}（${saved.due_label}）`);
    } else {
      saved = await api.createDeadline({
        asset_id: form.asset_id as number,
        title: form.title.trim(),
        kind: form.kind,
        category: form.category,
        due_on: form.due_on,
        status: form.status,
        amount: form.category === "fee" ? form.amount : 0,
        note: form.note.trim(),
      });
      ElMessage.success(`期限已添加：${saved.title}（${saved.due_label}）`);
    }
    dialogVisible.value = false;
    await focusDeadline(saved);
  } catch (exc) {
    ElMessage.error(exc instanceof Error ? exc.message : editingId.value ? "保存失败" : "添加失败");
  } finally {
    creating.value = false;
  }
}

/** 新建/编辑后：切到对应分类与范围、定位到该期限所在日期/分页并短暂高亮 */
async function focusDeadline(item: DeadlineItem) {
  let reload = false;
  const itemCategory = item.category ?? categoryFromKind(item.kind);
  if (itemCategory !== category.value) {
    category.value = itemCategory;
    reload = true;
  }
  if (scope.value !== "all") {
    scope.value = "all";
    reload = true;
  }
  if (reload) {
    void router.replace({ path: "/deadlines", query: buildQuery() });
  }
  // 无论是否切换分类/范围，都重新拉取列表，保证新期限已在数据中可定位
  await load();
  const dueDay = item.due_on.slice(0, 10);
  if (view.value === "calendar") {
    viewDate.value = new Date(`${dueDay}T00:00:00`);
    selectedDay.value = dueDay;
  } else {
    listKeyword.value = "";
    listSort.value = "due_asc";
    await nextTick();
    const index = listItems.value.findIndex((row) => row.id === item.id);
    if (index >= 0) listPage.value = Math.floor(index / listPageSize.value) + 1;
  }
  flashHighlight(item.id);
  await nextTick();
  document
    .querySelector(`[data-deadline-id="${item.id}"]`)
    ?.scrollIntoView({ block: "nearest", behavior: "smooth" });
}

async function removeItem(item: DeadlineItem) {
  const extra =
    item.category === "fee"
      ? "对应的提醒待办与费用记录会一并移除"
      : "对应的提醒待办会一并移除";
  try {
    await ElMessageBox.confirm(
      `确认删除期限「${item.title}」？删除后${extra}，且无法恢复。`,
      "删除期限",
      {
        confirmButtonText: "删除",
        cancelButtonText: "取消",
        confirmButtonClass: "el-button--danger",
        type: "warning",
      },
    );
  } catch {
    return;
  }
  try {
    await api.deleteDeadline(item.id);
    ElMessage.success("期限已删除");
    await load();
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "删除失败");
  }
}

async function openHandleDialog(item: DeadlineItem) {
  overdueTarget.value = item;
  overdueOpen.value = true;
  if (!owners.value.length) {
    try {
      const page = await api.assets({ page: 1, page_size: 1 });
      owners.value = page.filters.owners ?? [];
    } catch {
      owners.value = [];
    }
  }
}

function closeHandleDialog() {
  overdueOpen.value = false;
  overdueTarget.value = null;
}

async function onHandleSubmitted() {
  closeHandleDialog();
  await load();
}

function changeScope(value: string, keepListView = false) {
  scope.value = value;
  selectedDay.value = "";
  void router.replace({ path: "/deadlines", query: buildQuery(keepListView) });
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

watch(
  () => route.query.category,
  (value) => {
    const next = value === "fee" || value === "workflow" ? value : "";
    if (next && next !== category.value) {
      category.value = next;
      selectedDay.value = "";
      void load();
    }
  },
);

// 通知面板等入口在期限页内再次跳转到另一条期限时，同样定位并高亮
watch(
  () => route.query.focus,
  () => {
    void applyFocusQuery();
  },
);

function selectDay(cell: { inMonth: boolean; date: string; items: DeadlineItem[] }) {
  if (!cell.inMonth) return;
  selectedDay.value = selectedDay.value === cell.date ? "" : cell.date;
}

function shiftMonth(step: number) {
  viewDate.value = new Date(viewDate.value.getFullYear(), viewDate.value.getMonth() + step, 1);
  selectedDay.value = "";
}

function resetMonth() {
  viewDate.value = new Date();
  selectedDay.value = "";
}

// 支持从案件详情页「+新增待办」进入：预选案件并自动打开新建对话框
async function prefillFromQuery() {
  const raw = route.query.asset_id;
  const assetId = Number(typeof raw === "string" ? raw : "");
  if (!Number.isInteger(assetId) || assetId <= 0) return;
  try {
    const asset = await api.asset(assetId);
    assetOptions.value = [asset as unknown as AssetBrief];
    resetForm();
    form.asset_id = assetId;
    dialogVisible.value = true;
  } catch {
    // 案件不存在或无权限时忽略，正常进入页面
  }
}

/** 从待办详情「在期限管理中查看」进入：定位并高亮指定期限 */
async function applyFocusQuery() {
  const raw = route.query.focus;
  const id = Number(typeof raw === "string" ? raw : "");
  if (!Number.isInteger(id) || id <= 0) return;
  let item = allItems.value.find((row) => row.id === id);
  if (!item) {
    // 可能刚通过路由切换了分类 / 范围，等最新数据回来后再定位
    await load();
    item = allItems.value.find((row) => row.id === id);
  }
  if (!item) return;
  const dueDay = item.due_on.slice(0, 10);
  if (view.value === "calendar") {
    viewDate.value = new Date(`${dueDay}T00:00:00`);
    selectedDay.value = dueDay;
  } else {
    listKeyword.value = "";
    listSort.value = "due_asc";
    await nextTick();
    const index = listItems.value.findIndex((row) => row.id === id);
    if (index >= 0) listPage.value = Math.floor(index / listPageSize.value) + 1;
  }
  flashHighlight(id);
  await nextTick();
  document
    .querySelector(`[data-deadline-id="${id}"]`)
    ?.scrollIntoView({ block: "nearest", behavior: "smooth" });
}

onMounted(async () => {
  await load();
  await applyFocusQuery();
  void prefillFromQuery();
});

onBeforeUnmount(() => {
  if (highlightTimer) clearTimeout(highlightTimer);
});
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
  gap: 14px;
}

.page-head .head-top {
  display: flex;
  flex: 1 1 100%;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.page-head .page-subtitle {
  max-width: 720px;
}

/* 日历 / 清单视图切换 */
.view-switch {
  display: inline-flex;
  flex: none;
  align-items: center;
  gap: 2px;
  padding: 3px;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: var(--surface-soft);
}

.view-switch button {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 28px;
  padding: 0 11px;
  border: 0;
  border-radius: 7px;
  background: transparent;
  color: var(--muted-strong);
  font-family: inherit;
  font-size: var(--fs-xs);
  font-weight: 600;
  cursor: pointer;
  transition:
    background 0.14s ease,
    color 0.14s ease,
    box-shadow 0.14s ease;
}

.view-switch button:hover {
  color: var(--primary);
}

.view-switch button.active {
  background: var(--surface);
  color: var(--primary);
  box-shadow: 0 1px 4px rgba(29, 33, 30, 0.1);
}

.view-switch button:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: 1px;
}

/* 两类业务切换：案件流程 / 缴费期限 */
.category-bar {
  display: flex;
  flex: 1 1 100%;
  flex-wrap: wrap;
  gap: 10px;
}

.category-tab {
  display: flex;
  min-width: 220px;
  align-items: center;
  gap: 10px;
  padding: 9px 14px;
  border: 1px solid var(--line);
  border-radius: 11px;
  background: var(--surface);
  color: var(--ink-2);
  text-align: left;
  cursor: pointer;
  transition:
    border-color 0.15s ease,
    background 0.15s ease,
    color 0.15s ease,
    box-shadow 0.15s ease;
}

.category-tab:hover {
  border-color: var(--muted);
}

.category-tab.active.workflow {
  border-color: rgba(46, 91, 69, 0.45);
  background: var(--primary-soft);
  color: var(--primary);
  box-shadow: 0 2px 8px rgba(46, 91, 69, 0.08);
}

.category-tab.active.fee {
  border-color: rgba(217, 102, 8, 0.42);
  background: #fff0dc;
  color: #c45d08;
  box-shadow: 0 2px 8px rgba(217, 102, 8, 0.08);
}

.category-text {
  display: flex;
  flex-direction: column;
  line-height: 1.35;
}

.category-name {
  font-size: var(--fs-sm);
  font-weight: 600;
}

.category-desc {
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
}

.category-tab.active .category-desc {
  color: inherit;
  opacity: 0.82;
}

.category-count {
  display: inline-flex;
  min-width: 24px;
  height: 22px;
  align-items: center;
  justify-content: center;
  margin-left: auto;
  padding: 0 7px;
  border-radius: 999px;
  background: var(--surface-soft);
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
  font-variant-numeric: tabular-nums;
}

.category-tab.active .category-count {
  background: rgba(255, 255, 255, 0.78);
  color: inherit;
  font-weight: 600;
}

.form-category-hint {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 10px;
  border-radius: 9px;
  font-size: var(--fs-xs);
}

.form-category-hint.workflow {
  background: var(--primary-soft);
  color: var(--primary);
}

.form-category-hint.fee {
  background: #fff0dc;
  color: #c45d08;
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
  flex: 1 1 auto;
  min-height: 58px;
  align-items: center;
  padding: 4px 0;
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
  .page-fit .deadline-meta {
    margin-top: 2px;
  }

  .page-fit .deadline-owner {
    margin-top: 4px;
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
  color: var(--muted);
  cursor: default;
}

.day-cell.selected {
  background: var(--primary-soft);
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

.day-tag.tag-workflow {
  background: var(--green);
  color: var(--green-ink);
}

.day-tag.tag-fee {
  background: #fff0dc;
  color: #c45d08;
}

.day-tag.is-urgent {
  box-shadow: inset 0 0 0 1px rgba(180, 84, 74, 0.45);
}

/* 已办结的期限：日历上灰色标签，不抢待办视觉 */
.day-tag.tag-done {
  background: var(--surface-soft);
  color: var(--muted-strong);
  text-decoration: line-through;
  text-decoration-color: rgba(0, 0, 0, 0.18);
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
  position: relative;
  display: flex;
  gap: 12px;
  min-height: 64px;
  padding-bottom: 16px;
  border-bottom: 1px solid var(--line);
  cursor: pointer;
}

.deadline-row:hover .deadline-title {
  color: var(--primary);
}

.deadline-row:last-child {
  padding-bottom: 0;
  border-bottom: 0;
}

.date-badge {
  display: grid;
  flex: 0 0 44px;
  height: 48px;
  border-radius: var(--radius-md);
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
  margin-top: 5px;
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
  margin-top: 8px;
  min-width: 0;
  color: var(--ink-2);
  font-size: var(--fs-xs);
}

/* 右侧只放一个「⋯」更多操作，信息区与操作区互不覆盖 */
.deadline-side {
  display: flex;
  flex: 0 0 26px;
  align-items: center;
  justify-content: flex-end;
  align-self: stretch;
}

.dots-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 26px;
  height: 26px;
  padding: 0;
  border: 0;
  border-radius: 7px;
  background: transparent;
  color: var(--muted);
  cursor: pointer;
  transition: color 0.14s ease;
}

.dots-icon {
  fill: currentColor;
}

.dots-btn:hover {
  color: var(--primary);
}

.dots-btn:focus-visible {
  color: var(--primary);
  outline: 2px solid var(--primary);
  outline-offset: 1px;
}

.dots-btn:disabled {
  cursor: not-allowed;
  opacity: 0.5;
}

.owner-name {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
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

/* 已办结标识：灰色胶囊 */
.status-chip.finished {
  background: var(--surface-soft);
  color: var(--muted-strong);
  border: 1px solid var(--line);
}

/* 已办结的期限行：整体灰显但保留在列表中 */
.deadline-row.is-done .deadline-title,
.deadline-row.is-done .deadline-meta,
.deadline-row.is-done .owner-name {
  color: var(--muted-strong);
}

.deadline-row.is-done .date-badge {
  background: var(--surface-soft);
  color: var(--muted-strong);
  opacity: 0.85;
}

.deadline-row.is-done:hover .deadline-title {
  color: var(--muted-strong);
}

.status-chip.pending {
  background: var(--surface-soft);
  color: var(--muted-strong);
}

/* 到期状态与「已核实」并排，逾期时红色更醒目 */
.due-chip {
  flex: 0 0 auto;
  color: var(--beige-ink);
  font-size: var(--fs-2xs);
  font-weight: 600;
  white-space: nowrap;
}

.due-chip.late {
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
  border-radius: var(--radius-input);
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
  margin-bottom: 18px;
}

/* 清单表格：表头与数据行等高节奏，统一细分隔线，内部滚动条轻量化 */
.list-table {
  display: flex;
  flex-direction: column;
  min-height: 0;
  scrollbar-width: thin;
  scrollbar-color: var(--line) transparent;
}

.list-table::-webkit-scrollbar {
  width: 6px;
}

.list-table::-webkit-scrollbar-thumb {
  border-radius: var(--radius-pill);
  background: var(--line);
}

.list-table::-webkit-scrollbar-track {
  background: transparent;
}

.list-tools {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 14px;
}

.scope-chips {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.list-filter {
  display: flex;
  align-items: center;
  gap: 8px;
}

.search-box {
  display: flex;
  align-items: center;
  gap: 6px;
  width: 240px;
  height: 32px;
  padding: 0 9px;
  border: 1px solid var(--line);
  border-radius: 9px;
  background: var(--surface);
  color: var(--muted-strong);
  transition:
    border-color 0.14s ease,
    box-shadow 0.14s ease;
}

.search-box:focus-within {
  border-color: var(--primary);
  box-shadow: var(--focus-ring);
}

.search-box input {
  flex: 1;
  min-width: 0;
  border: 0;
  outline: none;
  background: transparent;
  color: var(--ink);
  font-family: inherit;
  font-size: var(--fs-xs);
}

.search-box input::-webkit-search-cancel-button {
  display: none;
}

.search-clear {
  display: inline-flex;
  flex: none;
  align-items: center;
  justify-content: center;
  width: 17px;
  height: 17px;
  padding: 0;
  border: 0;
  border-radius: 50%;
  background: transparent;
  color: var(--muted-strong);
  cursor: pointer;
}

.search-clear:hover {
  background: var(--line);
  color: var(--ink);
}

.sort-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 32px;
  padding: 0 10px;
  border: 1px solid var(--line);
  border-radius: 9px;
  background: var(--surface);
  color: var(--ink-2);
  font-family: inherit;
  font-size: var(--fs-xs);
  white-space: nowrap;
  cursor: pointer;
  transition:
    border-color 0.14s ease,
    color 0.14s ease;
}

.sort-btn:hover {
  border-color: var(--primary);
  color: var(--primary);
}

.list-head {
  align-items: center;
}

.list-table-head,
.list-table-row {
  display: grid;
  grid-template-columns: 72px minmax(150px, 1.6fr) minmax(120px, 1.1fr) 78px 70px 78px;
  align-items: center;
  gap: 12px;
  padding: 0 10px;
}

.list-table.admin-cols .list-table-head,
.list-table.admin-cols .list-table-row {
  grid-template-columns: 72px minmax(150px, 1.6fr) minmax(120px, 1.1fr) 78px 70px 78px 78px;
}

.list-table.fee-cols .list-table-head,
.list-table.fee-cols .list-table-row {
  grid-template-columns: 72px minmax(140px, 1.5fr) minmax(110px, 1.05fr) 70px 96px 66px 76px;
}

.list-table.fee-cols.admin-cols .list-table-head,
.list-table.fee-cols.admin-cols .list-table-row {
  grid-template-columns: 72px minmax(140px, 1.5fr) minmax(110px, 1.05fr) 70px 96px 66px 76px 78px;
}

.list-table-head {
  flex: 0 0 36px;
  border-bottom: 1px solid var(--line);
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
  font-weight: 600;
}

.list-table-row {
  flex: 0 0 46px;
  border-bottom: 1px solid var(--line-soft, var(--line));
  font-size: var(--fs-xs);
  text-decoration: none;
  cursor: pointer;
  transition: background 0.14s ease;
}

.list-table-row:last-of-type {
  border-bottom: 0;
}

.list-table-row:hover {
  background: var(--surface-soft);
}

.list-table-row:hover .cell-title {
  color: var(--primary);
}

/* 清单视图：已办结行灰显 */
.list-table-row.is-done .cell-title,
.list-table-row.is-done .cell-sub,
.list-table-row.is-done .cell-date,
.list-table-row.is-done .cell-due {
  color: var(--muted-strong);
}

.list-table-row.is-done:hover .cell-title {
  color: var(--muted-strong);
}

.cell-ops {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 2px;
}

.row-act {
  height: 24px;
  padding: 0 8px;
  border: 0;
  border-radius: 6px;
  background: var(--primary-soft);
  color: var(--primary);
  font-family: inherit;
  font-size: var(--fs-2xs);
  font-weight: 600;
  cursor: pointer;
  transition:
    background 0.14s ease,
    color 0.14s ease;
}

.row-act:hover {
  background: var(--primary);
  color: #fff;
}

.row-act:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: 1px;
}

/* 新建 / 编辑后的定位高亮 */
@keyframes deadlineFlash {
  0%,
  100% {
    background-color: transparent;
  }
  35% {
    background-color: var(--beige);
  }
}

.deadline-row.is-new,
.list-table-row.is-new {
  border-radius: 8px;
  animation: deadlineFlash 1.4s ease 2;
}

.cell-title-wrap {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
}

.kind-chip {
  flex: none;
  padding: 1px 6px;
  border-radius: 5px;
  background: var(--surface-soft);
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
  font-weight: 500;
  white-space: nowrap;
}

.cell-title {
  min-width: 0;
  overflow: hidden;
  color: var(--ink);
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.cell-amount {
  color: var(--ink-2);
  font-variant-numeric: tabular-nums;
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

  .list-table-row,
  .list-table.admin-cols .list-table-row,
  .list-table.fee-cols .list-table-row,
  .list-table.fee-cols.admin-cols .list-table-row {
    grid-template-columns: 64px minmax(0, 1fr) auto;
    row-gap: 4px;
    min-height: 56px;
    flex-basis: auto;
    padding: 8px 10px;
  }

  .list-filter {
    width: 100%;
  }

  .search-box {
    flex: 1;
    width: auto;
  }

  .list-table-row .cell-sub:nth-of-type(3) {
    display: none;
  }

  .list-table.admin-cols .cell-ops {
    grid-column: 2 / -1;
    justify-content: flex-start;
  }
}

.list-pager {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-top: 14px;
  padding-top: 12px;
  border-top: 1px solid var(--line);
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  font-variant-numeric: tabular-nums;
}

.empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 10px;
  padding: 26px 0;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  text-align: center;
}

.empty-add {
  height: 30px;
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

.asset-readonly {
  display: flex;
  align-items: center;
  min-height: 32px;
  padding: 6px 11px;
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
  background: var(--surface-soft);
  color: var(--ink-2);
  font-size: var(--fs-sm);
}

.form-effect-hint {
  display: flex;
  align-items: flex-start;
  gap: 7px;
  padding: 8px 10px;
  border-radius: 9px;
  background: var(--surface-soft);
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  line-height: 1.55;
}

.form-effect-hint :deep(svg) {
  flex: none;
  margin-top: 2px;
}

.form-effect-hint.fee {
  background: #fff7ec;
  color: #9a5b1c;
}

.amount-field {
  position: relative;
  display: flex;
  align-items: center;
  width: 100%;
}

.amount-prefix {
  position: absolute;
  left: 11px;
  z-index: 1;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  pointer-events: none;
}

.amount-field :deep(.amount-number) {
  width: 100%;
}

.amount-field :deep(.amount-number .el-input__wrapper) {
  padding-left: 24px;
  padding-right: 10px;
}

.amount-field :deep(.amount-number .el-input__inner) {
  text-align: left;
  font-variant-numeric: tabular-nums;
}

.dialog-footer {
  display: flex;
  justify-content: flex-end;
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

<style>
/* 期限行「⋯」下拉菜单（弹层挂载到 body，使用全局样式） */
.deadline-menu-popper.el-popper {
  padding: 6px;
  border: 1px solid var(--line);
  border-radius: 11px;
  box-shadow: 0 10px 28px rgba(29, 33, 30, 0.12);
}

.deadline-menu-popper .el-dropdown-menu {
  padding: 0;
}

.deadline-menu-popper .el-dropdown-menu__item {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 30px;
  padding: 4px 14px;
  border-radius: 7px;
  color: var(--ink-2);
  font-size: var(--fs-xs);
  line-height: 1.5;
  white-space: nowrap;
}

.deadline-menu-popper .el-dropdown-menu__item:not(.is-disabled):hover,
.deadline-menu-popper .el-dropdown-menu__item:focus {
  background: var(--surface-soft);
  color: var(--primary);
}

.deadline-menu-popper .el-dropdown-menu__item.danger-item {
  color: var(--red-ink);
}

.deadline-menu-popper .el-dropdown-menu__item.danger-item:hover,
.deadline-menu-popper .el-dropdown-menu__item.danger-item:focus {
  background: rgba(180, 84, 74, 0.08);
  color: var(--red-ink);
}
</style>
