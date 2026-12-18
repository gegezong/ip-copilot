<template>
  <section class="stat-card">
    <div class="stat-top">
      <span class="stat-label">{{ label }}</span>
      <span class="stat-icon">
        <AppIcon :name="icon" :size="16" />
      </span>
    </div>
    <div class="stat-value">{{ value }}</div>
    <div class="stat-hint">{{ hint }}</div>
  </section>
</template>

<script setup lang="ts">
import AppIcon from "./AppIcon.vue";

const props = withDefaults(
  defineProps<{
    label: string;
    value: number | string;
    hint?: string;
    icon?: string;
  }>(),
  { hint: "", icon: "overview" },
);

const icon = props.icon;
</script>

<style scoped>
.stat-card {
  padding: 20px 22px;
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--surface);
  box-shadow: var(--shadow);
}

.stat-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.stat-label {
  color: var(--ink-2);
  font-size: var(--fs-sm);
}

.stat-icon {
  display: grid;
  width: 30px;
  height: 30px;
  border-radius: var(--radius-md);
  background: var(--primary-soft);
  color: var(--primary);
  place-items: center;
}

.stat-value {
  margin-top: 12px;
  font-size: var(--fs-display);
  font-weight: 700;
  letter-spacing: -0.8px;
}

.stat-hint {
  margin-top: 6px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}
</style>
