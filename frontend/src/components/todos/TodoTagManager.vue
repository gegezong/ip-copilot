<template>
  <el-dialog
    :model-value="modelValue"
    title="管理待办标签"
    width="420px"
    @update:model-value="$emit('close')"
  >
    <div class="tag-list">
      <div v-for="tag in draft" :key="tag.id || tag.name" class="tag-row">
        <el-input v-model="tag.name" placeholder="标签名" maxlength="32" />
        <el-select v-model="tag.color" placeholder="颜色" style="width: 100px">
          <el-option label="绿" value="green" />
          <el-option label="蓝" value="blue" />
          <el-option label="橙" value="amber" />
          <el-option label="紫" value="violet" />
        </el-select>
        <button class="icon-btn" type="button" title="删除" @click="remove(tag)">
          <AppIcon name="trash" :size="14" />
        </button>
      </div>
      <div v-if="!draft.length" class="empty">还没有标签，添加一个吧</div>
    </div>
    <button class="add-btn" type="button" @click="add">
      <AppIcon name="plus" :size="13" />
      新增标签
    </button>
    <template #footer>
      <button class="btn" type="button" @click="$emit('close')">取消</button>
      <button class="btn primary" type="button" :disabled="saving" @click="save">
        {{ saving ? "保存中…" : "保存" }}
      </button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { ref, watch } from "vue";
import { ElMessage } from "element-plus";
import AppIcon from "@/components/AppIcon.vue";
import { todoApi } from "@/api/client";
import type { TodoTag, TodoTagInput } from "@/types/todo";

const props = defineProps<{ modelValue: boolean; tags: TodoTag[] }>();
const emit = defineEmits<{ (e: "close"): void; (e: "saved"): void }>();

interface DraftTag extends TodoTagInput {
  id?: number;
}

const draft = ref<DraftTag[]>([]);
const saving = ref(false);

watch(
  () => props.modelValue,
  (open) => {
    if (open) {
      draft.value = props.tags.map((t) => ({
        id: t.id,
        name: t.name,
        color: t.color,
        sort_order: t.sort_order,
        enabled: t.enabled,
      }));
    }
  },
);

function add() {
  draft.value.push({ name: "", color: "green", sort_order: draft.value.length });
}
function remove(tag: DraftTag) {
  const i = draft.value.indexOf(tag);
  if (i >= 0) draft.value.splice(i, 1);
}

async function save() {
  const names = draft.value.map((t) => t.name.trim());
  if (names.some((n) => !n) || new Set(names).size !== names.length) {
    ElMessage.error("标签名不能为空且不能重复");
    return;
  }
  saving.value = true;
  try {
    for (let i = 0; i < draft.value.length; i++) {
      const tag = draft.value[i];
      await todoApi.saveTag(
        { name: tag.name.trim(), color: tag.color, sort_order: i, enabled: true },
        tag.id,
      );
    }
    ElMessage.success("标签已保存");
    emit("saved");
    emit("close");
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "保存失败");
  } finally {
    saving.value = false;
  }
}
</script>

<style scoped>
.tag-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.tag-row {
  display: flex;
  align-items: center;
  gap: 8px;
}
.tag-row > :first-child {
  flex: 1;
}
.icon-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 30px;
  height: 30px;
  border: 0;
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--muted-strong);
  cursor: pointer;
  transition:
    background-color 0.14s ease,
    color 0.14s ease;
}
.icon-btn:hover:not(:disabled) {
  background: var(--red);
  color: var(--red-ink);
}
.icon-btn:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: 1px;
}
.icon-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}
.add-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  margin-top: 12px;
  padding: 6px 10px;
  border: 1px dashed var(--line);
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--primary);
  font-size: var(--fs-xs);
  cursor: pointer;
  transition:
    border-color 0.14s ease,
    background-color 0.14s ease;
}
.add-btn:hover:not(:disabled) {
  border-color: var(--primary);
  background: var(--primary-soft);
}
.add-btn:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: 1px;
}
.add-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}
.empty {
  padding: 18px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  text-align: center;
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
</style>
