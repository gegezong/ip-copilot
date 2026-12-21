<template>
  <div class="table-pager">
    <el-select
      :model-value="pageSize"
      class="tp-size-select"
      @update:model-value="onSizeChange"
    >
      <el-option
        v-for="size in sizeOptions"
        :key="size"
        :label="`${size} 条/页`"
        :value="size"
      />
    </el-select>
    <button
      class="tp-link"
      :disabled="page <= 1"
      type="button"
      title="上一页"
      @click="go(page - 1)"
    >
      <AppIcon name="chevron-left" :size="13" />
      上一页
    </button>
    <span class="tp-jump">
      <input
        v-model="pageInput"
        class="tp-input"
        inputmode="numeric"
        type="text"
        aria-label="跳转到页码"
        @keydown.enter.prevent="jumpToPage"
        @blur="jumpToPage"
      />
      / {{ totalPages }}
    </span>
    <button
      class="tp-link"
      :disabled="page >= totalPages"
      type="button"
      title="下一页"
      @click="go(page + 1)"
    >
      下一页
      <AppIcon name="chevron-right" :size="13" />
    </button>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue";
import AppIcon from "@/components/AppIcon.vue";

const props = withDefaults(
  defineProps<{
    page: number;
    pageSize: number;
    total: number;
    pageSizeOptions?: number[];
  }>(),
  { pageSizeOptions: () => [10, 20, 50, 100] },
);

const emit = defineEmits<{
  (e: "update:page", value: number): void;
  (e: "update:pageSize", value: number): void;
  (e: "page-change", value: number): void;
  (e: "size-change", value: number): void;
}>();

const sizeOptions = computed(() =>
  props.pageSizeOptions.includes(props.pageSize)
    ? props.pageSizeOptions
    : [...new Set([props.pageSize, ...props.pageSizeOptions])].sort((a, b) => a - b),
);
const totalPages = computed(() => Math.max(1, Math.ceil(props.total / props.pageSize)));
const pageInput = ref(String(props.page));

watch(
  () => props.page,
  (value) => {
    pageInput.value = String(value);
  },
);

function go(next: number) {
  if (next < 1 || next > totalPages.value || next === props.page) return;
  emit("update:page", next);
  emit("page-change", next);
}

function jumpToPage() {
  const raw = Number(pageInput.value);
  if (!Number.isFinite(raw)) {
    pageInput.value = String(props.page);
    return;
  }
  const target = Math.min(totalPages.value, Math.max(1, Math.floor(raw)));
  pageInput.value = String(target);
  go(target);
}

function onSizeChange(value: number | string) {
  const size = Number(value);
  if (!Number.isFinite(size) || size <= 0 || size === props.pageSize) return;
  emit("update:pageSize", size);
  emit("size-change", size);
  if (props.page !== 1) {
    emit("update:page", 1);
    emit("page-change", 1);
  }
}
</script>

<style scoped>
.table-pager {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  color: var(--ink-2);
  font-size: var(--fs-xs);
}

.tp-size-select {
  width: 104px;
  margin-right: 8px;
}

.table-pager :deep(.el-select__wrapper) {
  min-height: 26px;
  padding: 0 8px;
  border-radius: 6px;
  font-size: var(--fs-xs);
  box-shadow: 0 0 0 1px var(--line) inset;
  transition: box-shadow 0.14s ease;
}

.table-pager :deep(.el-select__wrapper:hover),
.table-pager :deep(.el-select__wrapper.is-hovering) {
  box-shadow: 0 0 0 1px #b9c0b1 inset;
}

.table-pager :deep(.el-select__wrapper.is-focused) {
  box-shadow: 0 0 0 1px var(--primary) inset;
}

.table-pager :deep(.el-select__selected-item) {
  color: #383e39;
}

.table-pager :deep(.el-select__caret) {
  font-size: 12px;
  color: var(--muted-strong);
}

.tp-link {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  padding: 4px 6px;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: var(--ink-2);
  font-family: inherit;
  font-size: var(--fs-xs);
  cursor: pointer;
  transition: color 0.14s ease, background 0.14s ease;
}

.tp-link:hover:not(:disabled) {
  background: var(--surface-soft);
  color: var(--primary);
}

.tp-link:disabled {
  color: var(--muted);
  cursor: not-allowed;
}

.tp-jump {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 0 4px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.tp-input {
  width: 42px;
  height: 26px;
  padding: 0 4px;
  border: 1px solid var(--line);
  border-radius: 6px;
  background: var(--surface);
  color: var(--ink-2);
  font-family: inherit;
  font-size: var(--fs-xs);
  text-align: center;
  outline: none;
  transition: border-color 0.14s ease, box-shadow 0.14s ease;
}

.tp-input:focus {
  border-color: var(--primary);
  box-shadow: var(--focus-ring);
}

.tp-input::-webkit-outer-spin-button,
.tp-input::-webkit-inner-spin-button {
  margin: 0;
  -webkit-appearance: none;
}
</style>
