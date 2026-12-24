<template>
  <section class="card rules-card setting-card">
    <div class="card-head">
      <div class="card-heading">
        <span class="card-badge">
          <AppIcon name="checkbox" :size="17" />
        </span>
        <div>
          <h2 class="card-title">期限提醒设置</h2>
          <p class="card-subtitle">
            期限与待办全部由用户手动登记。系统只保留一项自动动作：新增或修改期限时同步一条简单提醒，办结期限时提醒自动关闭。
          </p>
        </div>
      </div>
    </div>

    <div v-if="loading" class="hint">设置加载中…</div>
    <template v-else-if="config">
      <div class="reminder-card" :class="{ off: !reminderEnabled }">
        <div class="reminder-main">
          <div class="reminder-head">
            <div class="reminder-title-row">
              <span class="reminder-title">设置期限后生成一条提醒待办</span>
              <span class="rule-kind task">期限提醒</span>
            </div>
            <el-switch v-model="reminderEnabled" />
          </div>
          <p class="reminder-desc">
            开启后，在「期限管理」新增、编辑或延期未完成的期限时，会在「待办复核」同步一条普通优先级的提醒待办；关闭后不再新建或重新打开提醒，已生成的提醒继续保留并随期限同步，可手动处理。
          </p>
          <div class="reminder-flow">
            <span class="flow-block">
              <span class="flow-tag trigger">触发</span>
              新增 / 修改 / 延期期限
            </span>
            <AppIcon name="arrow-right" :size="13" class="flow-arrow" />
            <span class="flow-block">
              <span class="flow-tag action">动作</span>
              同步一条提醒待办
            </span>
          </div>
          <div class="rule-details">
            <span class="detail-chip">缴费期限 →「缴费提醒：期限标题」</span>
            <span class="detail-chip">案件流程 →「流程提醒：期限标题」</span>
            <span class="detail-chip">截止日跟随期限</span>
            <span class="detail-chip">优先级固定「普通」</span>
          </div>
        </div>
      </div>

      <div class="linkage-box">
        <div class="linkage-title">期限与待办如何联动</div>
        <ul class="linkage-list">
          <li>
            <b>办理期限</b>
            <span>在期限管理或待办中执行办结、延期、指派跟进，提醒待办会同步更新或自动关闭。</span>
          </li>
          <li>
            <b>勾选完成提醒</b>
            <span>直接把提醒待办标记完成，会同步办结对应期限；缴费期限还会同步更新费用台账。</span>
          </li>
          <li>
            <b>删除期限</b>
            <span>对应提醒待办会一并删除；删除提醒待办本身不会删除期限。</span>
          </li>
        </ul>
      </div>

      <div class="section-head rules-head">
        <span class="section-title">复核辅助</span>
        <span class="section-desc">仅影响待复核任务的复核决策，不影响期限提醒</span>
      </div>
      <div class="base-grid">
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
            {{ saving ? "保存中…" : "保存设置" }}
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

const REMINDER_KEY = "deadline_warning";
const REMINDER_RULE_FALLBACK = {
  key: REMINDER_KEY,
  name: "设置期限后生成一条提醒待办",
  enabled: true,
  event: "deadline_changed",
  conditions: {},
  action: {
    type: "create_task",
    title: "期限提醒",
    source_type: "deadline",
    assignee: "asset_owner",
    due: { mode: "source_due" },
    priority: "普通",
    kind: "期限提醒",
  },
  dedupe: "deadline:{source_id}:{rule_key}",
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

/** 唯一保留的自动动作：期限提醒。总开关与规则开关合并成一个，避免两处状态不一致 */
const reminderEnabled = computed({
  get: () => {
    const rule = draft.value.rules.find((item) => item.key === REMINDER_KEY);
    return Boolean(draft.value.enabled && rule?.enabled);
  },
  set: (value: boolean) => {
    draft.value.enabled = true;
    const rule = draft.value.rules.find((item) => item.key === REMINDER_KEY);
    if (rule) rule.enabled = value;
    else draft.value.rules.push({ ...REMINDER_RULE_FALLBACK, enabled: value });
  },
});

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
  // 其它历史自动规则保持停用，仅保存期限提醒与复核辅助设置
  for (const rule of draft.value.rules) {
    if (rule.key !== REMINDER_KEY) rule.enabled = false;
  }
  saving.value = true;
  try {
    config.value = await todoApi.saveRules(draft.value);
    draft.value = JSON.parse(JSON.stringify(config.value));
    ElMessage.success("期限提醒设置已保存");
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "保存失败");
  } finally {
    saving.value = false;
  }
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

.hint {
  padding: 18px 0;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.reminder-card {
  display: flex;
  gap: 12px;
  padding: 14px 16px;
  border: 1px solid color-mix(in srgb, var(--primary) 30%, var(--line));
  border-radius: 12px;
  background: var(--surface);
  transition: opacity 0.16s ease;
}

.reminder-card.off {
  border-color: var(--line);
  background: var(--surface-soft);
}

.reminder-card.off .reminder-main {
  opacity: 0.7;
}

.reminder-main {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 9px;
  min-width: 0;
}

.reminder-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.reminder-title-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.reminder-title {
  color: var(--ink);
  font-size: var(--fs-sm);
  font-weight: 650;
  line-height: 1.4;
}

.rule-kind {
  display: inline-flex;
  align-items: center;
  padding: 1px 8px;
  border-radius: 999px;
  background: var(--green);
  color: var(--primary);
  font-size: var(--fs-2xs);
  font-weight: 600;
  line-height: 1.6;
}

.reminder-desc {
  margin: 0;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  line-height: 1.65;
}

.reminder-flow {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  color: var(--ink-2);
  font-size: var(--fs-xs);
  line-height: 1.55;
}

.flow-block {
  display: inline-flex;
  align-items: center;
  gap: 6px;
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

.linkage-box {
  margin-top: 12px;
  padding: 12px 14px;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: var(--surface-soft);
}

.linkage-title {
  margin-bottom: 8px;
  color: var(--ink);
  font-size: var(--fs-xs);
  font-weight: 650;
}

.linkage-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.linkage-list li {
  display: flex;
  gap: 8px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  line-height: 1.55;
}

.linkage-list b {
  flex: none;
  width: 92px;
  color: var(--ink-2);
  font-weight: 600;
}

.section-head {
  display: flex;
  align-items: baseline;
  gap: 10px;
  margin-bottom: 10px;
}

.rules-head {
  margin-top: 20px;
}

.section-title {
  color: var(--ink);
  font-size: var(--fs-sm);
  font-weight: 650;
}

.section-desc {
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.base-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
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

  .linkage-list li {
    flex-direction: column;
    gap: 2px;
  }

  .linkage-list b {
    width: auto;
  }
}
</style>
