<template>
  <el-dialog
    :model-value="modelValue"
    title="新建待办"
    width="520px"
    @update:model-value="$emit('close')"
  >
    <el-form label-position="top">
      <el-form-item label="事项标题" required>
        <el-input v-model="form.title" placeholder="请输入待办事项标题" maxlength="128" />
      </el-form-item>
      <el-form-item label="关联案件（可选）">
        <el-select
          v-model="form.asset_id"
          filterable
          clearable
          placeholder="搜索案件名称或案号"
          style="width: 100%"
          @focus="loadAssets"
        >
          <el-option
            v-for="asset in assets"
            :key="asset.id"
            :label="`${asset.name} · ${asset.case_no}`"
            :value="asset.id"
          />
        </el-select>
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
        <el-select v-model="form.tags" multiple filterable allow-create placeholder="选择或输入标签" style="width: 100%">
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
        {{ submitting ? "创建中…" : "创建待办" }}
      </button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { reactive, ref, watch } from "vue";
import { api } from "@/api/client";
import type { TodoCreateInput, TodoTag } from "@/types/todo";

const props = defineProps<{
  modelValue: boolean;
  tags: TodoTag[];
  submitting: boolean;
}>();
const emit = defineEmits<{
  (e: "close"): void;
  (e: "submit", payload: TodoCreateInput): void;
}>();

const form = reactive<TodoCreateInput>({
  title: "",
  asset_id: undefined,
  assignee: "",
  external_owner: "",
  priority: "普通",
  due_on: undefined,
  tags: [],
  note: "",
});
const assets = ref<{ id: number; name: string; case_no: string }[]>([]);

watch(
  () => props.modelValue,
  (open) => {
    if (open) {
      form.title = "";
      form.asset_id = undefined;
      form.assignee = "";
      form.external_owner = "";
      form.priority = "普通";
      form.due_on = undefined;
      form.tags = [];
      form.note = "";
      loadAssets();
    }
  },
);

async function loadAssets() {
  if (assets.value.length) return;
  try {
    const data = await api.assets({ page_size: 200 });
    assets.value = data.items.map((item) => ({
      id: item.id,
      name: item.name,
      case_no: item.case_no,
    }));
  } catch {
    assets.value = [];
  }
}

function submit() {
  if (!form.title.trim()) return;
  emit("submit", { ...form });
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
