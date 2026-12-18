<template>
  <aside class="side">
    <div class="side-head">
      <AppIcon name="review" :size="16" />
      <span>待办分类</span>
    </div>
    <nav class="side-nav">
      <button
        v-for="item in views"
        :key="item.key"
        type="button"
        class="side-item"
        :class="{ active: active === item.key }"
        :title="
          item.key === 'created'
            ? '仅显示自己手动新建的待办，不含系统按规则自动生成的任务'
            : undefined
        "
        @click="$emit('change', item.key)"
      >
        <AppIcon :name="item.icon" :size="15" />
        <span class="side-label">{{ item.label }}</span>
        <span v-if="countOf(item.key)" class="side-count">{{ countOf(item.key) }}</span>
      </button>
    </nav>
    <div v-if="overdue" class="overdue-note">
      <AppIcon name="clock" :size="14" />
      <span>{{ overdue }} 项已逾期，优先处理</span>
    </div>
  </aside>
</template>

<script setup lang="ts">
import AppIcon from "@/components/AppIcon.vue";
import type { TodoCountSet, TodoView } from "@/types/todo";

const props = defineProps<{
  counts: TodoCountSet;
  active: TodoView;
  overdue: number;
}>();
defineEmits<{ (e: "change", view: TodoView): void }>();

const views: { key: TodoView; label: string; icon: string }[] = [
  { key: "priority", label: "优先处理", icon: "star" },
  { key: "assigned", label: "待我处理", icon: "user" },
  { key: "created", label: "我创建的", icon: "pencil" },
  { key: "done", label: "已完成", icon: "check" },
  { key: "all", label: "全部待办", icon: "list" },
];

const COUNT_KEY: Partial<Record<TodoView, keyof TodoCountSet>> = {
  priority: "priority",
  assigned: "assigned",
  created: "created",
  done: "done",
};

function countOf(key: TodoView): number {
  const field = COUNT_KEY[key];
  return field ? (props.counts[field] as number) || 0 : 0;
}
</script>

<style scoped>
.side {
  display: flex;
  flex-direction: column;
  min-width: 0;
}
.side-head {
  display: flex;
  align-items: center;
  gap: 7px;
  padding: 2px 8px 10px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  font-weight: 600;
}
.side-nav {
  display: flex;
  flex-direction: column;
  gap: 3px;
}
.side-item {
  display: flex;
  width: 100%;
  align-items: center;
  gap: 9px;
  padding: 9px 12px;
  border: 0;
  border-radius: 9px;
  background: transparent;
  color: var(--ink-2);
  font-size: var(--fs-sm);
  text-align: left;
  cursor: pointer;
  transition: background 0.14s ease, color 0.14s ease;
}
.side-item:hover {
  background: var(--surface-soft);
}
.side-item:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: -2px;
  border-radius: var(--radius-input);
}
.side-item:disabled {
  cursor: not-allowed;
  opacity: 0.5;
}
.side-item.active {
  background: var(--primary-soft);
  color: var(--primary);
  font-weight: 600;
}
.side-label {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.side-count {
  flex: none;
  min-width: 20px;
  padding: 1px 6px;
  border-radius: var(--radius-pill);
  background: var(--surface-soft);
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
  text-align: center;
}
.side-item.active .side-count {
  background: var(--surface);
  color: var(--primary);
}
.overdue-note {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 18px;
  padding: 10px 12px;
  border-radius: 9px;
  background: var(--red);
  color: var(--red-ink);
  font-size: var(--fs-xs);
}
</style>
