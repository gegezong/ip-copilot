<template>
  <div class="list-wrap">
    <div v-if="loading" class="state">加载中…</div>
    <div v-else-if="error" class="state error">{{ error }}</div>
    <div v-else-if="!items.length" class="state empty">
      <AppIcon name="review" :size="26" />
      <p>{{ emptyText }}</p>
    </div>
    <div v-else class="cards">
      <TodoCard
        v-for="item in items"
        :key="item.id"
        :item="item"
        :active="currentId === item.id"
        :selected="selectedIds.includes(item.id)"
        :readonly="readonly"
        :selection-mode="selectionMode"
        @open="$emit('select', item.id)"
        @toggle="$emit('toggle', item.id, item.status)"
        @pick="$emit('pick', item.id)"
        @handle="$emit('handle', $event)"
        @decide="$emit('decide', item.id)"
        @open-asset="$emit('open-asset', item.asset_id)"
        @edit="$emit('edit', $event)"
        @delete="$emit('delete', $event)"
      />
    </div>
    <div v-if="total > pageSize" class="pager">
      <button type="button" :disabled="page <= 1" @click="$emit('page', page - 1)">
        <AppIcon name="chevron-left" :size="13" />
      </button>
      <span>{{ page }} / {{ Math.max(1, Math.ceil(total / pageSize)) }} · 共 {{ total }} 条</span>
      <button type="button" :disabled="page >= Math.ceil(total / pageSize)" @click="$emit('page', page + 1)">
        <AppIcon name="chevron-right" :size="13" />
      </button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from "vue";
import AppIcon from "@/components/AppIcon.vue";
import TodoCard from "./TodoCard.vue";
import type { TodoItem } from "@/types/todo";

const props = defineProps<{
  items: TodoItem[];
  loading: boolean;
  error: string;
  total: number;
  page: number;
  pageSize: number;
  currentId: number | null;
  selectedIds: number[];
  readonly: boolean;
  filtered: boolean;
  selectionMode: boolean;
}>();
defineEmits<{
  (e: "select", id: number): void;
  (e: "toggle", id: number, status: string): void;
  (e: "pick", id: number): void;
  (e: "handle", id: number): void;
  (e: "decide", id: number): void;
  (e: "open-asset", assetId: number | null): void;
  (e: "edit", id: number): void;
  (e: "delete", id: number): void;
  (e: "page", page: number): void;
}>();

const emptyText = computed(() =>
  props.filtered ? "当前筛选条件下没有待办事项" : "暂无待办事项",
);
</script>

<style scoped>
.list-wrap {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.cards {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 10px;
  min-height: 340px;
  color: var(--muted-strong);
  font-size: var(--fs-sm);
}
.state.error {
  color: var(--red-ink);
}
.state.empty p {
  margin: 0;
}
.pager {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 12px;
  padding: 12px 0;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}
.pager button {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
  background: var(--surface);
  color: var(--ink-2);
  cursor: pointer;
  transition:
    border-color 0.14s ease,
    color 0.14s ease;
}
.pager button:hover:not(:disabled) {
  border-color: var(--primary);
  color: var(--primary);
}
.pager button:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: 1px;
}
.pager button:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}
</style>
