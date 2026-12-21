<template>
  <div class="page">
    <section class="page-head">
      <div>
        <h1 class="page-title">最近动态</h1>
        <p class="page-subtitle">
          覆盖全部案件与系统的操作记录，按时间倒序。点击带案件的动态可直达详情。
        </p>
      </div>
      <span class="tag tag-beige">共 {{ total }} 条</span>
    </section>

    <section class="card activity-card">
      <div class="filter-row">
        <div class="cat-tabs" role="tablist" aria-label="动态分类">
          <button
            v-for="tab in tabs"
            :key="tab.value"
            type="button"
            role="tab"
            class="cat-tab"
            :class="{ active: category === tab.value }"
            :aria-selected="category === tab.value"
            @click="setCategory(tab.value)"
          >
            {{ tab.label }}
            <span class="cat-count">{{ tab.count }}</span>
          </button>
        </div>

        <div class="filter-tail">
          <el-input
            v-model="keywordInput"
            class="filter-search"
            placeholder="搜索事项 / 详情 / 操作人"
            clearable
            @keyup.enter="applyFilters"
            @clear="applyFilters"
          >
            <template #prefix>
              <AppIcon name="search" :size="15" />
            </template>
          </el-input>
          <el-date-picker
            v-model="dateRange"
            class="filter-date"
            type="daterange"
            value-format="YYYY-MM-DD"
            range-separator="至"
            start-placeholder="开始日期"
            end-placeholder="结束日期"
            @change="applyFilters"
          />
          <button
            v-if="hasFilters"
            class="btn btn-ghost btn-small"
            type="button"
            @click="resetFilters"
          >
            重置
          </button>
        </div>
      </div>

      <div v-if="loading" class="state-inline" role="status">正在加载动态…</div>
      <div v-else-if="error" class="state-inline" role="alert">
        <span>动态加载失败</span>
        <button class="btn btn-ghost btn-small" type="button" @click="load">
          重试
        </button>
      </div>
      <template v-else>
        <ol v-if="groups.length" class="timeline">
          <template v-for="group in groups" :key="group.key">
            <li class="tl-day" role="presentation">{{ group.label }}</li>
            <li v-for="item in group.items" :key="item.id" class="tl-item">
              <span class="tl-rail">
                <i
                  class="tl-dot"
                  :class="`dot-${categoryClass(item.category)}`"
                ></i>
              </span>
              <component
                :is="item.asset_id ? RouterLink : 'div'"
                class="tl-content"
                :class="{ 'tl-link': !!item.asset_id }"
                :to="item.asset_id ? `/assets/${item.asset_id}` : undefined"
              >
                <div class="tl-head">
                  <span class="tl-chip" :class="categoryClass(item.category)">
                    {{ item.category }}
                  </span>
                  <span class="tl-title" :title="item.title">{{
                    item.title
                  }}</span>
                </div>
                <div class="tl-meta">
                  <span class="tl-meta-source">{{ item.source }} ·</span>
                  <span class="tl-meta-name" :title="metaName(item)">{{
                    metaName(item)
                  }}</span>
                  <span v-if="item.operator" class="tl-meta-operator"
                    >· 操作人 {{ item.operator }}</span
                  >
                </div>
                <time
                  class="tl-time"
                  :datetime="item.created_at"
                  :title="fullTime(item.created_at)"
                  >{{ clockTime(item.created_at) }}</time
                >
                <p v-if="item.detail" class="tl-detail">{{ item.detail }}</p>
              </component>
            </li>
          </template>
        </ol>
        <div v-else class="state-inline" role="status">
          <span>没有符合条件的动态</span>
          <button
            v-if="hasFilters"
            class="btn btn-ghost btn-small"
            type="button"
            @click="resetFilters"
          >
            清空筛选
          </button>
        </div>
      </template>

      <div class="pager">
        <span class="pager-info">共 {{ total }} 条</span>
        <TablePager
          :page="page"
          :page-size="pageSize"
          :total="total"
          :page-size-options="pageSizeOptions"
          @page-change="goPage"
          @size-change="onPageSizeChange"
        />
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { RouterLink } from "vue-router";
import AppIcon from "@/components/AppIcon.vue";
import TablePager from "@/components/TablePager.vue";
import { api } from "@/api/client";
import type { ActivityCategory, ActivityItem } from "@/types/ip";
import { parseServerDateTime } from "@/utils/format";

const CATEGORY_ORDER: ActivityCategory[] = ["案件", "流程", "待办", "期限", "系统"];
const pageSizeOptions = [10, 20, 50, 100];
const savedPageSize = Number(localStorage.getItem("ipc_activities_page_size"));
const pageSize = ref(pageSizeOptions.includes(savedPageSize) ? savedPageSize : 20);

const loading = ref(true);
const error = ref(false);
const items = ref<ActivityItem[]>([]);
const total = ref(0);
const page = ref(1);
const category = ref("");
const keywordInput = ref("");
const keyword = ref("");
const dateRange = ref<[string, string] | null>(null);
const counts = ref<Record<string, number>>({});

const tabs = computed(() => {
  const allCount = CATEGORY_ORDER.reduce(
    (sum, name) => sum + (counts.value[name] ?? 0),
    0,
  );
  return [
    { value: "", label: "全部", count: allCount },
    ...CATEGORY_ORDER.map((name) => ({
      value: name,
      label: name,
      count: counts.value[name] ?? 0,
    })),
  ];
});

const totalPages = computed(() => Math.max(1, Math.ceil(total.value / pageSize.value)));
const hasFilters = computed(
  () =>
    !!category.value ||
    !!keyword.value ||
    !!dateRange.value?.[0] ||
    !!dateRange.value?.[1],
);

function pad(value: number): string {
  return String(value).padStart(2, "0");
}

function parseDate(value: string): Date | null {
  return parseServerDateTime(value);
}

function fullTime(value: string): string {
  const date = parseDate(value);
  if (!date) return value;
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

function clockTime(value: string): string {
  const date = parseDate(value);
  if (!date) return "–";
  return `${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

function dayLabel(value: string): string {
  const date = parseDate(value);
  if (!date) return value.slice(0, 10);
  const weekday = ["周日", "周一", "周二", "周三", "周四", "周五", "周六"][
    date.getDay()
  ];
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${weekday}`;
}

function dayKey(value: string): string {
  const date = parseDate(value);
  if (!date) return value.slice(0, 10);
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

function categoryClass(name: ActivityCategory | string): string {
  switch (name) {
    case "案件":
      return "case";
    case "流程":
      return "flow";
    case "待办":
      return "todo";
    case "期限":
      return "due";
    default:
      return "system";
  }
}

function metaName(item: ActivityItem): string {
  return item.asset_id ? item.asset_name || "已删除案件" : "全局";
}

const groups = computed(() => {
  const result: { key: string; label: string; items: ActivityItem[] }[] = [];
  for (const item of items.value) {
    const key = dayKey(item.created_at);
    let group = result.find((entry) => entry.key === key);
    if (!group) {
      group = { key, label: dayLabel(item.created_at), items: [] };
      result.push(group);
    }
    group.items.push(item);
  }
  return result;
});

async function load() {
  loading.value = true;
  error.value = false;
  try {
    const res = await api.activities({
      category: category.value,
      keyword: keyword.value,
      date_from: dateRange.value?.[0] ?? "",
      date_to: dateRange.value?.[1] ?? "",
      page: page.value,
      page_size: pageSize.value,
    });
    items.value = res.items;
    total.value = res.total;
    counts.value = Object.fromEntries(
      res.categories.map((entry) => [entry.name, entry.count]),
    );
    // 筛选后当前页超出范围时回退到最后一页
    if (page.value > totalPages.value) {
      page.value = totalPages.value;
      await load();
    }
  } catch {
    error.value = true;
    items.value = [];
  } finally {
    loading.value = false;
  }
}

function setCategory(value: string) {
  if (category.value === value) return;
  category.value = value;
  page.value = 1;
  load();
}

function applyFilters() {
  keyword.value = keywordInput.value.trim();
  page.value = 1;
  load();
}

function resetFilters() {
  category.value = "";
  keywordInput.value = "";
  keyword.value = "";
  dateRange.value = null;
  page.value = 1;
  load();
}

function goPage(target: number) {
  if (target < 1 || target > totalPages.value || target === page.value) return;
  page.value = target;
  load();
}

function onPageSizeChange(size: number) {
  pageSize.value = size;
  localStorage.setItem("ipc_activities_page_size", String(size));
  page.value = 1;
  load();
}

onMounted(load);
</script>

<style scoped>
.activity-card {
  padding: 18px 20px 16px;
}

.filter-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px 12px;
  margin-bottom: 14px;
}

.cat-tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.cat-tab {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 30px;
  padding: 0 11px;
  border: 1px solid var(--line);
  border-radius: 999px;
  background: var(--surface);
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  cursor: pointer;
  transition: background 0.15s ease, color 0.15s ease, border-color 0.15s ease;
}

.cat-tab:hover {
  border-color: var(--primary);
  color: var(--primary);
}

.cat-tab.active {
  border-color: var(--primary);
  background: var(--primary-soft);
  color: var(--primary);
  font-weight: 600;
}

.cat-count {
  color: var(--muted-strong);
  font-variant-numeric: tabular-nums;
  font-weight: 500;
}

.cat-tab.active .cat-count {
  color: var(--primary);
}

.filter-tail {
  display: flex;
  flex: 1;
  flex-wrap: wrap;
  align-items: center;
  justify-content: flex-end;
  gap: 8px;
  margin-left: auto;
}

.filter-search {
  width: 220px;
}

.filter-date {
  width: 240px;
}

.state-inline {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  padding: 36px 0;
  color: var(--muted-strong);
  font-size: var(--fs-sm);
}

.timeline {
  display: flex;
  flex-direction: column;
  margin: 0;
  padding-left: 4px;
  list-style: none;
}

.tl-day {
  padding: 14px 0 4px 28px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  font-weight: 600;
}

.tl-day:first-child {
  padding-top: 2px;
}

.tl-item {
  display: flex;
  align-items: flex-start;
  gap: 14px;
  padding: 9px 0;
}

.tl-rail {
  position: relative;
  display: flex;
  flex: 0 0 14px;
  justify-content: center;
  align-self: stretch;
}

.tl-rail::after {
  position: absolute;
  top: 16px;
  bottom: -12px;
  left: 50%;
  width: 1px;
  background: var(--line);
  content: "";
}

.tl-item:last-child .tl-rail::after {
  display: none;
}

.tl-dot {
  width: 9px;
  height: 9px;
  margin-top: 4px;
  border: 2px solid var(--surface);
  border-radius: 50%;
  background: var(--primary);
  box-shadow: 0 0 0 2px var(--primary-soft);
}

.tl-dot.dot-case {
  background: var(--blue-ink);
  box-shadow: 0 0 0 2px var(--blue);
}

.tl-dot.dot-flow {
  background: var(--primary);
  box-shadow: 0 0 0 2px var(--primary-soft);
}

.tl-dot.dot-todo {
  background: var(--amber-ink);
  box-shadow: 0 0 0 2px var(--amber);
}

.tl-dot.dot-due {
  background: var(--violet-ink);
  box-shadow: 0 0 0 2px var(--violet);
}

.tl-dot.dot-system {
  background: var(--gray-ink);
  box-shadow: 0 0 0 2px var(--gray);
}

.tl-content {
  display: grid;
  flex: 1;
  min-width: 0;
  grid-template-areas:
    "head time"
    "meta meta"
    "detail detail";
  grid-template-columns: minmax(0, 1fr) auto;
  column-gap: 10px;
  padding: 8px 10px;
  margin: -8px -10px;
  border-radius: 10px;
  color: inherit;
  text-decoration: none;
  transition: background 0.15s ease;
}

.tl-link {
  cursor: pointer;
}

.tl-link:hover {
  background: var(--surface-soft);
}

.tl-link:hover .tl-title {
  color: var(--primary);
}

.tl-head {
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 7px;
  grid-area: head;
}

.tl-chip {
  flex: 0 0 auto;
  padding: 2px 7px;
  border-radius: 999px;
  font-size: var(--fs-xs);
  font-weight: 600;
  line-height: 1.4;
}

.tl-chip.case {
  background: var(--blue);
  color: var(--blue-ink);
}

.tl-chip.flow {
  background: var(--primary-soft);
  color: var(--primary);
}

.tl-chip.todo {
  background: var(--amber);
  color: var(--amber-ink);
}

.tl-chip.due {
  background: var(--violet);
  color: var(--violet-ink);
}

.tl-chip.system {
  background: var(--gray);
  color: var(--muted-strong);
}

.tl-title {
  overflow: hidden;
  color: var(--ink);
  font-size: var(--fs-sm);
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.tl-meta {
  display: flex;
  min-width: 0;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 4px;
  margin-top: 4px;
  grid-area: meta;
}

.tl-meta-source {
  flex: 0 0 auto;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.tl-meta-name {
  min-width: 0;
  overflow: hidden;
  color: var(--ink-2);
  font-size: var(--fs-xs);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.tl-meta-operator {
  flex: 0 0 auto;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.tl-time {
  justify-self: end;
  grid-area: time;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}

.tl-detail {
  display: -webkit-box;
  margin: 4px 0 0;
  overflow: hidden;
  grid-area: detail;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  line-height: 1.5;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 3;
}

.pager {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-top: 14px;
  padding-top: 12px;
  border-top: 1px solid var(--line);
}

.pager-info {
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  font-variant-numeric: tabular-nums;
}

@media (max-width: 900px) {
  .filter-tail {
    justify-content: flex-start;
  }

  .filter-search,
  .filter-date {
    width: 100%;
  }
}
</style>
