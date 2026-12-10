<template>
  <div class="page">
    <section class="page-head">
      <div>
        <h1 class="page-title">让每一份创意，稳步向前。</h1>
        <p class="page-subtitle">全局资产一目了然，重要事项尽在掌握。</p>
      </div>
      <router-link class="btn btn-primary" to="/assets/new">
        <AppIcon name="plus" :size="16" />
        新建专利案件
      </router-link>
    </section>

    <div v-if="loading" class="state-panel loading-panel" role="status" aria-live="polite">
      <div class="loading-body">
        <span class="skeleton skeleton-title"></span>
        <span class="skeleton skeleton-line"></span>
        <span class="skeleton skeleton-line short"></span>
        <span class="loading-text">正在加载…</span>
      </div>
    </div>
    <div v-else-if="error" class="state-panel" role="alert">
      <span>数据加载失败</span>
      <button class="btn btn-ghost btn-small" type="button" :disabled="loading" @click="loadOverview">
        重试
      </button>
    </div>
    <div v-else-if="!overview" class="state-panel" role="status">暂无数据</div>

    <template v-else>
    <section class="stat-grid">
      <StatCard
        v-for="(item, index) in overview?.metrics ?? []"
        :key="item.label"
        :label="item.label"
        :value="item.value"
        :hint="item.hint"
        :icon="metricIcons[index] ?? 'overview'"
      />
    </section>

    <section class="charts-row">
      <div class="card">
        <div class="card-head">
          <div>
            <h2 class="card-title">资产生命周期分布</h2>
            <p class="card-subtitle">进行中、已授权、已驳回与已失效的占比。</p>
          </div>
          <span class="tag tag-beige">共 {{ overview?.total_assets ?? 0 }} 件</span>
        </div>
        <div ref="pieRef" class="chart chart-pie"></div>
        <div class="legend">
          <span v-for="item in overview?.status_distribution ?? []" :key="item.name" class="legend-item">
            <i class="legend-dot" :style="{ background: statusColor(item.name) }"></i>
            {{ item.name }}
            <strong>{{ item.value }}</strong>
          </span>
        </div>
      </div>

      <div class="card type-card">
        <div class="card-head">
          <div>
            <h2 class="card-title">按知识产权类别</h2>
            <p class="card-subtitle">各类别资产数量分布 · 占比以全部类别资产为基数</p>
          </div>
          <span class="tag tag-beige">共 {{ typeTotal }} 件</span>
        </div>

        <div v-if="typeEmptyText" class="type-empty" role="status">{{ typeEmptyText }}</div>

        <template v-else>
          <ul class="type-list">
            <li v-for="row in visibleTypeRows" :key="row.name" class="type-row">
              <span class="type-name">
                <i class="type-dot" aria-hidden="true" :style="{ background: typeColor(row.name) }"></i>
                <span class="type-name-text">{{ row.name }}</span>
              </span>
              <span class="type-track" :style="{ background: `${typeColor(row.name)}1f` }">
                <i
                  class="type-fill"
                  :style="{
                    width: `${typePercent(row.value)}%`,
                    background: `linear-gradient(90deg, ${typeColor(row.name)}, ${typeColor(row.name)}cc)`,
                  }"
                ></i>
              </span>
              <span class="type-measure">
                <span
                  class="type-pct"
                  :aria-label="`${row.name}占比 ${typePercentText(row.value)}`"
                >{{ typePercentText(row.value) }}</span>
                <span class="type-measure-sep" aria-hidden="true">·</span>
                <span
                  class="type-value"
                  :title="`${row.value} 件`"
                  :aria-label="`${row.value} 件`"
                >{{ row.value }}</span>
              </span>
            </li>
          </ul>
        </template>

        <div class="type-meta-row">
          <div
            v-if="typeInsight"
            class="type-insight"
            :style="{ borderLeftColor: typeInsight.color }"
          >
            {{ typeInsight.text }}
          </div>
          <router-link class="link type-meta-link" to="/assets">查看台账 →</router-link>
        </div>
      </div>

      <div class="card rate-panel">
        <div class="card-head">
          <div>
            <h2 class="card-title">专利授权率</h2>
            <p class="card-subtitle">授权案件 ÷ 受理案件。</p>
          </div>
        </div>

        <div class="rate-tabs">
          <button
            v-for="tab in rateTabs"
            :key="tab.key"
            class="rate-tab"
            :class="{ active: rateMode === tab.key }"
            type="button"
            @click="rateMode = tab.key"
          >
            {{ tab.label }}
          </button>
        </div>

        <div class="ring-wrap">
          <svg class="ring" viewBox="0 0 120 120" aria-hidden="true">
            <circle class="ring-track" cx="60" cy="60" r="52" />
            <circle
              v-if="currentRate"
              class="ring-progress"
              cx="60"
              cy="60"
              r="52"
              :stroke-dasharray="`${ringDash} ${ringCircumference}`"
            />
          </svg>
          <span class="ring-inner">
            <strong>{{ rateText(currentRate) }}</strong>
            <em>{{ currentTabLabel }}</em>
          </span>
        </div>

        <div class="rate-note">
          <span><em>已授权</em><strong>{{ currentGranted }} 件</strong></span>
          <span><em>{{ currentDenomLabel }}</em><strong>{{ currentDenom }} 件</strong></span>
        </div>
      </div>
    </section>

    <section class="card flow-card">
      <div class="card-head">
        <div>
          <h2 class="card-title">案件流程</h2>
          <p class="card-subtitle">从撰写到授权的生命周期流转与各阶段沉淀数量。</p>
        </div>
        <span class="tag tag-beige">共 {{ overview?.total_assets ?? 0 }} 件</span>
      </div>

      <div class="flow-chain">
        <template v-for="(node, index) in overview?.case_flow ?? []" :key="node.stage">
          <router-link
            class="flow-node"
            :class="`tone-${index}`"
            :to="{ path: '/assets', query: { stage: node.stage } }"
            :title="`查看「${node.stage}」的 ${node.count} 件案件`"
          >
            <div class="flow-node-head">
              <i class="flow-dot"></i>
              <span>0{{ index + 1 }} {{ node.stage }}</span>
            </div>
            <div class="flow-count">{{ node.count }} <em>件</em></div>
            <p class="flow-hint">{{ node.hint }}</p>
          </router-link>
          <span v-if="index < (overview?.case_flow.length ?? 0) - 1" class="flow-arrow">
            <AppIcon name="arrow-right" :size="16" />
          </span>
        </template>
      </div>

      <div class="flow-branch">
        <span class="branch-arrow">↳</span>
        <span class="branch-label">审核未通过后</span>
        <router-link class="branch-chip reject" :to="{ path: '/assets', query: { stage: '已驳回' } }">
          驳回 {{ overview?.rejected_count ?? 0 }} 件
        </router-link>
        <router-link class="branch-chip expire" :to="{ path: '/assets', query: { stage: '已失效' } }">
          失效 {{ overview?.expired_count ?? 0 }} 件
        </router-link>
      </div>
    </section>

    <section class="grid-2">
      <div class="card">
        <div class="card-head">
          <div>
            <h2 class="card-title">优先待办</h2>
            <p class="card-subtitle">按优先级与截止日期排序的待处理事项。</p>
          </div>
          <span class="tag tag-beige">{{ overview?.priority_tasks.length ?? 0 }} 项</span>
        </div>

        <div class="todo-table">
          <div class="todo-head">
            <span>事项</span>
            <span>责任人</span>
            <span>截止日期</span>
            <span>状态</span>
          </div>
          <router-link
            v-for="item in overview?.priority_tasks ?? []"
            :key="item.id"
            class="todo-row"
            :to="item.asset_id ? `/assets/${item.asset_id}` : '/reviews'"
          >
            <span class="todo-title">
              <i v-if="item.priority === '高'" class="priority-dot"></i>
              {{ item.title }}
            </span>
            <span class="todo-assignee">{{ item.assignee || "—" }}</span>
            <span class="todo-due" :class="{ urgent: isUrgent(item.due_on) }">
              {{ formatDate(item.due_on) }}
            </span>
            <span class="todo-status">{{ item.status }}</span>
          </router-link>
          <div v-if="!overview?.priority_tasks.length" class="empty">暂无待办事项</div>
        </div>

        <router-link class="btn btn-ghost btn-small foot-btn" to="/reviews">
          查看全部待办
          <AppIcon name="arrow-right" :size="14" />
        </router-link>
      </div>

      <div class="card">
        <div class="card-head">
          <div>
            <h2 class="card-title">{{ upcomingMonth }}月即将到期</h2>
            <p class="card-subtitle">提前掌握每一个关键节点。</p>
          </div>
          <span class="tag tag-beige">{{ upcomingShown.length }} 项</span>
        </div>

        <div class="deadline-list">
          <router-link
            v-for="item in upcomingShown"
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
              <div class="deadline-label" :class="{ urgent: (item.days_left ?? 99) <= 7 }">
                {{ item.due_label }}
              </div>
            </div>
          </router-link>
          <div v-if="!upcomingShown.length" class="empty">暂无临近期限</div>
        </div>

        <router-link class="link foot-link" to="/deadlines">
          查看期限日历
          <AppIcon name="arrow-right" :size="14" />
        </router-link>
      </div>
    </section>

    <section class="grid-2">
      <div class="card">
        <div class="card-head">
          <div>
            <h2 class="card-title">最近动态</h2>
            <p class="card-subtitle">团队最近的操作与进展，按时间倒序。</p>
          </div>
          <span class="tag tag-beige">{{ overview?.recent_activities.length ?? 0 }} 条</span>
        </div>

        <ol v-if="timelineGroups.length" class="timeline">
          <template v-for="group in timelineGroups" :key="group.key">
            <li class="tl-day" role="presentation">{{ group.label }}</li>
            <li v-for="item in group.items" :key="item.id" class="tl-item">
              <span class="tl-rail">
                <i class="tl-dot" :style="{ background: sourceColor(item.source) }"></i>
              </span>
              <div class="tl-content">
                <div class="tl-head">
                  <span class="tl-chip" :class="item.source === '案件' ? 'case' : 'system'">
                    {{ item.source }}
                  </span>
                  <span class="tl-title" :title="item.title">{{ item.title }}</span>
                </div>
                <div class="tl-meta">
                  <span class="tl-meta-source">{{ item.source }} ·</span>
                  <span class="tl-meta-name" :title="item.metaName">{{ item.metaName }}</span>
                </div>
                <time
                  class="tl-time"
                  :datetime="item.datetime"
                  :title="item.fullTime"
                >{{ item.timeText }}</time>
                <p v-if="item.detail" class="tl-detail">{{ item.detail }}</p>
              </div>
            </li>
          </template>
        </ol>
        <div v-else class="empty" role="status">暂无动态</div>

        <div class="tl-foot">此处展示最近 5 条</div>
      </div>

      <div class="card">
        <div class="card-head">
          <div>
            <h2 class="card-title">年费缴纳提醒</h2>
            <p class="card-subtitle">已逾期与 {{ feeWarningDays }} 天内到期的年费缴纳事项。</p>
          </div>
          <span class="tag tag-beige">{{ overview?.annual_fees.length ?? 0 }} 项</span>
        </div>

        <div class="fee-list">
          <router-link
            v-for="item in overview?.annual_fees ?? []"
            :key="item.id"
            class="fee-item"
            :class="`fee-${item.tone}`"
            :to="`/assets/${item.asset_id}`"
          >
            <div class="fee-main">
              <div class="fee-title">{{ item.asset_name || item.title }}</div>
              <div class="fee-meta">
                缴费截止 {{ formatDate(item.due_on) }}
                <span
                  v-if="item.days_left !== null && item.tone !== 'done'"
                  class="fee-days"
                  :class="item.tone"
                >
                  {{ item.days_left < 0 ? `逾期 ${Math.abs(item.days_left)} 天` : `剩 ${item.days_left} 天` }}
                </span>
              </div>
            </div>
            <span class="fee-badge" :class="item.tone">{{ item.state }}</span>
          </router-link>
          <div v-if="!overview?.annual_fees.length" class="empty">暂无年费提醒</div>
        </div>
      </div>
    </section>

    <div class="links-divider" aria-hidden="true"></div>

    <section class="card links-card">
      <div class="card-head">
        <div>
          <h2 class="card-title">常用工具与网站</h2>
          <p class="card-subtitle">按用途整理的专利工作常用站点，点击卡片即可在新标签页打开。</p>
        </div>
        <span class="links-total">{{ usefulLinkCount }} 个站点</span>
      </div>
      <div class="link-groups">
        <div v-for="group in usefulLinkGroups" :key="group.key" class="link-group" :class="group.tone">
          <div class="link-group-head">
            <span class="group-icon" :class="group.tone">
              <AppIcon :name="group.icon" :size="15" />
            </span>
            <div class="group-heading">
              <h3>{{ group.title }}</h3>
              <p>{{ group.subtitle }}</p>
            </div>
            <span class="group-count">{{ group.links.length }}</span>
          </div>
          <div class="link-grid">
            <a
              v-for="link in group.links"
              :key="link.url"
              class="link-item"
              :href="link.url"
              target="_blank"
              rel="noopener noreferrer"
              :data-desc="link.desc"
              :aria-label="`${link.name}：${link.desc}`"
            >
              <span class="link-item-head">
                <strong>{{ link.name }}</strong>
                <AppIcon class="link-arrow" name="arrow-up-right" :size="13" />
              </span>
              <span class="link-host">{{ linkHost(link.url) }}</span>
            </a>
          </div>
        </div>
      </div>
      <p class="links-note">网址以各平台官方域名为准；第三方平台的账号与权限请自行申请。</p>
    </section>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from "vue";
import * as echarts from "echarts/core";
import { BarChart, PieChart } from "echarts/charts";
import { GridComponent, TooltipComponent } from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";
import type { ECharts } from "echarts/core";
import AppIcon from "@/components/AppIcon.vue";
import StatCard from "@/components/StatCard.vue";
import { api } from "@/api/client";
import { usefulLinkGroups } from "@/data/usefulLinks";
import { useSettingsStore } from "@/stores/settings";
import type { Overview } from "@/types/ip";
import { dayNumber, formatDate, isUrgent, parseServerDateTime, weekday } from "@/utils/format";

echarts.use([PieChart, BarChart, TooltipComponent, GridComponent, CanvasRenderer]);

const settingsStore = useSettingsStore();

const overview = ref<Overview | null>(null);
const loading = ref(true);
const error = ref(false);
const metricIcons = ["cases", "check", "overview", "calendar"];
const pieRef = ref<HTMLDivElement | null>(null);

const upcomingShown = computed(() => (overview.value?.upcoming_deadlines ?? []).slice(0, 4));
const upcomingMonth = computed(() => new Date().getMonth() + 1);

const usefulLinkCount = usefulLinkGroups.reduce((sum, group) => sum + group.links.length, 0);
function linkHost(url: string): string {
  return url.replace(/^https?:\/\//, "").replace(/\/.*$/, "");
}

function rateText(value: number | null): string {
  return value === null || value === undefined ? "—" : `${value}%`;
}

type RateMode = "overall" | "year" | "month";
const rateMode = ref<RateMode>("overall");

const rateTabs = computed(() => [
  { key: "overall" as RateMode, label: "整体" },
  { key: "year" as RateMode, label: overview.value?.grant_rates.year_label ?? "本年度" },
  { key: "month" as RateMode, label: overview.value?.grant_rates.month_label ?? "本月" },
]);

const currentRate = computed(() => {
  const rates = overview.value?.grant_rates;
  if (!rates) return null;
  if (rateMode.value === "year") return rates.year;
  if (rateMode.value === "month") return rates.month;
  return rates.overall;
});

const currentGranted = computed(() => {
  const rates = overview.value?.grant_rates;
  if (!rates) return 0;
  if (rateMode.value === "year") return rates.year_granted;
  if (rateMode.value === "month") return rates.month_granted;
  return rates.granted;
});

const currentDenom = computed(() => {
  const rates = overview.value?.grant_rates;
  if (!rates) return 0;
  if (rateMode.value === "year") return rates.year_filed;
  if (rateMode.value === "month") return rates.month_filed;
  return rates.total;
});

const currentDenomLabel = computed(() => {
  if (rateMode.value === "year") return "本年受理";
  if (rateMode.value === "month") return "本月受理";
  return "总案件";
});

const currentTabLabel = computed(
  () => rateTabs.value.find((tab) => tab.key === rateMode.value)?.label ?? "",
);

const ringCircumference = 2 * Math.PI * 52;

const ringDash = computed(
  () => (Math.min(Math.max(currentRate.value ?? 0, 0), 100) / 100) * ringCircumference,
);

let pieChart: ECharts | null = null;

const STATUS_COLORS: Record<string, string> = {
  进行中: "#2e5b45",
  已授权: "#6f9c7c",
  已驳回: "#b4544a",
  已失效: "#c9cdc4",
};

const TYPE_COLORS: Record<string, string> = {
  发明专利: "#4a7796",
  实用新型: "#3f8a63",
  外观设计: "#bf7f5c",
  软件著作权: "#8574a8",
  其他类型: "#94a298",
};

function statusColor(name: string): string {
  return STATUS_COLORS[name] ?? "#a9b3a4";
}

function typeColor(name: string): string {
  // 优先使用系统设置中维护的类别颜色，其次视图兜底色。
  // 「其他类型」仅在视图层过滤，不会走到这里；兜底色也避免落在灰色 #94a298。
  return settingsStore.typeColors[name] ?? TYPE_COLORS[name] ?? "#2e5b45";
}

const feeWarningDays = computed(() => settingsStore.annualFee?.warning_days ?? 30);

function renderPie() {
  if (!pieRef.value || !overview.value) return;
  pieChart ??= echarts.init(pieRef.value);
  const data = overview.value.status_distribution.map((item) => ({
    name: item.name,
    value: item.value,
    itemStyle: { color: statusColor(item.name) },
  }));
  pieChart.setOption({
    tooltip: { trigger: "item", formatter: "{b}：{c} 件（{d}%）" },
    series: [
      {
        type: "pie",
        radius: ["56%", "80%"],
        center: ["50%", "50%"],
        avoidLabelOverlap: false,
        label: { show: false },
        labelLine: { show: false },
        itemStyle: {
          borderColor: "#ffffff",
          borderWidth: 3,
          borderRadius: 8,
        },
        data,
      },
    ],
  });
}

const typeTotal = computed(() =>
  (overview.value?.ip_type_distribution ?? []).reduce((sum, row) => sum + row.value, 0),
);

// 分母保留原始数组（含被隐藏的类别），只对展示行做视图层过滤。
const allTypeRows = computed(() => overview.value?.ip_type_distribution ?? []);
const visibleTypeRows = computed(() =>
  allTypeRows.value.filter((row) => row.name !== "其他类型"),
);

const typeEmptyText = computed(() => {
  const rows = allTypeRows.value;
  if (!rows.length || rows.every((row) => row.value === 0)) return "暂无资产类别数据";
  if (!visibleTypeRows.value.length) return "暂无可展示的类别明细";
  return "";
});

function typePercent(value: number): number {
  if (!typeTotal.value) return 0;
  return Math.min(100, Math.max(0, (value / typeTotal.value) * 100));
}

function typePercentText(value: number): string {
  return `${typePercent(value).toFixed(1)}%`;
}

const typeInsight = computed(() => {
  const positive = visibleTypeRows.value.filter((row) => row.value > 0);
  if (positive.length < 2) return null;
  const max = Math.max(...positive.map((row) => row.value));
  const champions = positive.filter((row) => row.value === max);
  const leader = champions[0];
  if (!leader) return null;
  const percent = typePercent(max).toFixed(1);
  if (champions.length === 1) {
    return {
      text: `${leader.name}占比最高 · ${percent}%（${max} 件）`,
      color: typeColor(leader.name),
    };
  }
  const names = champions.slice(0, 2).map((row) => row.name).join("、");
  const more = champions.length > 2 ? ` 等 ${champions.length} 类` : "";
  return {
    text: `${names}${more} 并列最高 · 各 ${percent}%（${max} 件）`,
    color: typeColor(leader.name),
  };
});

type Activity = Overview["recent_activities"][number];
type ActivitySource = "案件" | "系统";

interface TimelineItem {
  id: number;
  source: ActivitySource;
  title: string;
  metaName: string;
  detail: string;
  timeText: string;
  fullTime: string;
  datetime: string;
}

interface TimelineGroup {
  key: string;
  label: string;
  items: TimelineItem[];
}

function pad(value: number): string {
  return String(value).padStart(2, "0");
}

function parseActivityDate(value: string): Date | null {
  return parseServerDateTime(value);
}

function fullDateTime(value: string): string {
  const date = parseActivityDate(value);
  if (!date) return value;
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

function clockTime(value: string): string {
  const date = parseActivityDate(value);
  if (!date) return "—";
  return `${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

function dayLabel(value: string): string {
  return fullDateTime(value).slice(0, 10);
}

function sourceOf(item: Activity): ActivitySource {
  return item.asset_name ? "案件" : "系统";
}

function sourceColor(source: ActivitySource): string {
  // 案件 / 系统唯一口径：主题色 --primary / --gray-ink，不按 title 做动作语义着色。
  return source === "案件" ? "var(--primary)" : "var(--gray-ink)";
}

function cleanDetail(item: Activity): string {
  const detail = (item.detail ?? "").trim();
  const name = (item.asset_name ?? "").trim();
  if (!name || !detail.startsWith(name)) return detail;
  return detail
    .slice(name.length)
    .replace(/^[\s，,、：:·.。;；\-—/]+/, "")
    .trim();
}

// 组头只做日期切分，条目上限按数据条目计算（组头不占名额）。
const timelineGroups = computed<TimelineGroup[]>(() => {
  const groups: TimelineGroup[] = [];
  for (const item of (overview.value?.recent_activities ?? []).slice(0, 5)) {
    const source = sourceOf(item);
    const key = fullDateTime(item.created_at).slice(0, 10);
    let group = groups.find((entry) => entry.key === key);
    if (!group) {
      group = { key, label: dayLabel(item.created_at), items: [] };
      groups.push(group);
    }
    group.items.push({
      id: item.id,
      source,
      title: item.title || "未命名动态",
      metaName: source === "案件" ? item.asset_name : "全局",
      detail: cleanDetail(item),
      timeText: clockTime(item.created_at),
      fullTime: fullDateTime(item.created_at),
      datetime: item.created_at,
    });
  }
  return groups;
});

function handleResize() {
  pieChart?.resize();
}

async function loadOverview() {
  loading.value = true;
  error.value = false;
  try {
    overview.value = await api.overview();
    // 必须先解除 loading，饼图容器（v-else 分支）才会挂载，否则 pieRef 为空导致饼图不渲染。
    loading.value = false;
    await nextTick();
    renderPie();
  } catch {
    overview.value = null;
    error.value = true;
    pieChart?.dispose();
    pieChart = null;
  } finally {
    loading.value = false;
  }
}

onMounted(() => {
  void loadOverview();
  void settingsStore.load();
  window.addEventListener("resize", handleResize);
});

onBeforeUnmount(() => {
  window.removeEventListener("resize", handleResize);
  pieChart?.dispose();
  pieChart = null;
});
</script>

<style scoped>
.stat-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 18px;
}

.charts-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr) 300px;
  gap: 18px;
}

/* 授权率面板 */
.rate-panel {
  display: flex;
  flex-direction: column;
}

.rate-tabs {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 3px;
  padding: 3px;
  border-radius: 10px;
  background: var(--surface-soft);
}

.rate-tab {
  padding: 6px 4px;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  cursor: pointer;
  transition: background 0.16s ease, color 0.16s ease, box-shadow 0.16s ease;
}

.rate-tab:hover {
  color: var(--ink);
}

.rate-tab.active {
  background: var(--surface);
  color: var(--primary);
  font-weight: 600;
  box-shadow: 0 1px 3px rgba(46, 91, 69, 0.14);
}

.ring-wrap {
  position: relative;
  display: grid;
  flex: 1;
  padding: 14px 0 8px;
  place-items: center;
}

.ring {
  width: 148px;
  height: 148px;
  transform: rotate(-90deg);
}

.ring circle {
  fill: none;
  stroke-width: 12;
}

.ring-track {
  stroke: #eef1ea;
}

.ring-progress {
  stroke: var(--primary);
  stroke-linecap: round;
  transition: stroke-dasharray 0.35s ease;
}

.ring-inner {
  position: absolute;
  top: 50%;
  left: 50%;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  width: 106px;
  height: 106px;
  border-radius: 50%;
  background: var(--surface);
  transform: translate(-50%, -50%);
}

.ring-inner strong {
  color: var(--ink);
  font-size: var(--fs-3xl);
  font-weight: 700;
  letter-spacing: -0.6px;
}

.ring-inner em {
  margin-top: 2px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  font-style: normal;
}

.rate-note {
  display: flex;
  gap: 8px;
  padding-top: 8px;
}

.rate-note span {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 2px;
  padding: 8px 10px;
  border-radius: 9px;
  background: var(--surface-soft);
}

.rate-note em {
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  font-style: normal;
}

.rate-note strong {
  font-size: var(--fs-sm);
  font-weight: 600;
}

.chart {
  width: 100%;
}

.chart-pie {
  height: 196px;
}

/* 加载 / 错误 / 空态 */
.state-panel {
  display: flex;
  min-height: 220px;
  align-items: center;
  justify-content: center;
  gap: 14px;
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--surface);
  color: var(--muted-strong);
  font-size: var(--fs-sm);
}

.loading-body {
  display: flex;
  width: min(420px, 80%);
  flex-direction: column;
  gap: 10px;
}

.skeleton {
  display: block;
  height: 12px;
  border-radius: 999px;
  background: var(--line);
  animation: skeleton-pulse 1.2s ease-in-out infinite alternate;
}

.skeleton-title {
  width: 46%;
  height: 18px;
}

.skeleton-line {
  width: 100%;
}

.skeleton-line.short {
  width: 68%;
}

.loading-text {
  margin-top: 2px;
  font-size: var(--fs-xs);
}

@keyframes skeleton-pulse {
  from {
    opacity: 0.45;
  }
  to {
    opacity: 1;
  }
}

.card-subtitle {
  color: var(--muted-strong);
}

/* 概览页内的统计卡提示文字也遵循同一对比度口径 */
:deep(.stat-hint) {
  color: var(--muted-strong);
}

/* 类别卡片：L1 列表 / L2 洞察 / L3 覆盖度 / L4 页脚 */
.type-card {
  display: flex;
  flex-direction: column;
  container-type: inline-size;
}

.type-list {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 6px;
  margin: 0;
  padding: 0 2px;
  list-style: none;
}

.type-row {
  display: grid;
  flex: 1 1 auto;
  grid-template-columns: 84px minmax(0, 1fr) 46px 40px;
  min-height: 32px;
  align-items: center;
  gap: 10px;
  border-radius: 6px;
  font-family: inherit;
}

.type-row:hover {
  background: var(--surface-soft);
}

.type-name {
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 7px;
  color: var(--ink-2);
  font-size: var(--fs-xs);
  font-weight: 500;
  text-align: left;
}

.type-name-text {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.type-dot {
  flex: 0 0 8px;
  width: 8px;
  height: 8px;
  border-radius: 50%;
}

.type-track {
  display: block;
  height: 10px;
  overflow: hidden;
  border-radius: 999px;
}

.type-fill {
  display: block;
  height: 100%;
  border-radius: inherit;
  transition: width 0.4s ease;
}

.type-measure {
  display: contents;
}

.type-pct {
  grid-column: 3;
  color: var(--ink);
  font-size: var(--fs-xs);
  font-variant-numeric: tabular-nums;
  font-weight: 600;
  text-align: right;
  white-space: nowrap;
}

.type-value {
  grid-column: 4;
  color: var(--ink-2);
  font-size: var(--fs-xs);
  font-variant-numeric: tabular-nums;
  font-weight: 500;
  text-align: right;
  white-space: nowrap;
}

.type-measure-sep {
  display: none;
}

.type-meta-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 12px;
  margin-top: 14px;
}

.type-insight {
  flex: 1 1 221px;
  min-width: 221px;
  padding: 9px 12px;
  border-left: 3px solid var(--primary);
  border-radius: 10px;
  background: var(--surface-soft);
  color: var(--ink-2);
  font-size: var(--fs-xs);
  font-weight: 500;
  line-height: 1.5;
}

.type-meta-link {
  flex: none;
  margin-left: auto;
  font-size: var(--fs-xs);
  white-space: nowrap;
}

.type-empty {
  display: flex;
  min-height: 140px;
  align-items: center;
  justify-content: center;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

/* 卡宽不足时才让占比提示与跳转链接上下堆叠；阈值按「提示最小宽 221 + 间距 12 + 链接约 80」留出余量 */
@container (max-width: 340px) {
  .type-insight {
    flex-basis: 100%;
    min-width: 0;
  }

  .type-meta-link {
    margin-left: 0;
  }
}

.legend {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 8px 20px;
  padding-top: 4px;
}

.legend-item {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: var(--ink-2);
  font-size: var(--fs-xs);
}

.legend-item strong {
  color: var(--ink);
  font-weight: 600;
}

.legend-dot {
  width: 9px;
  height: 9px;
  border-radius: 50%;
}

/* 优先待办表格 */
.todo-table {
  display: flex;
  flex-direction: column;
}

.todo-head,
.todo-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 76px 96px 70px;
  align-items: center;
  gap: 12px;
}

.todo-head {
  padding: 8px 10px;
  border-radius: 8px;
  background: var(--surface-soft);
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.todo-row {
  padding: 12px 10px;
  border-bottom: 1px solid var(--line);
  font-size: var(--fs-xs);
  transition: background 0.14s ease;
}

.todo-row:last-of-type {
  border-bottom: 0;
}

.todo-row:hover {
  background: var(--surface-soft);
}

.todo-title {
  display: flex;
  align-items: center;
  gap: 7px;
  overflow: hidden;
  color: var(--ink);
  font-weight: 500;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.priority-dot {
  flex: 0 0 6px;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #b4544a;
}

.todo-assignee {
  color: var(--ink-2);
}

.todo-due {
  color: var(--ink-2);
}

.todo-due.urgent {
  color: #b4544a;
  font-weight: 600;
}

.todo-status {
  display: inline-flex;
  justify-content: center;
  padding: 3px 8px;
  border-radius: 999px;
  background: var(--primary-soft);
  color: var(--primary);
  font-size: var(--fs-xs);
}

.foot-btn {
  margin-top: 14px;
}

/* 最近动态时间线 */
.timeline {
  display: flex;
  flex-direction: column;
  margin: 0;
  padding-left: 4px;
  list-style: none;
}

.tl-day {
  padding: 10px 0 2px 28px;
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
  -webkit-line-clamp: 2;
}

.tl-foot {
  display: flex;
  height: 32px;
  align-items: center;
  justify-content: flex-end;
  margin-top: 12px;
  border-top: 1px solid var(--line);
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

/* 案件流程 */
.flow-chain {
  display: flex;
  align-items: stretch;
  gap: 10px;
  margin-top: 4px;
}

.flow-node {
  display: block;
  flex: 1;
  min-width: 0;
  padding: 13px 16px;
  border: 1px solid var(--line);
  border-radius: 12px;
  background: var(--surface-soft);
  color: inherit;
  text-decoration: none;
  transition: border-color 0.15s ease, background 0.15s ease, box-shadow 0.15s ease;
}

/* 可点：整块进入对应阶段的案件列表 */
.flow-node:hover {
  border-color: var(--dot);
  background: var(--surface);
  box-shadow: 0 4px 14px rgba(29, 33, 30, 0.07);
}

.flow-node:hover .flow-hint {
  color: var(--ink-2);
}

.flow-node:focus-visible {
  border-color: var(--dot);
  outline: 2px solid var(--dot);
  outline-offset: 2px;
}

.flow-node-head {
  display: flex;
  align-items: center;
  gap: 7px;
  color: var(--ink-2);
  font-size: var(--fs-xs);
}

.flow-dot {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  background: var(--dot);
  /* 同色浅晕让 9px 的圆点在米白底上更跳、也更好区分 */
  box-shadow: 0 0 0 2.5px var(--dot-ring);
}

/* 五阶段用五个明确分开的色相：沙金 → 赭橙 → 钢蓝 → 青绿 → 墨绿 */
.tone-0 {
  --dot: #c2913a;
  --dot-ring: rgba(194, 145, 58, 0.2);
}

.tone-1 {
  --dot: #c05a1e;
  --dot-ring: rgba(192, 90, 30, 0.2);
}

.tone-2 {
  --dot: #3576a8;
  --dot-ring: rgba(53, 118, 168, 0.2);
}

.tone-3 {
  --dot: #1f8f72;
  --dot-ring: rgba(31, 143, 114, 0.2);
}

.tone-4 {
  --dot: #2e5b45;
  --dot-ring: rgba(46, 91, 69, 0.2);
}

.flow-count {
  margin-top: 9px;
  font-size: var(--fs-2xl);
  font-weight: 700;
  line-height: 1.1;
}

.flow-count em {
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  font-style: normal;
  font-weight: 400;
}

.flow-hint {
  margin-top: 4px;
  overflow: hidden;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.flow-arrow {
  display: grid;
  flex: 0 0 20px;
  color: #b3bbae;
  place-items: center;
}

.flow-branch {
  display: flex;
  align-items: center;
  gap: 9px;
  margin: 12px 0 2px 8px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.branch-arrow {
  color: #b4544a;
  font-size: var(--fs-md);
}

.branch-chip {
  padding: 4px 10px;
  border-radius: 999px;
  font-size: var(--fs-xs);
  text-decoration: none;
  transition: background 0.15s ease, border-color 0.15s ease;
}

.branch-chip.reject {
  border: 1px solid #f0d5d1;
  background: rgba(180, 84, 74, 0.08);
  color: #b4544a;
}

.branch-chip.reject:hover {
  border-color: #e3bdb7;
  background: rgba(180, 84, 74, 0.14);
}

.branch-chip.expire {
  border: 1px solid var(--line);
  background: var(--surface-soft);
  color: var(--ink-2);
}

.branch-chip.expire:hover {
  border-color: #c9cdc5;
  background: #eef0ea;
}

/* 年费提醒 */
.fee-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.fee-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 11px 14px;
  border: 1px solid var(--line);
  border-left: 3px solid transparent;
  border-radius: 10px;
  background: var(--surface);
  transition: border-color 0.14s ease, background 0.14s ease;
}

.fee-item:hover {
  background: var(--surface-soft);
}

.fee-overdue {
  border-left-color: #d9534f;
}

.fee-soon {
  border-left-color: #c2a878;
}

.fee-done {
  border-left-color: #cfd6cb;
}

.fee-main {
  min-width: 0;
}

.fee-title {
  overflow: hidden;
  font-size: var(--fs-sm);
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.fee-meta {
  margin-top: 4px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.fee-days {
  font-weight: 600;
}

.fee-days.overdue {
  color: #b4544a;
}

.fee-days.soon {
  color: #a8823f;
}

.fee-badge {
  flex: 0 0 auto;
  padding: 4px 10px;
  border-radius: 999px;
  font-size: var(--fs-xs);
  white-space: nowrap;
}

.fee-badge.overdue {
  background: rgba(180, 84, 74, 0.1);
  color: #b4544a;
}

.fee-badge.soon {
  background: var(--beige);
  color: var(--beige-ink);
}

.fee-badge.done {
  background: var(--surface-soft);
  color: var(--muted-strong);
}

.fee-badge.pending {
  background: var(--primary-soft);
  color: var(--primary);
}

/* 即将到期 */
.deadline-list {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.deadline-row {
  display: flex;
  gap: 14px;
  padding-bottom: 14px;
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
  background: var(--primary-soft);
  color: var(--primary);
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
  font-size: var(--fs-sm);
  font-weight: 600;
}

.deadline-meta {
  margin-top: 3px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.deadline-label {
  margin-top: 5px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.deadline-label.urgent {
  color: var(--red-ink);
}

.foot-link {
  display: flex;
  justify-content: flex-end;
  margin-top: 14px;
}

.empty {
  padding: 26px 0;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  text-align: center;
}

@media (max-width: 1440px) {
  .charts-row {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .rate-panel {
    grid-column: span 2;
    align-items: center;
  }

  .rate-panel > * {
    width: 100%;
    max-width: 360px;
  }
}

@media (max-width: 1180px) {
  .stat-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .flow-chain {
    flex-wrap: wrap;
  }

  .flow-node {
    flex: 1 1 150px;
  }

  .flow-arrow {
    display: none;
  }
}

@media (max-width: 900px) {
  .charts-row {
    grid-template-columns: minmax(0, 1fr);
  }

  .rate-panel {
    grid-column: auto;
    align-items: stretch;
  }

  .rate-panel > * {
    max-width: none;
  }

  /* 窄屏两列会把详情卡压到不足 100px，改为单列避免横向溢出 */
  .grid-2 {
    grid-template-columns: minmax(0, 1fr);
  }
}

@media (max-width: 520px) {
  .type-row {
    grid-template-columns: 60px minmax(0, 1fr) 62px;
    min-height: 36px;
    gap: 7px;
  }

  .type-name {
    font-size: var(--fs-xs);
  }

  .type-track {
    height: 10px;
  }

  .type-measure {
    display: flex;
    align-items: center;
    justify-content: flex-end;
    gap: 3px;
  }

  .type-pct,
  .type-value {
    grid-column: auto;
    font-size: var(--fs-xs);
  }

  .type-measure-sep {
    display: inline;
    color: var(--muted-strong);
  }

  .type-meta-row {
    gap: 10px;
  }

  .type-insight {
    flex-basis: 100%;
    min-width: 0;
  }

  .rate-tab {
    min-height: 44px;
  }

  .type-meta-link,
  .foot-link,
  .foot-btn,
  .state-panel .btn {
    min-height: 44px;
    align-items: center;
  }

  .tl-content {
    grid-template-areas:
      "head head"
      "meta time"
      "detail detail";
  }

  .tl-meta-name,
  .tl-time {
    font-size: var(--fs-xs);
  }

  /* 待办表格的四列在窄屏放不下，改为两行布局 */
  .todo-head {
    display: none;
  }

  .todo-row {
    grid-template-areas:
      "title status"
      "due due";
    grid-template-columns: minmax(0, 1fr) auto;
    gap: 6px 8px;
  }

  .todo-title {
    grid-area: title;
  }

  .todo-assignee {
    display: none;
  }

  .todo-due {
    grid-area: due;
  }

  .todo-status {
    grid-area: status;
  }
}

@media (max-width: 400px) {
  .tl-chip {
    display: none;
  }
}

/* 常用工具与网站 */
.links-divider {
  height: 1px;
  margin: 14px 0 10px;
  background: #d8dbd2;
}

.links-total {
  flex: none;
  padding: 5px 11px;
  border: 1px solid var(--line);
  border-radius: 999px;
  background: var(--surface-soft);
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  white-space: nowrap;
}

.link-groups {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}

.link-group {
  min-width: 0;
  padding: 12px 14px 14px;
  border: 1px solid var(--line);
  border-radius: 12px;
}

.link-group.green {
  background: var(--green);
}

.link-group.blue {
  background: var(--blue);
}

.link-group.amber {
  background: var(--amber);
}

.link-group.violet {
  background: var(--violet);
}

.link-group-head {
  display: flex;
  align-items: center;
  gap: 9px;
  margin-bottom: 10px;
}

.group-icon {
  display: inline-flex;
  width: 26px;
  height: 26px;
  flex: none;
  align-items: center;
  justify-content: center;
  border-radius: 8px;
}

.group-icon.green {
  background: var(--surface);
  color: var(--green-ink);
}

.group-icon.blue {
  background: var(--surface);
  color: var(--blue-ink);
}

.group-icon.amber {
  background: var(--surface);
  color: var(--amber-ink);
}

.group-icon.violet {
  background: var(--surface);
  color: var(--violet-ink);
}

.group-heading {
  min-width: 0;
  flex: 1;
}

.group-heading h3 {
  font-size: var(--fs-base);
  font-weight: 650;
  line-height: 1.35;
}

.group-heading p {
  margin-top: 1px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  line-height: 1.4;
}

.group-count {
  flex: none;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.link-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
  gap: 8px;
}

.link-item {
  position: relative;
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 3px;
  padding: 8px 10px;
  border: 1px solid var(--line);
  border-radius: 9px;
  background: var(--surface);
  color: inherit;
  text-decoration: none;
  transition: border-color 0.16s ease, box-shadow 0.16s ease, transform 0.16s ease;
}

.link-item:hover {
  border-color: var(--primary);
  box-shadow: 0 4px 14px rgba(46, 91, 69, 0.12);
  transform: translateY(-2px);
}

/* 悬浮时浮在相邻卡片之上，避免描述气泡被后序兄弟节点盖住 */
.link-item:hover,
.link-item:focus-visible {
  z-index: 30;
}

/* 描述改为悬浮气泡显示，卡片本身只保留名称与网址两行 */
.link-item::after {
  content: attr(data-desc);
  position: absolute;
  top: calc(100% + 6px);
  left: 0;
  z-index: 31;
  width: max-content;
  max-width: 240px;
  padding: 7px 10px;
  border-radius: 8px;
  background: #1c1e1c;
  color: #f6f6f2;
  font-size: var(--fs-xs);
  line-height: 1.5;
  white-space: normal;
  opacity: 0;
  transform: translateY(-2px);
  pointer-events: none;
  transition: opacity 0.14s ease, transform 0.14s ease;
}

.link-item:hover::after,
.link-item:focus-visible::after {
  opacity: 1;
  transform: translateY(0);
}

.link-item-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
}

.link-item-head strong {
  min-width: 0;
  overflow: hidden;
  color: var(--ink);
  font-size: var(--fs-sm);
  font-weight: 600;
  line-height: 1.4;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.link-arrow {
  flex: none;
  color: var(--muted-strong);
  transition: color 0.16s ease, transform 0.16s ease;
}

.link-item:hover .link-arrow {
  color: var(--primary);
  transform: translate(1px, -1px);
}

.link-host {
  overflow: hidden;
  color: var(--primary);
  font-size: var(--fs-xs);
  line-height: 1.4;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.links-note {
  margin-top: 12px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

@media (max-width: 1100px) {
  .link-groups {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
