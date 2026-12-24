<template>
  <el-dialog
    :model-value="modelValue"
    title="编辑待办"
    width="520px"
    @update:model-value="$emit('close')"
  >
    <div v-if="isDeadlineReminder" class="sync-banner">
      <AppIcon name="info" :size="14" />
      <span>
        这条待办是期限提醒，标题、类型、优先级与截止日期随期限自动同步；如需修改请到
        <router-link :to="{ path: '/deadlines', query: { view: 'list', scope: 'all', category: deadlineCategory } }" @click="$emit('close')">
          期限管理
        </router-link>
        编辑对应期限。这里可以调整跟进人、备注、标签与到期闹钟。
      </span>
    </div>
    <el-form label-position="top">
      <el-form-item label="关联案件">
        <div class="asset-text">{{ assetText }}</div>
      </el-form-item>
      <el-form-item label="事项标题" required>
        <el-input
          v-model="form.title"
          placeholder="请输入待办事项标题"
          maxlength="128"
          :disabled="isDeadlineReminder"
        />
      </el-form-item>
      <div class="form-row">
        <el-form-item label="内部跟进人">
          <el-input v-model="form.assignee" placeholder="选填，姓名" maxlength="64" />
        </el-form-item>
        <el-form-item label="外部对接人">
          <el-input v-model="form.external_owner" placeholder="选填，姓名" maxlength="64" />
        </el-form-item>
      </div>
      <div class="form-row">
        <el-form-item label="优先级">
          <el-select v-model="form.priority" style="width: 140px" :disabled="isDeadlineReminder">
            <el-option label="高" value="高" />
            <el-option label="普通" value="普通" />
            <el-option label="低" value="低" />
          </el-select>
        </el-form-item>
        <el-form-item label="内部截止日">
          <el-date-picker
            v-model="form.due_on"
            type="date"
            value-format="YYYY-MM-DD"
            placeholder="选择日期"
            :disabled="isDeadlineReminder"
          />
        </el-form-item>
      </div>
      <el-form-item label="标签">
        <el-select
          v-model="form.tags"
          multiple
          filterable
          allow-create
          placeholder="选择或输入标签"
          style="width: 100%"
        >
          <el-option v-for="tag in tags" :key="tag.id" :label="tag.name" :value="tag.name" />
        </el-select>
      </el-form-item>
      <el-form-item label="备注">
        <el-input v-model="form.note" type="textarea" :rows="2" placeholder="补充说明（可选）" />
      </el-form-item>
      <el-form-item label="到期提醒">
        <div class="alarm-box">
          <el-select v-model="alarmMode" :disabled="!form.due_on" style="width: 160px">
            <el-option label="跟随系统默认" value="default" />
            <el-option label="开启（自定义）" value="on" />
            <el-option label="关闭" value="off" />
          </el-select>
          <template v-if="alarmMode === 'on'">
            <el-select v-model="form.reminder_days_before" style="width: 120px">
              <el-option label="当天" :value="0" />
              <el-option label="提前 1 天" :value="1" />
              <el-option label="提前 3 天" :value="3" />
              <el-option label="提前 7 天" :value="7" />
            </el-select>
            <el-time-select
              v-model="form.reminder_time"
              start="00:00"
              step="00:30"
              end="23:30"
              style="width: 110px"
            />
          </template>
          <span class="alarm-hint" :class="{ warn: alarmMode === 'on' && !form.due_on }">
            {{ alarmHint }}
          </span>
        </div>
      </el-form-item>
    </el-form>
    <template #footer>
      <button class="btn" type="button" @click="$emit('close')">取消</button>
      <button class="btn primary" type="button" :disabled="submitting" @click="submit">
        {{ submitting ? "保存中…" : "保存修改" }}
      </button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { computed, reactive, ref, watch } from "vue";
import { ElMessage } from "element-plus";
import AppIcon from "@/components/AppIcon.vue";
import type { TodoDetail, TodoPatch, TodoPriority, TodoTag } from "@/types/todo";

const props = defineProps<{
  modelValue: boolean;
  detail: TodoDetail | null;
  tags: TodoTag[];
  submitting: boolean;
}>();
const emit = defineEmits<{
  (e: "close"): void;
  (e: "submit", payload: TodoPatch): void;
}>();

const form = reactive<{
  title: string;
  assignee: string;
  external_owner: string;
  priority: TodoPriority;
  due_on: string | null;
  tags: string[];
  note: string;
  reminder_days_before: number;
  reminder_time: string;
}>({
  title: "",
  assignee: "",
  external_owner: "",
  priority: "普通",
  due_on: null,
  tags: [],
  note: "",
  reminder_days_before: 0,
  reminder_time: "09:00",
});

type AlarmMode = "default" | "on" | "off";
const alarmMode = ref<AlarmMode>("default");

const alarmHint = computed(() => {
  if (!form.due_on) return "设置内部截止日后才可配置提醒";
  if (alarmMode.value === "default") return "按通知设置中的默认规则提醒";
  if (alarmMode.value === "off") return "不再按指定时刻提醒";
  return "到点在群里推送一条「到期提醒」，只推一次";
});

const isDeadlineReminder = computed(() => Boolean(props.detail?.is_deadline_reminder));
const deadlineCategory = computed(() => props.detail?.deadline_category || props.detail?.deadline?.category || "workflow");

const assetText = computed(() => {
  const asset = props.detail;
  if (!asset?.asset_id) return "未关联案件";
  return `${asset.asset_name}${asset.case_no ? ` · ${asset.case_no}` : ""}`;
});

watch(
  () => props.modelValue,
  (open) => {
    if (!open || !props.detail) return;
    const d = props.detail;
    form.title = d.title;
    form.assignee = d.assignee;
    form.external_owner = d.external_owner;
    form.priority = d.priority;
    form.due_on = d.due_on;
    form.tags = [...d.tags];
    form.note = d.note;
    form.reminder_days_before = d.reminder_days_before ?? 0;
    form.reminder_time = d.reminder_time || "09:00";
    alarmMode.value = d.reminder_enabled === true ? "on" : d.reminder_enabled === false ? "off" : "default";
  },
);

function submit() {
  const title = form.title.trim();
  if (!title) {
    ElMessage.warning("请填写事项标题");
    return;
  }
  const payload: TodoPatch = {
    assignee: form.assignee.trim(),
    external_owner: form.external_owner.trim(),
    tags: [...form.tags],
    note: form.note.trim(),
    reminder_enabled: alarmMode.value === "on" ? true : alarmMode.value === "off" ? false : null,
  };
  if (!isDeadlineReminder.value) {
    payload.title = title;
    payload.priority = form.priority;
    payload.due_on = form.due_on ?? null;
  }
  if (alarmMode.value === "on") {
    payload.reminder_days_before = form.reminder_days_before;
    payload.reminder_time = form.reminder_time || "09:00";
  }
  emit("submit", payload);
}
</script>

<style scoped>
.form-row {
  display: flex;
  flex-wrap: wrap;
  gap: 0 16px;
}
.form-row > * {
  flex: 1 1 180px;
  min-width: 0;
}
.form-row :deep(.el-select),
.form-row :deep(.el-date-editor) {
  width: 100% !important;
}
.alarm-box {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  width: 100%;
}
.alarm-hint {
  flex: 1 1 auto;
  min-width: 0;
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
}
.alarm-hint.warn {
  color: var(--red-ink);
}
.sync-banner {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  margin-bottom: 14px;
  padding: 9px 11px;
  border-radius: 9px;
  background: var(--surface-soft);
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  line-height: 1.6;
}
.sync-banner :deep(svg) { flex: none; margin-top: 2px; }
.sync-banner a { color: var(--primary); font-weight: 600; text-decoration: none; }
.sync-banner a:hover { text-decoration: underline; }
.asset-text {
  width: 100%;
  padding: 6px 12px;
  border-radius: var(--radius-sm);
  background: var(--surface-soft);
  color: var(--ink-2);
  font-size: var(--fs-xs);
  line-height: 1.6;
}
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
.btn:hover:not(:disabled) {
  border-color: var(--primary);
  color: var(--primary);
}
.btn.primary {
  border-color: var(--primary);
  background: var(--primary);
  color: #fff;
}
.btn.primary:hover:not(:disabled) {
  background: var(--primary-dark);
  color: #fff;
}
.btn:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: 2px;
}
.btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}
@media (max-width: 560px) {
  .form-row {
    flex-direction: column;
  }
  .form-row > * {
    flex: 1 1 auto;
    width: 100%;
  }
}
</style>
