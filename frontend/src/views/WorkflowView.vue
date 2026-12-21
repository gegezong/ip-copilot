<template>
  <div class="page">
    <section class="page-head">
      <div>
        <h1 class="page-title">流程管理</h1>
        <p class="page-subtitle">
          每行一件案件，阶段链一眼看清"走到哪、从哪来、往哪去"；管理员可直接推进、回退或指定阶段。
        </p>
      </div>
      <div class="head-actions">
        <button class="btn btn-ghost" type="button" :disabled="loading" @click="loadAll">
          {{ loading ? "刷新中…" : "刷新数据" }}
        </button>
      </div>
    </section>

    <!-- 粗选筛选区 -->
    <section class="card">
      <div class="filter-block">
        <div class="filter-row">
          <el-input
            v-model="filters.search"
            class="filter-search"
            placeholder="搜索名称 / 编号 / 负责人"
            clearable
          >
            <template #prefix>
              <AppIcon name="search" :size="15" />
            </template>
          </el-input>

          <el-select v-model="filters.stage" placeholder="全部阶段" clearable>
            <el-option
              v-for="item in stageOptions"
              :key="item.value"
              :label="item.label"
              :value="item.value"
              :style="item.tone ? { color: item.tone } : undefined"
            />
          </el-select>

          <el-select v-model="filters.owner" placeholder="全部负责人" clearable>
            <el-option v-for="item in ownerOptions" :key="item" :label="item" :value="item" />
          </el-select>

          <el-select v-model="filters.legal_status" placeholder="全部法律状态" clearable>
            <el-option
              v-for="item in legalStatusOptions"
              :key="item"
              :label="item"
              :value="item"
            />
          </el-select>

          <TableViewToolbar
            v-model:group-by="groupBy"
            v-model:sort-rules="sortRules"
            v-model:filter-state="viewFilter"
            :group-fields="WF_GROUP_FIELDS"
            :sort-fields="WF_SORT_FIELDS"
            :filter-fields="WF_FILTER_FIELDS"
            :value-options="wfFilterOptions"
            v-model:search-text="searchText"
            v-model:search-selected="searchSelected"
            :search-fields="WF_SEARCH_FIELDS"
            @clear-all="resetFilters"
          />

          <div class="filter-tail">
            <button
              v-if="hasActiveFilters"
              class="btn btn-ghost filter-reset"
              type="button"
              @click="resetFilters"
            >
              <span class="reset-icon">↺</span>
              重置
            </button>
          </div>
        </div>

        <p v-if="hasActiveFilters" class="filter-hint">
          已应用 {{ activeCount }} 个筛选条件 · 匹配 {{ filteredItems.length }} 件案件
        </p>
      </div>
    </section>

    <!-- 主列表 -->
    <section class="card">
      <div v-if="loading" class="state-panel">正在加载案件流程…</div>
      <div v-else-if="loadError" class="state-panel">
        <span>加载失败</span>
        <button class="btn btn-ghost btn-small" type="button" @click="loadAll">重试</button>
      </div>

      <div v-else>
        <div v-if="!paginatedItems.length" class="empty-state">
          {{ hasActiveFilters ? "没有匹配的案件" : "暂无案件数据" }}
        </div>

        <div v-else class="flow-table-wrap">
        <table class="flow-table">
          <colgroup>
            <col style="width: 52px" />
            <col style="width: 250px" />
            <col />
            <col style="width: 100px" />
            <col style="width: 80px" />
            <col style="width: 100px" />
            <col style="width: 160px" />
          </colgroup>
          <thead>
            <tr>
              <th class="index-col">序号</th>
              <th>案件</th>
              <th>流程轨迹</th>
              <th>法律状态</th>
              <th>负责人</th>
              <th>下一截止日期</th>
              <th class="op-th">操作</th>
            </tr>
          </thead>
          <tbody>
            <template v-for="group in displayGroups" :key="group.key || 'all'">
              <tr v-if="groupBy" class="group-row">
                <td :colspan="7">
                  <span class="group-chip">
                    <AppIcon name="list" :size="13" />
                    <span class="group-name">{{ group.label }}</span>
                    <span class="group-count">{{ group.items.length }} 件</span>
                  </span>
                </td>
              </tr>
              <tr v-for="item in group.items" :key="item.__wf_id">
                <td class="index-col">{{ rowIndexByKey.get(item.__wf_id) }}</td>
              <td class="case-cell">
                <router-link
                  class="case-name"
                  :to="`/assets/${item.id}`"
                  :title="item.name"
                >
                  {{ item.name }}
                </router-link>
                <div class="case-meta">
                  <span class="mono case-no">{{ item.case_no || "未编号" }}</span>
                  <span class="case-type">{{ item.ip_type }}</span>
                </div>
              </td>

              <td class="track-cell">
                <div class="track" :title="trackTitle(item.__wf_stage, item.__wf_is_closed)">
                  <template v-for="(stage, index) in item.__wf_chain" :key="`${stage}-${index}`">
                    <span
                      class="track-node"
                      :class="trackNodeClass(item.__wf_stage, stage, item.__wf_is_closed)"
                    >
                      {{ stage }}
                    </span>
                    <i
                      v-if="index < item.__wf_chain.length - 1"
                      class="track-arrow"
                    />
                  </template>
                </div>
              </td>

              <td>
                <StatusTag :status="item.legal_status" />
              </td>

              <td class="muted-text">{{ item.owner || "待分配" }}</td>

              <td>
                <span
                  class="due-text"
                  :class="{
                    urgent: isUrgent(item.due_on),
                    'empty-dash': !item.due_on,
                  }"
                >
                  {{ formatDate(item.due_on) }}
                </span>
              </td>

              <td class="op-col">
                <div class="op-wrap">
                  <span v-if="item.__wf_is_closed" class="op-badge">已结案</span>
                  <button
                    v-else-if="isAdmin && item.__wf_next"
                    class="op-btn primary"
                    type="button"
                    :title="`推进到「${item.__wf_next}」`"
                    @click="openTransition('advance', [item.id])"
                  >
                    推进
                  </button>
                  <el-dropdown
                    v-if="isAdmin"
                    trigger="click"
                    placement="bottom-end"
                    popper-class="wf-dropdown"
                  >
                    <button class="op-btn more" type="button" aria-label="更多操作">
                      更多
                    </button>
                    <template #dropdown>
                      <el-dropdown-menu>
                        <el-dropdown-item
                          v-if="item.__wf_is_closed"
                          @click="openTransition('reopen', [item.id])"
                        >
                          重新激活
                        </el-dropdown-item>
                        <template v-else>
                          <el-dropdown-item
                            :disabled="!policy.allow_back || !item.__wf_prev"
                            @click="openTransition('back', [item.id])"
                          >
                            {{ item.__wf_prev ? `回退到「${item.__wf_prev}」` : "已是最前阶段" }}
                          </el-dropdown-item>
                          <el-dropdown-item @click="openTransition('set_stage', [item.id])">
                            指定阶段…
                          </el-dropdown-item>
                          <el-dropdown-item divided @click="openTransition('close', [item.id])">
                            归档结案…
                          </el-dropdown-item>
                        </template>
                      </el-dropdown-menu>
                    </template>
                  </el-dropdown>
                  <router-link class="op-btn detail" :to="`/assets/${item.id}`">
                    详情
                  </router-link>
                </div>
              </td>
            </tr>
            </template>
          </tbody>
        </table>
        </div>

        <!-- 分页 -->
        <div v-if="sortedItems.length" class="pagination">
          <span class="page-total">共 {{ sortedItems.length }} 件</span>
          <TablePager
            :page="page"
            :page-size="pageSize"
            :total="sortedItems.length"
            @page-change="onPageChange"
            @size-change="onPageSizeChange"
          />
        </div>
      </div>
    </section>

    <!-- 流程变更对话框（复用现有逻辑） -->
    <el-dialog
      v-model="dialogOpen"
      :title="dialogTitle"
      width="540px"
      :close-on-click-modal="false"
      append-to-body
      @closed="dialogResult = null"
    >
      <template v-if="!dialogResult">
        <p class="dialog-tip">{{ dialogTip }}</p>
        <div class="dialog-scope">
          <span class="scope-label">变更案件</span>
          <span class="scope-names">{{ scopePreview }}</span>
        </div>
        <div class="dialog-form">
          <div v-if="batchNeedsStage" class="field">
            <label>
              {{ form.action === "close" ? "结案结果" : "目标阶段" }}
              <span class="required">*</span>
            </label>
            <el-select v-model="form.target" placeholder="选择目标阶段">
              <el-option
                v-for="stage in batchStageChoices"
                :key="stage"
                :label="stage"
                :value="stage"
              />
            </el-select>
          </div>
          <div v-if="form.action === 'close'" class="field-note">
            结案后法律状态按阶段映射自动同步：{{ closeStatusHint }}
          </div>
          <div class="field">
            <label>
              变更说明
              <span v-if="policy.require_note" class="required">*</span>
              <span v-else class="optional">（选填）</span>
            </label>
            <el-input
              v-model="form.note"
              type="textarea"
              :rows="2"
              maxlength="200"
              placeholder="例如：材料已齐备，推进到审核"
            />
          </div>
          <template v-if="form.action === 'advance'">
            <div class="field">
              <label>下一截止日期</label>
              <el-date-picker
                v-model="form.due_on"
                type="date"
                value-format="YYYY-MM-DD"
                placeholder="选填，推进后同步到案件"
                style="width: 100%"
              />
            </div>
            <div class="field-row">
              <div class="field">
                <label>跟进人</label>
                <el-input v-model="form.follow_up" maxlength="64" placeholder="选填" />
              </div>
              <div class="field">
                <label>对接人</label>
                <el-input v-model="form.contact" maxlength="64" placeholder="选填" />
              </div>
            </div>
          </template>
          <p class="dialog-meta">
            <span>操作人</span>
            <strong>{{ form.operator }}</strong>
            <em>自动记录</em>
          </p>
        </div>
      </template>
      <template v-else>
        <p v-if="dialogResult.updated.length" class="result-line ok">
          已生效，看板与案件详情都已同步。
        </p>
        <p
          v-for="item in dialogResult.skipped"
          :key="`s-${item.asset_id}`"
          class="result-line warn"
        >
          已跳过：{{ item.reason }}
        </p>
        <p
          v-for="item in dialogResult.failed"
          :key="item.asset_id"
          class="result-line bad"
        >
          失败：{{ item.reason }}
        </p>
      </template>
      <template #footer>
        <template v-if="!dialogResult">
          <button class="btn btn-ghost" type="button" @click="dialogOpen = false">
            取消
          </button>
          <button
            class="btn btn-primary"
            type="button"
            :disabled="dialogSaving"
            @click="submitTransition"
          >
            {{ dialogSaving ? "提交中…" : "确认变更" }}
          </button>
        </template>
        <button
          v-else
          class="btn btn-primary"
          type="button"
          @click="dialogOpen = false"
        >
          完成
        </button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from "vue";
import { ElMessage } from "element-plus";
import AppIcon from "@/components/AppIcon.vue";
import TablePager from "@/components/TablePager.vue";
import StatusTag from "@/components/StatusTag.vue";
import TableViewToolbar from "@/components/TableViewToolbar.vue";
import { api } from "@/api/client";
import { useSettingsStore } from "@/stores/settings";
import { useSessionStore } from "@/stores/session";
import type {
  AssetBrief,
  BatchTransitionResult,
  TransitionAction,
  WorkflowPayload,
} from "@/types/ip";
import { formatDate, isUrgent } from "@/utils/format";
import {
  effectiveConditions,
  emptyViewFilter,
  matchViewFilter,
  parseSortRules,
  parseViewFilter,
  serializeSortRules,
  serializeViewFilter,
  type FilterFieldDef,
  type SortFieldDef,
  type SortRule,
} from "@/utils/viewFilter";

/** 拍平后的案件条目，带流程轨迹元信息 */
type Row = AssetBrief & {
  progress?: string;
  __wf_id: string;       // 唯一键（活动用 id，归档用 closed-{id}）
  __wf_stage: string;    // 当前/归档后阶段
  __wf_chain: string[];  // 完整阶段链（活动用活动阶段；归档用阶段链+归档阶段）
  __wf_is_closed: boolean;
  __wf_next?: string;
  __wf_prev?: string;
};

const ACTION_TITLES: Record<TransitionAction, string> = {
  advance: "推进到下一阶段",
  back: "回退到上一阶段",
  set_stage: "指定流程阶段",
  set_type: "指定申请类型",
  set_status: "仅修改法律状态",
  close: "归档结案",
  reopen: "重新激活",
};

const settingsStore = useSettingsStore();
const session = useSessionStore();

const board = ref<WorkflowPayload | null>(null);
const activeColumns = ref<{ stage: string; items: AssetBrief[] }[]>([]);
const closedItems = ref<AssetBrief[]>([]);
const loading = ref(true);
const loadError = ref(false);

const isAdmin = computed(() => session.can("workflow_ops"));
const policy = computed(() => settingsStore.workflowPolicy);

const DEFAULT_OPERATOR = "工作台管理员";

/** 活动阶段链（按 columns 顺序） */
const activeStages = computed(() =>
  (board.value?.columns ?? []).map((c) => c.stage),
);

/** 归档阶段（从 summary 拿，兜底三个） */
const closeStages = computed(() => {
  const fromBoard = (board.value?.summary ?? []).map((s) => s.stage);
  return fromBoard.length ? fromBoard : ["已授权", "已驳回", "已失效"];
});

/** 完整阶段链 = 活动阶段 + 归档阶段（避免重复） */
const fullChain = computed(() => {
  const seen = new Set<string>(activeStages.value);
  const extras = closeStages.value.filter((s) => !seen.has(s));
  return [...activeStages.value, ...extras];
});

/** 阶段在完整链中的索引 */
function chainIndex(stage: string): number {
  return fullChain.value.indexOf(stage);
}

/** 拍平：活动 columns + 归档 items */
const allRows = ref<Row[]>([]);

function buildRows() {
  const rows: Row[] = [];

  for (const column of activeColumns.value) {
    for (const item of column.items) {
      const idx = chainIndex(column.stage);
      const next = idx >= 0 && idx < activeStages.value.length - 1
        ? activeStages.value[idx + 1]
        : undefined;
      // 完整轨迹：全部进行中阶段（含「已受理」）+ 灰色「已结案」占位
      const chain = [...activeStages.value, "已结案"];
      rows.push({
        ...item,
        __wf_id: `a-${item.id}`,
        __wf_stage: column.stage,
        __wf_chain: chain,
        __wf_is_closed: false,
        __wf_next: next,
        __wf_prev: idx > 0 ? activeStages.value[idx - 1] : undefined,
      });
    }
  }

  for (const item of closedItems.value) {
    const closedStage = item.stage || closeStages.value[0] || "已结案";
    // 归档案件：全部进行中阶段（含「已受理」）均已完成，末尾为具体结案结果
    const chain = [...activeStages.value];
    if (!chain.includes(closedStage)) chain.push(closedStage);
    rows.push({
      ...item,
      __wf_id: `c-${item.id}`,
      __wf_stage: closedStage,
      __wf_chain: chain,
      __wf_is_closed: true,
      __wf_next: undefined,
      __wf_prev: activeStages.value[activeStages.value.length - 1],
    });
  }

  // 按完整链中当前阶段的索引排序：越靠前的阶段排越前面
  rows.sort((a, b) => {
    const ai = chainIndex(a.__wf_stage);
    const bi = chainIndex(b.__wf_stage);
    if (ai !== bi) return ai - bi;
    return b.id - a.id; // 同阶段内按 id 降序（更新的在前）
  });

  allRows.value = rows;
}

// ===== 筛选 =====
const filters = reactive({
  search: "",
  stage: "",
  owner: "",
  legal_status: "",
});

// ===== 分组 / 排序（本地视图设置，随 localStorage 保留） =====
const WF_GROUP_FIELDS = [
  { value: "__wf_stage", label: "案件阶段" },
  { value: "legal_status", label: "法律状态" },
  { value: "owner", label: "负责人" },
];
const WF_SORT_FIELDS: SortFieldDef[] = [
  { value: "case_no", label: "专利号", kind: "text" },
  { value: "name", label: "知识产权名称", kind: "text" },
  { value: "filed_on", label: "申请日期", kind: "date" },
  { value: "due_on", label: "截止日期", kind: "date" },
  { value: "__wf_stage", label: "案件阶段", kind: "option" },
  { value: "legal_status", label: "法律状态", kind: "option" },
  { value: "ip_type", label: "申请类型", kind: "option" },
  { value: "owner", label: "负责人", kind: "text" },
];

const WF_FILTER_FIELDS: FilterFieldDef[] = [
  { value: "__wf_stage", label: "案件阶段" },
  { value: "name", label: "案件名称" },
  { value: "case_no", label: "案件编号" },
  { value: "ip_type", label: "申请类型" },
  { value: "legal_status", label: "法律状态" },
  { value: "owner", label: "负责人" },
  { value: "company", label: "公司" },
  { value: "agency", label: "代理公司" },
  { value: "filed_on", label: "申请日期", kind: "date" },
  { value: "due_on", label: "下一截止日期", kind: "date" },
];
/** 新增「搜索」入口支持的字段范围（不改动已有快捷筛选） */
const WF_SEARCH_FIELDS = [
  { value: "name", label: "案件名称", icon: "text" },
  { value: "case_no", label: "案件编号", icon: "hash" },
  { value: "__wf_stage", label: "案件阶段", icon: "list" },
  { value: "legal_status", label: "法律状态", icon: "checkbox" },
  { value: "owner", label: "负责人", icon: "user" },
  { value: "due_on", label: "下一截止日期", icon: "calendar" },
  { value: "ip_type", label: "申请类型", icon: "tag" },
];
const searchText = ref("");
const searchSelected = ref<string[]>(WF_SEARCH_FIELDS.map((f) => f.value));
watch(searchText, () => {
  page.value = 1;
});

const wfFilterOptions = computed<Record<string, string[]>>(() => ({
  __wf_stage: activeStages.value.concat(closeStages.value),
  ip_type: Array.from(new Set(allRows.value.map((r) => r.ip_type).filter(Boolean))),
  legal_status: legalStatusDict.value,
  owner: ownerOptions.value,
  company: Array.from(new Set(allRows.value.map((r) => r.company).filter(Boolean))),
  agency: Array.from(new Set(allRows.value.map((r) => r.agency).filter(Boolean))),
}));
const viewFilter = ref(parseViewFilter(localStorage.getItem("ipc_workflow_view_filter")));

const savedGroupBy = localStorage.getItem("ipc_workflow_group_by") || "";
const groupBy = ref(
  WF_GROUP_FIELDS.some((f) => f.value === savedGroupBy) ? savedGroupBy : "",
);
const savedSortRules = parseSortRules(localStorage.getItem("ipc_workflow_sort_rules"));
const sortRules = ref<SortRule[]>(
  savedSortRules.length
    ? savedSortRules.filter((r) => WF_SORT_FIELDS.some((f) => f.value === r.field))
    : (() => {
        const legacy = localStorage.getItem("ipc_workflow_sort_key") || "";
        return WF_SORT_FIELDS.some((f) => f.value === legacy)
          ? [{ field: legacy, dir: localStorage.getItem("ipc_workflow_sort_dir") === "asc" ? "asc" : "desc" }]
          : [];
      })(),
);
const sortKey = ref(sortRules.value[0]?.field ?? "");
const sortDir = ref<"asc" | "desc">(sortRules.value[0]?.dir ?? "desc");

watch(groupBy, (value) => {
  localStorage.setItem("ipc_workflow_group_by", value);
});
watch(
  sortRules,
  (rules) => {
    const valid = rules.filter((r) => Boolean(r.field));
    sortKey.value = valid[0]?.field ?? "";
    sortDir.value = valid[0]?.dir ?? "desc";
    localStorage.setItem("ipc_workflow_sort_rules", serializeSortRules(valid));
    localStorage.setItem("ipc_workflow_sort_key", sortKey.value);
    localStorage.setItem("ipc_workflow_sort_dir", sortDir.value);
    page.value = 1;
  },
  { deep: true },
);
watch(
  viewFilter,
  (value) => {
    localStorage.setItem("ipc_workflow_view_filter", serializeViewFilter(value));
    page.value = 1;
  },
  { deep: true },
);

const filteredItems = computed(() => {
  const text = filters.search.trim().toLowerCase();
  const query = searchText.value.trim().toLowerCase();
  const queryFields = query ? WF_SEARCH_FIELDS.filter((f) => searchSelected.value.includes(f.value)) : [];
  return allRows.value.filter((item) => {
    if (text) {
      const hay = [item.name, item.case_no, item.owner]
        .some((v) => (v || "").toLowerCase().includes(text));
      if (!hay) return false;
    }
    if (query) {
      const rec = item as unknown as Record<string, unknown>;
      const hit = queryFields.some((f) => {
        const v = rec[f.value];
        return v != null && String(v).toLowerCase().includes(query);
      });
      if (!hit) return false;
    }
    if (filters.stage && item.__wf_stage !== filters.stage) return false;
    if (filters.owner && item.owner !== filters.owner) return false;
    if (filters.legal_status && item.legal_status !== filters.legal_status) return false;
    return matchViewFilter(item as unknown as Record<string, unknown>, viewFilter.value);
  });
});

const activeCount = computed(
  () =>
    [filters.search, filters.stage, filters.owner, filters.legal_status, searchText.value.trim()]
      .filter(Boolean).length +
    effectiveConditions(viewFilter.value).length,
);
const hasActiveFilters = computed(() => activeCount.value > 0);

function resetFilters() {
  filters.search = "";
  filters.stage = "";
  filters.owner = "";
  filters.legal_status = "";
  searchText.value = "";
  searchSelected.value = WF_SEARCH_FIELDS.map((f) => f.value);
  viewFilter.value = emptyViewFilter();
  page.value = 1;
}

// ===== 筛选项选项 =====
const stageOptions = computed(() => {
  const options: { value: string; label: string; tone?: string }[] = [];
  for (const s of activeStages.value) {
    options.push({ value: s, label: s });
  }
  for (const s of closeStages.value) {
    if (!activeStages.value.includes(s)) {
      options.push({ value: s, label: s, tone: "var(--primary)" });
    }
  }
  return options;
});

const ownerOptions = computed(() => {
  const set = new Set<string>();
  for (const item of allRows.value) if (item.owner) set.add(item.owner);
  return Array.from(set).sort();
});

const legalStatusDict = computed(() =>
  (settingsStore.settings?.dicts.legal_status ?? [])
    .filter((d) => d.enabled)
    .map((d) => d.name),
);
const legalStatusOptions = computed(() => legalStatusDict.value);

// ===== 分页 =====
const pageSizeOptions = [10, 20, 50, 100];
const savedPageSize = Number(localStorage.getItem("ipc_workflow_page_size"));
const pageSize = ref(pageSizeOptions.includes(savedPageSize) ? savedPageSize : 10);
const page = ref(1);
const totalPages = computed(() =>
  Math.max(1, Math.ceil(sortedItems.value.length / pageSize.value)),
);
function onPageChange(next: number) {
  page.value = Math.min(totalPages.value, Math.max(1, next));
}
function onPageSizeChange(size: number) {
  pageSize.value = size;
  localStorage.setItem("ipc_workflow_page_size", String(size));
  page.value = 1;
}

/** 排序：按规则数组顺序逐级比较；空值始终排在最后 */
const sortedItems = computed(() => {
  const rules = sortRules.value.filter((r) => Boolean(r.field));
  if (!rules.length) return filteredItems.value;
  const valueOf = (row: Row, field: string): string =>
    (field === "__wf_stage" ? row.__wf_stage : String((row as unknown as Record<string, unknown>)[field] ?? "")).trim();
  return [...filteredItems.value].sort((a, b) => {
    for (const rule of rules) {
      const av = valueOf(a, rule.field);
      const bv = valueOf(b, rule.field);
      if (!av && bv) return 1;
      if (av && !bv) return -1;
      if (!av && !bv) continue;
      const cmp = av.localeCompare(bv, "zh-CN");
      if (cmp) return cmp * (rule.dir === "asc" ? 1 : -1);
    }
    return 0;
  });
});

/** 当前页内按分组字段分桶 */
const displayGroups = computed(() => {
  const rows = paginatedItems.value;
  if (!groupBy.value) {
    return [{ key: "", label: "", items: rows }];
  }
  const buckets = new Map<string, Row[]>();
  for (const row of rows) {
    const raw = String(
      (row as unknown as Record<string, unknown>)[groupBy.value] ?? "",
    ).trim();
    const key = raw || "未填写";
    const list = buckets.get(key);
    if (list) list.push(row);
    else buckets.set(key, [row]);
  }
  return [...buckets.entries()].map(([key, list]) => ({ key, label: key, items: list }));
});

/** 跨分组连续编号，保证与分页序号一致 */
const rowIndexByKey = computed(() => {
  const out = new Map<string, number>();
  let index = (page.value - 1) * pageSize.value;
  for (const group of displayGroups.value) {
    for (const row of group.items) out.set(row.__wf_id, ++index);
  }
  return out;
});

const paginatedItems = computed(() => {
  const start = (page.value - 1) * pageSize.value;
  return sortedItems.value.slice(start, start + pageSize.value);
});
watch(totalPages, (value) => {
  if (page.value > value) page.value = value;
});

// ===== 轨迹节点样式 =====
function trackNodeClass(currentStage: string, nodeStage: string, isClosed: boolean) {
  if (isClosed) {
    // 归档案件：活动阶段与「已受理」都已完成，末尾结案结果高亮虚线
    return nodeStage === currentStage ? "current closed" : "done";
  }
  // 进行中案件：不在活动阶段链中的占位节点（如「已结案」）灰色未完成
  const ai = activeStages.value.indexOf(nodeStage);
  if (ai < 0) return "future";
  const ci = activeStages.value.indexOf(currentStage);
  if (ai < ci) return "done";
  if (ai === ci) return "current";
  return "future";
}

function trackTitle(currentStage: string, isClosed: boolean) {
  const names = isClosed
    ? [...activeStages.value, currentStage]
    : [...activeStages.value, "已结案"];
  const ci = names.indexOf(currentStage);
  return names.map((name, i) => `${i <= ci ? "●" : "○"} ${name}`).join("  ");
}

// ===== 加载 =====
async function loadAll() {
  loading.value = true;
  loadError.value = false;
  try {
    const b = await api.workflow();
    const [active, closed] = await Promise.all([
      fetchActiveItems(b),
      fetchAllClosed(),
    ]);
    board.value = b;
    activeColumns.value = active;
    closedItems.value = closed;
    buildRows();
  } catch {
    board.value = null;
    loadError.value = true;
  } finally {
    loading.value = false;
  }
}

/** 看板列默认每列只返回少量样本，这里按阶段全量拉取，保证列表完整 */
async function fetchActiveItems(
  b: WorkflowPayload,
): Promise<{ stage: string; items: AssetBrief[] }[]> {
  const out: { stage: string; items: AssetBrief[] }[] = [];
  for (const column of b.columns) {
    try {
      const page = await api.assets({ stage: column.stage, page: 1, page_size: 200 });
      out.push({ stage: column.stage, items: page.items });
    } catch {
      out.push({ stage: column.stage, items: column.items });
    }
  }
  return out;
}

async function fetchAllClosed(): Promise<AssetBrief[]> {
  const out: AssetBrief[] = [];
  // 把各归档阶段的案件都拉一遍
  for (const s of ["已授权", "已驳回", "已失效"]) {
    try {
      const page = await api.assets({ stage: s, page: 1, page_size: 100 });
      out.push(...page.items);
    } catch {
      /* 忽略单个阶段的拉取失败 */
    }
  }
  return out;
}

// ===== 流程变更对话框（复用原逻辑） =====
const dialogOpen = ref(false);
const dialogSaving = ref(false);
const dialogResult = ref<BatchTransitionResult | null>(null);
const targetIds = ref<number[]>([]);
const form = reactive({
  action: "advance" as TransitionAction,
  target: "",
  operator: "",
  note: "",
  due_on: "",
  follow_up: "",
  contact: "",
});

const scopeNames = computed(() => {
  const byId = new Map<number, string>();
  for (const row of allRows.value) byId.set(row.id, row.name);
  return targetIds.value.slice(0, 4).map((id) => byId.get(id) || `#${id}`);
});
const scopePreview = computed(() => scopeNames.value.join("、"));

const batchNeedsStage = computed(() => ["set_stage", "close", "reopen"].includes(form.action));
const batchStageChoices = computed(() => {
  if (form.action === "close") return closeStages.value;
  if (form.action === "reopen") {
    return activeStages.value.length ? activeStages.value : fullChain.value;
  }
  return fullChain.value.filter((s) => !closeStages.value.includes(s));
});
const dialogTitle = computed(() => ACTION_TITLES[form.action]);
const dialogTip = computed(() => {
  const tips: Record<TransitionAction, string> = {
    advance: "按案件的流程模板推进到下一阶段。已是最后阶段或已归档的案件会被跳过。",
    back: "退回到流程的上一阶段，已产生的流转记录会保留。",
    set_stage: "直接改到所选进行中阶段，不经过中间环节；归档终态请使用「归档结案」。",
    set_type: "只更新申请类型，不改变流程阶段与法律状态。",
    set_status: "法律状态已与阶段解耦：请在案件详情页推进弹窗或编辑表单中按官方口径修改。",
    close: "归入归档阶段，法律状态默认按阶段建议值带出，可在详情页单独修改。",
    reopen: "重新放回进行中流程，法律状态默认按目标阶段建议值带出，可在详情页单独修改。",
  };
  return tips[form.action];
});
const closeStatusHint = computed(() => {
  const map = policy.value.stage_status_map;
  const parts = closeStages.value
    .map((stage) => `${stage} → ${map[stage] || "保持原状态"}`)
    .join("，");
  return parts || "按系统设置";
});

function openTransition(action: TransitionAction, ids: number[]) {
  if (!isAdmin.value) {
    ElMessage.warning("当前账号未开放流程推进功能");
    return;
  }
  if (!ids.length) return;
  targetIds.value = [...ids];
  form.action = action;
  form.target =
    action === "close"
      ? closeStages.value[0] || "已授权"
      : action === "reopen"
        ? activeStages.value[0] || fullChain.value[0]
        : "";
  form.operator = session.displayName || DEFAULT_OPERATOR;
  form.note = "";
  form.due_on = "";
  form.follow_up = "";
  form.contact = "";
  dialogResult.value = null;
  dialogOpen.value = true;
}

async function submitTransition() {
  if (batchNeedsStage.value && !form.target) {
    ElMessage.warning("请选择目标阶段");
    return;
  }
  if (policy.value.require_note && !form.note.trim()) {
    ElMessage.warning("系统设置要求填写变更说明");
    return;
  }
  dialogSaving.value = true;
  try {
    const result = await api.batchTransition({
      action: form.action,
      target: batchNeedsStage.value ? form.target : "",
      operator: form.operator.trim(),
      note: form.note.trim(),
      due_on: form.action === "advance" ? form.due_on || undefined : undefined,
      follow_up: form.action === "advance" ? form.follow_up.trim() : "",
      contact: form.action === "advance" ? form.contact.trim() : "",
      asset_ids: [...targetIds.value],
    });
    dialogResult.value = result;
    await loadAll();
    ElMessage.success(result.updated.length ? "变更已生效" : "没有可变更的案件");
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "变更失败");
  } finally {
    dialogSaving.value = false;
  }
}

// 筛选变化时回到第 1 页
import { watch } from "vue";
watch(
  () => [filters.search, filters.stage, filters.owner, filters.legal_status],
  () => {
    page.value = 1;
  },
);

onMounted(async () => {
  await Promise.all([settingsStore.load(), loadAll()]);
});
</script>

<style scoped>
/* 多维表格视图工具条：与前筛选控件区分 */
.filter-row .view-toolbar {
  margin-left: auto;
}

.group-row td {
  padding: 6px 10px !important;
  background: var(--surface-soft);
}

.group-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: var(--ink-2);
  font-size: var(--fs-xs);
  font-weight: 600;
}

.group-count {
  padding: 1px 8px;
  border-radius: var(--radius-sm);
  background: var(--primary-soft);
  color: var(--primary);
  font-size: var(--fs-2xs);
  font-weight: 600;
}

.head-actions {
  display: flex;
  gap: 10px;
}

/* 筛选卡与列表卡无缝贴合为一张整卡：去掉中缝横线并收缩上下间距 */
.card:has(.filter-block) {
  border-bottom: none;
  border-bottom-left-radius: 0;
  border-bottom-right-radius: 0;
  padding-bottom: 8px;
  box-shadow: none;
}
.card:has(.filter-block) + .card {
  margin-top: -20px;
  border-top: none;
  border-top-left-radius: 0;
  border-top-right-radius: 0;
  padding-top: 6px;
}

/* ===== 筛选区（全部一行） ===== */
.filter-block {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.filter-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
}
.filter-row > :deep(.el-input) {
  flex: 0 1 240px;
  width: auto;
  min-width: 200px;
}
.filter-row > :deep(.el-select) {
  flex: 0 1 160px;
  width: auto;
  min-width: 140px;
}
.filter-row > :deep(.el-cascader) {
  flex: 0 1 180px;
  width: auto;
  min-width: 160px;
}
.filter-tail {
  display: flex;
  margin-left: auto;
  gap: 8px;
  flex-shrink: 0;
}
.filter-reset {
  font-size: var(--fs-xs);
}
.filter-hint {
  margin: 0;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}
.reset-icon {
  margin-right: 3px;
}

/* ===== 状态面板 & 空态 ===== */
.state-panel {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 12px;
  min-height: 120px;
  border: 1px dashed var(--line);
  border-radius: var(--radius-lg);
  color: var(--muted-strong);
  font-size: var(--fs-sm);
}
.empty-state {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 180px;
  padding: 40px 0;
  color: var(--muted-strong);
  font-size: var(--fs-sm);
  text-align: center;
}

/* ===== 表格 ===== */
.flow-table-wrap {
  overflow-x: auto;
  overscroll-behavior-x: contain;
  scrollbar-width: thin;
}
.flow-table {
  width: 100%;
  min-width: 960px;
  table-layout: fixed;
  border-collapse: separate;
  border-spacing: 0;
  font-size: var(--fs-sm);
}
.flow-table thead th {
  padding: 10px 14px;
  border-bottom: 1px solid var(--line);
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  font-weight: 600;
  text-align: left;
  white-space: nowrap;
  background: var(--surface-soft);
}
.flow-table thead th.op-th {
  text-align: right;
}
.flow-table tbody tr {
  transition: background 0.15s ease;
}
.flow-table tbody tr:hover {
  background: var(--surface-soft);
}
.flow-table tbody td {
  padding: 12px 14px;
  border-bottom: 1px solid var(--line);
  vertical-align: middle;
}
.flow-table tbody tr:last-child td {
  border-bottom: 0;
}

/* 序号列：表头与内容均水平居中 */
.flow-table thead th.index-col,
.flow-table tbody td.index-col {
  text-align: center;
  color: var(--muted-strong);
  font-variant-numeric: tabular-nums;
}

/* 案件信息 */
.case-cell {
  min-width: 0;
}
.case-name {
  display: block;
  overflow: hidden;
  color: var(--ink);
  font-weight: 600;
  text-decoration: none;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.case-name:hover {
  color: var(--primary);
}
.case-meta {
  display: flex;
  gap: 8px;
  align-items: center;
  margin-top: 4px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}
.case-no {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.case-type {
  flex: 0 0 auto;
  padding: 1px 8px;
  border-radius: var(--radius-sm);
  background: var(--surface-soft);
  color: var(--ink-2);
}

/* 流程轨迹：紧凑横向步骤条 */
.track-cell {
  min-width: 0;
  padding: 10px 14px !important;
}
.track {
  display: flex;
  flex-wrap: nowrap;
  align-items: center;
  gap: 0;
  white-space: nowrap;
  overflow: hidden;
}
.track-node {
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  padding: 1px 8px;
  height: 22px;
  border: 1px solid var(--line);
  border-radius: var(--radius-pill);
  background: var(--surface);
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
  line-height: 20px;
  white-space: nowrap;
  transition: border-color 0.15s ease, background 0.15s ease, color 0.15s ease;
}
.track-arrow {
  flex-shrink: 0;
  width: 9px;
  height: 1px;
  margin: 0 1px;
  background: var(--line);
  position: relative;
}
.track-arrow::after {
  content: "";
  position: absolute;
  right: -1px;
  top: -3px;
  width: 0;
  height: 0;
  border-left: 4px solid var(--line);
  border-top: 3px solid transparent;
  border-bottom: 3px solid transparent;
}

/* 轨迹节点状态 */
.track-node.done {
  border-color: var(--green);
  background: var(--green);
  color: var(--green-ink);
}
.track-node.current {
  border-color: var(--primary);
  background: var(--primary-soft);
  color: var(--primary);
  font-weight: 700;
  box-shadow: 0 0 0 2px rgba(46, 91, 69, 0.1);
}
.track-node.current.closed {
  border-style: dashed;
}
.track-node.future {
  opacity: 0.5;
}

/* 已删除 track-next 文字提示，轨迹本身已清晰表达去向 */

/* 其他列 */
.muted-text {
  color: var(--muted-strong);
}
.due-text {
  color: var(--ink-2);
}
.due-text.urgent {
  color: var(--red-ink);
}
.due-text.empty-dash {
  display: block;
  color: var(--empty-dash);
  font-weight: 400;
  text-align: center;
}

/* 操作列：保持 table-cell 布局以对齐行分割线，内部用 flex 容器对齐按钮 */
td.op-col {
  text-align: right;
  white-space: nowrap;
}
.op-wrap {
  display: inline-flex;
  align-items: center;
  justify-content: flex-end;
  gap: 10px;
  height: 22px;
  vertical-align: middle;
}
.op-btn {
  padding: 0;
  border: 0;
  background: transparent;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  font-weight: 500;
  cursor: pointer;
  text-decoration: none;
  line-height: 20px;
  height: 22px;
  display: inline-flex;
  align-items: center;
}
.op-btn:hover {
  color: var(--primary);
}
.op-btn.primary {
  padding: 0 10px;
  border-radius: 999px;
  background: var(--primary-soft);
  color: var(--primary);
  font-weight: 600;
}
.op-btn.primary:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}
/* 已结案标识：非按钮，仅占位提示 */
.op-badge {
  display: inline-flex;
  align-items: center;
  height: 22px;
  padding: 0 10px;
  border-radius: 999px;
  background: var(--surface-soft);
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  font-weight: 600;
  user-select: none;
}
.op-btn.more {
  color: var(--ink-2);
}
.op-btn.detail {
  color: var(--muted-strong);
}
/* 让 el-dropdown 包装层也对齐 */
.op-wrap :deep(.el-dropdown) {
  display: inline-flex;
  align-items: center;
  height: 22px;
}

/* ===== 分页 ===== */
.pagination {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-top: 16px;
  padding-top: 14px;
  border-top: 1px solid var(--line);
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}
.page-total {
  font-size: var(--fs-xs);
}

/* ===== 对话框 ===== */
.dialog-tip,
.field-note {
  margin: 0 0 14px;
  color: var(--ink-2);
  font-size: var(--fs-sm);
  line-height: 1.5;
}
.dialog-scope {
  display: flex;
  gap: 10px;
  margin-bottom: 14px;
  padding: 10px 12px;
  border-radius: 10px;
  background: var(--surface-soft);
  font-size: var(--fs-xs);
  line-height: 1.5;
}
.scope-label {
  flex: 0 0 auto;
  color: var(--muted-strong);
}
.scope-names {
  color: var(--ink);
  font-weight: 600;
}
.dialog-form {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.field-row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}
.field label {
  display: block;
  margin-bottom: 6px;
  font-size: var(--fs-xs);
  font-weight: 600;
}
.required {
  color: var(--red-ink);
}
.optional {
  color: var(--muted-strong);
  font-weight: 400;
}
.dialog-meta {
  display: flex;
  align-items: baseline;
  gap: 8px;
  margin: 2px 0 0;
  padding-top: 12px;
  border-top: 1px dashed var(--line);
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}
.dialog-meta strong {
  color: var(--ink-2);
  font-weight: 600;
}
.dialog-meta em {
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  font-style: normal;
}
.result-line {
  margin: 0;
  padding: 11px 13px;
  border-radius: 10px;
  font-size: var(--fs-sm);
  line-height: 1.5;
}
.result-line + .result-line {
  margin-top: 8px;
}
.result-line.ok {
  background: var(--primary-soft);
  color: var(--green-ink);
}
.result-line.warn {
  background: var(--amber);
  color: var(--amber-ink);
}
.result-line.bad {
  background: var(--red);
  color: var(--red-ink);
}

@media (max-width: 900px) {
  .head-actions {
    flex-wrap: wrap;
  }

  .filter-tail {
    margin-left: 0;
    flex: 1 1 100%;
    justify-content: flex-end;
  }

  .field-row {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>

<style>
/* 下拉菜单对齐主题（非 scoped） */
.wf-dropdown.el-popper {
  padding: 4px;
  border-color: var(--line);
  border-radius: 10px;
  box-shadow: 0 8px 24px rgba(29, 33, 30, 0.1);
}
.wf-dropdown .el-dropdown-menu {
  padding: 0;
  background: transparent;
}
.wf-dropdown .el-dropdown-menu__item {
  padding: 7px 10px;
  border-radius: 7px;
  color: var(--ink-2);
  font-size: var(--fs-sm);
  line-height: 1.5;
}
.wf-dropdown .el-dropdown-menu__item:not(.is-disabled):hover {
  background: var(--primary-soft);
  color: var(--primary);
}
.wf-dropdown .el-dropdown-menu__item.is-disabled {
  color: var(--muted);
}
.wf-dropdown .el-dropdown-menu__item--divided {
  margin-top: 4px;
}
.wf-dropdown .el-dropdown-menu__item--divided::before {
  border-top-color: var(--line);
}
</style>
