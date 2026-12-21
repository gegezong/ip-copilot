<template>
  <section :id="id" class="card cleanup-card setting-card">
    <div class="card-head">
      <div class="card-heading">
        <span class="card-badge">
          <AppIcon name="trash" :size="17" />
        </span>
        <div>
          <h2 class="card-title">逾期自动清理</h2>
          <p class="card-subtitle">
            逾期超过设定天数仍未处理的期限与待办，每日自动删除；已完成记录与无截止日期的待办不受影响。
          </p>
        </div>
      </div>
      <div class="head-control">
        <span class="switch-state" :class="{ on: draft.enabled }">
          <span class="state-dot" />
          {{ draft.enabled ? "已启用" : "未启用" }}
        </span>
        <el-switch v-model="draft.enabled" size="small" aria-label="启用逾期自动清理" />
      </div>
    </div>

    <div v-if="loading" class="cleanup-hint" role="status">规则加载中…</div>
    <template v-else-if="saved">
      <div v-if="!draft.enabled" class="off-banner" role="status">
        <AppIcon name="info" :size="14" />
        <span>
          当前未启用：系统不会自动删除任何期限或待办。启用并保存后，每日按下方口径执行清理，也可随时关闭。
        </span>
      </div>

      <div class="cleanup-summary" aria-live="polite">
        <div class="summary-item">
          <span class="summary-label">
            清理口径
            <span v-if="dirty" class="saved-tag">按已保存规则</span>
          </span>
          <span class="summary-value">
            截止日期 ≤ <b class="cutoff-date">{{ preview?.cutoff || "—" }}</b> 的未处理记录
          </span>
        </div>
        <div class="summary-item">
          <span class="summary-label">当前符合清理条件</span>
          <span class="summary-value">
            <strong :class="{ zero: !preview?.total }">{{ preview?.deadlines ?? 0 }}</strong> 条期限
            <span class="summary-sep">·</span>
            <strong :class="{ zero: !preview?.total }">{{ preview?.todos ?? 0 }}</strong> 条待办
          </span>
        </div>
      </div>

      <div class="cleanup-grid">
        <div class="cleanup-field">
          <span class="field-label">逾期天数</span>
          <div class="day-input">
            <el-input-number
              v-model="draft.overdue_days"
              class="days-number"
              :min="1"
              :max="365"
              :step="1"
              @change="onDaysChange"
            />
            <span class="unit">天</span>
          </div>
        </div>
        <div class="cleanup-field">
          <span class="field-label">清理范围</span>
          <div class="scope-row">
            <el-checkbox v-model="draft.include_deadlines" class="scope-chip">
              未处理期限
            </el-checkbox>
            <el-checkbox v-model="draft.include_todos" class="scope-chip">
              未处理待办
            </el-checkbox>
          </div>
          <span v-if="!validScope" class="scope-error">请至少选择一项清理范围</span>
        </div>
      </div>

      <div class="cleanup-footnote">
        <AppIcon name="info" :size="13" />
        <span>
          默认 30 天（约一个月）；截止日距今达到该天数仍未处理即纳入清理。删除期限会同步移除关联提醒待办并重算案件最近截止日期，所有删除均记入操作日志。
        </span>
      </div>

      <p v-if="dirty" class="dirty-note">
        <span class="dirty-dot" />
        规则已修改但尚未保存：上方预览与「立即清理一次」仍按已保存配置执行。
      </p>

      <div class="card-actions">
        <button
          class="btn btn-ghost btn-small"
          type="button"
          :disabled="saving || !dirty"
          @click="reset"
        >
          还原
        </button>
        <button
          class="btn btn-danger-ghost btn-small"
          type="button"
          :disabled="running || !preview?.total"
          :title="runButtonTitle"
          @click="confirmRun"
        >
          <AppIcon name="trash" :size="13" />
          {{ running ? "清理中…" : "立即清理一次" }}
        </button>
        <button
          class="btn btn-primary btn-small"
          type="button"
          :disabled="saving || !dirty || !validScope || !validDays"
          @click="save"
        >
          {{ saving ? "保存中…" : "保存规则" }}
        </button>
      </div>
    </template>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from "vue";
import { ElMessage, ElMessageBox } from "element-plus";

import AppIcon from "@/components/AppIcon.vue";
import { api } from "@/api/client";
import type { OverdueCleanupConfig, OverdueCleanupRule } from "@/types/system";

withDefaults(defineProps<{ id?: string }>(), { id: "sec-cleanup" });

const draft = reactive<OverdueCleanupRule>({
  enabled: false,
  overdue_days: 30,
  include_deadlines: true,
  include_todos: true,
});
const saved = ref<OverdueCleanupConfig | null>(null);
const preview = ref<OverdueCleanupConfig["preview"] | null>(null);
const loading = ref(true);
const saving = ref(false);
const running = ref(false);

const validScope = computed(
  () => draft.include_deadlines || draft.include_todos,
);
const validDays = computed(
  () =>
    Number.isInteger(draft.overdue_days) &&
    draft.overdue_days >= 1 &&
    draft.overdue_days <= 365,
);
const runButtonTitle = computed(() => {
  if (running.value) return "正在执行清理…";
  if (!preview.value?.total) return "当前没有符合已保存规则的清理记录";
  return `按已保存规则删除 ${preview.value.total} 条逾期记录（不可恢复）`;
});

function onDaysChange(val: number | undefined) {
  if (val === undefined || val === null || Number.isNaN(val)) {
    draft.overdue_days = saved.value?.overdue_days ?? 30;
    return;
  }
  draft.overdue_days = Math.min(365, Math.max(1, Math.round(val)));
}
const dirty = computed(() => {
  if (!saved.value) return false;
  return (
    draft.enabled !== saved.value.enabled ||
    draft.overdue_days !== saved.value.overdue_days ||
    draft.include_deadlines !== saved.value.include_deadlines ||
    draft.include_todos !== saved.value.include_todos
  );
});

function apply(config: OverdueCleanupConfig) {
  saved.value = config;
  preview.value = config.preview;
  draft.enabled = config.enabled;
  draft.overdue_days = config.overdue_days;
  draft.include_deadlines = config.include_deadlines;
  draft.include_todos = config.include_todos;
}

async function load() {
  loading.value = true;
  try {
    apply(await api.overdueCleanup());
  } catch {
    ElMessage.error("逾期清理规则加载失败，请刷新重试");
  } finally {
    loading.value = false;
  }
}

async function save() {
  if (!validScope.value || !validDays.value) {
    ElMessage.warning("请填写 1–365 天，并至少选择清理期限或待办中的一项");
    return;
  }
  saving.value = true;
  try {
    apply(await api.saveOverdueCleanup({ ...draft }));
    ElMessage.success("逾期自动清理规则已保存");
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "保存失败");
  } finally {
    saving.value = false;
  }
}

function reset() {
  if (saved.value) apply(saved.value);
}

async function confirmRun() {
  if (!preview.value?.total) return;
  try {
    await ElMessageBox.confirm(
      `将立即删除 ${preview.value.total} 条逾期未处理记录（${preview.value.deadlines} 条期限、${preview.value.todos} 条待办），删除后不可恢复。确认继续？`,
      "执行逾期清理",
      {
        type: "warning",
        confirmButtonText: "确认清理",
        cancelButtonText: "取消",
      },
    );
  } catch {
    return;
  }
  running.value = true;
  try {
    const result = await api.runOverdueCleanup();
    ElMessage.success(
      result.total
        ? `已清理 ${result.deleted_deadlines} 条期限、${result.deleted_todos} 条待办`
        : "当前没有符合清理条件的记录",
    );
    await load();
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "清理失败");
  } finally {
    running.value = false;
  }
}

onMounted(load);
</script>

<style scoped>
.cleanup-card {
  --el-color-primary: var(--primary);
  --el-color-primary-light-3: #4c7c63;
  --el-color-primary-light-5: #7ea18d;
  --el-color-primary-light-7: #b4cabd;
  --el-color-primary-light-8: #d2e1d8;
  --el-color-primary-light-9: var(--primary-soft);
  padding: 20px 24px;
}

.cleanup-card .card-head {
  align-items: center;
  margin-bottom: 14px;
}

.head-control {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  flex: none;
}

.switch-state {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: var(--fs-xs);
  color: var(--muted-strong);
  white-space: nowrap;
}

.state-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #b6bbb4;
}

.switch-state.on {
  color: var(--primary);
  font-weight: 600;
}

.switch-state.on .state-dot {
  background: var(--primary);
}

.head-control :deep(.el-switch) {
  --el-switch-on-color: var(--primary);
  --el-switch-off-color: #cfd4cb;
}

.cleanup-hint {
  margin-top: 16px;
  font-size: var(--fs-sm);
  color: var(--muted-strong);
}

.off-banner {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 9px 12px;
  border-radius: var(--radius-sm);
  background: var(--beige);
  color: var(--beige-ink);
  font-size: var(--fs-xs);
  line-height: 1.6;
}

.off-banner :deep(svg) {
  flex: none;
}

.cleanup-summary {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0;
  margin-top: 14px;
  padding: 12px 0;
  border: 1px solid var(--line);
  border-radius: var(--radius-md);
  background: var(--surface-soft);
}

.summary-item {
  display: flex;
  flex-direction: column;
  gap: 5px;
  min-width: 0;
  padding: 0 20px;
}

.summary-item + .summary-item {
  border-left: 1px solid var(--line);
}

.summary-label {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: var(--fs-xs);
  color: var(--muted-strong);
}

.saved-tag {
  padding: 1px 7px;
  border-radius: var(--radius-pill);
  background: var(--beige);
  color: var(--beige-ink);
  font-size: var(--fs-2xs);
  font-weight: 500;
}

.summary-value {
  font-size: var(--fs-sm);
  color: var(--ink-2);
  white-space: nowrap;
}

.cutoff-date {
  font-variant-numeric: tabular-nums;
  font-weight: 600;
  color: var(--ink);
}

.summary-value strong {
  color: var(--primary);
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}

.summary-value strong.zero {
  color: var(--ink-2);
}

.summary-sep {
  margin: 0 4px;
  color: var(--muted);
}

.cleanup-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 20px 24px;
  margin-top: 20px;
}

.cleanup-field {
  display: flex;
  flex-direction: column;
  gap: 8px;
  min-width: 0;
}

.field-label {
  font-size: var(--fs-sm);
  font-weight: 600;
  color: var(--ink);
}

.day-input {
  display: flex;
  align-items: center;
  gap: 10px;
}

.day-input :deep(.days-number) {
  width: 136px;
}

.day-input :deep(.days-number .el-input__wrapper) {
  height: var(--control-h);
  min-height: var(--control-h);
  border-radius: var(--radius-input);
  box-shadow: 0 0 0 1px #dfe2d9 inset !important;
}

.unit {
  font-size: var(--fs-xs);
  color: var(--muted-strong);
}

.scope-row {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.scope-row :deep(.scope-chip) {
  margin-right: 0;
  flex: 1 1 120px;
  height: var(--control-h);
  padding: 0 12px;
  border: 1px solid #dfe2d9;
  border-radius: var(--radius-input);
  background: var(--surface);
  transition: border-color 0.16s ease, background 0.16s ease;
}

.scope-row :deep(.scope-chip:hover) {
  border-color: #b9d5c4;
  background: var(--surface-soft);
}

.scope-row :deep(.scope-chip.is-checked) {
  border-color: #b9d5c4;
  background: var(--primary-soft);
}

.scope-row :deep(.scope-chip .el-checkbox__input) {
  display: inline-flex;
  align-items: center;
}

.scope-row :deep(.scope-chip .el-checkbox__inner) {
  width: 16px;
  height: 16px;
  border-radius: 5px;
  border-color: #c6ccc0;
  background: var(--surface);
}

.scope-row :deep(.scope-chip.is-checked .el-checkbox__inner) {
  background-color: var(--primary);
  border-color: var(--primary);
}

.scope-row :deep(.scope-chip .el-checkbox__label) {
  padding-left: 8px;
  font-size: var(--fs-sm);
  color: var(--ink-2);
}

.scope-row :deep(.scope-chip.is-checked .el-checkbox__label) {
  color: var(--primary);
  font-weight: 600;
}

.scope-error {
  font-size: var(--fs-xs);
  color: var(--red-ink);
}

.cleanup-footnote {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  margin-top: 14px;
  font-size: var(--fs-xs);
  line-height: 1.6;
  color: var(--muted-strong);
}

.cleanup-footnote :deep(svg) {
  flex: none;
  margin-top: 3px;
  color: var(--muted);
}

.dirty-note {
  display: flex;
  align-items: center;
  gap: 7px;
  margin: 12px 0 0;
  padding: 7px 10px;
  border-radius: var(--radius-sm);
  background: var(--beige);
  color: var(--beige-ink);
  font-size: var(--fs-xs);
}

.dirty-dot {
  width: 6px;
  height: 6px;
  flex: none;
  border-radius: 50%;
  background: currentColor;
}

.card-actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  margin-top: 14px;
  padding-top: 14px;
  border-top: 1px solid var(--line);
}

.card-actions .btn:disabled {
  opacity: 1;
  background: var(--surface-soft);
  border-color: #e4e7df;
  color: #9aa39a;
}

.card-actions .btn-primary:disabled {
  background: #d9e6dc;
  border-color: #d9e6dc;
  color: #6f8a79;
}

@media (max-width: 840px) {
  .cleanup-summary,
  .cleanup-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .summary-item + .summary-item {
    border-left: 0;
    border-top: 1px solid var(--line);
    padding-top: 12px;
  }

  .summary-item:first-child {
    padding-bottom: 12px;
  }

  .card-head {
    flex-direction: column;
    align-items: flex-start;
  }
}
</style>
