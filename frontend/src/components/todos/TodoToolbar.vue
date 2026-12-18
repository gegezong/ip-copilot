<template>
  <div class="toolbar">
    <div class="tool-row">
      <div class="search-box">
        <AppIcon name="search" :size="15" />
        <input
          :value="keyword"
          type="text"
          placeholder="搜索标题 / 案号 / 案件 / 负责人"
          @input="onSearch(($event.target as HTMLInputElement).value)"
        />
        <button
          v-if="keyword"
          class="search-clear"
          type="button"
          title="清除搜索"
          @click="$emit('clear-keyword')"
        >
          <AppIcon name="close" :size="12" />
        </button>
      </div>
      <button class="tool-btn" type="button" title="刷新" @click="$emit('refresh')">
        <AppIcon name="refresh" :size="15" />
      </button>
      <el-dropdown trigger="click" @command="onSort">
        <button class="tool-btn" type="button">
          <AppIcon name="sort" :size="15" />
          <span>{{ sortLabel }}</span>
          <AppIcon name="chevron-down" :size="12" />
        </button>
        <template #dropdown>
          <el-dropdown-menu>
            <el-dropdown-item command="priority">优先级优先</el-dropdown-item>
            <el-dropdown-item command="due_asc">截止日期最近</el-dropdown-item>
            <el-dropdown-item command="created_desc">最近创建</el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>
      <el-dropdown trigger="click">
        <button class="tool-btn" :class="{ applied: filterApplied }" type="button">
          <AppIcon name="filter" :size="15" />
          <span>筛选</span>
          <AppIcon name="chevron-down" :size="12" />
        </button>
        <template #dropdown>
          <div class="filter-panel">
            <section class="filter-section">
              <div class="filter-title">来源类型</div>
              <div class="opt-grid">
                <button
                  v-for="opt in sourceOptions"
                  :key="opt.value"
                  class="opt-chip"
                  :class="{ active: opt.value === activeSource }"
                  type="button"
                  @click="$emit('filter', { source_type: opt.value })"
                >
                  {{ opt.label }}<span v-if="opt.count" class="opt-count">{{ opt.count }}</span>
                </button>
              </div>
            </section>
            <section class="filter-section">
              <div class="filter-title">期限范围</div>
              <div class="opt-grid">
                <button
                  v-for="opt in dueOptions"
                  :key="opt.value"
                  class="opt-chip"
                  :class="{ active: opt.value === activeDue }"
                  type="button"
                  @click="selectDue(opt.value)"
                >
                  {{ opt.label }}
                </button>
              </div>
            </section>
            <section class="filter-section">
              <div class="filter-title">标签</div>
              <div v-if="tags.length" class="opt-grid">
                <button
                  v-for="tag in tags"
                  :key="tag.id"
                  class="opt-chip"
                  :class="{ active: activeTag === tag.name }"
                  type="button"
                  @click="selectTag(tag.name)"
                >
                  {{ tag.name }}
                </button>
              </div>
              <p v-else class="panel-empty">暂无标签，可在「管理标签」中添加</p>
            </section>
            <div class="panel-foot">
              <span>已选 {{ activeCount }} 项</span>
              <button class="foot-link" type="button" @click="$emit('reset')">清除筛选</button>
            </div>
          </div>
        </template>
      </el-dropdown>
      <button
        v-if="isAdmin"
        class="tool-btn"
        :class="{ applied: batchMode }"
        type="button"
        @click="$emit('toggle-batch')"
      >
        <AppIcon name="checkbox" :size="15" />
        <span>{{ batchMode ? "退出批量" : "批量选择" }}</span>
      </button>
      <el-dropdown v-if="batchMode && selectedIds.length" trigger="click" @command="onBatch">
        <button class="tool-btn batch-btn" type="button">
          <AppIcon name="checkbox" :size="15" />
          <span>批量（{{ selectedIds.length }}）</span>
          <AppIcon name="chevron-down" :size="12" />
        </button>
        <template #dropdown>
          <el-dropdown-menu>
            <el-dropdown-item command="complete">标记完成</el-dropdown-item>
            <el-dropdown-item command="cancel">取消事项</el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>
      <button v-if="isAdmin" class="tool-btn primary" type="button" @click="$emit('create')">
        <AppIcon name="plus" :size="15" />
        <span>新建待办</span>
      </button>
    </div>
    <div class="tag-row">
      <button
        class="tag-chip"
        :class="{ active: isAllActive }"
        type="button"
        @click="$emit('filter', { tag: '', due_range: '' })"
      >
        全部
      </button>
      <button
        class="tag-chip safe-chip"
        :class="{ active: activeDue === 'not_overdue' }"
        type="button"
        @click="selectDue('not_overdue')"
      >
        未逾期
      </button>
      <button
        class="tag-chip overdue-chip"
        :class="{ active: activeDue === 'overdue' }"
        type="button"
        @click="selectDue('overdue')"
      >
        已逾期
      </button>
      <template v-if="filterConds.length">
        <span class="chip-divider" aria-hidden="true"></span>
        <button
          v-for="cond in filterConds"
          :key="cond.key"
          class="cond-chip"
          type="button"
          :title="`点击清除「${cond.text}」`"
          @click="clearCond(cond.key)"
        >
          <span>{{ cond.text }}</span>
          <span class="cond-x" aria-hidden="true">×</span>
        </button>
      </template>
      <button class="tag-chip manage" type="button" @click="$emit('manage-tags')">
        <AppIcon name="settings" :size="12" />
        管理标签
      </button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from "vue";
import AppIcon from "@/components/AppIcon.vue";
import type { TodoFacet, TodoTag } from "@/types/todo";

const props = defineProps<{
  keyword: string;
  sort: string;
  sourceTypes: TodoFacet[];
  tags: TodoTag[];
  activeTag: string;
  activeDue: string;
  activeSource: string;
  selectedIds: number[];
  isAdmin: boolean;
  batchMode: boolean;
}>();
const emit = defineEmits<{
  (e: "search", value: string): void;
  (e: "sort", value: string): void;
  (e: "filter", patch: Record<string, string>): void;
  (e: "clear-keyword"): void;
  (e: "toggle-batch"): void;
  (e: "reset"): void;
  (e: "refresh"): void;
  (e: "create"): void;
  (e: "batch", op: string): void;
  (e: "manage-tags"): void;
}>();

const SORT_LABELS: Record<string, string> = {
  priority: "优先级优先",
  due_asc: "截止最近",
  created_desc: "最近创建",
};
const sortLabel = computed(() => SORT_LABELS[props.sort] ?? "优先级优先");

const sourceOptions = computed(() => [
  { value: "", label: "不限来源", count: 0 },
  ...props.sourceTypes.map((item) => ({
    value: item.value,
    label: item.label || item.value,
    count: item.count,
  })),
]);
const dueOptions = [
  { value: "", label: "不限期限" },
  { value: "not_overdue", label: "未逾期" },
  { value: "overdue", label: "已逾期" },
  { value: "today", label: "今天到期" },
  { value: "3days", label: "3 天内" },
  { value: "week", label: "本周内" },
];

// 标签栏是单选的：「全部 / 未逾期 / 已逾期」三者互斥，
// 只有当前生效的条件才高亮，避免出现「全部」与「已逾期」同时点亮的错觉。
const DUE_CHIPS = ["not_overdue", "overdue"];
const isAllActive = computed(() => !props.activeTag && !props.activeDue);
// 来自「筛选」下拉的条件（来源 / 标签 / 今天到期 / 3 天内 / 本周内等）不在标签栏体现，
// 在标签同一行追加可点击清除的条件小标签，让当前筛选条件一眼可见
const filterConds = computed(() => {
  const conds: { key: string; text: string }[] = [];
  if (props.keyword) {
    conds.push({ key: "keyword", text: `关键词：${props.keyword}` });
  }
  if (props.activeSource) {
    const found = props.sourceTypes.find((item) => item.value === props.activeSource);
    conds.push({ key: "source_type", text: `来源：${found?.label || props.activeSource}` });
  }
  if (props.activeTag) {
    conds.push({ key: "tag", text: `标签：${props.activeTag}` });
  }
  if (props.activeDue && !DUE_CHIPS.includes(props.activeDue)) {
    const found = dueOptions.find((item) => item.value === props.activeDue);
    conds.push({ key: "due_range", text: `期限：${found?.label || props.activeDue}` });
  }
  return conds;
});
// 筛选按钮同步提示下拉里有条件生效
const filterApplied = computed(() => filterConds.value.length > 0);
// 已生效的筛选条件数（来源 / 期限 / 标签各算 1 项），显示在面板底部
const activeCount = computed(
  () => (props.keyword ? 1 : 0) + (props.activeSource ? 1 : 0)
    + (props.activeDue ? 1 : 0) + (props.activeTag ? 1 : 0),
);

// 搜索防抖：连续输入只在停顿后发一次请求，避免每个字符都触发列表重载
let searchTimer: ReturnType<typeof setTimeout> | undefined;
function onSearch(value: string) {
  if (searchTimer) clearTimeout(searchTimer);
  searchTimer = setTimeout(() => emit("search", value), 300);
}

function clearCond(key: string) {
  if (key === "keyword") emit("clear-keyword");
  else emit("filter", { [key]: "" });
}

// 标签来自「筛选」下拉，和来源/期限下拉项一样可叠加；再点一次同一个即取消
function selectTag(name: string) {
  emit("filter", { tag: props.activeTag === name ? "" : name });
}

function selectDue(value: string) {
  emit("filter", { due_range: props.activeDue === value ? "" : value });
}

function onSort(command: string) {
  emit("sort", command);
}
function onBatch(command: string) {
  emit("batch", command);
}
</script>

<style scoped>
.toolbar {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin-bottom: 14px;
}
.tool-row {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.search-box {
  display: flex;
  flex: 1;
  min-width: 200px;
  align-items: center;
  gap: 8px;
  height: 34px;
  padding: 0 11px;
  border: 1px solid var(--line);
  border-radius: 9px;
  background: var(--surface-soft);
  color: var(--muted-strong);
}
.search-box:focus-within {
  border-color: var(--primary);
  background: var(--surface);
  box-shadow: var(--focus-ring);
}
.search-box input {
  flex: 1;
  min-width: 0;
  border: 0;
  outline: none;
  background: transparent;
  color: var(--ink);
  font-size: var(--fs-xs);
}
.search-clear {
  display: inline-flex;
  flex: none;
  align-items: center;
  justify-content: center;
  width: 18px;
  height: 18px;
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
.search-clear:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: 1px;
}
.tool-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 34px;
  padding: 0 11px;
  border: 1px solid var(--line);
  border-radius: var(--radius-input);
  background: var(--surface);
  color: var(--ink-2);
  font-size: var(--fs-xs);
  white-space: nowrap;
  cursor: pointer;
  transition:
    border-color 0.14s ease,
    color 0.14s ease,
    background-color 0.14s ease;
}
.tool-btn:hover:not(:disabled) {
  border-color: var(--primary);
  color: var(--primary);
}
.tool-btn:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: 1px;
}
.tool-btn:disabled {
  cursor: not-allowed;
  opacity: 0.5;
}
.tool-btn.primary {
  border-color: var(--primary);
  background: var(--primary);
  color: #fff;
}
.tool-btn.batch-btn {
  border-color: var(--primary);
  color: var(--primary);
}
.tool-btn.applied {
  border-color: var(--primary);
  background: var(--primary-soft);
  color: var(--primary);
}
.tag-row {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}
.tag-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  height: 26px;
  padding: 0 10px;
  border: 1px solid var(--line);
  border-radius: var(--radius-pill);
  background: var(--surface);
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
  cursor: pointer;
  transition:
    border-color 0.14s ease,
    background-color 0.14s ease,
    color 0.14s ease;
}
.tag-chip:hover:not(:disabled) {
  border-color: var(--primary);
  color: var(--primary);
}
.tag-chip:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: 1px;
}
.tag-chip:disabled {
  cursor: not-allowed;
  opacity: 0.5;
}
.tag-chip.active {
  border-color: var(--primary);
  background: var(--primary-soft);
  color: var(--primary);
  font-weight: 600;
}
.overdue-chip.active {
  border-color: var(--red-ink);
  background: var(--red);
  color: var(--red-ink);
}
.safe-chip.active {
  border-color: var(--green-ink);
  background: var(--green);
  color: var(--green-ink);
}
.chip-divider {
  width: 1px;
  height: 14px;
  margin: 0 3px;
  background: var(--line);
}
.tag-chip.manage {
  margin-left: auto;
  border-style: dashed;
}
.cond-chip {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 26px;
  padding: 0 8px 0 10px;
  border: 1px solid var(--blue-ink);
  border-radius: 999px;
  background: var(--blue);
  color: var(--blue-ink);
  font-size: var(--fs-2xs);
  font-weight: 600;
  cursor: pointer;
}
.cond-chip:hover {
  border-color: var(--red-ink);
  background: var(--red);
  color: var(--red-ink);
}
.cond-x {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 14px;
  height: 14px;
  border-radius: 50%;
  background: rgba(47, 110, 168, 0.14);
  font-size: var(--fs-2xs);
  font-weight: 400;
  line-height: 1;
}
.cond-chip:hover .cond-x {
  background: rgba(180, 84, 74, 0.16);
}
.filter-panel {
  width: 336px;
  padding: 12px 14px 10px;
  border-radius: 10px;
  background: var(--surface);
}
.filter-section + .filter-section {
  margin-top: 12px;
}
.filter-title {
  margin-bottom: 7px;
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
  font-weight: 600;
}
.opt-grid {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.opt-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  height: 26px;
  padding: 0 10px;
  border: 1px solid var(--line);
  border-radius: 999px;
  background: var(--surface);
  color: var(--ink-2);
  font-size: var(--fs-2xs);
  cursor: pointer;
  transition: border-color 0.12s, background-color 0.12s, color 0.12s;
}
.opt-chip:hover {
  border-color: var(--primary);
  color: var(--primary);
}
.opt-chip.active {
  border-color: var(--primary);
  background: var(--primary-soft);
  color: var(--primary);
  font-weight: 600;
}
.opt-count {
  color: var(--muted-strong);
  font-weight: 400;
}
.opt-chip.active .opt-count {
  color: var(--primary);
}
.panel-empty {
  margin: 0;
  padding: 2px 0;
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
}
.panel-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 12px;
  padding-top: 9px;
  border-top: 1px solid var(--line);
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
}
.foot-link {
  border: 0;
  background: transparent;
  color: var(--primary);
  font-size: var(--fs-2xs);
  font-weight: 600;
  cursor: pointer;
}
.foot-link:hover {
  text-decoration: underline;
}
</style>
