<template>
  <div class="map-panel">
    <!-- 案件基本信息 Hero 带 -->
    <header class="map-hero">
      <svg class="hero-decor" viewBox="0 0 420 180" fill="none" aria-hidden="true">
        <path
          d="M-20 150 C 70 60, 130 170, 210 96 S 350 40, 450 70"
          stroke="currentColor"
          stroke-width="1.4"
          stroke-dasharray="5 7"
        />
        <circle cx="64" cy="118" r="5" fill="currentColor" stroke="none" />
        <circle cx="210" cy="96" r="5" fill="currentColor" stroke="none" />
        <circle cx="352" cy="56" r="5" fill="currentColor" stroke="none" />
      </svg>
      <div class="hero-top">
        <button class="hero-back" type="button" @click="emit('back')">
          <AppIcon name="chevron-left" :size="15" />
          返回案件详情
        </button>
        <button v-if="session.can('progress_map')" class="hero-add" type="button" @click="openCreate">
          <AppIcon name="plus" :size="15" />
          登记进展
        </button>
      </div>
      <div class="hero-body">
        <div class="hero-title-row">
          <h2 class="hero-name" :title="asset.name">{{ asset.name }}</h2>
          <span class="hero-stage">{{ asset.stage || "未设置阶段" }}</span>
          <span v-if="asset.legal_status" class="hero-status">{{ asset.legal_status }}</span>
        </div>
        <div class="hero-meta">
          <span class="hero-chip mono">{{ asset.case_no || "暂无案号" }}</span>
          <span class="hero-chip">{{ asset.ip_type || "未分类" }}</span>
          <span v-if="asset.application_no" class="hero-chip">
            申请号 {{ asset.application_no }}
          </span>
          <span v-if="asset.filed_on" class="hero-chip">
            申请日 {{ formatDate(asset.filed_on) }}
          </span>
          <span class="hero-chip">负责人 {{ asset.owner || "待分配" }}</span>
          <span v-if="asset.agency" class="hero-chip">代理机构 {{ asset.agency }}</span>
          <span v-if="asset.company" class="hero-chip">{{ asset.company }}</span>
        </div>
      </div>
    </header>

    <!-- 统计概览 -->
    <section class="map-stats">
      <div v-for="stat in stats" :key="stat.label" class="stat-card">
        <span class="stat-icon" :class="stat.tone">
          <AppIcon :name="stat.icon" :size="17" />
        </span>
        <div class="stat-text">
          <strong>{{ stat.value }}</strong>
          <span>{{ stat.label }}</span>
        </div>
      </div>
    </section>

    <!-- 可视化区：进展路线 + 分布 -->
    <section class="map-viz">
      <div class="viz-card route-card">
        <div class="viz-head">
          <h3>
            <AppIcon name="route" :size="16" />
            进展路线
          </h3>
          <span>由含阶段变更的记录按时间自动串联</span>
        </div>
        <div v-if="routeNodes.length" class="route-scroll">
          <div class="route-track">
            <template v-for="(node, index) in routeNodes" :key="node.id">
              <div class="route-node">
                <span class="route-dot" :class="toneOf(node.event_type)" />
                <span class="route-date">{{ formatRouteDate(node.occurred_at) }}</span>
                <span class="route-stage">{{ node.stage_to }}</span>
                <span class="route-type" :title="node.event_type">{{ node.event_type }}</span>
              </div>
              <span v-if="index < routeNodes.length - 1" class="route-link" aria-hidden="true" />
            </template>
          </div>
        </div>
        <div v-else class="viz-empty">
          <AppIcon name="route" :size="22" />
          <p>登记进展时选择「阶段变更」，这里会自动生成案件的行进路线</p>
        </div>
      </div>

      <div class="viz-side">
        <div class="viz-card">
          <div class="viz-head">
            <h3>
              <AppIcon name="review" :size="16" />
              事件类型
            </h3>
            <span>Top 6</span>
          </div>
          <div v-if="typeStats.length" class="bar-list">
            <div v-for="item in typeStats" :key="item.label" class="bar-row">
              <span class="bar-label" :title="item.label">{{ item.label }}</span>
              <span class="bar-track">
                <i
                  class="bar-fill"
                  :class="toneOf(item.label)"
                  :style="{ width: `${Math.max(10, (item.count / maxTypeCount) * 100)}%` }"
                />
              </span>
              <span class="bar-count">{{ item.count }}</span>
            </div>
          </div>
          <p v-else class="viz-empty-inline">暂无数据</p>
        </div>

        <div class="viz-card">
          <div class="viz-head">
            <h3>
              <AppIcon name="share" :size="16" />
              来源构成
            </h3>
          </div>
          <div v-if="sourceStats.length" class="source-list">
            <div v-for="item in sourceStats" :key="item.label" class="source-row">
              <span class="source-name">{{ item.label }}</span>
              <span class="source-track">
                <i :style="{ width: `${item.percent}%` }" />
              </span>
              <span class="source-value">{{ item.count }} · {{ item.percent }}%</span>
            </div>
          </div>
          <p v-else class="viz-empty-inline">暂无数据</p>
        </div>
      </div>
    </section>

    <!-- 进展时间线 -->
    <section class="feed-card">
      <div class="feed-head">
        <h3>
          <AppIcon name="list" :size="16" />
          进展时间线
          <span class="feed-count">{{ events.length }} 条</span>
        </h3>
        <button v-if="session.can('progress_map')" class="btn btn-primary btn-small" type="button" @click="openCreate">
          <AppIcon name="plus" :size="13" />
          登记进展
        </button>
      </div>

      <div v-if="loading" class="feed-state">
        <span class="loading-dot" />
        正在加载进展记录…
      </div>

      <div v-else-if="!events.length" class="feed-empty">
        <span class="empty-icon">
          <AppIcon name="route" :size="26" />
        </span>
        <strong>还没有自主进展记录</strong>
        <p>不套用固定阶段模板，按实际跟进情况填写一张表单，系统会自动整理成时间线与进展地图。</p>
        <button v-if="session.can('progress_map')" class="btn btn-primary" type="button" @click="openCreate">
          <AppIcon name="plus" :size="14" />
          登记第一条进展
        </button>
      </div>

      <template v-else>
        <div v-for="group in groupedEvents" :key="group.key" class="feed-group">
          <div class="group-label">
            <span>{{ group.label }}</span>
            <i>{{ group.items.length }}</i>
          </div>
          <article
            v-for="(ev, index) in group.items"
            :key="ev.id"
            class="event-card"
            :style="{ animationDelay: `${Math.min(index * 55, 330)}ms` }"
          >
            <span class="event-rail">
              <span class="event-dot" :class="toneOf(ev.event_type)" />
            </span>
            <div class="event-body">
              <div class="event-head">
                <span class="event-type" :class="toneOf(ev.event_type)">{{ ev.event_type }}</span>
                <span class="event-time">
                  <AppIcon name="clock" :size="12" />
                  {{ formatDateTime(ev.occurred_at) }}
                </span>
                <span v-if="ev.source" class="event-source">
                  <AppIcon name="pin" :size="12" />
                  {{ ev.source }}<template v-if="ev.source_detail"> · {{ ev.source_detail }}</template>
                </span>
                <span v-if="session.can('progress_map')" class="event-ops">
                  <button type="button" title="编辑" @click="openEdit(ev)">
                    <AppIcon name="pencil" :size="14" />
                  </button>
                  <button type="button" title="删除" class="danger" @click="removeEvent(ev)">
                    <AppIcon name="trash" :size="14" />
                  </button>
                </span>
              </div>

              <div v-if="ev.stage_to" class="stage-change">
                <span class="stage-pill from">{{ ev.stage_from || "未设置" }}</span>
                <AppIcon name="arrow-right" :size="13" />
                <span class="stage-pill to">{{ ev.stage_to }}</span>
              </div>

              <p v-if="ev.content" class="event-content">{{ ev.content }}</p>

              <div v-if="ev.materials.length" class="material-list">
                <span v-for="name in ev.materials" :key="name" class="material-chip">
                  <AppIcon name="doc" :size="12" />
                  {{ name }}
                </span>
              </div>

              <div v-if="ev.handler || ev.created_by" class="event-foot">
                <span v-if="ev.handler" class="event-handler">
                  <AppIcon name="user" :size="12" />
                  当前处理方：{{ ev.handler }}
                </span>
                <span v-if="ev.created_by" class="event-creator">登记人 {{ ev.created_by }}</span>
              </div>
            </div>
          </article>
        </div>
      </template>
    </section>

    <ProgressEventDialog
      :model-value="dialogVisible"
      :asset="asset"
      :event="editingEvent"
      :stage-options="stageOptions"
      :owners="owners"
      @close="dialogVisible = false"
      @saved="handleSaved"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { ElMessage, ElMessageBox } from "element-plus";
import AppIcon from "@/components/AppIcon.vue";
import ProgressEventDialog from "@/components/ProgressEventDialog.vue";
import { api } from "@/api/client";
import { useSessionStore } from "@/stores/session";
import type { AssetDetail, ProgressEvent } from "@/types/ip";
import { formatDate, formatDateTime, parseServerDateTime } from "@/utils/format";

const props = defineProps<{
  asset: AssetDetail;
  stageOptions?: string[];
  owners?: string[];
}>();

const emit = defineEmits<{
  (e: "back"): void;
  /** 事件保存后案件阶段可能被同步，父组件需重新拉取详情 */
  (e: "changed"): void;
}>();

const session = useSessionStore();

const events = ref<ProgressEvent[]>([]);
const loading = ref(true);
const dialogVisible = ref(false);
const editingEvent = ref<ProgressEvent | null>(null);

type Tone = "green" | "rust" | "gold" | "blue" | "plum" | "gray";

/** 按事件类型语义分配色彩，形成可识别的视觉编码 */
function toneOf(eventType: string): Tone {
  const text = eventType || "";
  if (/审查意见|驳回|补正|复审|无效|纠纷/.test(text)) return "rust";
  if (/授权|受理|登记|办结|完成|缴费|年费/.test(text)) return "green";
  if (/费用|退款|资助/.test(text)) return "gold";
  if (/沟通|电话|会议|交接|客户|代理/.test(text)) return "blue";
  if (/评审|复核|检索|分析|报告|调研/.test(text)) return "plum";
  return "gray";
}

const stats = computed(() => {
  const now = new Date();
  const monthPrefix = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;
  const monthCount = events.value.filter((ev) => {
    const d = parseServerDateTime(ev.occurred_at);
    return (
      d &&
      `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}` === monthPrefix
    );
  }).length;
  const stageCount = events.value.filter(
    (ev) => ev.stage_to && ev.stage_from !== ev.stage_to,
  ).length;
  const materialCount = events.value.reduce((sum, ev) => sum + ev.materials.length, 0);
  return [
    { label: "进展事件", value: events.value.length, icon: "route", tone: "green" as Tone },
    { label: "本月新增", value: monthCount, icon: "calendar", tone: "blue" as Tone },
    { label: "阶段变更", value: stageCount, icon: "workflow", tone: "gold" as Tone },
    { label: "关联材料", value: materialCount, icon: "doc", tone: "plum" as Tone },
  ];
});

const typeStats = computed(() => {
  const map = new Map<string, number>();
  events.value.forEach((ev) => map.set(ev.event_type, (map.get(ev.event_type) ?? 0) + 1));
  return [...map.entries()]
    .map(([label, count]) => ({ label, count }))
    .sort((a, b) => b.count - a.count)
    .slice(0, 6);
});

const maxTypeCount = computed(() => typeStats.value[0]?.count ?? 1);

const sourceStats = computed(() => {
  const map = new Map<string, number>();
  events.value.forEach((ev) => {
    const label = ev.source || "未填写";
    map.set(label, (map.get(label) ?? 0) + 1);
  });
  const total = events.value.length || 1;
  return [...map.entries()]
    .map(([label, count]) => ({
      label,
      count,
      percent: Math.round((count / total) * 100),
    }))
    .sort((a, b) => b.count - a.count)
    .slice(0, 5);
});

/** 路线节点：真正发生阶段变化的事件，按时间正序串联 */
const routeNodes = computed(() =>
  events.value
    .filter((ev) => ev.stage_to && ev.stage_from !== ev.stage_to)
    .slice()
    .reverse(),
);

function formatRouteDate(value: string): string {
  const d = parseServerDateTime(value);
  if (!d) return "";
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

const groupedEvents = computed(() => {
  const groups: { key: string; label: string; items: ProgressEvent[] }[] = [];
  for (const ev of events.value) {
    const d = parseServerDateTime(ev.occurred_at);
    const key = d ? `${d.getFullYear()}-${d.getMonth()}` : "unknown";
    const label = d ? `${d.getFullYear()} 年 ${d.getMonth() + 1} 月` : "时间未记录";
    let group = groups.find((item) => item.key === key);
    if (!group) {
      group = { key, label, items: [] };
      groups.push(group);
    }
    group.items.push(ev);
  }
  return groups;
});

async function load() {
  loading.value = true;
  try {
    const data = await api.listProgressEvents(props.asset.id);
    events.value = data.items ?? [];
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "进展记录加载失败");
  } finally {
    loading.value = false;
  }
}

function openCreate() {
  editingEvent.value = null;
  dialogVisible.value = true;
}

function openEdit(event: ProgressEvent) {
  editingEvent.value = event;
  dialogVisible.value = true;
}

async function removeEvent(event: ProgressEvent) {
  try {
    await ElMessageBox.confirm(
      `确定删除进展记录「${event.event_type}」吗？此操作不可恢复。`,
      "删除进展记录",
      {
        confirmButtonText: "删除",
        cancelButtonText: "取消",
        type: "warning",
        confirmButtonClass: "el-button--danger",
      },
    );
  } catch {
    return;
  }
  try {
    await api.deleteProgressEvent(props.asset.id, event.id);
    events.value = events.value.filter((item) => item.id !== event.id);
    ElMessage.success("进展记录已删除");
    emit("changed");
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "删除失败");
  }
}

function handleSaved() {
  dialogVisible.value = false;
  void load();
  emit("changed");
}

onMounted(() => {
  void load();
});
</script>

<style scoped>
.map-panel {
  /* 组件级语义色板：统一收口硬编码色值，映射到主题色 */
  --map-green: var(--green-ink);
  --map-green-soft: var(--green);
  --map-rust: var(--red-ink);
  --map-rust-soft: var(--red);
  --map-gold: var(--amber-ink);
  --map-gold-soft: var(--amber);
  --map-blue: var(--blue-ink);
  --map-blue-soft: var(--blue);
  --map-plum: var(--violet-ink);
  --map-plum-soft: var(--violet);
  --map-gray: var(--gray-ink);
  --map-gray-soft: var(--gray);
  --map-hero-start: #244a38;
  --map-hero-mid: #2e5b45;
  --map-hero-end: #3a644c;
  --map-on-hero: #eef4ee;
  --map-on-hero-soft: #eaf3eb;
  --map-on-hero-strong: #f3f8f2;
  --map-line-strong: #b9cbbb;
  --map-bar-start: #5d8a68;
  --map-bar-end: #8bb594;
  display: flex;
  flex-direction: column;
  gap: 18px;
}

/* ---------------- Hero 信息带 ---------------- */
.map-hero {
  position: relative;
  overflow: hidden;
  padding: 18px 24px 22px;
  border-radius: var(--radius);
  color: var(--map-on-hero);
  background:
    radial-gradient(120% 160% at 88% -30%, rgba(126, 178, 143, 0.35) 0%, rgba(126, 178, 143, 0) 55%),
    linear-gradient(132deg, var(--map-hero-start) 0%, var(--map-hero-mid) 52%, var(--map-hero-end) 100%);
  box-shadow: 0 14px 34px -20px rgba(31, 58, 43, 0.65);
}

.hero-decor {
  position: absolute;
  top: 0;
  right: 0;
  width: 46%;
  height: 100%;
  color: rgba(196, 226, 205, 0.55);
  pointer-events: none;
}

.hero-top {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 16px;
}

.hero-back {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 5px 12px 5px 8px;
  border: 1px solid rgba(255, 255, 255, 0.22);
  border-radius: var(--radius-pill);
  background: rgba(255, 255, 255, 0.08);
  color: var(--map-on-hero-soft);
  font-size: var(--fs-xs);
  font-family: inherit;
  cursor: pointer;
  transition: background-color 0.16s ease, border-color 0.16s ease;
}

.hero-back:hover {
  background: rgba(255, 255, 255, 0.16);
  border-color: rgba(255, 255, 255, 0.4);
}

.hero-back:focus-visible,
.hero-add:focus-visible {
  outline: 2px solid var(--surface);
  outline-offset: 2px;
}

.hero-back:disabled,
.hero-add:disabled {
  cursor: not-allowed;
  opacity: 0.5;
}

.hero-add {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 7px 16px;
  border: none;
  border-radius: var(--radius-pill);
  background: var(--map-on-hero-strong);
  color: var(--primary-dark);
  font-size: var(--fs-xs);
  font-weight: 700;
  font-family: inherit;
  cursor: pointer;
  box-shadow: 0 6px 18px -8px rgba(0, 0, 0, 0.5);
  transition: transform 0.15s ease, box-shadow 0.15s ease;
}

.hero-add:hover {
  transform: translateY(-1px);
  box-shadow: 0 10px 22px -8px rgba(0, 0, 0, 0.55);
}

.hero-body {
  position: relative;
  min-width: 0;
}

.hero-title-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
}

.hero-name {
  margin: 0;
  max-width: 100%;
  color: var(--surface);
  font-size: var(--fs-xl);
  font-weight: 700;
  line-height: 1.4;
  letter-spacing: 0.2px;
  overflow-wrap: anywhere;
}

.hero-stage,
.hero-status {
  flex: 0 0 auto;
  padding: 3px 12px;
  border-radius: var(--radius-sm);
  font-size: var(--fs-2xs);
  font-weight: 600;
  white-space: nowrap;
}

.hero-stage {
  background: rgba(214, 236, 219, 0.92);
  color: var(--primary-dark);
}

.hero-status {
  border: 1px solid rgba(255, 255, 255, 0.35);
  color: var(--map-on-hero-soft);
}

.hero-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 12px;
}

.hero-chip {
  padding: 3px 10px;
  border-radius: var(--radius-sm);
  background: rgba(255, 255, 255, 0.1);
  color: rgba(238, 246, 239, 0.86);
  font-size: var(--fs-2xs);
  white-space: nowrap;
}

.hero-chip.mono {
  font-variant-numeric: tabular-nums;
  letter-spacing: 0.4px;
}

/* ---------------- 统计卡片 ---------------- */
.map-stats {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
}

.stat-card {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 15px 18px;
  border: 1px solid var(--line);
  border-radius: var(--radius-lg);
  background: var(--surface);
  transition: transform 0.18s ease, box-shadow 0.18s ease;
}

.stat-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 12px 26px -18px rgba(34, 58, 44, 0.45);
}

.stat-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 38px;
  height: 38px;
  border-radius: var(--radius-md);
  flex: 0 0 auto;
}

.stat-icon.green {
  background: var(--map-green-soft);
  color: var(--map-green);
}
.stat-icon.blue {
  background: var(--map-blue-soft);
  color: var(--map-blue);
}
.stat-icon.gold {
  background: var(--map-gold-soft);
  color: var(--map-gold);
}
.stat-icon.plum {
  background: var(--map-plum-soft);
  color: var(--map-plum);
}

.stat-text {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.stat-text strong {
  color: var(--ink);
  font-size: var(--fs-xl);
  font-weight: 700;
  line-height: 1.15;
  font-variant-numeric: tabular-nums;
}

.stat-text span {
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
}

/* ---------------- 可视化区 ---------------- */
.map-viz {
  display: grid;
  grid-template-columns: minmax(0, 1.65fr) minmax(280px, 1fr);
  gap: 14px;
}

.viz-side {
  display: flex;
  flex-direction: column;
  gap: 14px;
  min-width: 0;
}

.viz-card {
  padding: 16px 18px;
  border: 1px solid var(--line);
  border-radius: var(--radius-lg);
  background: var(--surface);
  min-width: 0;
}

.viz-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 14px;
}

.viz-head h3 {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  margin: 0;
  color: var(--ink);
  font-size: var(--fs-sm);
  font-weight: 700;
}

.viz-head h3 :svg {
  color: var(--primary);
}

.viz-head > span {
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
}

/* 路线图 */
.route-scroll {
  overflow-x: auto;
  padding-bottom: 4px;
}

.route-track {
  display: flex;
  align-items: stretch;
  min-width: min-content;
  padding: 6px 2px 10px;
}

.route-node {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 5px;
  width: 118px;
  flex: 0 0 118px;
  text-align: center;
}

.route-dot {
  width: 13px;
  height: 13px;
  border-radius: 50%;
  background: var(--map-green);
  box-shadow: 0 0 0 4px var(--map-green-soft);
}

.route-date {
  margin-top: 4px;
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
  font-variant-numeric: tabular-nums;
}

.route-stage {
  color: var(--ink);
  font-size: var(--fs-xs);
  font-weight: 700;
}

.route-type {
  max-width: 100%;
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
  line-height: 1.4;
  overflow: hidden;
  text-overflow: ellipsis;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
}

.route-link {
  align-self: flex-start;
  flex: 0 0 34px;
  width: 34px;
  height: 2px;
  margin-top: 11px;
  background: repeating-linear-gradient(90deg, var(--map-line-strong) 0 5px, transparent 5px 10px);
}

.viz-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  padding: 22px 12px;
  color: var(--muted-strong);
  text-align: center;
}

.viz-empty :svg {
  color: var(--map-line-strong);
}

.viz-empty p {
  margin: 0;
  font-size: var(--fs-xs);
  line-height: 1.6;
}

.viz-empty-inline {
  margin: 0;
  padding: 8px 0;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

/* 条形分布 */
.bar-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.bar-row {
  display: grid;
  grid-template-columns: 96px minmax(0, 1fr) 26px;
  align-items: center;
  gap: 10px;
}

.bar-label {
  color: var(--ink-2);
  font-size: var(--fs-2xs);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.bar-track {
  height: 8px;
  border-radius: var(--radius-pill);
  background: var(--surface-soft);
  overflow: hidden;
}

.bar-fill {
  display: block;
  height: 100%;
  border-radius: var(--radius-pill);
  background: var(--map-green);
  transition: width 0.5s cubic-bezier(0.22, 0.8, 0.32, 1);
}

.bar-fill.rust {
  background: var(--map-rust);
}
.bar-fill.gold {
  background: var(--map-gold);
}
.bar-fill.blue {
  background: var(--map-blue);
}
.bar-fill.plum {
  background: var(--map-plum);
}
.bar-fill.gray {
  background: var(--map-gray);
}

.bar-count {
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
  text-align: right;
  font-variant-numeric: tabular-nums;
}

/* 来源构成 */
.source-list {
  display: flex;
  flex-direction: column;
  gap: 11px;
}

.source-row {
  display: grid;
  grid-template-columns: 86px minmax(0, 1fr) 64px;
  align-items: center;
  gap: 10px;
}

.source-name {
  color: var(--ink-2);
  font-size: var(--fs-2xs);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.source-track {
  height: 6px;
  border-radius: var(--radius-pill);
  background: var(--surface-soft);
  overflow: hidden;
}

.source-track i {
  display: block;
  height: 100%;
  border-radius: var(--radius-pill);
  background: linear-gradient(90deg, var(--map-bar-start), var(--map-bar-end));
  transition: width 0.5s cubic-bezier(0.22, 0.8, 0.32, 1);
}

.source-value {
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
  text-align: right;
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}

/* ---------------- 时间线 ---------------- */
.feed-card {
  padding: 18px 22px 22px;
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--surface);
}

.feed-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding-bottom: 14px;
  border-bottom: 1px solid var(--line);
}

.feed-head h3 {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  margin: 0;
  color: var(--ink);
  font-size: var(--fs-md);
  font-weight: 700;
}

.feed-head h3 :svg {
  color: var(--primary);
}

.feed-count {
  padding: 1px 9px;
  border-radius: var(--radius-pill);
  background: var(--primary-soft);
  color: var(--primary);
  font-size: var(--fs-2xs);
  font-weight: 600;
}

.feed-state {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 48px 0;
  color: var(--muted-strong);
  font-size: var(--fs-sm);
}

.loading-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--primary);
  animation: pulse 1s ease-in-out infinite;
}

@keyframes pulse {
  0%,
  100% {
    opacity: 0.35;
    transform: scale(0.85);
  }
  50% {
    opacity: 1;
    transform: scale(1.1);
  }
}

.feed-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
  padding: 46px 20px;
  text-align: center;
}

.empty-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 58px;
  height: 58px;
  border-radius: var(--radius-lg);
  background: var(--primary-soft);
  color: var(--primary);
}

.feed-empty strong {
  color: var(--ink);
  font-size: var(--fs-sm);
}

.feed-empty p {
  max-width: 460px;
  margin: 0 0 6px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  line-height: 1.7;
}

.feed-group {
  padding-top: 16px;
}

.group-label {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 12px;
  color: var(--ink-2);
  font-size: var(--fs-xs);
  font-weight: 700;
  letter-spacing: 0.5px;
}

.group-label i {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 20px;
  height: 18px;
  padding: 0 6px;
  border-radius: var(--radius-pill);
  background: var(--surface-soft);
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
  font-style: normal;
  font-weight: 600;
}

.event-card {
  display: flex;
  align-items: stretch;
  gap: 12px;
  padding: 4px 8px 4px 0;
  border-radius: var(--radius-lg);
  animation: event-rise 0.45s cubic-bezier(0.22, 0.8, 0.32, 1) both;
  transition: background-color 0.15s ease;
}

.event-card:hover {
  background: var(--surface-soft);
}

@keyframes event-rise {
  from {
    opacity: 0;
    transform: translateY(12px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

.event-rail {
  position: relative;
  flex: 0 0 16px;
  width: 16px;
}

.event-card:not(:last-child) .event-rail::after {
  content: "";
  position: absolute;
  left: 50%;
  top: 18px;
  bottom: -12px;
  width: 2px;
  transform: translateX(-50%);
  background: var(--line);
}

.event-dot {
  position: relative;
  z-index: 1;
  display: block;
  width: 12px;
  height: 12px;
  margin: 7px auto 0;
  border-radius: 50%;
  background: var(--map-green);
  box-shadow: 0 0 0 3px var(--map-green-soft);
}

.event-dot.rust {
  background: var(--map-rust);
  box-shadow: 0 0 0 3px var(--map-rust-soft);
}
.event-dot.gold {
  background: var(--map-gold);
  box-shadow: 0 0 0 3px var(--map-gold-soft);
}
.event-dot.blue {
  background: var(--map-blue);
  box-shadow: 0 0 0 3px var(--map-blue-soft);
}
.event-dot.plum {
  background: var(--map-plum);
  box-shadow: 0 0 0 3px var(--map-plum-soft);
}
.event-dot.gray {
  background: var(--map-gray);
  box-shadow: 0 0 0 3px var(--map-gray-soft);
}

.event-body {
  flex: 1 1 auto;
  min-width: 0;
  padding: 8px 10px 12px 4px;
}

.event-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 12px;
}

.event-type {
  padding: 2px 11px;
  border-radius: var(--radius-sm);
  background: var(--map-green-soft);
  color: var(--map-green);
  font-size: var(--fs-xs);
  font-weight: 700;
  white-space: nowrap;
}

.event-type.rust {
  background: var(--map-rust-soft);
  color: var(--map-rust);
}
.event-type.gold {
  background: var(--map-gold-soft);
  color: var(--map-gold);
}
.event-type.blue {
  background: var(--map-blue-soft);
  color: var(--map-blue);
}
.event-type.plum {
  background: var(--map-plum-soft);
  color: var(--map-plum);
}
.event-type.gray {
  background: var(--map-gray-soft);
  color: var(--map-gray);
}

.event-time,
.event-source {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
}

.event-time {
  font-variant-numeric: tabular-nums;
}

.event-ops {
  display: inline-flex;
  gap: 2px;
  margin-left: auto;
  opacity: 0;
  transition: opacity 0.15s ease;
}

.event-card:hover .event-ops,
.event-ops:focus-within {
  opacity: 1;
}

.event-ops button {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 26px;
  height: 26px;
  border: none;
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--muted-strong);
  cursor: pointer;
  transition: background-color 0.14s ease, color 0.14s ease;
}

.event-ops button:hover {
  background: var(--line);
  color: var(--ink);
}

.event-ops button:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: 1px;
}

.event-ops button:disabled {
  cursor: not-allowed;
  opacity: 0.5;
}

.event-ops button.danger:hover {
  background: var(--map-rust-soft);
  color: var(--map-rust);
}

.stage-change {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  margin-top: 9px;
  color: var(--muted-strong);
}

.stage-pill {
  padding: 2px 10px;
  border-radius: var(--radius-sm);
  font-size: var(--fs-2xs);
  font-weight: 600;
}

.stage-pill.from {
  background: var(--surface-soft);
  color: var(--muted-strong);
  text-decoration: line-through;
  text-decoration-color: rgba(0, 0, 0, 0.25);
}

.stage-pill.to {
  background: var(--map-green-soft);
  color: var(--map-green);
}

.event-content {
  margin: 9px 0 0;
  color: var(--ink-2);
  font-size: var(--fs-xs);
  line-height: 1.75;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.material-list {
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
  margin-top: 10px;
}

.material-chip {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  max-width: 100%;
  padding: 3px 10px;
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
  background: var(--surface);
  color: var(--ink-2);
  font-size: var(--fs-2xs);
}

.material-chip :svg {
  flex: 0 0 auto;
  color: var(--primary);
}

.event-foot {
  display: flex;
  flex-wrap: wrap;
  gap: 14px;
  margin-top: 10px;
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
}

.event-handler,
.event-creator {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

@media (max-width: 1080px) {
  .map-viz {
    grid-template-columns: minmax(0, 1fr);
  }
}

@media (max-width: 760px) {
  .map-stats {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .map-hero {
    padding: 16px 18px 18px;
  }
  .hero-decor {
    width: 70%;
    opacity: 0.5;
  }
  .feed-card {
    padding: 16px 14px 18px;
  }
  .event-ops {
    opacity: 1;
  }
}

@media (prefers-reduced-motion: reduce) {
  .map-panel,
  .event-card,
  .stat-card,
  .bar-fill,
  .source-track i {
    animation: none !important;
    transition: none !important;
  }
}
</style>
