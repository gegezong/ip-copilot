<template>
  <aside class="panel">
    <template v-if="detail">
      <div class="panel-head">
        <div class="head-top">
          <span class="source" :class="`source-${detail.source_tag}`">{{ detail.source_label }}</span>
          <StatusTag :status="detail.status" />
        </div>
        <h2 class="panel-title">{{ detail.title }}</h2>
        <p v-if="detail.asset_summary" class="panel-sub">
          {{ detail.asset_summary.name }} / {{ detail.asset_summary.case_no }}
        </p>
        <router-link v-if="detail.asset_id" class="asset-link" :to="`/assets/${detail.asset_id}`">
          查看关联案件 <AppIcon name="arrow-right" :size="12" />
        </router-link>
      </div>

      <div v-if="detail.asset_summary" class="block">
        <h3 class="block-title">关联案件</h3>
        <div class="facts">
          <div class="fact"><span>阶段</span><strong>{{ detail.asset_summary.stage }}</strong></div>
          <div class="fact"><span>类型</span><strong>{{ detail.asset_summary.ip_type }}</strong></div>
          <div class="fact"><span>负责人</span><strong>{{ detail.asset_summary.owner || "待分配" }}</strong></div>
          <div class="fact"><span>案件期限</span><strong :class="{ 'empty-dash': !detail.asset_summary.due_on }">{{ formatDate(detail.asset_summary.due_on) }}</strong></div>
        </div>
      </div>

      <div v-if="detail.deadline" class="block">
        <div class="block-head">
          <h3 class="block-title">关联期限</h3>
          <span class="dl-cat" :class="detail.deadline.category">
            {{ detail.deadline.category === "fee" ? "缴费期限" : "案件流程" }}
          </span>
        </div>
        <div class="dl-card" :class="{ done: detail.deadline.status === '已完成' }">
          <div class="dl-top">
            <strong class="dl-title">{{ detail.deadline.title }}</strong>
            <span class="dl-status" :class="{ done: detail.deadline.status === '已完成', late: detail.deadline.overdue }">
              {{ detail.deadline.status === "已完成" ? "已完成" : detail.deadline.due_label }}
            </span>
          </div>
          <div class="dl-meta">
            <span>{{ detail.deadline.kind }}</span>
            <span>截止 {{ detail.deadline.due_on }}</span>
            <span v-if="detail.deadline.category === 'fee' && detail.deadline.amount">
              预计 ¥{{ formatMoney(detail.deadline.amount) }}
            </span>
          </div>
          <p v-if="detail.deadline.note" class="dl-note">{{ detail.deadline.note }}</p>
        </div>
        <p v-if="reminderClosedHint" class="dl-closed-hint">
          这条提醒已关闭，但对应期限仍待处理；可在「期限管理」中重新打开或修改期限以同步提醒。
        </p>
        <div class="dl-actions">
          <button
            v-if="detail.deadline.status !== '已完成' && !readonly"
            type="button"
            class="btn primary btn-sm"
            @click="$emit('handle-deadline', detail.deadline.id)"
          >
            办理期限
          </button>
          <router-link
            class="btn btn-sm"
            :to="{ path: '/deadlines', query: { view: 'list', scope: 'all', category: detail.deadline.category, focus: detail.deadline.id } }"
          >
            在期限管理中查看
          </router-link>
          <router-link
            v-if="detail.deadline.category === 'fee'"
            class="btn btn-sm"
            :to="{ path: '/fees', query: { keyword: detail.deadline.title, year: detail.deadline.due_on.slice(0, 4) } }"
          >
            查看费用
          </router-link>
        </div>
        <p class="dl-hint">
          提醒与期限同步：办理期限（办结 / 延期 / 指派跟进）后，这条提醒会自动更新或关闭。
        </p>
      </div>

      <div class="block">
        <h3 class="block-title">事项信息</h3>
        <div class="info-list">
          <div><span>内部跟进人</span><b>{{ detail.assignee || "未指定" }}</b></div>
          <div v-if="detail.external_owner">
            <span>外部对接人</span><b>{{ detail.external_owner }}</b>
          </div>
          <div v-if="detail.reviewer"><span>复核人</span><b>{{ detail.reviewer }}</b></div>
          <div><span>优先级</span><b>{{ detail.priority }}</b></div>
          <div><span>内部期限</span><b>{{ detail.due_label }}</b></div>
          <div v-if="detail.due_on"><span>到期提醒</span><b>{{ reminderText }}</b></div>
          <div v-for="tag in detail.tags" :key="tag"><span>标签</span><b>{{ tag }}</b></div>
        </div>
        <div v-if="detail.note" class="decided">{{ detail.note }}</div>
      </div>

      <div v-if="detail.checklist.length" class="block">
        <h3 class="block-title">复核要点</h3>
        <label v-for="(text, i) in detail.checklist" :key="i" class="check-row">
          <input
            type="checkbox"
            :checked="draftChecked[i] || false"
            :disabled="!canDecide || readonly"
            @change="updateChecked(i, ($event.target as HTMLInputElement).checked)"
          />
          <span>{{ text }}</span>
        </label>
      </div>

      <div v-if="detail.review" class="block">
        <h3 class="block-title">复核结果</h3>
        <div class="review-result">
          <StatusTag :status="detail.review.status" />
          <span v-if="detail.review.decided_by">
            {{ detail.review.decided_by }} · {{ formatDateTime(detail.review.decided_at) }}
          </span>
        </div>
        <p v-if="detail.review.note" class="review-note">{{ detail.review.note }}</p>
      </div>

      <div v-if="canDecide && !readonly" class="decision">
        <h3 class="block-title">复核决策</h3>
        <el-input v-model="note" type="textarea" :rows="2" placeholder="填写复核意见；退回时请说明原因" />
        <div class="decision-actions">
          <button type="button" class="btn" :disabled="submitting" @click="decide('退回修改')">退回修改</button>
          <button type="button" class="btn primary" :disabled="submitting" @click="decide('通过复核')">
            {{ submitting ? "提交中…" : "通过复核" }}
          </button>
        </div>
      </div>

      <div v-if="detail.history.length" class="block">
        <h3 class="block-title">处理记录</h3>
        <div class="timeline">
          <div v-for="(h, i) in detail.history" :key="i" class="timeline-item">
            <strong>{{ h.title }}</strong>
            <span v-if="h.detail">{{ h.detail }}</span>
            <span>{{ formatDateTime(h.created_at) }}</span>
          </div>
        </div>
      </div>
    </template>
    <div v-else class="panel-empty">
      <AppIcon name="review" :size="26" />
      <p>从左侧选择一条待办查看详情</p>
    </div>
  </aside>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue";
import AppIcon from "@/components/AppIcon.vue";
import StatusTag from "@/components/StatusTag.vue";
import { formatDate, formatDateTime, formatMoney } from "@/utils/format";
import type { TodoDecision, TodoDetail } from "@/types/todo";

const props = defineProps<{
  detail: TodoDetail | null;
  readonly: boolean;
  submitting: boolean;
}>();
const emit = defineEmits<{
  (e: "decide", payload: TodoDecision): void;
  (e: "handle-deadline", deadlineId: number): void;
}>();

const note = ref("");
const draftChecked = ref<boolean[]>([]);
const canDecide = computed(() => props.detail?.can_decide ?? false);
const reminderClosedHint = computed(() => {
  const d = props.detail;
  if (!d?.deadline) return false;
  return (
    d.deadline.status !== "已完成" &&
    ["已完成", "已取消"].includes(d.status)
  );
});
const reminderText = computed(() => {
  const d = props.detail;
  if (!d) return "";
  if (d.reminder_enabled === false) return "已关闭";
  const days = d.reminder_days_before ?? 0;
  const when = days ? `提前 ${days} 天` : "当天";
  const time = d.reminder_time || "09:00";
  return d.reminder_enabled === true ? `${when} ${time}` : `跟随系统 · ${when} ${time}`;
});

watch(
  () => props.detail?.id,
  () => {
    draftChecked.value = [...(props.detail?.checklist_checked ?? [])];
    if (props.detail?.checklist?.length && draftChecked.value.length !== props.detail.checklist.length) {
      draftChecked.value = props.detail.checklist.map(() => false);
    }
    note.value = "";
  },
  { immediate: true },
);

function updateChecked(index: number, value: boolean) {
  const next = [...draftChecked.value];
  next[index] = value;
  draftChecked.value = next;
}

function decide(decision: TodoDecision["decision"]) {
  emit("decide", {
    decision,
    note: note.value,
    checklist_checked: draftChecked.value,
  });
}
</script>

<style scoped>
.panel {
  display: flex;
  flex-direction: column;
  min-width: 0;
  padding: 20px;
  border: 1px solid var(--line);
  border-radius: 12px;
  background: var(--surface);
}
.panel-head {
  padding-bottom: 16px;
  border-bottom: 1px solid var(--line);
}
.head-top {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 10px;
}
.source {
  padding: 2px 8px;
  border-radius: 6px;
  background: var(--surface-soft);
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
}
.source-review,
.source-overdue,
.source-deadline,
.source-response { background: var(--surface-soft); color: var(--muted-strong); }
.panel-title {
  margin: 0;
  color: var(--ink);
  font-size: var(--fs-md);
  font-weight: 600;
}
.panel-sub {
  margin: 6px 0 0;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}
.asset-link {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  margin-top: 10px;
  color: var(--primary);
  font-size: var(--fs-xs);
  text-decoration: none;
}
.block {
  margin-top: 18px;
}
.block-title {
  margin: 0 0 10px;
  color: var(--ink);
  font-size: var(--fs-sm);
  font-weight: 600;
}
.facts {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
}
.fact strong.empty-dash {
  color: var(--empty-dash);
  font-weight: 400;
  text-align: center;
}

.fact {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 9px 11px;
  border-radius: 8px;
  background: var(--surface-soft);
}
.fact span { color: var(--muted-strong); font-size: var(--fs-2xs); }
.fact strong { color: var(--ink); font-size: var(--fs-xs); }
.block-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 10px;
}
.block-head .block-title { margin: 0; }
.dl-cat {
  padding: 1px 8px;
  border-radius: 999px;
  font-size: var(--fs-2xs);
  font-weight: 600;
  line-height: 1.6;
}
.dl-cat.fee { background: #fff0dc; color: #c45d08; }
.dl-cat.workflow { background: var(--green); color: var(--primary); }
.dl-card {
  padding: 11px 12px;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: var(--surface-soft);
}
.dl-card.done { opacity: 0.78; }
.dl-top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 8px;
}
.dl-title {
  color: var(--ink);
  font-size: var(--fs-xs);
  font-weight: 600;
  line-height: 1.5;
  word-break: break-word;
}
.dl-card.done .dl-title { text-decoration: line-through; color: var(--muted-strong); }
.dl-status {
  flex: none;
  color: var(--beige-ink);
  font-size: var(--fs-2xs);
  font-weight: 600;
  white-space: nowrap;
}
.dl-status.late { color: var(--red-ink); }
.dl-status.done { color: var(--muted-strong); }
.dl-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 10px;
  margin-top: 6px;
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
}
.dl-note {
  margin: 7px 0 0;
  color: var(--ink-2);
  font-size: var(--fs-2xs);
  line-height: 1.55;
}
.dl-closed-hint {
  margin: 8px 0 0;
  padding: 7px 9px;
  border-radius: 8px;
  background: var(--beige);
  color: var(--beige-ink-strong);
  font-size: var(--fs-2xs);
  line-height: 1.55;
}
.dl-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 10px;
}
.dl-actions .btn-sm {
  height: 32px;
  padding: 0 12px;
  font-size: var(--fs-xs);
  font-weight: 600;
  text-decoration: none;
}
.dl-hint {
  margin: 8px 0 0;
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
  line-height: 1.55;
}
.info-list { display: flex; flex-direction: column; gap: 8px; }
.info-list > div { display: flex; justify-content: space-between; gap: 10px; font-size: var(--fs-xs); }
.info-list span { color: var(--muted-strong); }
.info-list b { color: var(--ink-2); }
.check-row {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 7px 0;
  color: var(--ink-2);
  font-size: var(--fs-xs);
  cursor: pointer;
}
.check-row input { width: 14px; height: 14px; accent-color: var(--primary); }
.check-row input:focus-visible { outline: 2px solid var(--primary); outline-offset: 2px; }
.review-result { display: flex; align-items: center; gap: 10px; font-size: var(--fs-xs); color: var(--muted-strong); }
.review-note { margin: 8px 0 0; font-size: var(--fs-xs); color: var(--ink-2); line-height: 1.6; }
.decision { margin-top: 18px; }
.decision-actions { display: flex; justify-content: flex-end; gap: 8px; margin-top: 14px; }
.btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  height: 38px;
  padding: 0 16px;
  border: 1px solid var(--line);
  border-radius: var(--radius-input);
  background: var(--surface);
  color: var(--ink-2);
  font-family: inherit;
  font-size: var(--fs-sm);
  font-weight: 600;
  cursor: pointer;
  transition:
    border-color 0.16s ease,
    background-color 0.16s ease,
    color 0.16s ease;
}
.btn:hover:not(:disabled) { border-color: var(--primary); color: var(--primary); }
.btn.primary { border-color: var(--primary); background: var(--primary); color: #fff; }
.btn.primary:hover:not(:disabled) { background: var(--primary-dark); color: #fff; }
.btn:focus-visible { outline: 2px solid var(--primary); outline-offset: 2px; }
.btn:disabled { opacity: 0.5; cursor: not-allowed; }
.decided {
  margin-top: 10px;
  padding: 10px 12px;
  border-radius: var(--radius-sm);
  background: var(--surface-soft);
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  line-height: 1.6;
}
.timeline { display: flex; flex-direction: column; gap: 12px; }
.timeline-item {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding-left: 12px;
  border-left: 2px solid var(--line);
}
.timeline-item strong { color: var(--ink-2); font-size: var(--fs-xs); }
.timeline-item span { color: var(--muted-strong); font-size: var(--fs-2xs); }
.panel-empty {
  display: flex;
  flex: 1;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 12px;
  min-height: 340px;
  color: var(--muted-strong);
  font-size: var(--fs-sm);
}
.panel-empty p { margin: 0; }
</style>
