<template>
  <div class="vt-select" :class="$attrs.class" ref="rootEl">
    <button
      type="button"
      class="vt-select-trigger"
      :class="{ 'is-open': open, 'is-placeholder': !selected }"
      :title="selected?.label || placeholder"
      @click.stop="toggle"
    >
      <span v-if="selected" class="vt-select-main">
        <AppIcon v-if="selected.icon" :name="selected.icon" :size="15" class="vt-select-icon" />
        <span
          class="vt-select-value"
          :class="selected.tone ? `vt-tone-${selected.tone}` : ''"
        >{{ selected.label }}</span>
      </span>
      <span v-else class="vt-select-placeholder">{{ placeholder }}</span>
      <AppIcon name="chevron-down" :size="14" class="vt-select-arrow" :class="{ 'is-open': open }" />
    </button>

    <div v-if="open" class="vt-select-menu" :class="{ 'is-above': openAbove }" @click.stop>
      <div v-if="searchable" class="vt-select-search">
        <input
          v-model="keyword"
          type="text"
          :placeholder="searchPlaceholder"
          @keydown.enter.prevent="chooseFirst"
        />
      </div>
      <div class="vt-select-options">
        <button
          v-for="opt in filteredOptions"
          :key="opt.value"
          type="button"
          class="vt-select-option"
          :class="{ 'is-selected': opt.value === modelValue }"
          @click.stop="choose(opt)"
        >
          <span class="vt-select-opt-main">
            <AppIcon v-if="opt.icon" :name="opt.icon" :size="15" class="vt-select-icon" />
            <span class="vt-select-opt-text" :class="opt.tone ? `vt-tone-${opt.tone}` : ''">
              {{ opt.label }}
            </span>
          </span>
          <AppIcon v-if="opt.value === modelValue" name="check" :size="14" class="vt-select-check" />
        </button>
        <div v-if="!filteredOptions.length" class="vt-select-none">无匹配选项</div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue";
import AppIcon from "@/components/AppIcon.vue";

export interface VtOption {
  label: string;
  value: string;
  tone?: "blue" | "amber" | "cyan" | "green" | "violet" | "gray";
  icon?: string;
}

const props = withDefaults(
  defineProps<{
    modelValue: string;
    options: VtOption[];
    placeholder?: string;
    searchable?: boolean;
    searchPlaceholder?: string;
  }>(),
  { placeholder: "请选择", searchable: false, searchPlaceholder: "查找选项" },
);

const emit = defineEmits<{ "update:modelValue": [value: string] }>();

const rootEl = ref<HTMLElement | null>(null);
const open = ref(false);
const openAbove = ref(false);
const keyword = ref("");
const selected = computed(() => {
  const hit = props.options.find((o) => o.value === props.modelValue);
  if (hit) return hit;
  // AI 解析或历史条件可能给出当前选项列表之外的值，仍需原样显示而不是显示占位符
  const raw = props.modelValue?.trim();
  return raw ? { label: raw, value: raw } : null;
});
const filteredOptions = computed<VtOption[]>(() => {
  const q = keyword.value.trim().toLowerCase();
  const list = q ? props.options.filter((o) => o.label.toLowerCase().includes(q)) : props.options;
  const raw = props.modelValue?.trim();
  if (raw && !props.options.some((o) => o.value === raw)) {
    const extra: VtOption = { label: raw, value: raw };
    return q && !raw.toLowerCase().includes(q) ? list : [extra, ...list];
  }
  return list;
});

function onDocMouseDown(e: MouseEvent) {
  if (open.value && rootEl.value && !rootEl.value.contains(e.target as Node)) {
    open.value = false;
    keyword.value = "";
  }
}

async function toggle() {
  open.value = !open.value;
  keyword.value = "";
  if (open.value) {
    await nextTick();
    const rect = rootEl.value?.getBoundingClientRect();
    const menuHeight = Math.min(300, 44 + props.options.length * 36);
    openAbove.value = Boolean(rect && window.innerHeight - rect.bottom < menuHeight + 16);
  }
}

function choose(opt: VtOption) {
  emit("update:modelValue", opt.value);
  open.value = false;
  keyword.value = "";
}

function chooseFirst() {
  if (filteredOptions.value.length) choose(filteredOptions.value[0]);
}

watch(
  () => props.modelValue,
  () => {
    open.value = false;
  },
);
onMounted(() => document.addEventListener("mousedown", onDocMouseDown, true));
onBeforeUnmount(() => document.removeEventListener("mousedown", onDocMouseDown, true));
</script>

<style scoped>
.vt-select {
  position: relative;
  min-width: 0;
}

.vt-select-trigger {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  width: 100%;
  height: 38px;
  padding: 0 10px;
  border: 1px solid #e2e4e0;
  border-radius: 8px;
  background: var(--surface);
  color: var(--ink);
  font-size: var(--fs-sm);
  line-height: 1;
  text-align: left;
  cursor: pointer;
  transition: border-color 0.15s ease, box-shadow 0.15s ease;
}

.vt-select-trigger:hover {
  border-color: #c6cac0;
}

.vt-select-trigger.is-open {
  border-color: var(--primary);
  box-shadow: 0 0 0 3px rgba(46, 91, 69, 0.12);
}

.vt-select-main,
.vt-select-opt-main {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  min-width: 0;
}

.vt-select-icon {
  flex: none;
  color: #7a8480;
}

.vt-select-value,
.vt-select-placeholder,
.vt-select-opt-text {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.vt-select-placeholder {
  color: var(--muted-strong);
}

.vt-select-arrow {
  flex: none;
  color: var(--muted-strong);
  transition: transform 0.15s ease;
}

.vt-select-arrow.is-open {
  transform: rotate(180deg);
  color: var(--primary);
}

.vt-select-menu {
  position: absolute;
  z-index: 3100;
  top: calc(100% + 4px);
  left: 0;
  width: max-content;
  min-width: 100%;
  max-width: 320px;
  padding: 6px;
  border: 1px solid #e7e8e5;
  border-radius: 10px;
  background: var(--surface);
  box-shadow: 0 8px 24px rgba(24, 31, 26, 0.12), 0 1px 3px rgba(24, 31, 26, 0.05);
}

.vt-select-menu.is-above {
  top: auto;
  bottom: calc(100% + 4px);
}

.vt-select-search {
  padding: 2px 4px 6px;
}

.vt-select-search input {
  width: 100%;
  height: 34px;
  padding: 0 10px;
  border: 1px solid #e5e7e3;
  border-radius: 7px;
  background: var(--surface-soft);
  color: var(--ink);
  font-size: var(--fs-sm);
  outline: none;
}

.vt-select-search input:focus {
  border-color: var(--primary);
  background: var(--surface);
}

.vt-select-options {
  display: flex;
  flex-direction: column;
  gap: 2px;
  max-height: 260px;
  overflow-y: auto;
}

.vt-select-option {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  min-height: 36px;
  padding: 0 10px;
  border: 0;
  border-radius: 7px;
  background: transparent;
  color: var(--ink);
  font-size: var(--fs-sm);
  text-align: left;
  cursor: pointer;
}

.vt-select-option:hover {
  background: #f3f4f5;
}

.vt-select-option.is-selected {
  background: #f2f5f2;
  font-weight: 600;
}

.vt-select-check {
  flex: none;
  color: var(--primary);
}

.vt-select-none {
  padding: 10px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  text-align: center;
}

/* 选项彩色标签（与列表内标签色板一致） */
.vt-tone-blue {
  display: inline-block;
  padding: 3px 9px;
  border-radius: 999px;
  background: var(--blue);
  color: var(--blue-ink);
  font-size: var(--fs-xs);
  font-weight: 500;
}

.vt-tone-amber {
  display: inline-block;
  padding: 3px 9px;
  border-radius: 999px;
  background: var(--amber);
  color: var(--amber-ink);
  font-size: var(--fs-xs);
  font-weight: 500;
}

.vt-tone-cyan {
  display: inline-block;
  padding: 3px 9px;
  border-radius: 999px;
  background: var(--cyan);
  color: var(--cyan-ink);
  font-size: var(--fs-xs);
  font-weight: 500;
}

.vt-tone-green {
  display: inline-block;
  padding: 3px 9px;
  border-radius: 999px;
  background: var(--green);
  color: var(--green-ink);
  font-size: var(--fs-xs);
  font-weight: 500;
}

.vt-tone-violet {
  display: inline-block;
  padding: 3px 9px;
  border-radius: 999px;
  background: var(--violet);
  color: var(--violet-ink);
  font-size: var(--fs-xs);
  font-weight: 500;
}

.vt-tone-gray {
  display: inline-block;
  padding: 3px 9px;
  border-radius: 999px;
  background: var(--gray);
  color: var(--gray-ink);
  font-size: var(--fs-xs);
  font-weight: 500;
}
</style>
