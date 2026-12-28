<script setup lang="ts">
import { computed, ref } from "vue";
import { splitInventors } from "../utils/format";

const props = withDefaults(
  defineProps<{
    modelValue: string;
    placeholder?: string;
    /** 固定单行高度，标签过多时横向滚动，避免撑高表单行 */
    singleLine?: boolean;
  }>(),
  { singleLine: false },
);

const emit = defineEmits<{ (e: "update:modelValue", value: string): void }>();

const draft = ref("");
const focused = ref(false);
const inputEl = ref<HTMLInputElement | null>(null);

const chips = computed(() => splitInventors(props.modelValue));

/** 输入内容里出现任何分隔写法（顿号/逗号等）即视为一次提交。 */
const hasSeparator = (text: string) => /[、,，;；/\n]/.test(text);

function commit() {
  const names = splitInventors(draft.value);
  if (!names.length) return;
  emit("update:modelValue", [...chips.value, ...names].join(" "));
  draft.value = "";
}

function removeAt(index: number) {
  emit(
    "update:modelValue",
    chips.value.filter((_, i) => i !== index).join(" "),
  );
}

function removeLast() {
  if (chips.value.length) {
    emit("update:modelValue", chips.value.slice(0, -1).join(" "));
  }
}

function onBackspace() {
  if (!draft.value) removeLast();
}

function onBlur() {
  focused.value = false;
  commit();
}

function onPaste(event: ClipboardEvent) {
  const text = event.clipboardData?.getData("text") ?? "";
  if (!text) return;
  event.preventDefault();
  const names = text
    .split(/[、,，;；/\n]+/)
    .map((part) => part.replace(/\s+/g, " ").trim())
    .filter(Boolean);
  if (names.length) {
    emit("update:modelValue", [...chips.value, ...names].join(" "));
  }
}

function focusInput() {
  inputEl.value?.focus();
}

defineExpose({ focusInput });
</script>

<template>
  <div
    class="inv-input"
    :class="{ focused, 'single-line': singleLine }"
    @click="focusInput"
  >
    <span
      v-for="(name, index) in chips"
      :key="`${name}-${index}`"
      class="inv-chip"
    >
      {{ name }}
      <button
        type="button"
        class="inv-remove"
        title="移除"
        @click.stop="removeAt(index)"
      >
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round">
          <path d="M6 6l12 12M18 6L6 18" />
        </svg>
      </button>
    </span>
    <input
      ref="inputEl"
      v-model="draft"
      class="inv-editor"
      :placeholder="chips.length ? '' : (placeholder || '输入姓名后回车，可继续添加')"
      @keydown.enter.prevent="commit"
      @keydown.backspace="onBackspace"
      @keydown.delete="onBackspace"
      @focus="focused = true"
      @blur="onBlur"
      @input="hasSeparator(draft) && commit()"
      @paste="onPaste"
    />
  </div>
</template>

<style scoped>
.inv-input {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px;
  min-height: var(--control-h);
  padding: 4px 10px;
  background: var(--surface);
  border-radius: var(--radius-input);
  box-shadow: 0 0 0 1px var(--line) inset;
  cursor: text;
  transition:
    box-shadow 0.14s ease,
    border-color 0.14s ease;
}

.inv-input.focused {
  box-shadow:
    0 0 0 1.5px var(--primary) inset,
    var(--focus-ring);
}

/* 单行模式：高度与 el-input 一致，标签不折行、超出横向滚动 */
.inv-input.single-line {
  flex-wrap: nowrap;
  height: var(--control-h);
  min-height: var(--control-h);
  padding: 3px 10px;
  overflow-x: auto;
  overflow-y: hidden;
  scrollbar-width: thin;
}

.inv-input.single-line .inv-chip {
  flex: 0 0 auto;
}

.inv-input.single-line .inv-editor {
  flex: 0 0 90px;
}

.inv-chip {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  max-width: 160px;
  padding: 1px 4px 1px 8px;
  background: var(--primary-soft);
  border-radius: 6px;
  color: var(--primary-dark);
  font-size: var(--fs-sm);
  line-height: 22px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.inv-remove {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 16px;
  height: 16px;
  padding: 0;
  border: none;
  border-radius: 50%;
  background: transparent;
  color: var(--primary-dark);
  cursor: pointer;
  transition: background 0.12s ease;
}

.inv-remove:hover {
  background: rgba(46, 91, 69, 0.14);
}

.inv-remove:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: 1px;
}

.inv-remove:disabled {
  cursor: not-allowed;
  opacity: 0.5;
}

.inv-remove svg {
  width: 10px;
  height: 10px;
}

.inv-editor {
  flex: 1 1 90px;
  min-width: 90px;
  border: none;
  outline: none;
  background: transparent;
  font-size: var(--fs-sm);
  color: var(--ink-2);
  padding: 2px 0;
}

.inv-editor::placeholder {
  color: var(--muted-strong);
}
</style>
