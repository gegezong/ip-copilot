<template>
  <el-dialog
    :model-value="modelValue"
    title="编辑待办"
    width="520px"
    @update:model-value="$emit('close')"
  >
    <el-form label-position="top">
      <el-form-item label="关联案件">
        <div class="asset-text">{{ assetText }}</div>
      </el-form-item>
      <el-form-item label="事项标题" required>
        <el-input v-model="form.title" placeholder="请输入待办事项标题" maxlength="128" />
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
          <el-select v-model="form.priority" style="width: 140px">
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
import { computed, reactive, watch } from "vue";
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
}>({
  title: "",
  assignee: "",
  external_owner: "",
  priority: "普通",
  due_on: null,
  tags: [],
  note: "",
});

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
  },
);

function submit() {
  const title = form.title.trim();
  if (!title) return;
  emit("submit", {
    title,
    assignee: form.assignee.trim(),
    external_owner: form.external_owner.trim(),
    priority: form.priority,
    due_on: form.due_on ?? null,
    tags: [...form.tags],
    note: form.note.trim(),
  });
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
