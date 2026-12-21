<template>
  <div class="page fees-page">
    <section class="page-head fees-head">
      <div>
        <span class="page-eyebrow">财务与合规</span>
        <h1 class="page-title">产权费用管理</h1>
        <p class="page-subtitle">按年度追踪专利年费，提前安排缴费并清晰掌握每一笔节约。</p>
      </div>
      <div class="head-actions">
        <button class="btn btn-ghost" type="button" @click="exportRows">
          <AppIcon name="download" :size="15" />
          导出清单
        </button>
        <button class="btn btn-primary" type="button" @click="openCreate">
          <AppIcon name="plus" :size="16" />
          新增费用记录
        </button>
      </div>
    </section>

    <section class="management-layout" aria-label="产权费用工作区">
      <aside class="overview-rail">
    <section class="summary-grid" aria-label="费用概览">
      <article class="summary-card summary-card-primary">
        <div class="summary-label">{{ selectedYear }} 年预计缴费</div>
        <div class="summary-value">¥{{ formatMoney(totalPayable) }}</div>
        <div class="summary-foot"><span class="status-dot"></span><span>{{ dueCount }} 笔待安排</span></div>
      </article>
      <article class="summary-card">
        <div class="summary-label">预计节约费用</div>
        <div class="summary-value green-value">¥{{ formatMoney(totalSaved) }}</div>
        <div class="summary-foot"><AppIcon name="chart" :size="14" /><span title="较原价节省 {{ savingRate }}%">省 {{ savingRate }}%</span></div>
      </article>
      <article class="summary-card">
        <div class="summary-label">本年度缴费进度</div>
        <div class="summary-value">{{ paidCount }}<span class="summary-unit">/{{ filteredRows.length }}</span></div>
        <div class="progress-track"><span class="progress-fill" :style="{ width: progressRate + '%' }"></span></div>
        <div class="summary-foot"><span>{{ progressRate }}% 已完成</span></div>
      </article>
      <article class="summary-card">
        <div class="summary-label">持续管理的专利</div>
        <div class="summary-value">{{ patentCount }}<span class="summary-unit">件</span></div>
        <div class="summary-foot"><AppIcon name="refresh" :size="14" /><span title="年费将按年度自动延展">按年自动延展</span></div>
      </article>
    </section>
    <section class="analytics-grid" aria-label="费用分析">
      <article class="chart-card">
        <div class="chart-card-head">
          <div><h2>费用类型分布</h2><p>{{ selectedYear }} 年实付构成</p></div>
          <div class="chart-head-actions">
            <span class="chart-chip">{{ filteredRows.length }} 笔</span>
            <button
              class="chart-head-toggle"
              :class="{ 'is-active': typeView === 'pie' }"
              type="button"
              :title="typeView === 'pie' ? '切换为环形图' : '切换为饼状图'"
              :aria-label="typeView === 'pie' ? '切换为环形图' : '切换为饼状图'"
              @click="typeView = typeView === 'pie' ? 'donut' : 'pie'"
            >
              <AppIcon :name="typeView === 'pie' ? 'donut' : 'pie'" :size="16" />
            </button>
          </div>
        </div>
        <div ref="typeChartRef" class="chart-canvas chart-donut"></div>
        <div class="chart-legend">
          <span v-for="item in typeDistribution" :key="item.name"><span class="chart-legend-label"><i :style="{ background: item.color }"></i>{{ item.name }}</span><b>¥{{ formatMoney(item.value) }}</b></span>
        </div>
      </article>
      <article class="chart-card status-summary-card">
        <div class="chart-card-head">
          <div><h2>计划执行情况</h2><p>当前筛选结果的处理状态</p></div>
          <button
            class="chart-head-toggle"
            :class="{ 'is-active': statusView === 'bar' }"
            type="button"
            :title="statusView === 'bar' ? '切换为状态条' : '切换为柱状图'"
            :aria-label="statusView === 'bar' ? '切换为状态条' : '切换为柱状图'"
            @click="statusView = statusView === 'bar' ? 'bars' : 'bar'"
          >
            <AppIcon :name="statusView === 'bar' ? 'list' : 'chart'" :size="16" />
          </button>
        </div>
        <div class="status-summary-total"><strong>{{ paidCount }}</strong><span>/ {{ filteredRows.length }} 笔已完成</span></div>
        <div v-if="statusView === 'bars'" class="status-bars">
          <div v-for="item in statusDistribution" :key="item.name" class="status-bar-row"><div><span>{{ item.name }}</span><b>{{ item.count }}</b></div><div class="status-bar-track"><i :class="item.className" :style="{ width: item.percent + '%' }"></i></div></div>
        </div>
        <div v-else ref="statusChartRef" class="status-bar-chart"></div>
        <p class="status-summary-note">保持状态及时更新，系统才能准确提醒即将到期的年费。</p>
      </article>
      <article class="chart-card department-summary-card">
        <div class="chart-card-head">
          <div><h2>部门费用分布</h2><p>按预计实付金额从高到低排列</p></div>
          <span class="chart-chip">{{ filteredRows.length }} 笔</span>
        </div>
        <div v-if="departmentRanking.length" class="dept-rank-list">
          <div
            v-for="(item, index) in departmentRanking"
            :key="item.name"
            class="dept-rank-row"
            :title="`${item.name}：预计实付 ¥${formatMoneyExact(item.value)}，占比 ${item.share}%`"
          >
            <div class="dept-rank-top">
              <span class="dept-rank-name" :class="{ 'is-top': index === 0 }">{{ item.name }}</span>
              <span class="dept-rank-amount" :class="{ 'is-top': index === 0 }">¥{{ formatMoney(item.value) }}</span>
            </div>
            <div class="dept-bar-track">
              <div class="dept-bar-fill" :class="{ 'is-top': index === 0 }" :style="{ width: item.percent + '%' }"></div>
            </div>
          </div>
        </div>
        <p v-else class="dept-rank-empty">暂无符合条件的费用记录</p>
        <div class="dept-rank-foot">
          <span>共 {{ departmentRanking.length }} 个部门</span>
          <span>合计 ¥{{ formatMoney(departmentTotal) }}</span>
        </div>
      </article>
    </section>
      </aside>
      <main class="management-main">
<article class="chart-card">
        <div class="chart-card-head">
          <div><h2>缴费金额趋势</h2><p>按缴费月份查看预计实付与节约费用</p></div>
          <span class="chart-chip chart-chip-soft">{{ selectedYear }} 年实付 ¥{{ formatMoney(trendTotalPayable) }}</span>
        </div>
        <div ref="trendChartRef" class="chart-canvas chart-trend"></div>
        <div class="chart-footnote">
          <span class="chart-footnote-legend"><i class="legend-bar"></i>预计实付 <span class="legend-line legend-line-save"></span>节约费用</span>
          <span class="chart-footnote-meta">峰值 {{ trendPeakMonth.month }} · ¥{{ formatMoney(trendPeakMonth.payable) }}</span>
        </div>
      </article>

    <section ref="feeWorkspaceRef" class="fee-workspace card">
      <div class="workspace-toolbar">
        <div class="filter-tabs" role="tablist" aria-label="费用项目">
          <button
            v-for="tab in tabs"
            :key="tab"
            class="filter-tab"
            :class="{ active: activeTab === tab }"
            type="button"
            @click="activeTab = tab"
          >{{ tab }}</button>
        </div>
        <div class="toolbar-actions">
          <label class="select-wrap">
            <span>缴费年度</span>
            <select v-model="selectedYear" aria-label="缴费年度">
              <option v-for="year in years" :key="year" :value="year">{{ year }} 年</option>
            </select>
            <AppIcon name="chevron-down" :size="14" />
          </label>
          <label class="search-wrap">
            <AppIcon name="search" :size="15" />
            <input v-model="keyword" type="search" placeholder="搜索专利号或费用项目" />
          </label>
        </div>
      </div>

      <div class="iteration-callout">
        <div class="iteration-icon"><AppIcon name="refresh" :size="18" /></div>
        <div>
          <strong>年度计划管理</strong>
          <p>按现有专利清单生成下一年度待缴计划，生成后可单独调整金额、日期和备注。</p>
        </div>
        <button class="iteration-action" type="button" @click="generateNextYear">
          <AppIcon name="plus" :size="15" />
          生成 {{ nextPlanYear }} 年计划
        </button>
      </div>

      <div v-if="actionNotice" class="action-notice" role="status">
        <div class="action-notice-icon"><AppIcon name="check" :size="15" /></div>
        <div class="action-notice-copy"><strong>{{ actionNotice.title }}</strong><span>{{ actionNotice.detail }}</span></div>
        <button class="action-notice-link" type="button" @click="focusAction">查看记录</button>
        <button class="action-notice-close" type="button" aria-label="关闭提示" @click="actionNotice = null"><AppIcon name="close" :size="13" /></button>
      </div>

      <div class="table-head">
        <div>
          <h2 class="card-title">{{ selectedYear }} 年缴费计划</h2>
          <p class="card-subtitle">共 {{ filteredRows.length }} 条记录 · 最后更新于今天 09:30</p>
        </div>
        <div class="table-tools">
          <TableViewToolbar
            :tabs="['filter', 'sort']"
            :group-fields="[]"
            :filter-fields="FEE_FILTER_FIELDS"
            :sort-fields="FEE_SORT_FIELDS"
            :value-options="FEE_VALUE_OPTIONS"
            :sort-label-formatter="feeSortLabel"
            v-model:filter-state="advancedFilter"
            v-model:sort-rules="sortRules"
            @clear-all="resetAllFilters"
          />
        </div>
      </div>

      <div class="fee-table-wrap">
        <table class="fee-table">
          <thead>
            <tr>
              <th>{{ selectedYear }}年缴费日期</th>
              <th>费用项目</th>
              <th>年份</th>
              <th>原价</th>
              <th>节约费用</th>
              <th>备注</th>
              <th>状态</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in displayRows" :key="row.id" :class="{ 'is-new': newlyAddedIds.has(row.id) }" @click="clearHighlight">
              <td>
                <div class="date-cell">
                  <span class="date-main">{{ row.date }}</span>
                  <span class="date-countdown" :class="{ overdue: row.status === '已逾期' }">{{ row.status === "已缴费" ? "已完成" : row.countdown }}</span>
                </div>
              </td>
              <td>
                <div class="fee-name">
                  <span class="fee-type-icon" :class="'type-' + row.typeKey"><AppIcon :name="row.typeKey === 'patent' ? 'cases' : row.typeKey === 'software' ? 'doc' : 'tag'" :size="15" /></span>
                  <div><strong>{{ row.name }}</strong><span>{{ row.patent }}</span></div>
                </div>
              </td>
              <td><span class="year-pill">第 {{ row.year }} 年</span></td>
              <td class="money">¥{{ formatMoney(row.original) }}</td>
              <td class="money saved">¥{{ formatMoney(row.saved) }}</td>
              <td class="remark">{{ row.remark }}</td>
              <td><span class="status-pill" :class="statusClass(row.status)"><i></i>{{ row.status }}</span></td>
              <td>
                <div class="row-actions">
                  <button class="row-action" type="button" @click="openDetail(row)">详情</button>
                  <button class="row-action" type="button" @click="openEdit(row)">编辑</button>
                  <button class="row-action row-action-danger" type="button" @click="deleteRow(row)">删除</button>
                </div>
              </td>
            </tr>
            <tr v-if="!displayRows.length">
              <td colspan="8" class="empty-row">没有符合条件的费用记录</td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="table-footer">
        <span class="table-footer-left">
          <span>显示 {{ displayRows.length }} / {{ filteredRows.length }} 条记录</span>
          <span class="footer-note"><AppIcon name="info" :size="14" />金额为人民币，节约费用按当前代理方案估算</span>
        </span>
        <TablePager :page="page" :page-size="pageSize" :total="sortedRows.length" @page-change="onPageChange" @size-change="onPageSizeChange" />
      </div>
    </section>
      </main>
    </section>
    <section class="card timeline-card">
      <div class="card-head">
        <div>
          <h2 class="card-title">专利年费迭代视图</h2>
          <p class="card-subtitle">以专利为单位查看未来年度，及时发现连续缴费和金额变化。</p>
        </div>
        <span class="tag tag-green">自动生成计划</span>
      </div>
      <div class="timeline-list">
        <article v-for="patent in patentTimelines" :key="patent.number" class="timeline-item">
          <div class="timeline-patent">
            <span class="patent-avatar"><AppIcon name="calendar" :size="17" /></span>
            <div><strong>{{ patent.title }}</strong><span>{{ patent.number }} · {{ patent.department }}</span></div>
          </div>
          <div class="year-track">
            <div v-for="item in patent.years" :key="item.year" class="year-node" :class="{ current: item.year === selectedYear, done: item.status === '已缴费' }">
              <span class="node-dot"></span><span class="node-year">{{ item.year }}</span><span class="node-status">{{ item.status }}</span>
            </div>
          </div>
          <button class="timeline-view-btn" type="button" title="查看该专利的费用记录" @click="focusPatentFees(patent.number)">
            查看费用
            <AppIcon name="arrow-right" :size="14" />
          </button>
        </article>
      </div>
    </section>

    <el-dialog v-model="planDialogVisible" :title="`生成 ${nextPlanYear} 年计划`" width="560px" :close-on-click-modal="false">
      <div class="plan-dialog-copy">
        <strong>选择需要生成的专利年费</strong>
        <p>系统找到 {{ planCandidates.length }} 条可延展记录。取消勾选后，本次不会为该专利生成下一年度计划。</p>
      </div>
      <div class="plan-candidates">
        <label v-for="row in planCandidates" :key="row.id" class="plan-candidate">
          <input v-model="selectedPlanIds" type="checkbox" :value="row.id" />
          <span class="plan-check"></span>
          <span class="plan-candidate-main"><strong>{{ row.patent }}</strong><small>{{ row.name }} · 第 {{ row.year + 1 }} 年 · {{ row.date.slice(5) }} 预计缴费</small></span>
          <span class="plan-candidate-amount">¥{{ formatMoney(Math.round((row.original - row.saved) * 1.08)) }}</span>
        </label>
        <div v-if="!planCandidates.length" class="plan-empty">当前年度没有可以生成下一年度的专利年费。</div>
      </div>
      <template #footer>
        <button class="btn btn-ghost" type="button" @click="planDialogVisible = false">取消</button>
        <button class="btn btn-primary" type="button" :disabled="!selectedPlanIds.length" @click="confirmGenerateNextYear">生成 {{ selectedPlanIds.length }} 条计划</button>
      </template>
    </el-dialog>

    <el-dialog v-model="showCreate" :title="editMode ? '编辑费用记录' : '新增费用记录'" width="520px" :close-on-click-modal="false">
      <div class="create-form">
        <label><span>专利号</span><input v-model="draft.patent" placeholder="如 ZL2021 0123456.7" /></label>
        <div class="form-row"><label><span>费用项目</span><select v-model="draft.name"><option>专利年费</option><option>专利授权费</option><option>软著登记费</option><option>商标注册费</option></select></label><label><span>归属部门</span><select v-model="draft.department"><option v-for="dept in DEPARTMENTS" :key="dept" :value="dept">{{ dept }}</option></select></label></div>
        <div class="form-row"><label><span>缴费日期</span><input v-model="draft.date" type="date" /></label><label><span>年份</span><input v-model.number="draft.year" type="number" min="1" max="20" /></label></div>
        <div class="form-row"><label><span>原价</span><input v-model.number="draft.original" type="number" min="0" /></label><label><span>节约费用</span><input v-model.number="draft.saved" type="number" min="0" /></label></div>
        <label><span>状态</span><select v-model="draft.status"><option value="待缴费">待缴费</option><option value="已缴费">已缴费</option><option value="已逾期">已逾期</option></select></label>
        <label><span>备注</span><input v-model="draft.remark" placeholder="可填写代理方案或付款说明" /></label>
      </div>
      <template #footer><button class="btn btn-ghost" type="button" @click="showCreate = false">取消</button><button class="btn btn-primary" type="button" @click="saveRecord">{{ editMode ? '保存修改' : '保存记录' }}</button></template>
    </el-dialog>

    <el-dialog v-model="detailVisible" title="费用记录详情" width="460px">
      <div v-if="selectedRow" class="detail-panel">
        <div class="detail-hero"><span class="fee-type-icon type-patent"><AppIcon name="cases" :size="17" /></span><div><strong>{{ selectedRow.name }}</strong><span>{{ selectedRow.patent }}</span></div><span class="status-pill" :class="statusClass(selectedRow.status)"><i></i>{{ selectedRow.status }}</span></div>
        <dl><div><dt>{{ selectedYear }}年缴费日期</dt><dd>{{ selectedRow.date }}</dd></div><div><dt>费用年份</dt><dd>第 {{ selectedRow.year }} 年</dd></div><div><dt>原价</dt><dd>¥{{ formatMoney(selectedRow.original) }}</dd></div><div><dt>节约费用</dt><dd class="saved">¥{{ formatMoney(selectedRow.saved) }}</dd></div><div class="detail-wide"><dt>备注</dt><dd>{{ selectedRow.remark }}</dd></div></dl>
      </div>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from "vue";
import * as echarts from "echarts/core";
import { BarChart, LineChart, PieChart } from "echarts/charts";
import { GridComponent, LegendComponent, TooltipComponent } from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";
import type { ECharts } from "echarts/core";
import { ElMessage, ElMessageBox } from "element-plus";
import AppIcon from "@/components/AppIcon.vue";
import TablePager from "@/components/TablePager.vue";
import TableViewToolbar from "@/components/TableViewToolbar.vue";
import { emptyViewFilter, matchViewFilter, type FilterFieldDef, type SortFieldDef, type SortRule, type ViewFilterState } from "@/utils/viewFilter";

echarts.use([BarChart, LineChart, PieChart, GridComponent, LegendComponent, TooltipComponent, CanvasRenderer]);

type FeeStatus = "待缴费" | "已缴费" | "已逾期";
type FeeRow = {
  id: number;
  date: string;
  name: string;
  patent: string;
  department: string;
  typeKey: "patent" | "software" | "trademark";
  year: number;
  original: number;
  saved: number;
  remark: string;
  status: FeeStatus;
  countdown: string;
};
type ActionNotice = { title: string; detail: string; year: number; ids: number[] };

const DEPARTMENTS = ["产品部", "法务部", "技术部", "品牌部", "设计部", "市场部", "研发部"];
const tabs = ["全部", "专利年费", "专利授权费", "软著登记费", "商标注册费"];
const FEE_STATUSES: FeeStatus[] = ["待缴费", "已缴费", "已逾期"];
const FEE_FILTER_FIELDS: FilterFieldDef[] = [
  { value: "date", label: "缴费日期", kind: "date" },
  { value: "name", label: "费用项目", options: tabs.slice(1) },
  { value: "department", label: "归属部门", options: DEPARTMENTS },
  { value: "status", label: "状态", options: FEE_STATUSES },
  { value: "patent", label: "专利号 / 项目名" },
  { value: "original", label: "原价" },
  { value: "saved", label: "节约费用" },
  { value: "year", label: "年份" },
  { value: "remark", label: "备注" },
];
const FEE_SORT_FIELDS: SortFieldDef[] = [
  { value: "date", label: "缴费日期", kind: "date" },
  { value: "original", label: "原价", kind: "number" },
  { value: "saved", label: "节约费用", kind: "number" },
  { value: "year", label: "年份", kind: "number" },
  { value: "name", label: "费用项目", kind: "option" },
  { value: "department", label: "归属部门", kind: "option" },
  { value: "status", label: "状态", kind: "option" },
];
const FEE_VALUE_OPTIONS: Record<string, string[]> = {
  name: tabs.slice(1),
  department: DEPARTMENTS,
  status: FEE_STATUSES,
};
const DEFAULT_SORT: SortRule[] = [{ field: "date", dir: "asc" }];
function feeSortLabel(rule?: SortRule): string {
  const field = rule?.field ?? "date";
  const label = field === "date" ? "日期" : FEE_SORT_FIELDS.find((f) => f.value === field)?.label ?? field;
  return `按${label}${rule?.dir === "desc" ? "倒序" : "正序"}`;
}
const activeTab = ref("全部");
const selectedYear = ref(2026);
const keyword = ref("");
const advancedFilter = ref<ViewFilterState>(emptyViewFilter());
const sortRules = ref<SortRule[]>([...DEFAULT_SORT]);
const showCreate = ref(false);
const detailVisible = ref(false);
const selectedRow = ref<FeeRow | null>(null);
const feeWorkspaceRef = ref<HTMLElement | null>(null);
const typeChartRef = ref<HTMLDivElement | null>(null);
const trendChartRef = ref<HTMLDivElement | null>(null);
const statusChartRef = ref<HTMLDivElement | null>(null);
const statusView = ref<"bars" | "bar">("bars");
const typeView = ref<"donut" | "pie">("donut");
let typeChart: ECharts | null = null;
let trendChart: ECharts | null = null;
let statusChart: ECharts | null = null;
const nextId = ref(19);
const editMode = ref(false);
const editingId = ref<number | null>(null);
const newlyAddedIds = ref<Set<number>>(new Set());
const actionNotice = ref<ActionNotice | null>(null);
const nextPlanYear = computed(() => selectedYear.value + 1);
const planDialogVisible = ref(false);
const planCandidates = ref<FeeRow[]>([]);
const selectedPlanIds = ref<number[]>([]);

const rows = ref<FeeRow[]>([
  { id: 1, date: "2026/06/10", name: "专利年费", patent: "ZL2021 0123456.7", department: "研发部", typeKey: "patent", year: 5, original: 9000, saved: 2500, remark: "代理续费方案 A", status: "待缴费", countdown: "距缴费 18 天" },
  { id: 2, date: "2026/06/01", name: "专利年费", patent: "ZL2020 0088234.2", department: "产品部", typeKey: "patent", year: 6, original: 12000, saved: 3600, remark: "已匹配批量优惠", status: "待缴费", countdown: "距缴费 9 天" },
  { id: 3, date: "2026/05/15", name: "专利年费", patent: "ZL2019 0032109.5", department: "研发部", typeKey: "patent", year: 7, original: 15000, saved: 5000, remark: "研发部重点专利", status: "已缴费", countdown: "已完成" },
  { id: 4, date: "2026/05/05", name: "专利授权费", patent: "ZL2025 1006732.1", department: "法务部", typeKey: "patent", year: 1, original: 3200, saved: 800, remark: "授权登记一次性费用", status: "已缴费", countdown: "已完成" },
  { id: 5, date: "2026/07/20", name: "软著登记费", patent: "软著-数据引擎 V2.0", department: "技术部", typeKey: "software", year: 1, original: 1800, saved: 300, remark: "含材料整理服务", status: "待缴费", countdown: "距缴费 58 天" },
  { id: 6, date: "2026/04/18", name: "商标注册费", patent: "商标-知行云", department: "品牌部", typeKey: "trademark", year: 1, original: 3200, saved: 600, remark: "第 9 类 + 第 42 类", status: "已逾期", countdown: "请尽快处理" },
  { id: 7, date: "2026/08/12", name: "专利年费", patent: "ZL2022 0165488.9", department: "研发部", typeKey: "patent", year: 4, original: 6000, saved: 1800, remark: "自动生成的年度计划", status: "待缴费", countdown: "距缴费 81 天" },
  { id: 8, date: "2026/01/12", name: "专利年费", patent: "ZL2018 0045120.8", department: "研发部", typeKey: "patent", year: 8, original: 12000, saved: 3200, remark: "年初集中续费", status: "已缴费", countdown: "已完成" },
  { id: 9, date: "2026/02/09", name: "软著登记费", patent: "软著-智能网关 V1.5", department: "技术部", typeKey: "software", year: 1, original: 1800, saved: 200, remark: "含加急审查服务", status: "已缴费", countdown: "已完成" },
  { id: 10, date: "2026/03/16", name: "专利年费", patent: "ZL2021 0332190.4", department: "设计部", typeKey: "patent", year: 5, original: 9000, saved: 2400, remark: "代理批量方案", status: "已缴费", countdown: "已完成" },
  { id: 11, date: "2026/03/28", name: "商标注册费", patent: "商标-智检服务", department: "品牌部", typeKey: "trademark", year: 1, original: 2800, saved: 500, remark: "第 35 类 + 第 42 类", status: "已缴费", countdown: "已完成" },
  { id: 12, date: "2026/05/22", name: "专利年费", patent: "ZL2017 0067891.3", department: "研发部", typeKey: "patent", year: 9, original: 18000, saved: 6000, remark: "重点专利年费", status: "已缴费", countdown: "已完成" },
  { id: 13, date: "2026/06/24", name: "专利授权费", patent: "ZL2024 1109234.6", department: "法务部", typeKey: "patent", year: 2, original: 4600, saved: 1000, remark: "授权登记及印花税", status: "待缴费", countdown: "距缴费 32 天" },
  { id: 14, date: "2026/09/08", name: "专利年费", patent: "ZL2020 0192431.7", department: "产品部", typeKey: "patent", year: 6, original: 11000, saved: 3000, remark: "第三季度续费", status: "待缴费", countdown: "距缴费 78 天" },
  { id: 15, date: "2026/10/15", name: "专利年费", patent: "ZL2019 0118823.4", department: "研发部", typeKey: "patent", year: 7, original: 14000, saved: 4200, remark: "研发部重点专利", status: "待缴费", countdown: "距缴费 115 天" },
  { id: 16, date: "2026/10/26", name: "软著登记费", patent: "软著-风控引擎 V3.0", department: "设计部", typeKey: "software", year: 1, original: 1800, saved: 300, remark: "含材料整理服务", status: "待缴费", countdown: "距缴费 126 天" },
  { id: 17, date: "2026/11/11", name: "专利年费", patent: "ZL2022 0421908.2", department: "市场部", typeKey: "patent", year: 4, original: 7500, saved: 1800, remark: "按年度计划生成", status: "待缴费", countdown: "距缴费 142 天" },
  { id: 18, date: "2026/12/03", name: "商标注册费", patent: "商标-知行云（补充类）", department: "市场部", typeKey: "trademark", year: 1, original: 2600, saved: 400, remark: "第 9 类补充注册", status: "待缴费", countdown: "距缴费 164 天" },
]);

const years = computed(() => {
  const existingYears = rows.value.map((row) => Number(row.date.slice(0, 4)));
  return [...new Set([2026, 2027, 2028, ...existingYears])].sort((a, b) => a - b);
});

function filterRecord(row: FeeRow): Record<string, unknown> {
  return {
    date: row.date.replaceAll("/", "-"),
    name: row.name,
    department: row.department,
    status: row.status,
    patent: row.patent,
    original: row.original,
    saved: row.saved,
    year: row.year,
    remark: row.remark,
  };
}
const filteredRows = computed(() => {
  const query = keyword.value.trim().toLowerCase();
  return rows.value.filter((row) => {
    const matchTab = activeTab.value === "全部" || row.name === activeTab.value;
    const matchYear = Number(row.date.slice(0, 4)) === selectedYear.value;
    const matchQuery = !query || [row.patent, row.name, row.remark].join(" ").toLowerCase().includes(query);
    return matchTab && matchYear && matchQuery && matchViewFilter(filterRecord(row), advancedFilter.value);
  });
});

const pageSizeOptions = [10, 20, 50, 100];
const savedPageSize = Number(localStorage.getItem("ipc_fees_page_size"));
const pageSize = ref(pageSizeOptions.includes(savedPageSize) ? savedPageSize : 10);
const page = ref(1);
function sortValue(row: FeeRow, field: string): string | number {
  switch (field) {
    case "date": return row.date.replaceAll("/", "-");
    case "original": return row.original;
    case "saved": return row.saved;
    case "year": return row.year;
    case "name": return row.name;
    case "department": return row.department;
    case "status": return row.status;
    default: return "";
  }
}
const sortedRows = computed(() => {
  const rules = sortRules.value.filter((r) => r.field);
  if (!rules.length) return [...filteredRows.value];
  return [...filteredRows.value].sort((a, b) => {
    for (const rule of rules) {
      const av = sortValue(a, rule.field);
      const bv = sortValue(b, rule.field);
      if (av === "" && bv === "") continue;
      if (av === "") return 1;
      if (bv === "") return -1;
      const cmp = typeof av === "number" && typeof bv === "number"
        ? av - bv
        : String(av).localeCompare(String(bv), "zh-CN");
      if (cmp !== 0) return rule.dir === "desc" ? -cmp : cmp;
    }
    return 0;
  });
});
const totalPages = computed(() => Math.max(1, Math.ceil(sortedRows.value.length / pageSize.value)));
const displayRows = computed(() => {
  const start = (page.value - 1) * pageSize.value;
  return sortedRows.value.slice(start, start + pageSize.value);
});
function onPageChange(next: number) {
  page.value = Math.min(totalPages.value, Math.max(1, next));
}
function onPageSizeChange(size: number) {
  pageSize.value = size;
  localStorage.setItem("ipc_fees_page_size", String(size));
  page.value = 1;
}
watch(totalPages, (value) => {
  if (page.value > value) page.value = value;
});
watch([activeTab, selectedYear, keyword, advancedFilter, sortRules], () => {
  page.value = 1;
}, { deep: true });
function resetAllFilters() {
  activeTab.value = "全部";
  selectedYear.value = 2026;
  keyword.value = "";
  advancedFilter.value = emptyViewFilter();
}
const totalPayable = computed(() => filteredRows.value.filter((row) => row.status === "待缴费").reduce((sum, row) => sum + row.original - row.saved, 0));
const totalSaved = computed(() => filteredRows.value.reduce((sum, row) => sum + row.saved, 0));
const dueCount = computed(() => filteredRows.value.filter((row) => row.status === "待缴费").length);
const paidCount = computed(() => filteredRows.value.filter((row) => row.status === "已缴费").length);
const patentCount = computed(() => new Set(rows.value.filter((row) => row.typeKey === "patent").map((row) => row.patent)).size);
const savingRate = computed(() => {
  const original = filteredRows.value.reduce((sum, row) => sum + row.original, 0);
  return original ? Math.round((totalSaved.value / original) * 100) : 0;
});
const progressRate = computed(() => filteredRows.value.length ? Math.round((paidCount.value / filteredRows.value.length) * 100) : 0);
const TYPE_CHART_COLORS: Record<string, string> = { "专利年费": "#2e5b45", "专利授权费": "#6f96a8", "软著登记费": "#8574a8", "商标注册费": "#c28a53" };
const typeDistribution = computed(() => {
  const totals = new Map<string, number>();
  filteredRows.value.forEach((row) => totals.set(row.name, (totals.get(row.name) ?? 0) + row.original - row.saved));
  return [...totals.entries()].map(([name, value]) => ({ name, value, color: TYPE_CHART_COLORS[name] ?? "#94a298" })).sort((a, b) => b.value - a.value);
});
const statusDistribution = computed(() => {
  const statuses: FeeStatus[] = ["待缴费", "已缴费", "已逾期"];
  const classes: Record<FeeStatus, string> = { "待缴费": "status-bar-pending", "已缴费": "status-bar-paid", "已逾期": "status-bar-overdue" };
  return statuses.map((name) => {
    const count = filteredRows.value.filter((row) => row.status === name).length;
    return { name, count, className: classes[name], percent: filteredRows.value.length ? Math.round((count / filteredRows.value.length) * 100) : 0 };
  });
});
const departmentDistribution = computed(() => DEPARTMENTS.map((name) => ({
  name,
  value: filteredRows.value.filter((row) => row.department === name).reduce((sum, row) => sum + row.original - row.saved, 0),
})));
const departmentRanking = computed(() => {
  const items = departmentDistribution.value.sort((a, b) => b.value - a.value);
  const max = Math.max(1, ...items.map((item) => item.value));
  const total = items.reduce((sum, item) => sum + item.value, 0);
  return items.map((item) => ({
    ...item,
    percent: Math.round((item.value / max) * 100),
    share: total ? Math.round((item.value / total) * 100) : 0,
  }));
});
const departmentTotal = computed(() => departmentRanking.value.reduce((sum, item) => sum + item.value, 0));
const monthlyTrend = computed(() => {
  const totals = Array.from({ length: 12 }, (_, month) => ({ month: `${month + 1}月`, payable: 0, saved: 0 }));
  filteredRows.value.forEach((row) => {
    const month = Number(row.date.split("/")[1]) - 1;
    if (month >= 0 && month < 12) {
      totals[month].payable += row.original - row.saved;
      totals[month].saved += row.saved;
    }
  });
  return totals;
});
const trendTotalPayable = computed(() => monthlyTrend.value.reduce((sum, item) => sum + item.payable, 0));
const trendPeakMonth = computed(() => monthlyTrend.value.reduce((best, item) => (item.payable > best.payable ? item : best), monthlyTrend.value[0]));

function renderFeeCharts() {
  if (typeChartRef.value) {
    typeChart ??= echarts.init(typeChartRef.value);
    typeChart.setOption({
      animationDuration: 500,
      tooltip: { trigger: "item", confine: true, formatter: (params: { name: string; value: number; percent: number }) => `${params.name}<br/>预计实付：¥${formatMoney(params.value)}（${params.percent}%）` },
      series: [{
        type: "pie",
        radius: typeView.value === "pie" ? "70%" : ["44%", "70%"],
        center: ["50%", "50%"],
        padAngle: typeView.value === "pie" ? 0 : 2,
        avoidLabelOverlap: true,
        label: { show: false },
        itemStyle: {
          borderColor: "#fff",
          borderWidth: typeView.value === "pie" ? 1.5 : 1,
          borderRadius: typeView.value === "pie" ? 0 : 5,
        },
        emphasis: { scaleSize: 4 },
        data: typeDistribution.value.map((item) => ({ name: item.name, value: item.value, itemStyle: { color: item.color } })),
      }],
    }, true);
  }
  if (trendChartRef.value) {
    trendChart ??= echarts.init(trendChartRef.value);
    const trend = monthlyTrend.value;
    trendChart.setOption({
      animationDuration: 500,
      grid: { top: 18, right: 14, bottom: 26, left: 52 },
      tooltip: {
        trigger: "axis",
        axisPointer: { type: "shadow", shadowStyle: { color: "rgba(46,91,69,.06)" } },
        confine: true,
        formatter: (params: unknown) => {
          const list = params as { dataIndex: number }[];
          const item = trend[list?.[0]?.dataIndex ?? 0];
          if (!item) return "";
          return `<strong>${selectedYear.value} 年 ${item.month}</strong><br/>原价：¥${formatMoney(item.payable + item.saved)}<br/>预计实付：¥${formatMoney(item.payable)}<br/>节约费用：¥${formatMoney(item.saved)}`;
        },
      },
      xAxis: { type: "category", boundaryGap: true, data: trend.map((item) => item.month), axisTick: { show: false }, axisLine: { lineStyle: { color: "#e5e9e3" } }, axisLabel: { color: "#7a817a", fontSize: 11, margin: 10 } },
      yAxis: { type: "value", splitNumber: 4, axisLine: { show: false }, axisTick: { show: false }, axisLabel: { color: "#7a817a", fontSize: 10, formatter: (value: number) => (value >= 1000 ? `¥${Math.round(value / 1000)}k` : `¥${value}`) }, splitLine: { lineStyle: { color: "#eef1ed", type: "dashed" } } },
      series: [
        {
          name: "预计实付",
          type: "bar",
          barMaxWidth: 26,
          itemStyle: {
            borderRadius: [5, 5, 0, 0],
            color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: "#457a5e" },
              { offset: 1, color: "#a8c9b4" },
            ]),
          },
          emphasis: { itemStyle: { color: "#2e5b45" } },
          data: trend.map((item) => item.payable),
        },
        {
          name: "节约费用",
          type: "line",
          smooth: true,
          symbol: "circle",
          symbolSize: 6,
          lineStyle: { width: 2.5, color: "#c28a53" },
          itemStyle: { color: "#c28a53", borderColor: "#fff", borderWidth: 1.5 },
          data: trend.map((item) => item.saved),
        },
      ],
    }, true);
  }
}
function renderStatusChart() {
  if (statusView.value !== "bar" || !statusChartRef.value) return;
  if (statusChart && statusChart.getDom() !== statusChartRef.value) {
    statusChart.dispose();
    statusChart = null;
  }
  statusChart ??= echarts.init(statusChartRef.value);
  const colors: Record<FeeStatus, string> = { "待缴费": "#c28a53", "已缴费": "#2e5b45", "已逾期": "#c0504d" };
  const items = statusDistribution.value;
  statusChart.setOption({
    animationDuration: 450,
    grid: { top: 22, right: 6, bottom: 2, left: 6, containLabel: true },
    tooltip: {
      trigger: "axis",
      confine: true,
      axisPointer: { type: "shadow" },
      formatter: (params: { name: string; value: number }[]) => {
        const first = params[0];
        return first ? `${first.name}：${first.value} 笔` : "";
      },
    },
    xAxis: {
      type: "category",
      data: items.map((item) => item.name),
      axisLine: { lineStyle: { color: "#e5e9e3" } },
      axisTick: { show: false },
      axisLabel: { color: "#7a817a", fontSize: 10 },
    },
    yAxis: { type: "value", minInterval: 1, splitLine: { lineStyle: { color: "#f0f3ee" } }, axisLabel: { show: false } },
    series: [{
      type: "bar",
      barWidth: 24,
      data: items.map((item) => ({
        value: item.count,
        itemStyle: { color: colors[item.name as FeeStatus], borderRadius: [5, 5, 0, 0] },
      })),
      label: { show: true, position: "top", color: "#4b524c", fontSize: 11, fontWeight: 600 },
    }],
  }, true);
}
function resizeFeeCharts() {
  typeChart?.resize();
  trendChart?.resize();
  statusChart?.resize();
}
watch(filteredRows, () => {
  renderFeeCharts();
  renderStatusChart();
}, { deep: true });
watch(statusView, () => {
  void nextTick(renderStatusChart);
});
watch(typeView, () => {
  renderFeeCharts();
});
onMounted(() => {
  void nextTick(() => {
    renderFeeCharts();
    renderStatusChart();
  });
  window.addEventListener("resize", resizeFeeCharts);
});
onBeforeUnmount(() => {
  window.removeEventListener("resize", resizeFeeCharts);
  typeChart?.dispose();
  trendChart?.dispose();
  statusChart?.dispose();
  typeChart = null;
  trendChart = null;
  statusChart = null;
});

const patentTimelineMeta = [
  { number: "ZL2021 0123456.7", title: "一种智能检索方法及系统", department: "研发部" },
  { number: "ZL2020 0088234.2", title: "数据安全处理装置", department: "产品部" },
  { number: "ZL2019 0032109.5", title: "协同办公终端设备", department: "研发部" },
];
const patentTimelines = computed(() => patentTimelineMeta.map((patent) => ({
  ...patent,
  years: [2024, 2025, 2026, 2027, 2028].map((year) => {
    const record = rows.value.find((row) => row.patent === patent.number && Number(row.date.slice(0, 4)) === year);
    return { year, status: record?.status ?? (year < 2026 ? "已缴费" : "待生成") };
  }),
})));

function formatMoney(value: number) { return value.toLocaleString("zh-CN"); }
function formatMoneyExact(value: number) { return value.toLocaleString("zh-CN", { minimumFractionDigits: 2, maximumFractionDigits: 2 }); }
function statusClass(status: FeeStatus) { return status === "已缴费" ? "status-paid" : status === "已逾期" ? "status-overdue" : "status-pending"; }
function openDetail(row: FeeRow) { selectedRow.value = row; detailVisible.value = true; }
function exportRows() { ElMessage.success("已生成当前筛选条件下的费用清单"); }
function typeKeyFor(name: string): FeeRow["typeKey"] {
  return name === "软著登记费" ? "software" : name === "商标注册费" ? "trademark" : "patent";
}
function countdownFor(status: FeeStatus): string {
  return status === "已缴费" ? "已完成" : status === "已逾期" ? "请尽快处理" : "待安排";
}
function resetDraft() {
  Object.assign(draft, { id: null, patent: "", name: "专利年费", department: "研发部", date: "", year: 1, original: 0, saved: 0, status: "待缴费", remark: "" });
  editMode.value = false;
  editingId.value = null;
}
function openCreate() {
  resetDraft();
  showCreate.value = true;
}
function openEdit(row: FeeRow) {
  editMode.value = true;
  editingId.value = row.id;
  Object.assign(draft, {
    patent: row.patent,
    name: row.name,
    department: row.department,
    date: row.date.replaceAll("/", "-"),
    year: row.year,
    original: row.original,
    saved: row.saved,
    status: row.status,
    remark: row.remark,
  });
  showCreate.value = true;
}
async function revealRows(ids: number[], year: number) {
  selectedYear.value = year;
  activeTab.value = "全部";
  advancedFilter.value = emptyViewFilter();
  keyword.value = "";
  newlyAddedIds.value = new Set(ids);
  await nextTick();
  const targetIndex = sortedRows.value.findIndex((row) => ids.includes(row.id));
  if (targetIndex >= 0) page.value = Math.floor(targetIndex / pageSize.value) + 1;
  feeWorkspaceRef.value?.scrollIntoView({ behavior: "smooth", block: "start" });
}
async function focusAction() {
  if (!actionNotice.value) return;
  await revealRows(actionNotice.value.ids, actionNotice.value.year);
}
async function generateNextYear() {
  const sourceYear = selectedYear.value;
  const targetYear = nextPlanYear.value;
  const sourceRows = rows.value.filter((row) => row.name === "专利年费" && Number(row.date.slice(0, 4)) === sourceYear);
  const nextYearRows = sourceRows.filter((row) => !rows.value.some((candidate) => candidate.patent === row.patent && candidate.year === row.year + 1));
  if (!nextYearRows.length) {
    actionNotice.value = { title: `${targetYear} 年计划已存在`, detail: "没有新的专利年费需要生成，当前列表已切换到该年度。", year: targetYear, ids: [] };
    void revealRows([], targetYear);
    ElMessage.info("该年度计划已存在，无需重复生成");
    return;
  }
  planCandidates.value = nextYearRows;
  selectedPlanIds.value = nextYearRows.map((row) => row.id);
  planDialogVisible.value = true;
}
function confirmGenerateNextYear() {
  const targetYear = nextPlanYear.value;
  const selectedRows = planCandidates.value.filter((row) => selectedPlanIds.value.includes(row.id));
  const createdIds: number[] = [];
  selectedRows.forEach((row) => {
    const [, month, day] = row.date.split("/");
    const id = nextId.value++;
    createdIds.push(id);
    rows.value.push({
      ...row,
      id,
      date: `${targetYear}/${month}/${day}`,
      year: row.year + 1,
      original: Math.round(row.original * 1.08),
      saved: Math.round(row.saved * 1.05),
      remark: "系统自动生成的下一年度计划",
      status: "待缴费",
      countdown: "待安排",
    });
  });
  planDialogVisible.value = false;
  selectedYear.value = targetYear;
  if (createdIds.length) {
    actionNotice.value = { title: `已生成 ${createdIds.length} 条 ${targetYear} 年计划`, detail: "新计划已切换到当前列表，点击任意高亮记录即可取消定位提示。", year: targetYear, ids: createdIds };
    void revealRows(createdIds, targetYear);
    ElMessage.success("年度计划已生成");
  } else {
    actionNotice.value = { title: `${targetYear} 年计划已存在`, detail: "没有新增记录，当前列表已切换到该年度。", year: targetYear, ids: [] };
    void revealRows([], targetYear);
    ElMessage.info("该年度计划已存在");
  }
}
function clearHighlight() {
  if (newlyAddedIds.value.size) newlyAddedIds.value = new Set();
}
async function focusPatentFees(patentNumber: string) {
  activeTab.value = "全部";
  advancedFilter.value = emptyViewFilter();
  selectedYear.value = 2026;
  keyword.value = patentNumber;
  await nextTick();
  feeWorkspaceRef.value?.scrollIntoView({ behavior: "smooth", block: "start" });
}
function saveRecord() {
  const date = draft.date || "2026-09-01";
  const normalizedDate = date.replaceAll("-", "/");
  const status = draft.status as FeeStatus;
  const common = { date: normalizedDate, name: draft.name, patent: draft.patent || "待补充专利号", department: draft.department, typeKey: typeKeyFor(draft.name), year: draft.year, original: draft.original, saved: draft.saved, remark: draft.remark || "手工新增记录", status, countdown: countdownFor(status) };
  if (editMode.value && editingId.value !== null) {
    const index = rows.value.findIndex((row) => row.id === editingId.value);
    if (index !== -1) rows.value[index] = { ...rows.value[index], id: editingId.value, ...common };
    newlyAddedIds.value = new Set([editingId.value]);
    actionNotice.value = { title: "费用记录已更新", detail: "已保留在当前年度列表中，并以绿色高亮显示。", year: Number(normalizedDate.slice(0, 4)), ids: [editingId.value] };
    showCreate.value = false;
    void revealRows([editingId.value], Number(normalizedDate.slice(0, 4)));
    ElMessage.success("费用记录已更新");
  } else {
    const id = nextId.value++;
    rows.value.push({ id, ...common });
    const year = Number(normalizedDate.slice(0, 4));
    actionNotice.value = { title: "费用记录已新增", detail: "已切换到记录所在年度，并以绿色高亮显示。", year, ids: [id] };
    showCreate.value = false;
    void revealRows([id], year);
    ElMessage.success("费用记录已新增");
  }
  resetDraft();
}
async function deleteRow(row: FeeRow) {
  try {
    await ElMessageBox.confirm(`删除后将无法在当前列表中恢复“${row.name} · ${row.patent}”，确定继续吗？`, "删除费用记录", { type: "warning", confirmButtonText: "确认删除", cancelButtonText: "取消" });
  } catch {
    return;
  }
  rows.value = rows.value.filter((item) => item.id !== row.id);
  if (selectedRow.value?.id === row.id) detailVisible.value = false;
  actionNotice.value = { title: "费用记录已删除", detail: `${row.name} · ${row.patent} 已从费用计划中移除。`, year: selectedYear.value, ids: [] };
  ElMessage.success("费用记录已删除");
}

const draft = reactive({ id: null as number | null, patent: "", name: "专利年费", department: "研发部", date: "", year: 1, original: 0, saved: 0, status: "待缴费" as FeeStatus, remark: "" });
</script>

<style scoped>
.fees-page { gap: 18px; --fees-top-h: 258px; }
.fees-head { align-items: center; }
.head-actions { display: flex; gap: 10px; }
.management-layout { display: grid; grid-template-columns: 248px minmax(0, 1fr); align-items: start; gap: 16px; }
.overview-rail { display: flex; flex-direction: column; gap: 14px; min-width: 0; }
.management-main { display: flex; min-width: 0; flex-direction: column; gap: 14px; }
.summary-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px; }
.summary-card { min-height: 142px; padding: 20px; border: 1px solid var(--line); border-radius: var(--radius); background: var(--surface); box-shadow: var(--shadow); }
.overview-rail .summary-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); grid-template-rows: repeat(2, minmax(0, 1fr)); height: var(--fees-top-h); gap: 10px; }
.overview-rail .summary-card { min-height: 0; min-width: 0; height: 100%; overflow: hidden; padding: 13px; border-radius: 14px; }
.overview-rail .summary-label { font-size: var(--fs-xs); white-space: nowrap; }
.overview-rail .summary-value { margin-top: 7px; font-size: 22px; letter-spacing: -.6px; font-variant-numeric: tabular-nums; }
.overview-rail .summary-unit { font-size: var(--fs-xs); }
.overview-rail .progress-track { margin-top: 9px; }
.overview-rail .summary-foot { margin-top: 9px; }
.summary-card-primary { border-color: #cfe2d5; background: linear-gradient(135deg, #f3faf5 0%, #fff 80%); }
.summary-label { color: var(--muted-strong); font-size: var(--fs-xs); }
.summary-value { margin-top: 10px; color: var(--ink); font-size: var(--fs-3xl); font-weight: 750; letter-spacing: -.5px; line-height: 1; }
.green-value { color: var(--primary); }
.summary-unit { margin-left: 4px; color: var(--muted-strong); font-size: var(--fs-sm); font-weight: 500; }
.summary-foot { display: flex; align-items: center; gap: 6px; margin-top: 16px; color: var(--muted-strong); font-size: var(--fs-2xs); }
.summary-foot > svg { flex: none; }
.summary-foot > span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.status-dot { width: 7px; height: 7px; border-radius: 50%; background: #d99a45; }
.progress-track { height: 5px; margin-top: 18px; overflow: hidden; border-radius: 99px; background: #e8ece5; }
.progress-fill { display: block; height: 100%; border-radius: inherit; background: var(--primary); }
.analytics-grid { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.25fr) minmax(230px, .72fr); gap: 14px; }
.chart-card { min-width: 0; padding: 18px 18px 14px; border: 1px solid var(--line); border-radius: var(--radius); background: var(--surface); box-shadow: var(--shadow); }
.chart-card-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 10px; }
.chart-card-head h2 { color: var(--ink); font-size: var(--fs-md); font-weight: 700; line-height: 1.35; }
.chart-card-head p { margin-top: 4px; color: var(--muted-strong); font-size: var(--fs-2xs); }
.chart-head-actions { display: flex; flex: none; align-items: center; gap: 6px; }
.chart-chip { flex: none; padding: 3px 9px; border-radius: 99px; background: var(--primary-soft); color: var(--primary); font-size: var(--fs-2xs); font-weight: 650; }
.chart-chip-soft { background: #f3f0e7; color: #906f36; }
.chart-head-toggle { display: grid; flex: none; width: 28px; height: 28px; padding: 0; border: 1px solid transparent; border-radius: 7px; background: transparent; color: var(--muted-strong); cursor: pointer; place-items: center; transition: background .16s ease, border-color .16s ease, color .16s ease; }
.chart-head-toggle:hover { border-color: #d8e6db; background: var(--primary-soft); color: var(--primary); }
.chart-head-toggle.is-active { border-color: #cfe2d5; background: var(--primary-soft); color: var(--primary); }
.chart-head-toggle:focus-visible { outline: 2px solid var(--primary); outline-offset: 2px; }
.chart-canvas { width: 100%; }
.chart-donut { height: 168px; }
.chart-trend { height: 168px; margin-top: 4px; }
.chart-legend { display: flex; flex-wrap: wrap; gap: 7px 12px; min-height: 34px; color: var(--muted-strong); font-size: var(--fs-2xs); }
.chart-legend > span { display: inline-flex; align-items: center; justify-content: space-between; gap: 8px; }
.chart-legend-label { display: inline-flex; align-items: center; gap: 6px; min-width: 0; }
.chart-legend i { flex: none; width: 7px; height: 7px; border-radius: 50%; }
.chart-legend b { color: var(--ink-2); font-weight: 650; font-variant-numeric: tabular-nums; white-space: nowrap; }
.chart-footnote { display: flex; align-items: center; justify-content: space-between; gap: 10px; color: var(--muted-strong); font-size: var(--fs-2xs); }
.chart-footnote-legend { display: inline-flex; align-items: center; gap: 6px; }
.legend-bar { width: 9px; height: 9px; border-radius: 2px; background: linear-gradient(180deg, #457a5e, #a8c9b4); }
.legend-line { width: 16px; height: 2px; margin-left: 5px; border-radius: 2px; }
.legend-line-primary { background: var(--primary); }
.legend-line-save { background: #c28a53; }
.chart-footnote-meta { color: var(--muted); font-variant-numeric: tabular-nums; white-space: nowrap; }
.status-summary-total { display: flex; align-items: baseline; gap: 5px; margin-top: 22px; color: var(--muted-strong); }
.status-summary-total strong { color: var(--primary); font-size: var(--fs-3xl); line-height: 1; }
.status-summary-total span { font-size: var(--fs-xs); }
.status-bars { display: flex; flex-direction: column; gap: 15px; margin-top: 21px; }
.status-bar-row > div:first-child { display: flex; justify-content: space-between; color: var(--ink-2); font-size: var(--fs-xs); }
.status-bar-row b { color: var(--muted-strong); font-weight: 500; }
.status-bar-track { height: 6px; margin-top: 6px; overflow: hidden; border-radius: 99px; background: #edf0ec; }
.status-bar-track i { display: block; height: 100%; min-width: 3px; border-radius: inherit; }
.status-bar-pending { background: #c28a53; }
.status-bar-paid { background: var(--primary); }
.status-bar-overdue { background: var(--red-ink); }
.status-bar-chart { height: 150px; margin-top: 12px; }
.status-summary-note { margin-top: 20px; padding-top: 12px; border-top: 1px solid var(--line-soft); color: var(--muted-strong); font-size: var(--fs-2xs); line-height: 1.5; }
.department-summary-card .chart-card-head { align-items: flex-start; }
.dept-rank-list { display: flex; flex-direction: column; gap: 11px; margin-top: 14px; }
.dept-rank-row { display: flex; flex-direction: column; gap: 5px; }
.dept-rank-top { display: flex; align-items: baseline; justify-content: space-between; gap: 8px; }
.dept-rank-name { color: var(--ink-2); font-size: var(--fs-xs); font-weight: 500; }
.dept-rank-name.is-top { color: var(--ink); font-weight: 650; }
.dept-rank-amount { color: var(--ink); font-size: var(--fs-xs); font-weight: 600; font-variant-numeric: tabular-nums; white-space: nowrap; }
.dept-rank-amount.is-top { color: var(--primary); font-weight: 700; }
.dept-bar-track { height: 6px; border-radius: 999px; background: var(--primary-soft); overflow: hidden; }
.dept-bar-fill { height: 100%; border-radius: 999px; background: var(--primary); opacity: .78; transition: width .3s ease, opacity .15s ease; }
.dept-bar-fill.is-top { background: var(--primary-dark); opacity: 1; }
.dept-rank-row:hover .dept-bar-fill { opacity: 1; }
.dept-rank-empty { margin: 26px 0; color: var(--muted-strong); font-size: var(--fs-xs); text-align: center; }
.dept-rank-foot { display: flex; align-items: center; justify-content: space-between; margin-top: 14px; padding-top: 10px; border-top: 1px solid var(--line-soft); color: var(--muted-strong); font-size: var(--fs-2xs); font-variant-numeric: tabular-nums; }
.overview-rail .analytics-grid { display: flex; flex-direction: column; gap: 14px; }
.overview-rail .summary-foot { gap: 4px; font-size: var(--fs-2xs); white-space: nowrap; }
.management-main > .chart-card { display: flex; height: var(--fees-top-h); flex-direction: column; }
.management-main > .chart-card .chart-trend { flex: 1; height: auto; min-height: 0; }
.overview-rail .chart-card { padding: 14px; border-radius: 14px; }
.overview-rail .chart-card-head h2 { font-size: var(--fs-sm); }
.overview-rail .chart-card-head p { font-size: 10px; }
.overview-rail .chart-donut { height: 148px; margin: 4px 0 8px; }
.overview-rail .chart-legend { display: grid; gap: 7px; }
.overview-rail .chart-legend > span { justify-content: space-between; }
.overview-rail .status-summary-total { margin-top: 15px; }
.overview-rail .status-summary-total strong { font-size: var(--fs-2xl); }
.overview-rail .status-bars { gap: 11px; margin-top: 15px; }
.overview-rail .status-bar-chart { height: 146px; margin-top: 10px; }
.overview-rail .status-summary-note { margin-top: 14px; }
.management-main > .fee-workspace { width: 100%; }
.fee-workspace { padding: 0; overflow: hidden; }
.workspace-toolbar { display: flex; justify-content: space-between; gap: 16px; padding: 16px 22px; border-bottom: 1px solid var(--line); }
.filter-tabs { display: flex; flex-wrap: wrap; gap: 4px; }
.filter-tab { height: 34px; padding: 0 12px; border: 0; border-radius: 8px; background: transparent; color: var(--muted-strong); cursor: pointer; font-size: var(--fs-xs); transition: background .16s ease, color .16s ease; }
.filter-tab:hover { background: var(--surface-soft); color: var(--ink); }
.filter-tab.active { background: var(--primary-soft); color: var(--primary); font-weight: 650; }
.toolbar-actions { display: flex; gap: 10px; }
.select-wrap, .search-wrap { display: flex; align-items: center; gap: 8px; min-height: 34px; padding: 0 10px; border: 1px solid var(--line); border-radius: 8px; background: var(--surface); color: var(--muted-strong); font-size: var(--fs-xs); }
.select-wrap { position: relative; }
.select-wrap select { padding: 0 14px 0 0; border: 0; outline: 0; appearance: none; background: transparent; color: var(--ink-2); font: inherit; cursor: pointer; }
.select-wrap svg { pointer-events: none; }
.search-wrap input { width: 168px; border: 0; outline: 0; color: var(--ink); font: inherit; }
.search-wrap input::placeholder { color: var(--muted); }
.iteration-callout { display: flex; align-items: center; gap: 12px; margin: 16px 22px 4px; padding: 12px 14px; border: 1px solid #d8e9dc; border-radius: 10px; background: #f4faf5; }
.iteration-icon { display: grid; flex: none; width: 30px; height: 30px; border-radius: 8px; background: var(--primary-soft); color: var(--primary); place-items: center; }
.iteration-callout strong { color: var(--ink); font-size: var(--fs-sm); }
.iteration-callout p { margin-top: 2px; color: var(--muted-strong); font-size: var(--fs-xs); }
.iteration-action { display: inline-flex; align-items: center; justify-content: center; gap: 6px; min-height: 34px; margin-left: auto; padding: 0 12px; border: 1px solid #b9d6c1; border-radius: 8px; background: var(--surface); color: var(--primary); cursor: pointer; font: inherit; font-size: var(--fs-xs); font-weight: 650; white-space: nowrap; transition: background .16s ease, border-color .16s ease, box-shadow .16s ease; }
.iteration-action:hover { border-color: var(--primary); background: var(--primary-soft); box-shadow: 0 2px 6px rgba(46, 91, 69, .1); }
.iteration-action:focus-visible, .timeline-view-btn:focus-visible { outline: 2px solid var(--primary); outline-offset: 2px; }
.action-notice { display: flex; align-items: center; gap: 10px; margin: 12px 22px 0; padding: 10px 12px; border: 1px solid #cfe3d3; border-radius: 10px; background: #f5fbf6; }
.action-notice-icon { display: grid; flex: none; width: 25px; height: 25px; border-radius: 50%; background: var(--primary); color: #fff; place-items: center; }
.action-notice-copy { display: flex; min-width: 0; flex: 1; flex-direction: column; gap: 1px; }
.action-notice-copy strong { color: var(--ink); font-size: var(--fs-xs); }
.action-notice-copy span { overflow: hidden; color: var(--muted-strong); font-size: var(--fs-2xs); text-overflow: ellipsis; white-space: nowrap; }
.action-notice-link { flex: none; padding: 3px 7px; border: 0; border-radius: 6px; background: transparent; color: var(--primary); cursor: pointer; font: inherit; font-size: var(--fs-2xs); font-weight: 650; }
.action-notice-link:hover { background: var(--primary-soft); }
.action-notice-close { display: grid; flex: none; width: 24px; height: 24px; padding: 0; border: 0; border-radius: 6px; background: transparent; color: var(--muted-strong); cursor: pointer; place-items: center; }
.action-notice-close:hover { background: #e5f0e7; color: var(--ink); }
.table-head { display: flex; align-items: flex-end; justify-content: space-between; gap: 12px; padding: 22px 22px 14px; }
.table-head .card-title { font-size: var(--fs-lg); }
.table-tools { display: flex; gap: 6px; }
.tool-button { display: inline-flex; align-items: center; gap: 5px; height: 32px; padding: 0 9px; border: 1px solid transparent; border-radius: 8px; background: transparent; color: var(--muted-strong); cursor: pointer; font-size: var(--fs-xs); transition: background .16s ease, color .16s ease, border-color .16s ease; }
.tool-button:hover, .tool-button.selected { background: var(--primary-soft); color: var(--primary); }
.fee-table-wrap { overflow-x: auto; padding: 0 18px; }
.fee-table { width: 100%; min-width: 820px; border-collapse: collapse; }
.fee-table th { padding: 10px 8px; border-bottom: 1px solid var(--line); color: var(--muted-strong); font-size: var(--fs-2xs); font-weight: 600; text-align: left; white-space: nowrap; }
.fee-table td { padding: 14px 8px; border-bottom: 1px solid var(--line-soft); color: var(--ink-2); font-size: var(--fs-xs); vertical-align: middle; }
.fee-table th:first-child, .fee-table td:first-child { padding-left: 12px; }
.fee-table th:last-child, .fee-table td:last-child { padding-right: 6px; }
.fee-table tbody tr:hover { background: #fcfdfb; }
.fee-table tbody tr.is-new { background: #f2faf3; box-shadow: inset 3px 0 0 var(--primary); }
.fee-table tbody tr.is-new:hover { background: #eaf6ed; }
.date-cell, .fee-name, .detail-hero { display: flex; align-items: center; gap: 9px; }
.date-cell { align-items: flex-start; flex-direction: column; gap: 2px; }
.date-main { color: var(--ink); font-variant-numeric: tabular-nums; }
.date-countdown { color: #a5763a; font-size: var(--fs-2xs); }
.date-countdown.overdue { color: var(--red-ink); }
.fee-name { min-width: 160px; }
.fee-name > div, .detail-hero > div { display: flex; flex-direction: column; gap: 1px; }
.fee-name strong, .detail-hero strong { color: var(--ink); font-weight: 600; }
.fee-name span:not(.fee-type-icon), .detail-hero span:not(.fee-type-icon):not(.status-pill) { color: var(--muted-strong); font-size: var(--fs-2xs); }
.fee-type-icon { display: grid; flex: none; width: 30px; height: 30px; border-radius: 8px; place-items: center; }
.type-patent { background: #e7f0fb; color: #3a6e9e; }
.type-software { background: #f0ebfa; color: #6650a8; }
.type-trademark { background: #fbefdf; color: #a46d2e; }
.year-pill { color: var(--ink-2); white-space: nowrap; }
.money { color: var(--ink); font-variant-numeric: tabular-nums; white-space: nowrap; }
.money.saved, .saved { color: var(--primary); font-weight: 600; }
.remark { max-width: 130px; overflow: hidden; color: var(--muted-strong); text-overflow: ellipsis; white-space: nowrap; }
.status-pill { display: inline-flex; align-items: center; gap: 5px; padding: 4px 8px; border-radius: 99px; font-size: var(--fs-2xs); white-space: nowrap; }
.status-pill i { width: 5px; height: 5px; border-radius: 50%; background: currentColor; }
.status-pending { background: #fbf2e2; color: #9a6a2b; }
.status-paid { background: var(--green); color: var(--green-ink); }
.status-overdue { background: var(--red); color: var(--red-ink); }
.row-actions { display: inline-flex; align-items: center; gap: 4px; white-space: nowrap; }
.row-action { height: 28px; padding: 0 7px; border: 1px solid transparent; border-radius: 6px; background: transparent; color: var(--muted-strong); cursor: pointer; font: inherit; font-size: var(--fs-2xs); transition: background .16s ease, border-color .16s ease, color .16s ease; }
.row-action:hover { border-color: #cfe0d1; background: var(--primary-soft); color: var(--primary); }
.row-action-danger:hover { border-color: #eed3ce; background: var(--red); color: var(--red-ink); }
.empty-row { height: 150px; color: var(--muted-strong); text-align: center !important; }
.table-footer { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px 16px; padding: 13px 22px 16px; border-top: 1px solid var(--line); color: var(--muted-strong); font-size: var(--fs-2xs); }
.table-footer-left { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 16px; }
.footer-note { display: inline-flex; align-items: center; gap: 5px; }
.timeline-card { padding: 20px 22px; }
.timeline-list { display: flex; flex-direction: column; gap: 0; }
.timeline-item { display: grid; grid-template-columns: 250px minmax(0, 1fr) auto; align-items: center; gap: 18px; padding: 16px 0; border-top: 1px solid var(--line-soft); }
.timeline-patent { display: flex; align-items: center; gap: 10px; min-width: 0; }
.patent-avatar { display: grid; flex: none; width: 42px; height: 42px; border-radius: 12px; background: var(--primary-soft); color: var(--primary); font-size: var(--fs-xs); font-weight: 700; place-items: center; }
.timeline-patent div { display: flex; min-width: 0; flex-direction: column; gap: 1px; }
.timeline-patent strong { overflow: hidden; color: var(--ink); font-size: var(--fs-sm); text-overflow: ellipsis; white-space: nowrap; }
.timeline-patent span { color: var(--muted-strong); font-size: var(--fs-2xs); }
.year-track { display: flex; align-items: flex-start; justify-content: space-between; gap: 6px; }
.year-node { position: relative; display: flex; min-width: 64px; flex: 1; flex-direction: column; align-items: center; gap: 4px; color: var(--muted); font-size: var(--fs-2xs); }
.year-node::before { position: absolute; top: 5px; right: calc(50% + 5px); left: calc(-50% + 5px); height: 1px; background: var(--line); content: ""; }
.year-node:first-child::before { display: none; }
.node-dot { position: relative; z-index: 1; width: 11px; height: 11px; border: 2px solid var(--line); border-radius: 50%; background: var(--surface); }
.year-node.done { color: var(--green-ink); }
.year-node.done .node-dot { border-color: var(--primary); background: var(--primary); }
.year-node.current { color: var(--amber-ink); font-weight: 600; }
.year-node.current .node-dot { border-color: #d99a45; background: #fff3db; box-shadow: 0 0 0 3px #fbf2e2; }
.node-status { font-size: 10px; white-space: nowrap; }
.timeline-view-btn { display: inline-flex; align-items: center; justify-content: center; gap: 6px; min-width: 96px; height: 34px; padding: 0 12px; border: 1px solid #dce5dc; border-radius: 8px; background: var(--surface); color: var(--ink-2); cursor: pointer; font: inherit; font-size: var(--fs-xs); font-weight: 600; white-space: nowrap; transition: border-color .16s ease, background .16s ease, color .16s ease, box-shadow .16s ease; }
.timeline-view-btn svg { transition: transform .16s ease; }
.timeline-view-btn:hover { border-color: #b9d6c1; background: var(--primary-soft); color: var(--primary); box-shadow: 0 2px 6px rgba(46, 91, 69, .08); }
.timeline-view-btn:hover svg { transform: translateX(2px); }
.create-form { display: flex; flex-direction: column; gap: 14px; }
.create-form label { display: flex; flex-direction: column; gap: 5px; color: var(--ink-2); font-size: var(--fs-xs); font-weight: 600; }
.create-form input, .create-form select { width: 100%; height: 38px; padding: 0 10px; border: 1px solid var(--line); border-radius: var(--radius-input); outline: none; background: var(--surface); color: var(--ink); font: inherit; font-weight: 400; }
.create-form input:focus, .create-form select:focus { border-color: var(--primary); box-shadow: var(--focus-ring); }
.form-row { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
.detail-panel { padding: 2px 0 8px; }
.detail-hero { padding-bottom: 18px; border-bottom: 1px solid var(--line); }
.detail-hero .status-pill { margin-left: auto; }
.detail-panel dl { display: grid; grid-template-columns: 1fr 1fr; gap: 16px 20px; margin: 18px 0 0; }
.detail-panel dl div { display: flex; flex-direction: column; gap: 3px; }
.detail-panel dt { color: var(--muted-strong); font-size: var(--fs-2xs); }
.detail-panel dd { margin: 0; color: var(--ink); font-size: var(--fs-sm); }
.detail-wide { grid-column: 1 / -1; }
.plan-dialog-copy strong { color: var(--ink); font-size: var(--fs-sm); }
.plan-dialog-copy p { margin-top: 5px; color: var(--muted-strong); font-size: var(--fs-xs); line-height: 1.55; }
.plan-candidates { display: flex; flex-direction: column; gap: 7px; max-height: 300px; margin-top: 16px; overflow-y: auto; }
.plan-candidate { display: flex; align-items: center; gap: 10px; padding: 11px 12px; border: 1px solid var(--line); border-radius: 10px; background: var(--surface-soft); cursor: pointer; }
.plan-candidate:hover { border-color: #c5ddca; background: #f4faf5; }
.plan-candidate input { position: absolute; opacity: 0; pointer-events: none; }
.plan-check { display: grid; flex: none; width: 17px; height: 17px; border: 1px solid #c6cec5; border-radius: 5px; background: var(--surface); place-items: center; }
.plan-candidate input:checked + .plan-check { border-color: var(--primary); background: var(--primary); }
.plan-candidate input:checked + .plan-check::after { width: 7px; height: 4px; border-bottom: 2px solid #fff; border-left: 2px solid #fff; content: ""; transform: rotate(-45deg) translate(1px, -1px); }
.plan-candidate-main { display: flex; min-width: 0; flex: 1; flex-direction: column; gap: 2px; }
.plan-candidate-main strong { color: var(--ink); font-size: var(--fs-xs); }
.plan-candidate-main small { color: var(--muted-strong); font-size: var(--fs-2xs); }
.plan-candidate-amount { color: var(--primary); font-size: var(--fs-xs); font-weight: 650; white-space: nowrap; }
.plan-empty { padding: 28px 0; color: var(--muted-strong); font-size: var(--fs-xs); text-align: center; }
@media (max-width: 1180px) { .management-layout { grid-template-columns: 236px minmax(0, 1fr); gap: 14px; } .overview-rail .summary-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } .overview-rail .summary-card { min-height: 0; } .overview-rail .analytics-grid { display: flex; grid-template-columns: none; } .analytics-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } .status-summary-card { grid-column: 1 / -1; } .status-bars { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; } }
@media (max-width: 980px) { .fees-page { --fees-top-h: auto; } .management-layout { display: block; } .overview-rail { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); margin-bottom: 14px; } .overview-rail .summary-grid { grid-column: 1 / -1; grid-template-columns: repeat(4, minmax(0, 1fr)); grid-template-rows: auto; height: auto; } .overview-rail .summary-card { min-height: 118px; height: auto; } .overview-rail .chart-card { min-width: 0; } .management-main { display: block; } .management-main > .chart-card { height: auto; } .management-main > .chart-card .chart-trend { height: 168px; } .management-main > .fee-workspace { margin-top: 14px; } .summary-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } .workspace-toolbar { flex-direction: column; } .toolbar-actions { justify-content: space-between; } .timeline-item { grid-template-columns: 210px minmax(0, 1fr) auto; } }
@media (max-width: 680px) { .fees-head, .table-head, .table-footer { align-items: flex-start; flex-direction: column; } .head-actions { width: 100%; } .head-actions .btn { flex: 1; } .overview-rail { display: flex; } .overview-rail .summary-grid { grid-template-columns: 1fr 1fr; } .overview-rail .analytics-grid { display: flex; grid-template-columns: none; } .summary-grid { grid-template-columns: 1fr 1fr; gap: 10px; } .summary-card { min-height: 126px; padding: 14px; } .summary-value { font-size: var(--fs-2xl); } .analytics-grid { grid-template-columns: 1fr; } .status-summary-card { grid-column: auto; } .status-bars { display: flex; } .workspace-toolbar, .iteration-callout, .action-notice, .table-head, .timeline-card { padding-left: 14px; padding-right: 14px; } .iteration-callout { align-items: flex-start; flex-wrap: wrap; } .iteration-action { width: 100%; margin-left: 42px; } .action-notice { align-items: flex-start; flex-wrap: wrap; } .action-notice-copy { min-width: calc(100% - 40px); } .action-notice-link { margin-left: 35px; } .fee-table-wrap { padding: 0 14px; } .search-wrap { flex: 1; } .search-wrap input { width: 100%; } .timeline-item { grid-template-columns: 1fr auto; gap: 12px; } .year-track { grid-column: 1 / -1; grid-row: 2; } .timeline-item > .timeline-view-btn { grid-column: 2; grid-row: 1; } }
@media (max-width: 430px) { .summary-grid { grid-template-columns: 1fr; } .toolbar-actions { flex-direction: column; } .select-wrap { justify-content: space-between; } .form-row { grid-template-columns: 1fr; } }
</style>




