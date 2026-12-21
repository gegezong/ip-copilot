<template>
  <el-popover
    :visible="popoverVisible"
    placement="bottom-end"
    :width="popoverWidth"
    :show-arrow="false"
    :offset="0"
    trigger="manual"
    popper-class="view-toolbar-popper"
  >
    <template #reference>
      <div class="view-toolbar" ref="toolbarRef">
        <button
          v-if="showTab('filter')"
          class="vt-btn"
          :class="{ 'is-active': popoverVisible && activeTab === 'filter' }"
          type="button"
          title="设置多条件筛选"
          @click="toggleTab('filter')"
        >
          <AppIcon name="funnel" :size="15" />
          <span>筛选</span>
          <span v-if="effectiveCount" class="vt-badge">{{ effectiveCount }}</span>
        </button>
        <button
          v-if="showTab('group')"
          class="vt-btn"
          :class="{ 'is-active': popoverVisible && activeTab === 'group' }"
          type="button"
          title="按字段分组展示"
          @click="toggleTab('group')"
        >
          <AppIcon name="group" :size="15" />
          <span>分组</span>
          <span v-if="groupBy" class="vt-badge">1</span>
        </button>
        <button
          v-if="showTab('sort')"
          class="vt-btn"
          :class="{ 'is-active': popoverVisible && activeTab === 'sort' }"
          type="button"
          title="按字段升序或降序排序"
          @click="toggleTab('sort')"
        >
          <AppIcon name="sort" :size="15" />
          <span>{{ sortLabelFormatter ? sortLabelFormatter(sortRules[0]) : "排序" }}</span>
          <span v-if="sortRuleCount > 1" class="vt-badge">{{ sortRuleCount }}</span>
        </button>
        <template v-if="searchFields?.length">
          <!-- 点击「搜索」先在行内展开蓝框搜索条；再点右侧「查找设置」才弹出字段范围面板 -->
          <div v-if="searchOpen" ref="inlineSearchRef" class="vs-inline">
            <el-popover
              :visible="fieldsVisible"
              placement="bottom"
              :width="264"
              :show-arrow="false"
              :offset="8"
              trigger="manual"
              popper-class="view-fields-popper"
            >
              <template #reference>
                <div class="vs-inline-box" :class="{ 'is-focus': searchFocused }">
                  <AppIcon name="search" :size="16" class="vs-search-ico" />
                  <input
                    ref="searchInputRef"
                    v-model="searchText"
                    type="text"
                    class="vs-search-input"
                    placeholder="在列表中搜索"
                    @focus="searchFocused = true"
                    @blur="searchFocused = false"
                  />
                  <el-tooltip content="查找设置" placement="top" :show-after="150">
                    <button
                      class="vs-range-toggle"
                      :class="{ 'is-active': fieldsVisible }"
                      type="button"
                      title="查找设置"
                      @click="fieldsVisible = !fieldsVisible"
                    >
                      <AppIcon name="field-settings" :size="15" />
                    </button>
                  </el-tooltip>
                </div>
              </template>
              <div class="vs-range-card">
                <div class="vs-range-title">在以下字段范围内查找</div>
                <div class="vs-field-filter">
                  <input v-model="fieldQuery" type="text" placeholder="查找" />
                </div>
                <button class="vs-field-row" type="button" @click="toggleAllFields">
                  <span class="vs-check" :class="{ 'is-checked': allVisibleSelected }">
                    <AppIcon v-if="allVisibleSelected" name="check" :size="11" />
                  </span>
                  <span class="vs-field-label">所有字段（已选 {{ searchSelected.length }}）</span>
                </button>
                <button
                  v-for="f in visibleSearchFields"
                  :key="f.value"
                  class="vs-field-row"
                  type="button"
                  @click="toggleSearchField(f.value)"
                >
                  <span class="vs-check" :class="{ 'is-checked': searchSelected.includes(f.value) }">
                    <AppIcon v-if="searchSelected.includes(f.value)" name="check" :size="11" />
                  </span>
                  <AppIcon :name="f.icon || 'text'" :size="14" class="vs-field-icon" />
                  <span class="vs-field-label">{{ f.label }}</span>
                </button>
              </div>
            </el-popover>
          </div>
          <button
            v-else
            class="vt-btn"
            type="button"
            title="在列表中搜索"
            @click="openSearch"
          >
            <AppIcon name="search" :size="15" />
            <span>搜索</span>
          </button>
        </template>
      </div>
    </template>

    <!-- 筛选面板：紧凑布局，与多维表格「设置筛选条件」一致 -->
    <div v-if="activeTab === 'filter'" class="vt-filter-panel">
      <div class="vt-panel-head">
        <div class="vt-panel-title">
          <span>设置筛选条件</span>
          <el-tooltip
            content="支持「所有 / 任一」组合，与上方快捷筛选叠加生效；点「清空」将清除全部筛选并恢复列表。底部输入栏可让 AI 解析自然语言生成筛选条件。"
            placement="top"
          >
            <AppIcon name="info" :size="13" class="vt-info" />
          </el-tooltip>
        </div>
        <button
          v-if="filterState.conditions.length"
          class="vt-clear-btn"
          type="button"
          @click="clearFilters"
        >清空</button>
      </div>

      <div class="vt-logic-row">
        <span>符合以下</span>
        <TableViewSelect v-model="filterState.logic" :options="LOGIC_OPTIONS" class="vt-logic-select" />
        <span>条件</span>
      </div>

      <div class="vt-cond-list">
        <div v-for="cond in filterState.conditions" :key="cond.id" class="vt-cond-row">
          <TableViewSelect
            :model-value="cond.field"
            :options="fieldSelectOptions"
            placeholder="选择字段"
            searchable
            search-placeholder="查找字段"
            class="vt-cond-field"
            @update:model-value="onFieldChange(cond, $event)"
          />
          <TableViewSelect
            v-model="cond.op"
            :options="FILTER_OPS.map((o) => ({ label: o.label, value: o.value }))"
            placeholder="选择条件"
            class="vt-cond-op"
          />

          <span v-if="NO_VALUE_OPS.has(cond.op)" class="vt-novalue">无需填写</span>

          <template v-else-if="fieldKind(cond.field) === 'date'">
            <TableViewSelect
              :model-value="datePresetOf(cond)"
              :options="DATE_PRESET_OPTIONS"
              class="vt-date-preset"
              @update:model-value="onDatePresetChange(cond, $event)"
            />
            <input
              v-if="datePresetOf(cond) === 'specific'"
              :value="dateDayOf(cond)"
              type="date"
              class="vt-input vt-date-day"
              placeholder="yyyy/mm/dd"
              @input="onDateDayChange(cond, $event)"
            />
          </template>

          <TableViewSelect
            v-else-if="fieldOptions(cond.field)?.length"
            :model-value="cond.value"
            :options="optionSelectOptions(cond.field)"
            placeholder="请选择选项"
            searchable
            class="vt-cond-val"
            @update:model-value="cond.value = $event"
          />

          <input
            v-else
            v-model="cond.value"
            type="text"
            class="vt-input vt-cond-val"
            placeholder="请输入"
          />

          <button class="vt-cond-del" type="button" title="删除条件" @click="removeCondition(cond.id)">
            <AppIcon name="close" :size="14" />
          </button>
        </div>
      </div>

      <button class="vt-add-btn" type="button" @click="addCondition">
        <AppIcon name="plus" :size="14" />
        <span>添加条件</span>
      </button>

      <div class="vt-ai-bar">
        <input
          v-model="aiPrompt"
          type="text"
          :placeholder="aiBusy ? 'AI 正在识别筛选条件…' : '告诉 AI 你想看到什么'"
          :disabled="aiBusy"
          @keydown.enter.prevent="applyAiPrompt()"
        />
        <button
          class="vt-ai-icon"
          :class="{ 'is-listening': listening }"
          type="button"
          :disabled="aiBusy || !speechAvailable"
          :title="listening ? '正在聆听，点击停止' : speechAvailable ? '语音输入并转为筛选条件' : '当前浏览器不支持语音输入'"
          @click="toggleVoice"
        >
          <AppIcon name="mic" :size="15" />
        </button>
        <button
          class="vt-ai-icon vt-ai-send"
          :class="{ 'is-ready': Boolean(aiPrompt.trim()) && !aiBusy }"
          type="button"
          :disabled="aiBusy || !aiPrompt.trim()"
          title="让 AI 将描述转为筛选条件"
          @click="applyAiPrompt()"
        >
          <AppIcon name="send" :size="15" />
        </button>
      </div>
      <p v-if="aiNotice" class="vt-ai-notice" :class="{ 'is-error': aiError }">{{ aiNotice }}</p>
    </div>

    <!-- 分组面板 -->
    <div v-else-if="activeTab === 'group'" class="vt-list-panel">
      <div class="vt-panel-head">
        <div class="vt-panel-title">分组展示</div>
      </div>
      <div class="vt-option-list">
        <button
          class="vt-option"
          :class="{ active: !groupBy }"
          type="button"
          @click="pickGroup('')"
        >
          <span>不分组</span>
          <AppIcon v-if="!groupBy" name="check" :size="14" />
        </button>
        <button
          v-for="f in groupFields"
          :key="f.value"
          class="vt-option"
          :class="{ active: groupBy === f.value }"
          type="button"
          @click="pickGroup(f.value)"
        >
          <span>{{ f.label }}</span>
          <AppIcon v-if="groupBy === f.value" name="check" :size="14" />
        </button>
      </div>
    </div>

    <!-- 排序面板：默认空态，仅「+ 添加条件」；支持逐行删除与拖拽调序 -->
    <div v-else class="vt-sort-panel">
      <div class="vt-panel-head">
        <div class="vt-panel-title">设置排序条件</div>
      </div>
      <div class="vt-sort-list">
        <div
          v-for="row in sortRows"
          :key="row.id"
          :data-sort-id="row.id"
          class="vt-sort-row"
          :class="{ 'is-dragging': dragId === row.id }"
        >
          <button
            class="vt-sort-grip"
            type="button"
            title="按住拖动调整排序优先级"
            @pointerdown="startSortDrag($event, row.id)"
          >
            <AppIcon name="drag" :size="14" />
          </button>
          <TableViewSelect
            :model-value="row.field"
            :options="sortSelectOptions"
            placeholder="选择排序字段"
            searchable
            search-placeholder="查找字段"
            class="vt-sort-picker"
            @update:model-value="onSortFieldChange(row, $event)"
          />
          <div v-if="row.field" class="vt-sort-dirs">
            <button
              class="vt-dir-chip"
              :class="{ active: row.dir === 'asc' }"
              type="button"
              :title="`${sortFieldLabel(row.field)}：${dirLabels(sortFieldDef(row.field))[0]}`"
              @click="setSortDir(row, 'asc')"
            >{{ dirLabels(sortFieldDef(row.field))[0] }}</button>
            <button
              class="vt-dir-chip"
              :class="{ active: row.dir === 'desc' }"
              type="button"
              :title="`${sortFieldLabel(row.field)}：${dirLabels(sortFieldDef(row.field))[1]}`"
              @click="setSortDir(row, 'desc')"
            >{{ dirLabels(sortFieldDef(row.field))[1] }}</button>
          </div>
          <button class="vt-sort-del" type="button" title="移除该排序条件" @click="removeSortRow(row.id)">
            <AppIcon name="close" :size="14" />
          </button>
        </div>
      </div>
      <button class="vt-add-btn" type="button" @click="addSortRow">
        <AppIcon name="plus" :size="14" />
        <span>添加条件</span>
      </button>
    </div>
  </el-popover>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue";
import AppIcon from "@/components/AppIcon.vue";
import TableViewSelect, { type VtOption } from "@/components/TableViewSelect.vue";
import { api } from "@/api/client";
import {
  DATE_PRESETS,
  FILTER_OPS,
  NO_VALUE_OPS,
  decodeDateValue,
  effectiveConditions,
  emptyViewFilter,
  encodeDateValue,
  type FilterFieldDef,
  type FilterOp,
  type SortFieldDef,
  type SortRule,
  type ViewFilterCondition,
  type ViewFilterState,
} from "@/utils/viewFilter";

const groupBy = defineModel<string>("groupBy", { default: "" });
const sortRules = defineModel<SortRule[]>("sortRules", { default: () => [] });
const filterState = defineModel<ViewFilterState>("filterState", {
  default: () => emptyViewFilter(),
});

const props = defineProps<{
  groupFields: { value: string; label: string }[];
  sortFields: SortFieldDef[];
  filterFields: FilterFieldDef[];
  /** 动态枚举值：字段名 → 可选项 */
  valueOptions?: Record<string, string[]>;
  /** 传入后可额外显示「搜索」入口，并实现按字段范围查找 */
  searchFields?: { value: string; label: string; icon?: string }[];
  /** 自定义显示的入口，默认展示筛选 / 分组 / 排序 */
  tabs?: Array<"filter" | "group" | "sort">;
  /** 自定义排序按钮文案（如「按日期正序」） */
  sortLabelFormatter?: (rule: SortRule | undefined) => string;
}>();

function showTab(tab: "filter" | "group" | "sort") {
  return (props.tabs ?? ["filter", "group", "sort"]).includes(tab);
}

const emit = defineEmits<{ (e: "clear-all"): void }>();

const searchText = defineModel<string>("searchText", { default: "" });
const searchSelected = defineModel<string[]>("searchSelected", { default: () => [] });

type Tab = "filter" | "group" | "sort";
const toolbarRef = ref<HTMLElement | null>(null);
const popoverVisible = ref(false);
const activeTab = ref<Tab>("filter");
const inlineSearchRef = ref<HTMLElement | null>(null);
const searchInputRef = ref<HTMLInputElement | null>(null);
const searchFocused = ref(false);
const searchOpen = ref(false);
const fieldsVisible = ref(false);
const fieldQuery = ref("");
const aiPrompt = ref("");
const aiBusy = ref(false);
const aiNotice = ref("");
const aiError = ref(false);
let noticeTimer: number | undefined;

const popoverWidth = computed(() =>
  activeTab.value === "filter" ? 600 : activeTab.value === "sort" ? 540 : 240,
);
const effectiveCount = computed(() => effectiveConditions(filterState.value).length);
const sortRuleCount = computed(() => sortRules.value.filter((r) => Boolean(r.field)).length);
const visibleSearchFields = computed(() => {
  const q = fieldQuery.value.trim().toLowerCase();
  const fields = props.searchFields ?? [];
  return q ? fields.filter((f) => f.label.toLowerCase().includes(q)) : fields;
});
const allVisibleSelected = computed(
  () =>
    visibleSearchFields.value.length > 0 &&
    visibleSearchFields.value.every((f) => searchSelected.value.includes(f.value)),
);
const fieldSelectOptions = computed<VtOption[]>(() =>
  props.filterFields.map((f) => ({ label: f.label, value: f.value })),
);
const sortSelectOptions = computed<VtOption[]>(() =>
  props.sortFields.map((f) => ({
    label: f.label,
    value: f.value,
    icon: sortIcon(f),
  })),
);
const LOGIC_OPTIONS: VtOption[] = [
  { label: "所有", value: "and" },
  { label: "任一", value: "or" },
];
const DATE_PRESET_OPTIONS: VtOption[] = DATE_PRESETS.map((p) => ({ label: p.label, value: p.value }));

function toggleTab(tab: Tab) {
  if (popoverVisible.value && activeTab.value === tab) {
    popoverVisible.value = false;
    return;
  }
  activeTab.value = tab;
  popoverVisible.value = true;
  if (tab === "filter" && !filterState.value.conditions.length) addCondition();
}

function openSearch() {
  popoverVisible.value = false;
  fieldsVisible.value = false;
  searchOpen.value = true;
  void nextTick(() => searchInputRef.value?.focus());
}

function toggleAllFields() {
  const visible = visibleSearchFields.value.map((f) => f.value);
  if (allVisibleSelected.value) {
    searchSelected.value = searchSelected.value.filter((v) => !visible.includes(v));
  } else {
    searchSelected.value = Array.from(new Set([...searchSelected.value, ...visible]));
  }
}

function toggleSearchField(value: string) {
  searchSelected.value = searchSelected.value.includes(value)
    ? searchSelected.value.filter((v) => v !== value)
    : [...searchSelected.value, value];
}

function onDocMouseDown(e: MouseEvent) {
  const target = e.target as Node;
  const path = e.composedPath();
  const inToolbar = Boolean(toolbarRef.value?.contains(target));
  const inFieldsPopper = path.some(
    (node) => node instanceof Element && node.classList?.contains("view-fields-popper"),
  );
  if (fieldsVisible.value && !inToolbar && !inFieldsPopper) {
    fieldsVisible.value = false;
  }
  if (searchOpen.value && !inToolbar && !inFieldsPopper && !searchText.value.trim()) {
    searchOpen.value = false;
  }
  if (!popoverVisible.value) return;
  if (inToolbar) return;
  const insidePopper = path.some(
    (node) => node instanceof Element && node.classList?.contains("view-toolbar-popper"),
  );
  if (insidePopper) return;
  popoverVisible.value = false;
}

onMounted(() => document.addEventListener("mousedown", onDocMouseDown, true));
onBeforeUnmount(() => {
  document.removeEventListener("mousedown", onDocMouseDown, true);
  if (noticeTimer) window.clearTimeout(noticeTimer);
  stopVoice();
  stopSortDrag();
});

function fieldOptions(field: string): string[] | undefined {
  if (!field) return undefined;
  return props.valueOptions?.[field] ?? props.filterFields.find((f) => f.value === field)?.options;
}

function fieldKind(field: string): "text" | "date" {
  return props.filterFields.find((f) => f.value === field)?.kind ?? "text";
}

function optionSelectOptions(field: string): VtOption[] {
  return (fieldOptions(field) ?? []).map((label) => ({
    label,
    value: label,
    tone: optionTone(field, label),
  }));
}

function optionTone(field: string, label: string): VtOption["tone"] | undefined {
  if (field !== "ip_type" && field !== "application_type") return undefined;
  if (label.includes("发明")) return "blue";
  if (label.includes("实用新型")) return "amber";
  if (label.includes("外观")) return "cyan";
  return undefined;
}

function datePresetOf(cond: ViewFilterCondition): string {
  return decodeDateValue(cond.value).preset || "specific";
}

function dateDayOf(cond: ViewFilterCondition): string {
  return decodeDateValue(cond.value).day;
}

function todayIso(): string {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

function onDatePresetChange(cond: ViewFilterCondition, preset: string) {
  cond.op = "eq";
  cond.value = encodeDateValue(preset, dateDayOf(cond) || todayIso());
}

function onDateDayChange(cond: ViewFilterCondition, e: Event) {
  const day = (e.target as HTMLInputElement).value;
  cond.value = encodeDateValue("specific", day);
}

let seq = 0;
function nextId(): string {
  seq += 1;
  return `vf_${Date.now()}_${seq}`;
}

function hasOptions(field: FilterFieldDef): boolean {
  return Boolean(props.valueOptions?.[field.value]?.length || field.options?.length);
}

/** 新增条件默认不选中任何字段 */
function addCondition() {
  filterState.value.conditions.push({ id: nextId(), field: "", op: "contains", value: "" });
}

function removeCondition(id: string) {
  filterState.value.conditions = filterState.value.conditions.filter((c) => c.id !== id);
}

function onFieldChange(cond: ViewFilterCondition, field: string) {
  const def = props.filterFields.find((f) => f.value === field);
  cond.field = field;
  cond.op = def && (hasOptions(def) || def.kind === "date") ? "eq" : "contains";
  cond.value = def?.kind === "date" ? encodeDateValue("specific", todayIso()) : "";
}

function clearFilters() {
  aiPrompt.value = "";
  aiNotice.value = "";
  popoverVisible.value = false;
  // 统一交给页面重置全部筛选并重新加载列表（v-model 会同步清空本地条件）
  emit("clear-all");
}

function pickGroup(value: string) {
  groupBy.value = value;
  popoverVisible.value = false;
}

function sortIcon(f: SortFieldDef): string {
  if (f.icon) return f.icon;
  if (f.kind === "date") return "calendar";
  if (f.kind === "option") return "list";
  if (f.kind === "number") return "wallet";
  return f.value === "case_no" || f.value === "grant_no" ? "hash" : "text";
}

function sortFieldDef(field: string): SortFieldDef {
  return (
    props.sortFields.find((f) => f.value === field) ?? {
      value: field,
      label: field,
      kind: "text",
    }
  );
}

function sortFieldLabel(field: string): string {
  return sortFieldDef(field).label;
}

function dirLabels(f: SortFieldDef): [string, string] {
  if (f.kind === "date" || f.kind === "number") return ["0 → 9", "9 → 0"];
  if (f.kind === "option") return ["选项顺序", "选项倒序"];
  return ["A → Z", "Z → A"];
}

interface SortRow extends SortRule {
  id: string;
}

let sortSeq = 0;
function nextSortId(): string {
  sortSeq += 1;
  return `sr_${Date.now()}_${sortSeq}`;
}

/** 排序面板：打开时默认空态；每行独立增删，顺序即优先级 */
const sortRows = ref<SortRow[]>(
  sortRules.value.map((r) => ({ id: nextSortId(), field: r.field, dir: r.dir })),
);

watch(
  sortRules,
  (rules) => {
    const normalized = rules.filter((r) => Boolean(r.field));
    const validRows = sortRows.value.filter((r) => Boolean(r.field));
    const same =
      normalized.length === validRows.length &&
      normalized.every((r, i) => validRows[i].field === r.field && validRows[i].dir === r.dir);
    if (!same) {
      sortRows.value = [
        ...normalized.map((r) => ({ id: nextSortId(), field: r.field, dir: r.dir })),
        ...sortRows.value.filter((r) => !r.field),
      ];
    }
  },
  { deep: true },
);

function syncSortRules() {
  sortRules.value = sortRows.value
    .filter((r) => Boolean(r.field))
    .map((r) => ({ field: r.field, dir: r.dir }));
}

function addSortRow() {
  sortRows.value.push({ id: nextSortId(), field: "", dir: "asc" });
}

function removeSortRow(id: string) {
  sortRows.value = sortRows.value.filter((r) => r.id !== id);
  syncSortRules();
}

function onSortFieldChange(row: SortRow, field: string) {
  row.field = field;
  row.dir = "asc";
  syncSortRules();
}

function setSortDir(row: SortRow, dir: "asc" | "desc") {
  row.dir = dir;
  syncSortRules();
}

/* 拖拽把手排序：按住上下拖动即可调整条件优先级 */
const dragId = ref("");
let dragCleanup: (() => void) | null = null;

function startSortDrag(e: PointerEvent, id: string) {
  if (e.button !== 0) return;
  e.preventDefault();
  stopSortDrag();
  dragId.value = id;
  document.body.style.userSelect = "none";
  document.body.style.cursor = "grabbing";

  const onMove = (moveEvent: PointerEvent) => {
    if (!dragId.value) return;
    const rows = [...document.querySelectorAll<HTMLElement>(".view-toolbar-popper .vt-sort-row")];
    const from = rows.findIndex((el) => el.dataset.sortId === dragId.value);
    if (from < 0) return;
    const centers = rows.map((el) => {
      const rect = el.getBoundingClientRect();
      return rect.top + rect.height / 2;
    });
    let target = from;
    let bestDistance = Infinity;
    centers.forEach((centerY, index) => {
      const distance = Math.abs(centerY - moveEvent.clientY);
      if (distance < bestDistance) {
        bestDistance = distance;
        target = index;
      }
    });
    if (target !== from) {
      const list = [...sortRows.value];
      const [moved] = list.splice(from, 1);
      list.splice(target, 0, moved);
      sortRows.value = list;
      syncSortRules();
    }
  };
  const onUp = () => stopSortDrag();
  window.addEventListener("pointermove", onMove);
  window.addEventListener("pointerup", onUp);
  window.addEventListener("pointercancel", onUp);
  dragCleanup = () => {
    window.removeEventListener("pointermove", onMove);
    window.removeEventListener("pointerup", onUp);
    window.removeEventListener("pointercancel", onUp);
  };
}

function stopSortDrag() {
  dragCleanup?.();
  dragCleanup = null;
  dragId.value = "";
  document.body.style.userSelect = "";
  document.body.style.cursor = "";
}

function showNotice(text: string, error = false) {
  aiNotice.value = text;
  aiError.value = error;
  if (noticeTimer) window.clearTimeout(noticeTimer);
  noticeTimer = window.setTimeout(() => {
    aiNotice.value = "";
  }, 3500);
}

/** 回车 / 发送：调用后端大模型解析自然语言并应用为真实筛选条件 */
async function applyAiPrompt(overrideText?: string) {
  const text = (overrideText ?? aiPrompt.value).trim();
  if (!text || aiBusy.value) return;
  aiBusy.value = true;
  aiNotice.value = "";
  try {
    const result = await api.parseFilter({
      text,
      fields: props.filterFields.map((f) => ({
        value: f.value,
        label: f.label,
        kind: f.kind ?? "text",
        ...(fieldOptions(f.value)?.length ? { options: fieldOptions(f.value) } : {}),
      })),
      value_options: props.valueOptions ?? {},
    });
    const incoming = (result.conditions ?? [])
      .filter((c) => c && c.field && (NO_VALUE_OPS.has(c.op as FilterOp) || c.value))
      .map((c) => ({ id: nextId(), field: c.field, op: c.op as FilterOp, value: c.value }));
    if (!incoming.length) {
      showNotice("没有识别出筛选条件，可以试试「申请类型是发明专利」", true);
      return;
    }
    const blanks = filterState.value.conditions.filter((c) => !c.field);
    if (blanks.length) {
      filterState.value.conditions = filterState.value.conditions.filter((c) => c.field);
    }
    filterState.value.conditions.push(...incoming);
    if (result.logic === "or" || result.logic === "and") {
      filterState.value.logic = result.logic;
    }
    if (overrideText === undefined) aiPrompt.value = "";
    const source = result.mode === "大模型" ? "AI" : "本地解析";
    showNotice(`已添加 ${incoming.length} 个筛选条件（${source}）`);
  } catch (err) {
    showNotice(err instanceof Error ? err.message : "解析失败，请稍后重试", true);
  } finally {
    aiBusy.value = false;
  }
}

/* 语音输入：识别结果自动进入 AI 条件解析 */
interface SpeechRecognitionLike {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  onresult: ((e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
  onerror: ((e: { error?: string }) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
}
const speechCtor = computed(() => {
  const w = window as unknown as {
    SpeechRecognition?: new () => SpeechRecognitionLike;
    webkitSpeechRecognition?: new () => SpeechRecognitionLike;
  };
  return w.SpeechRecognition ?? w.webkitSpeechRecognition ?? null;
});
const speechAvailable = computed(() => Boolean(speechCtor.value));
const listening = ref(false);
let recognizer: SpeechRecognitionLike | null = null;

function stopVoice() {
  if (recognizer) {
    try {
      recognizer.onend = null;
      recognizer.stop();
    } catch {
      // 忽略已停止的识别器
    }
    recognizer = null;
  }
  listening.value = false;
}

function toggleVoice() {
  if (listening.value) {
    stopVoice();
    return;
  }
  const Ctor = speechCtor.value;
  if (!Ctor) return;
  const rec = new Ctor();
  rec.lang = "zh-CN";
  rec.continuous = false;
  rec.interimResults = false;
  rec.onresult = (e) => {
    const text = e.results?.[0]?.[0]?.transcript?.trim() ?? "";
    if (text) {
      aiPrompt.value = text;
      void applyAiPrompt(text);
    }
  };
  rec.onerror = (e) => {
    showNotice(e.error === "not-allowed" ? "请允许浏览器使用麦克风" : "语音识别失败，请重试", true);
  };
  rec.onend = () => {
    listening.value = false;
    recognizer = null;
  };
  try {
    rec.start();
    recognizer = rec;
    listening.value = true;
  } catch {
    showNotice("无法启动语音识别", true);
  }
}
</script>

<style scoped>
/* 工具条仅保留筛选 / 分组 / 排序，选中条件以绿色气泡计数 */
.view-toolbar {
  display: inline-flex;
  flex: 0 0 auto;
  align-items: center;
  gap: 2px;
}

.vt-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  height: var(--control-h);
  padding: 0 10px;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: var(--ink-2);
  font-size: var(--fs-sm);
  font-weight: 500;
  white-space: nowrap;
  cursor: pointer;
  transition: background 0.15s ease, color 0.15s ease;
}

.vt-btn:hover {
  background: #f2f3f4;
  color: var(--ink);
}

.vt-btn.is-active {
  background: #f0f1f3;
  color: var(--ink);
  font-weight: 600;
}

.vt-badge {
  display: inline-flex;
  min-width: 18px;
  height: 18px;
  align-items: center;
  justify-content: center;
  padding: 0 5px;
  border-radius: 9px;
  background: #d9f2e3;
  color: #1e7a4d;
  font-size: 11px;
  font-weight: 600;
  line-height: 1;
}

.vt-btn:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: 1px;
}

/* 弹出面板 */
.vt-filter-panel,
.vt-list-panel,
.vt-sort-panel {
  display: flex;
  flex-direction: column;
}

.vt-panel-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  min-height: 24px;
}

.vt-panel-title {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  color: var(--ink);
  font-size: 14px;
  font-weight: 600;
}

.vt-info {
  color: #9ca3a0;
  cursor: help;
}

.vt-clear-btn {
  border: 0;
  background: transparent;
  color: var(--muted-strong);
  font-size: 12px;
  cursor: pointer;
}

.vt-clear-btn:hover {
  color: var(--primary);
}

/* 逻辑行：小字 + 小下拉，不占多余空间 */
.vt-logic-row {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 10px;
  color: var(--ink-2);
  font-size: 12px;
}

.vt-logic-select {
  width: 82px;
  flex: none;
}

.vt-logic-select :deep(.vt-select-trigger) {
  height: 28px;
  padding: 0 8px;
  border-color: transparent;
  background: #f2f3f5;
  font-size: 12px;
}

.vt-cond-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-top: 10px;
}

.vt-cond-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.vt-cond-field {
  width: 136px;
  flex: none;
}

.vt-cond-op {
  width: 104px;
  flex: none;
}

.vt-date-preset {
  width: 120px;
  flex: none;
}

.vt-date-day {
  width: 152px;
  flex: none;
}

.vt-cond-val {
  min-width: 0;
  flex: 1 1 auto;
}

:deep(.vt-cond-row .vt-select-trigger),
.vt-input {
  height: 36px;
  font-size: 13px;
}

.vt-input {
  min-width: 0;
  padding: 0 10px;
  border: 1px solid #e2e4e0;
  border-radius: 8px;
  background: var(--surface);
  color: var(--ink);
  font-family: inherit;
  outline: none;
  transition: border-color 0.15s ease, box-shadow 0.15s ease;
}

.vt-input::placeholder {
  color: var(--muted-strong);
}

.vt-input:hover {
  border-color: #c6cac0;
}

.vt-input:focus {
  border-color: var(--primary);
  box-shadow: 0 0 0 3px rgba(46, 91, 69, 0.12);
}

.vt-novalue {
  flex: 1 1 auto;
  color: var(--muted-strong);
  font-size: 13px;
}

.vt-cond-del {
  display: inline-flex;
  width: 28px;
  height: 36px;
  flex: none;
  align-items: center;
  justify-content: center;
  padding: 0;
  border: 0;
  border-radius: 7px;
  background: transparent;
  color: #7c8280;
  cursor: pointer;
}

.vt-cond-del:hover {
  background: #f4f4f5;
  color: var(--ink);
}

.vt-add-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  align-self: flex-start;
  height: 28px;
  margin-top: 10px;
  padding: 0 4px;
  border: 0;
  background: transparent;
  color: var(--ink-2);
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
}

.vt-add-btn:hover {
  color: var(--primary);
}

/* AI 描述栏 */
.vt-ai-bar {
  display: flex;
  align-items: center;
  gap: 4px;
  margin: 12px -16px 0;
  padding: 6px 16px 2px;
  border-top: 1px solid #eff0ee;
}

.vt-ai-bar > input {
  flex: 1 1 auto;
  min-width: 0;
  height: 30px;
  border: 0;
  background: transparent;
  color: var(--ink);
  font-family: inherit;
  font-size: 13px;
  outline: none;
}

.vt-ai-bar > input::placeholder {
  color: #9aa0a6;
}

.vt-ai-icon {
  display: inline-flex;
  width: 28px;
  height: 28px;
  flex: none;
  align-items: center;
  justify-content: center;
  padding: 0;
  border: 0;
  border-radius: 7px;
  background: transparent;
  color: #8d9391;
  cursor: pointer;
}

.vt-ai-icon:hover:not(:disabled) {
  background: #f3f4f5;
  color: var(--ink);
}

.vt-ai-icon:disabled {
  cursor: not-allowed;
  opacity: 0.45;
}

.vt-ai-icon.is-listening {
  background: #d9f2e3;
  color: #1e7a4d;
}

.vt-ai-send.is-ready {
  color: var(--primary);
}

.vt-ai-notice {
  margin: 2px -16px -6px;
  padding: 0 16px 6px;
  color: var(--primary);
  font-size: 12px;
}

.vt-ai-notice.is-error {
  color: #c2410c;
}

/* 分组列表 */
.vt-option-list {
  display: flex;
  flex-direction: column;
  gap: 2px;
  max-height: 320px;
  overflow-y: auto;
}

.vt-option {
  display: flex;
  align-items: center;
  justify-content: space-between;
  width: 100%;
  height: 36px;
  padding: 0 10px;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: var(--ink-2);
  font-size: 13px;
  text-align: left;
  cursor: pointer;
}

.vt-option:hover,
.vt-sort-row:hover {
  background: #f5f6f7;
}

.vt-option.active,
.vt-sort-row.active {
  background: #f2f5f2;
}

.vt-option.active {
  color: var(--primary);
  font-weight: 600;
}

.vt-option.active :deep(.app-icon) {
  color: var(--primary);
}

/* 排序面板：拖拽把手 + 字段类型下拉 + 分段方向胶囊 + 删除 */
.vt-sort-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-top: 10px;
}

.vt-sort-row {
  display: flex;
  align-items: center;
  gap: 6px;
  height: 42px;
  padding: 0 4px;
  border-radius: 8px;
  color: var(--ink-2);
  transition: background 0.12s ease, box-shadow 0.12s ease;
}

.vt-sort-row.is-dragging {
  background: #f2f5f2;
  box-shadow: 0 4px 12px rgba(24, 31, 26, 0.1);
}

.vt-sort-grip {
  display: inline-flex;
  width: 18px;
  height: 36px;
  flex: none;
  align-items: center;
  justify-content: center;
  padding: 0;
  border: 0;
  background: transparent;
  color: #b6bbb8;
  cursor: grab;
  touch-action: none;
}

.vt-sort-grip:active {
  cursor: grabbing;
}

.vt-sort-grip:hover {
  color: #7a8480;
}

.vt-sort-picker {
  width: 190px;
  flex: none;
}

.vt-sort-picker :deep(.vt-select-trigger) {
  height: 36px;
}

/* 分段方向控件：外框 + 内嵌胶囊，选中项为浅蓝底蓝字 */
.vt-sort-dirs {
  display: inline-flex;
  flex: 1 1 auto;
  gap: 3px;
  min-width: 0;
  height: 36px;
  padding: 3px;
  border: 1px solid #e4e6e2;
  border-radius: 8px;
  background: var(--surface);
}

.vt-dir-chip {
  flex: 1 1 0;
  height: 28px;
  padding: 0 6px;
  border: 0;
  border-radius: 6px;
  background: transparent;
  color: var(--ink-2);
  font-size: 12px;
  white-space: nowrap;
  cursor: pointer;
  transition: background 0.15s ease, color 0.15s ease;
}

.vt-dir-chip:hover {
  background: #f3f4f5;
}

.vt-dir-chip.active {
  background: #e8f0ff;
  color: #2563eb;
  font-weight: 600;
}

.vt-sort-del {
  display: inline-flex;
  width: 28px;
  height: 36px;
  flex: none;
  align-items: center;
  justify-content: center;
  padding: 0;
  border: 0;
  background: transparent;
  color: #8d9391;
  cursor: pointer;
}

.vt-sort-del:hover {
  background: #f4f4f5;
  color: var(--ink);
}

/* 行内搜索条：点击「搜索」先展开，点击右侧「查找设置」再弹出字段范围面板 */
.vs-inline {
  flex: 0 0 240px;
  width: 240px;
}

.vs-inline-box {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  height: var(--control-h);
  padding: 0 5px 0 10px;
  border: 1.5px solid #3370ff;
  border-radius: 8px;
  background: #fff;
}

.vs-search-ico {
  flex: 0 0 auto;
  color: #8f959e;
}

.vs-search-input {
  flex: 1 1 auto;
  min-width: 0;
  border: 0;
  outline: none;
  background: transparent;
  color: #1f2329;
  font-size: 14px;
}

.vs-search-input::placeholder,
.vs-field-filter input::placeholder {
  color: #8f959e;
}

.vs-range-toggle {
  flex: 0 0 auto;
  display: grid;
  width: 28px;
  height: 28px;
  place-items: center;
  border: 0;
  border-radius: 6px;
  background: #f2f3f5;
  color: #646a73;
  cursor: pointer;
}

.vs-range-toggle:hover,
.vs-range-toggle.is-active {
  background: #e5e6eb;
  color: #1f2329;
}

.vs-range-card {
  display: flex;
  flex-direction: column;
}

.vs-range-title {
  margin: 4px 0 10px;
  color: #1f2329;
  font-size: 14px;
  font-weight: 500;
}

.vs-field-filter input {
  width: 100%;
  height: 32px;
  padding: 0 10px;
  border: 1.5px solid #3370ff;
  border-radius: 6px;
  outline: none;
  background: #fff;
  color: #1f2329;
  font-size: 14px;
}

.vs-field-row {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  height: 32px;
  padding: 0 2px;
  border: 0;
  border-radius: 6px;
  background: transparent;
  color: #1f2329;
  font-size: 14px;
  text-align: left;
  cursor: pointer;
}

.vs-field-row:hover {
  background: #f5f6f7;
}

.vs-check {
  flex: 0 0 auto;
  display: grid;
  width: 16px;
  height: 16px;
  place-items: center;
  border: 1.5px solid #c9cdd4;
  border-radius: 4px;
  background: #fff;
  color: #fff;
}

.vs-check.is-checked {
  border-color: #3370ff;
  background: #3370ff;
}

.vs-field-icon {
  flex: 0 0 auto;
  color: #8f959e;
}

.vs-field-label {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
</style>

<style>
/* el-popover Teleport 到 body，外壳需全局样式 */
.view-toolbar-popper.el-popper {
  padding: 16px !important;
  border: 1px solid #e9eae7 !important;
  border-radius: 12px !important;
  background: var(--surface) !important;
  box-shadow: 0 12px 32px rgba(24, 31, 26, 0.12), 0 2px 6px rgba(24, 31, 26, 0.04) !important;
  overflow: visible !important;
}

.view-toolbar-popper .el-popper__arrow {
  display: none !important;
}

.view-fields-popper.el-popper {
  padding: 12px 14px 16px !important;
  border: 1px solid #e5e6eb !important;
  border-radius: 8px !important;
  box-shadow: 0 6px 24px rgba(31, 35, 41, 0.14), 0 1px 4px rgba(31, 35, 41, 0.06) !important;
}

.view-fields-popper .el-popper__arrow {
  display: none !important;
}
</style>
