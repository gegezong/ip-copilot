<template>
  <section class="card rules-card setting-card">
    <div class="card-head">
      <div class="card-heading">
        <span class="card-badge">
          <AppIcon name="checkbox" :size="17" />
        </span>
        <div>
          <h2 class="card-title">待办规则</h2>
          <p class="card-subtitle">
            默认仅启用 3 条核心规则（期限提醒、待答复任务、归档关闭），避免自动生成过多待办；其余规则保持关闭，可按需开启。
          </p>
        </div>
      </div>
      <div class="master-switch" :class="{ on: draft.enabled }">
        <span class="master-text">{{ draft.enabled ? "自动规则已启用" : "自动规则已关闭" }}</span>
        <el-switch v-model="draft.enabled" />
      </div>
    </div>

    <div v-if="loading" class="hint">规则加载中…</div>
    <template v-else-if="config">
      <div v-if="!draft.enabled" class="off-banner">
        <AppIcon name="info" :size="14" />
        <span>自动规则当前已关闭：保存后系统不会按规则自动生成或关闭待办，仅保留手动待办与已生成事项。</span>
      </div>

      <div class="section-head">
        <span class="section-title">基础设置</span>
        <span class="section-desc">对下方全部自动规则生效的通用选项</span>
      </div>
      <div class="base-grid">
        <div class="base-item">
          <div class="base-head">
            <span class="base-label">默认办理天数</span>
            <div class="day-input">
              <el-input-number
                v-model="draft.default_due_days"
                :min="1"
                :max="30"
                size="small"
                controls-position="right"
              />
              <span class="unit">天</span>
            </div>
          </div>
          <p class="base-desc">未取到具体期限时的兜底天数，默认 3 天。</p>
        </div>
        <div class="base-item">
          <div class="base-head">
            <span class="base-label">通过复核需勾选全部要点</span>
            <el-switch v-model="draft.require_all_checklist" size="small" />
          </div>
          <p class="base-desc">开启后，复核必须勾选全部要点才能通过；关闭后可直接通过复核。</p>
        </div>
        <div class="base-item">
          <div class="base-head">
            <span class="base-label">复核退回自动回退阶段</span>
            <el-switch v-model="draft.auto_back_stage_on_return" size="small" />
          </div>
          <p class="base-desc">开启后，复核选择「退回修改」时案件阶段自动回退到「撰写中」。</p>
        </div>
      </div>

      <div class="section-head rules-head">
        <span class="section-title">自动规则</span>
        <span class="section-count">已启用 {{ enabledCount }} / {{ draft.rules.length }} 条</span>
      </div>
      <div class="rule-list">
        <div
          v-for="(rule, index) in draft.rules"
          :key="rule.key"
          class="rule-row"
          :class="{ 'is-off': !rule.enabled }"
        >
          <el-switch v-model="rule.enabled" />
          <div class="rule-info">
            <div class="rule-top">
              <span class="rule-name">{{ displayName(rule) }}</span>
              <span v-if="CORE_RULE_KEYS.has(rule.key)" class="rule-core">核心</span>
              <span class="rule-kind" :class="ruleViews[index]?.tone">
                {{ ruleViews[index]?.kind }}
              </span>
            </div>
            <div class="rule-flow">
              <span class="flow-tag trigger">触发</span>
              <span class="flow-text">{{ ruleViews[index]?.trigger }}</span>
              <AppIcon name="arrow-right" :size="13" class="flow-arrow" />
              <span class="flow-tag action">动作</span>
              <span class="flow-text strong">{{ ruleViews[index]?.action }}</span>
            </div>
            <div v-if="ruleViews[index]?.details.length" class="rule-details">
              <span
                v-for="detail in ruleViews[index]?.details ?? []"
                :key="detail"
                class="detail-chip"
              >
                {{ detail }}
              </span>
            </div>
          </div>
          <div class="rule-order" aria-label="调整规则顺序">
            <button
              class="icon-btn"
              type="button"
              title="上移规则"
              :disabled="index === 0"
              @click="move(index, -1)"
            >
              <AppIcon name="chevron-down" :size="14" class="flip" />
            </button>
            <button
              class="icon-btn"
              type="button"
              title="下移规则"
              :disabled="index === draft.rules.length - 1"
              @click="move(index, 1)"
            >
              <AppIcon name="chevron-down" :size="14" />
            </button>
          </div>
        </div>
        <div v-if="!draft.rules.length" class="empty-rules">暂无自动规则</div>
      </div>

      <div class="card-actions">
        <span class="save-state" :class="{ dirty }">
          {{ dirty ? "有未保存的修改" : "当前配置已保存" }}
        </span>
        <div class="action-buttons">
          <button
            class="btn btn-ghost btn-small"
            type="button"
            :disabled="saving || !dirty"
            @click="reset"
          >
            还原
          </button>
          <button
            class="btn btn-primary btn-small"
            type="button"
            :disabled="saving || !dirty"
            @click="save"
          >
            {{ saving ? "保存中…" : "保存规则" }}
          </button>
        </div>
      </div>
    </template>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { ElMessage } from "element-plus";
import AppIcon from "@/components/AppIcon.vue";
import { todoApi } from "@/api/client";
import type { TodoRulesConfig } from "@/types/todo";

type TodoRule = TodoRulesConfig["rules"][number];
type RuleTone = "review" | "task" | "close" | "sync" | "combo" | "other";

interface RuleView {
  trigger: string;
  action: string;
  details: string[];
  kind: string;
  tone: RuleTone;
}

interface ActionView {
  text: string;
  details: string[];
  kind: string;
  tone: RuleTone;
}

/** 默认保留的核心规则：期限提醒、待答复流程任务、归档关闭 */
const CORE_RULE_KEYS = new Set(["deadline_warning", "response_on_pending", "close_on_archive"]);

const FIELD_LABELS: Record<string, string> = {
  owner: "负责人",
  due_on: "截止日期",
  stage: "阶段",
  legal_status: "法律状态",
  ip_type: "专利类型",
  company: "公司",
  center: "申请中心",
  agency: "代理机构",
  name: "名称",
  application_no: "申请号",
  grant_no: "授权号",
  filed_on: "申请日",
  granted_on: "授权日",
};

function emptyConfig(): TodoRulesConfig {
  return {
    enabled: true,
    default_due_days: 3,
    require_all_checklist: true,
    auto_back_stage_on_return: false,
    checklists: {},
    rules: [],
  };
}

const config = ref<TodoRulesConfig | null>(null);
const draft = ref<TodoRulesConfig>(emptyConfig());
const loading = ref(false);
const saving = ref(false);

const dirty = computed(() => JSON.stringify(config.value) !== JSON.stringify(draft.value));
const enabledCount = computed(() => draft.value.rules.filter((rule) => rule.enabled).length);
const ruleViews = computed(() =>
  draft.value.rules.map((rule) => buildRuleView(rule, draft.value.checklists ?? {})),
);

onMounted(load);

async function load() {
  loading.value = true;
  try {
    config.value = await todoApi.rules();
    draft.value = JSON.parse(JSON.stringify(config.value));
  } catch {
    config.value = null;
    draft.value = emptyConfig();
  } finally {
    loading.value = false;
  }
}

function reset() {
  draft.value = config.value ? JSON.parse(JSON.stringify(config.value)) : emptyConfig();
}

async function save() {
  saving.value = true;
  try {
    config.value = await todoApi.saveRules(draft.value);
    draft.value = JSON.parse(JSON.stringify(config.value));
    ElMessage.success("待办规则已保存");
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "保存失败");
  } finally {
    saving.value = false;
  }
}

function move(index: number, delta: number) {
  const rules = draft.value?.rules;
  if (!rules) return;
  const target = index + delta;
  if (target < 0 || target >= rules.length) return;
  const [item] = rules.splice(index, 1);
  rules.splice(target, 0, item);
}

/* ---------- 规则中文说明：不向用户展示 key / event / action 等英文原字段 ---------- */

function textList(value: unknown): string[] {
  return Array.isArray(value)
    ? value.map((item) => String(item).trim()).filter(Boolean)
    : [];
}

/** 规则标题兜底：避免自定义规则退回成英文 key 直接展示 */
function displayName(rule: TodoRule): string {
  const name = (rule.name ?? "").trim();
  if (name && name !== rule.key && !/^[a-z0-9_\-]+$/i.test(name)) return name;
  return "自动规则";
}

function describeTrigger(rule: TodoRule): string {
  const cond = rule.conditions ?? {};
  switch (rule.event) {
    case "stage_changed": {
      const to = textList(cond.to_stage);
      const from = textList(cond.from_stage);
      if (to.length) return `案件进入「${to.join("、")}」阶段`;
      if (from.length) return `案件离开「${from.join("、")}」阶段`;
      return "案件阶段发生变化";
    }
    case "review_decided": {
      const decisions = textList(cond.decision);
      return decisions.length ? `复核结果为「${decisions.join("、")}」` : "复核产生结果";
    }
    case "asset_updated": {
      const fields = [
        ...new Set(textList(cond.changed_fields).map((field) => FIELD_LABELS[field] ?? "案件信息")),
      ];
      return fields.length ? `案件${fields.join("、")}发生变化` : "案件信息发生变化";
    }
    case "asset_created":
      return "新建案件时";
    case "deadline_changed":
      return "出现或变更办理期限时";
    case "stage_closed":
      return "案件阶段归档时";
    default:
      return "案件发生变化时";
  }
}

function personLabel(value: unknown, fallback: string): string {
  const key = String(value ?? "").trim();
  if (key === "admin_role") return "管理员";
  if (!key || key === "asset_owner") return fallback;
  if (key.startsWith("fixed:")) return key.slice(6).trim() || fallback;
  return fallback;
}

function describeDue(due: unknown): string {
  if (!due || typeof due !== "object") return "";
  const data = due as Record<string, unknown>;
  const mode = String(data.mode ?? "");
  const fallbackDays = Number(data.fallback_days ?? 0);
  if (mode === "asset_due") {
    return fallbackDays
      ? `随案件截止日期（未填写时 ${fallbackDays} 天后）`
      : "随案件截止日期";
  }
  if (mode === "transition_due") {
    return fallbackDays
      ? `随阶段流转日期（未填写时 ${fallbackDays} 天后）`
      : "随阶段流转日期";
  }
  if (mode === "fixed_days") {
    const days = Number(data.days ?? fallbackDays);
    return days ? `${days} 天后到期` : "";
  }
  if (mode === "source_due") return "跟随来源期限的截止日期";
  return "";
}

function describeAction(
  action: Record<string, unknown>,
  checklists: Record<string, string[]>,
): ActionView {
  const type = String(action.type ?? "");
  if (type === "create_review") {
    const title = String(action.title ?? "").trim() || "复核待办";
    const details: string[] = [];
    details.push(`复核人：${personLabel(action.reviewer, "管理员")}`);
    const checklistKey = String(action.checklist_key ?? "");
    const checklistCount = checklists[checklistKey]?.length ?? 0;
    if (checklistCount) details.push(`复核要点：${checklistCount} 项`);
    const due = describeDue(action.due);
    if (due) details.push(`办理期限：${due}`);
    if (action.priority) details.push(`优先级：${String(action.priority)}`);
    return {
      text: `派发复核待办「${title}」`,
      details,
      kind: "复核",
      tone: "review",
    };
  }
  if (type === "create_task") {
    const title = String(action.title ?? "").trim() || "待办任务";
    const details: string[] = [];
    details.push(`负责人：${personLabel(action.assignee, "案件负责人")}`);
    const due = describeDue(action.due);
    if (due) details.push(`办理期限：${due}`);
    if (action.priority) details.push(`优先级：${String(action.priority)}`);
    return {
      text: `生成待办「${title}」`,
      details,
      kind: "待办",
      tone: "task",
    };
  }
  if (type === "close_todos") {
    const source = String(action.source_type ?? "");
    const scope = source === "review" ? "复核" : source === "deadline" ? "期限" : "";
    return {
      text: `自动关闭${scope}待办`,
      details: [],
      kind: "关闭",
      tone: "close",
    };
  }
  if (type === "close_all" || type === "close_todos_all") {
    return {
      text: "关闭该案件下全部未完成待办",
      details: [],
      kind: "关闭",
      tone: "close",
    };
  }
  if (type === "sync_owner") {
    return {
      text: "同步更新该案件下未手动调整的待办负责人",
      details: [],
      kind: "同步",
      tone: "sync",
    };
  }
  if (type === "sync_due") {
    return {
      text: "同步更新该案件下未手动调整的待办期限",
      details: [],
      kind: "同步",
      tone: "sync",
    };
  }
  if (type === "combo") {
    const steps = Array.isArray(action.steps) ? action.steps : [];
    const parts = steps
      .filter((step): step is Record<string, unknown> => Boolean(step) && typeof step === "object")
      .map((step) => describeAction(step, checklists));
    const details = [...new Set(parts.flatMap((part) => part.details))];
    return {
      text: parts.map((part) => part.text).join("，并") || "执行多个联动动作",
      details,
      kind: "联动",
      tone: "combo",
    };
  }
  return { text: "执行系统内置动作", details: [], kind: "规则", tone: "other" };
}

function buildRuleView(
  rule: TodoRule,
  checklists: Record<string, string[]>,
): RuleView {
  const action = describeAction(rule.action ?? {}, checklists);
  return {
    trigger: describeTrigger(rule),
    action: action.text,
    details: action.details,
    kind: action.kind,
    tone: action.tone,
  };
}
</script>

<style scoped>
.rules-card {
  margin-top: 0;
}

.card-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 18px;
}

.card-title {
  margin: 0;
  font-size: var(--fs-lg);
  font-weight: 700;
  line-height: 1.35;
}

.card-subtitle {
  margin: 6px 0 0;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  line-height: 1.6;
}

.master-switch {
  display: inline-flex;
  flex: none;
  align-items: center;
  gap: 10px;
  padding: 6px 12px;
  border: 1px solid var(--line);
  border-radius: 999px;
  background: var(--surface-soft);
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  white-space: nowrap;
}

.master-switch.on {
  border-color: color-mix(in srgb, var(--primary) 26%, var(--line));
  background: var(--green);
  color: var(--primary);
}

.master-text {
  font-weight: 600;
}

.hint {
  padding: 18px 0;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.off-banner {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  margin-bottom: 16px;
  padding: 10px 12px;
  border: 1px solid var(--beige-ink);
  border-radius: 9px;
  background: var(--beige);
  color: var(--beige-ink-strong);
  font-size: var(--fs-xs);
  line-height: 1.55;
}

.off-banner :deep(svg) {
  flex: none;
  margin-top: 1px;
}

.section-head {
  display: flex;
  align-items: baseline;
  gap: 10px;
  margin-bottom: 10px;
}

.rules-head {
  margin-top: 22px;
}

.section-title {
  color: var(--ink);
  font-size: var(--fs-sm);
  font-weight: 650;
}

.section-desc,
.section-count {
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.section-count {
  margin-left: auto;
  padding: 1px 9px;
  border-radius: 999px;
  background: var(--surface-soft);
}

.base-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
}

.base-item {
  display: flex;
  flex-direction: column;
  gap: 7px;
  min-width: 0;
  padding: 12px 14px;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: var(--surface-soft);
}

.base-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  min-height: 28px;
}

.base-label {
  color: var(--ink);
  font-size: var(--fs-xs);
  font-weight: 600;
  line-height: 1.4;
}

.base-desc {
  margin: 0;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  line-height: 1.55;
}

.day-input {
  display: inline-flex;
  flex: none;
  align-items: center;
  gap: 5px;
  color: var(--ink-2);
  font-size: var(--fs-xs);
}

.day-input .unit {
  color: var(--muted-strong);
}

/* 天数步进器：统一 32px 高度，上下箭头等分右侧并完整贴合圆角 */
.day-input :deep(.el-input-number) {
  width: 104px;
  height: 32px;
  line-height: 30px;
}

.day-input :deep(.el-input-number.is-controls-right .el-input__wrapper) {
  height: 32px;
  min-height: 32px;
  padding-left: 8px;
  padding-right: 30px;
}

.day-input :deep(.el-input-number.is-controls-right .el-input__inner) {
  height: 30px;
  line-height: 30px;
  font-size: var(--fs-xs);
}

.day-input :deep(.el-input-number.is-controls-right .el-input-number__increase),
.day-input :deep(.el-input-number.is-controls-right .el-input-number__decrease) {
  top: auto;
  bottom: auto;
  right: 0;
  width: 24px;
  height: 16px;
  line-height: 16px;
  border: 0;
  border-left: 1px solid var(--line);
  background: var(--surface-soft);
  color: var(--muted-strong);
  transition:
    background 0.15s ease,
    color 0.15s ease;
}

.day-input :deep(.el-input-number.is-controls-right .el-input-number__increase) {
  top: 0;
  border-bottom: 1px solid var(--line);
  border-radius: 0 9px 0 0;
}

.day-input :deep(.el-input-number.is-controls-right .el-input-number__decrease) {
  bottom: 0;
  border-radius: 0 0 9px 0;
}

.day-input :deep(.el-input-number.is-controls-right .el-input-number__increase:hover:not(.is-disabled)),
.day-input :deep(.el-input-number.is-controls-right .el-input-number__decrease:hover:not(.is-disabled)) {
  background: var(--green);
  color: var(--primary);
}

.day-input :deep(.el-input-number.is-controls-right .el-input-number__increase.is-disabled),
.day-input :deep(.el-input-number.is-controls-right .el-input-number__decrease.is-disabled) {
  opacity: 0.45;
}

.day-input :deep(.el-input-number.is-controls-right .el-input-number__increase [class*="el-icon"]),
.day-input :deep(.el-input-number.is-controls-right .el-input-number__decrease [class*="el-icon"]) {
  transform: scale(0.75);
}

.rule-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.rule-row {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 12px 14px;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: var(--surface);
  transition:
    border-color 0.16s ease,
    box-shadow 0.16s ease;
}

.rule-row:hover {
  border-color: color-mix(in srgb, var(--primary) 28%, var(--line));
  box-shadow: 0 2px 8px rgba(46, 91, 69, 0.05);
}

.rule-row > :deep(.el-switch) {
  flex: none;
  margin-top: 2px;
}

.rule-row.is-off .rule-info {
  opacity: 0.55;
}

.rule-info {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.rule-top {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.rule-name {
  color: var(--ink);
  font-size: var(--fs-sm);
  font-weight: 650;
  line-height: 1.4;
}

.rule-core {
  display: inline-flex;
  align-items: center;
  padding: 1px 7px;
  border-radius: 999px;
  background: var(--primary-soft);
  color: var(--primary);
  font-size: var(--fs-2xs);
  font-weight: 600;
  line-height: 1.6;
}

.rule-kind {
  display: inline-flex;
  align-items: center;
  padding: 1px 8px;
  border-radius: 999px;
  background: var(--gray);
  color: var(--gray-ink);
  font-size: var(--fs-2xs);
  font-weight: 600;
  line-height: 1.6;
}

.rule-kind.review {
  background: var(--beige);
  color: var(--beige-ink-strong);
}

.rule-kind.task {
  background: var(--green);
  color: var(--primary);
}

.rule-kind.close {
  background: var(--red);
  color: var(--red-ink);
}

.rule-kind.sync {
  background: var(--blue);
  color: var(--blue-ink);
}

.rule-kind.combo {
  background: var(--violet);
  color: var(--violet-ink);
}

.rule-flow {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  color: var(--ink-2);
  font-size: var(--fs-xs);
  line-height: 1.55;
}

.flow-tag {
  flex: none;
  padding: 0 6px;
  border-radius: 5px;
  font-size: var(--fs-2xs);
  font-weight: 600;
  line-height: 18px;
}

.flow-tag.trigger {
  background: var(--surface-soft);
  color: var(--muted-strong);
}

.flow-tag.action {
  background: var(--primary-soft, var(--green));
  color: var(--primary);
}

.flow-text.strong {
  color: var(--ink);
  font-weight: 600;
}

.flow-arrow {
  flex: none;
  color: var(--muted-strong);
}

.rule-details {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.detail-chip {
  display: inline-flex;
  align-items: center;
  padding: 1px 8px;
  border: 1px solid var(--line);
  border-radius: 999px;
  background: var(--surface-soft);
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
  line-height: 1.65;
}

.rule-order {
  display: flex;
  flex: none;
  align-items: center;
  gap: 2px;
  align-self: center;
}

.icon-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 26px;
  height: 26px;
  border: 0;
  border-radius: 6px;
  background: transparent;
  color: var(--muted-strong);
  cursor: pointer;
}

.icon-btn:hover:not(:disabled) {
  background: var(--surface-soft);
  color: var(--primary);
}

.icon-btn:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: 1px;
}

.icon-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.flip {
  transform: rotate(180deg);
}

.empty-rules {
  padding: 20px 0;
  border: 1px dashed var(--line);
  border-radius: 10px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  text-align: center;
}

.card-actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-top: 16px;
  padding-top: 14px;
  border-top: 1px solid var(--line);
}

.save-state {
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.save-state.dirty {
  color: var(--beige-ink-strong);
  font-weight: 600;
}

.action-buttons {
  display: flex;
  gap: 10px;
}

@media (max-width: 1100px) {
  .base-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

@media (max-width: 720px) {
  .card-head {
    flex-direction: column;
  }

  .rule-row {
    flex-wrap: wrap;
  }

  .rule-order {
    margin-left: auto;
  }
}
</style>
