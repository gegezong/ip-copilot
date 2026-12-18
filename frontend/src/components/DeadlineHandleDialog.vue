<template>
  <el-dialog
    :model-value="modelValue"
    title="期限办理"
    width="560px"
    append-to-body
    @update:model-value="$emit('close')"
  >
    <div v-if="item" class="od-summary">
      <div class="od-name">{{ item.title }}</div>
      <div class="od-meta">
        <span v-if="item.asset_name">{{ item.asset_name }}</span>
        <span v-if="item.case_no" class="mono">{{ item.case_no }}</span>
        <span>截止 {{ item.due_on }}</span>
        <span class="od-state" :class="{ late: item.overdue }">{{ stateLabel }}</span>
      </div>
      <div v-if="item.note" class="od-last">备注：{{ item.note }}</div>
    </div>

    <div class="od-options">
      <button
        v-for="opt in OPTIONS"
        :key="opt.value"
        type="button"
        class="od-option"
        :class="{ active: action === opt.value }"
        @click="action = opt.value"
      >
        <strong>{{ opt.label }}</strong>
        <span>{{ opt.desc }}</span>
      </button>
    </div>

    <el-form label-position="top" class="od-form">
      <el-form-item v-if="action === '延期'" label="延期后的截止日期" required>
        <el-date-picker
          v-model="newDueOn"
          type="date"
          value-format="YYYY-MM-DD"
          placeholder="选择新的截止日期"
          :disabled-date="isDisabledDate"
          style="width: 100%"
        />
      </el-form-item>
      <el-form-item v-if="action === '指派跟进'" label="跟进负责人" required>
        <el-select
          v-model="assignee"
          filterable
          allow-create
          default-first-option
          placeholder="选择或输入负责人"
          style="width: 100%"
        >
          <el-option v-for="name in ownerList" :key="name" :label="name" :value="name" />
        </el-select>
      </el-form-item>
      <el-form-item :label="action === '延期' ? '延期原因' : '办理说明'" required>
        <el-input
          v-model="note"
          type="textarea"
          :rows="3"
          maxlength="256"
          show-word-limit
          :placeholder="notePlaceholder"
        />
      </el-form-item>
    </el-form>

    <p class="od-tip">{{ currentTip }}</p>

    <template #footer>
      <span class="od-footer">
        <button class="btn btn-ghost" type="button" :disabled="submitting" @click="$emit('close')">
          取消
        </button>
        <button
          class="btn btn-primary"
          type="button"
          :disabled="submitting"
          @click="submit"
        >
          {{ submitting ? "处理中…" : `确认${action}` }}
        </button>
      </span>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { ElMessage } from "element-plus";
import { api } from "@/api/client";
import type { DeadlineHandleItem, DeadlineItem } from "@/types/ip";

type HandleAction = "办结" | "延期" | "指派跟进";

const props = defineProps<{
  modelValue: boolean;
  item: DeadlineHandleItem | null;
  owners?: string[];
}>();
const emit = defineEmits<{
  (e: "close"): void;
  (e: "submitted", item: DeadlineItem): void;
}>();

const OPTIONS: { value: HandleAction; label: string; desc: string }[] = [
  { value: "办结", label: "办结期限", desc: "标记完成并关闭提醒待办" },
  { value: "延期", label: "延期办理", desc: "调整截止日并记录原因" },
  { value: "指派跟进", label: "指派跟进", desc: "改派负责人并指派待办" },
];

const TIPS: Record<HandleAction, string> = {
  办结: "办结后这条期限进入已完成清单，对应的提醒待办自动关闭；若案件截止日就是这条期限，会顺延到下一条未完成期限。",
  延期: "延期后按新日期重新计算提醒；若案件截止日就是这条期限，案件截止日与提醒待办会一并顺延。",
  指派跟进: "案件负责人会改为所选人员，并把这条期限的提醒待办指派给该负责人跟进。",
};

const NOTE_PLACEHOLDER: Record<HandleAction, string> = {
  办结: "补充说明办理结果，例如：已缴纳年费",
  延期: "例如：等待客户补充材料 / 官方补正",
  指派跟进: "补充跟进要求，例如：准备答复提纲",
};

const action = ref<HandleAction>("办结");
const newDueOn = ref("");
const assignee = ref("");
const note = ref("");
const submitting = ref(false);

const ownerList = computed(() => {
  const list = props.owners?.length
    ? props.owners
    : ["Alex Morgan", "陈思远", "林悦", "周宁", "许知行", "沈嘉"];
  return [...new Set([...list, props.item?.owner || ""].filter(Boolean))];
});
const notePlaceholder = computed(() => NOTE_PLACEHOLDER[action.value]);
const currentTip = computed(() => TIPS[action.value]);
const stateLabel = computed(() => {
  const item = props.item;
  if (!item) return "";
  if (item.overdue) return `已逾期 ${item.overdue_days ?? Math.abs(item.days_left ?? 0)} 天`;
  return item.due_label || (item.days_left === 0 ? "今天到期" : `${item.days_left ?? ""} 天后到期`);
});

watch(
  () => props.modelValue,
  (open) => {
    if (!open) return;
    action.value = "办结";
    newDueOn.value = "";
    assignee.value = props.item?.owner || "";
    note.value = "";
    submitting.value = false;
  },
);

function isDisabledDate(value: Date): boolean {
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  return value.getTime() <= today.getTime();
}

function todayString(): string {
  const d = new Date();
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

async function submit() {
  const target = props.item;
  if (!target) return;
  if (action.value === "延期") {
    if (!newDueOn.value) {
      ElMessage.warning("请选择延期后的截止日期");
      return;
    }
    if (newDueOn.value <= todayString()) {
      ElMessage.warning("延期后的截止日期必须晚于今天");
      return;
    }
    if (!note.value.trim()) {
      ElMessage.warning("请填写延期原因");
      return;
    }
  }
  if (action.value === "指派跟进" && !assignee.value.trim()) {
    ElMessage.warning("请选择或填写跟进负责人");
    return;
  }
  if (!note.value.trim()) {
    ElMessage.warning(action.value === "延期" ? "请填写延期原因" : "请填写办理说明");
    return;
  }
  submitting.value = true;
  try {
    const updated = await api.handleDeadline(target.id, {
      action: action.value,
      new_due_on: action.value === "延期" ? newDueOn.value : undefined,
      assignee: action.value === "指派跟进" ? assignee.value.trim() : "",
      note: note.value.trim(),
    });
    ElMessage.success(`期限已${action.value === "办结" ? "办结" : "处理"}：${action.value}`);
    emit("submitted", updated);
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "期限办理失败");
  } finally {
    submitting.value = false;
  }
}
</script>

<style scoped>
.od-summary {
  padding: 12px 14px;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: var(--surface-soft);
}
.od-name {
  color: var(--ink);
  font-size: var(--fs-base);
  font-weight: 600;
}
.od-meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  margin-top: 5px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}
.od-meta .mono {
  font-variant-numeric: tabular-nums;
}
.od-state {
  color: var(--beige-ink);
  font-weight: 600;
}
.od-state.late {
  color: var(--red-ink);
}
.od-last {
  margin-top: 6px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}
.od-options {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
  margin: 14px 0;
}
.od-option {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 10px;
  border: 1px solid var(--line);
  border-radius: var(--radius-md);
  background: var(--surface);
  color: var(--ink-2);
  font-size: var(--fs-2xs);
  text-align: left;
  cursor: pointer;
  transition:
    border-color 0.14s ease,
    background-color 0.14s ease;
}

.od-option:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: 1px;
}

.od-option:disabled {
  cursor: not-allowed;
  opacity: 0.5;
}
.od-option strong {
  color: var(--ink);
  font-size: var(--fs-sm);
}
.od-option span {
  line-height: 1.45;
  color: var(--muted-strong);
}
.od-option:hover {
  border-color: var(--primary);
}
.od-option.active {
  border-color: var(--primary);
  background: var(--primary-soft);
}
.od-option.active strong {
  color: var(--primary);
}
.od-form {
  margin-top: 4px;
}
.od-tip {
  margin: 0;
  padding: 8px 10px;
  border-radius: var(--radius-sm);
  background: var(--surface-soft);
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  line-height: 1.5;
}
.od-footer {
  display: inline-flex;
  gap: 8px;
}
@media (max-width: 640px) {
  .od-options {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
