<template>
  <el-dialog
    :model-value="modelValue"
    title="逾期处理"
    width="560px"
    append-to-body
    @update:model-value="$emit('close')"
  >
    <div v-if="asset" class="od-summary">
      <div class="od-name">{{ asset.name }}</div>
      <div class="od-meta">
        <span class="mono">{{ asset.case_no }}</span>
        <span class="dot">·</span>
        <span>原截止 {{ asset.due_on || "未设置" }}</span>
        <span class="dot">·</span>
        <span class="od-late">已逾期 {{ asset.overdue_days }} 天</span>
      </div>
      <div v-if="asset.overdue_action" class="od-last">
        上次处理：{{ asset.overdue_action
        }}<template v-if="asset.overdue_handled_by">
          （{{ asset.overdue_handled_by }}）</template
        ><template v-if="asset.overdue_note">
          · {{ asset.overdue_note }}</template
        >
      </div>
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
      <el-form-item
        :label="action === '延期' ? '延期原因' : '处理说明'"
        :required="action === '延期'"
      >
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
import type { AssetBrief, AssetDetail } from "@/types/ip";

type OverdueAction = "延期" | "已处理" | "转失效" | "指派跟进";

const props = defineProps<{
  modelValue: boolean;
  asset: AssetBrief | null;
  owners?: string[];
}>();
const emit = defineEmits<{
  (e: "close"): void;
  (e: "submitted", detail: AssetDetail): void;
}>();

const OPTIONS: { value: OverdueAction; label: string; desc: string }[] = [
  { value: "延期", label: "延期办理", desc: "设置新的截止日期并记录原因" },
  { value: "已处理", label: "标记已处理", desc: "事项已办结，关闭逾期提醒" },
  { value: "转失效", label: "转失效", desc: "案件归档为已失效并关闭待办" },
  { value: "指派跟进", label: "指派跟进", desc: "改派负责人并生成跟进待办" },
];

const TIPS: Record<OverdueAction, string> = {
  延期: "延期后会以新的截止日期重新计算提醒，未完成待办的期限同步顺延。",
  已处理: "标记后不再显示逾期，该案件的逾期提醒待办会自动关闭。",
  转失效: "案件将流转到「已失效」归档，未完成待办全部关闭，请谨慎操作。",
  指派跟进: "案件负责人会改为所选人员，并指派一条逾期跟进待办给该负责人。",
};

const NOTE_PLACEHOLDER: Record<OverdueAction, string> = {
  延期: "例如：等待官方补正通知 / 客户资料延期提供（必填）",
  已处理: "补充说明办理结果（选填）",
  转失效: "说明转失效原因（选填）",
  指派跟进: "补充跟进要求（选填）",
};

const action = ref<OverdueAction>("延期");
const newDueOn = ref("");
const assignee = ref("");
const note = ref("");
const submitting = ref(false);

const ownerList = computed(() => {
  const list = props.owners?.length
    ? props.owners
    : ["Alex Morgan", "陈思远", "林悦", "周宁", "许知行", "沈嘉"];
  return [...new Set([...list, props.asset?.owner || ""].filter(Boolean))];
});
const notePlaceholder = computed(() => NOTE_PLACEHOLDER[action.value]);
const currentTip = computed(() => TIPS[action.value]);

watch(
  () => props.modelValue,
  (open) => {
    if (!open) return;
    action.value = "延期";
    newDueOn.value = "";
    assignee.value = props.asset?.owner || "";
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
  const target = props.asset;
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
  submitting.value = true;
  try {
    const detail = await api.handleOverdue(target.id, {
      action: action.value,
      new_due_on: action.value === "延期" ? newDueOn.value : undefined,
      assignee: action.value === "指派跟进" ? assignee.value.trim() : "",
      note: note.value.trim(),
    });
    ElMessage.success(`逾期处理已提交：${action.value}`);
    emit("submitted", detail);
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "逾期处理失败");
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
.od-meta .dot {
  color: var(--muted-strong);
}
.od-late {
  color: var(--red-ink);
  font-weight: 600;
}
.od-last {
  margin-top: 6px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}
.od-options {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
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
  border-radius: 8px;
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
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
