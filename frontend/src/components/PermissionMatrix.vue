<template>
  <div class="matrix">
    <div class="matrix-toolbar">
      <div class="matrix-tabs" role="tablist">
        <button
          v-for="item in MATRIX_TABS"
          :key="item.key"
          class="matrix-tab"
          :class="{ active: activeTab === item.key }"
          type="button"
          role="tab"
          :aria-selected="activeTab === item.key"
          @click="activeTab = item.key"
        >
          {{ item.label }}
          <span class="matrix-tab-count">{{ countOf(item.key) }}</span>
        </button>
      </div>
      <div v-if="!disabled" class="matrix-quick">
        <button class="matrix-quick-btn" type="button" @click="toggleAll(true)">全选</button>
        <span class="sep">·</span>
        <button class="matrix-quick-btn" type="button" @click="toggleAll(false)">清空</button>
      </div>
    </div>

    <div class="matrix-body">
      <!-- 页面权限 -->
      <template v-if="activeTab === 'pages'">
        <div class="matrix-hint">控制该账号可进入的页面与菜单；未开放页面在导航中隐藏，直接访问也会被服务端拦截。</div>
        <div v-for="group in pageGroups" :key="group.name" class="matrix-group">
          <div class="matrix-group-head">
            <span>{{ group.name }}</span>
            <span class="matrix-group-count">{{ group.items.filter((i) => modelValue.pages.includes(i.key)).length }} / {{ group.items.length }}</span>
          </div>
          <div class="matrix-grid">
            <label
              v-for="item in group.items"
              :key="item.key"
              class="matrix-option"
              :class="{ checked: modelValue.pages.includes(item.key), locked: disabled }"
            >
              <input
                type="checkbox"
                :checked="modelValue.pages.includes(item.key)"
                :disabled="disabled"
                @change="toggle('pages', item.key)"
              />
              <span class="option-body">
                <span class="option-title">{{ item.label }}</span>
                <span class="option-desc" :title="item.desc">{{ item.desc }}</span>
              </span>
            </label>
          </div>
        </div>
      </template>

      <!-- 功能权限 -->
      <template v-else-if="activeTab === 'features'">
        <div class="matrix-hint">控制具体写操作；人员与系统管理等管理类操作仅管理员可执行，不在此下放。</div>
        <div class="matrix-hint matrix-hint-warn" v-if="viewerLocked">
          只读用户固定仅保留「数据导出」，账户类型不允许开放业务写功能。
        </div>
        <div v-for="group in featureGroups" :key="group.name" class="matrix-group">
          <div class="matrix-group-head">
            <span>{{ group.name }}</span>
            <span class="matrix-group-count">{{ group.items.filter((i) => modelValue.features.includes(i.key)).length }} / {{ group.items.length }}</span>
          </div>
          <div class="matrix-grid">
            <label
              v-for="item in group.items"
              :key="item.key"
              class="matrix-option"
              :class="{ checked: modelValue.features.includes(item.key), locked: disabled || viewerLocked }"
            >
              <input
                type="checkbox"
                :checked="modelValue.features.includes(item.key)"
                :disabled="disabled || viewerLocked"
                @change="toggle('features', item.key)"
              />
              <span class="option-body">
                <span class="option-title">{{ item.label }}</span>
                <span class="option-desc" :title="item.desc">{{ item.desc }}</span>
              </span>
            </label>
          </div>
        </div>
      </template>

      <!-- 案件字段与列表条数 -->
      <template v-else>
        <div class="matrix-hint">
          勾选可查看的案件字段（同时作用于列表列、案件详情与导出列）；对敏感字段可再开启「脱敏」，只展示部分内容。
        </div>
        <div class="limit-bar">
          <div>
            <div class="limit-title">案件列表展示条数</div>
            <div class="limit-desc">限制该账号在案件列表中最多可见的记录数，超出部分不返回。</div>
          </div>
          <el-select
            :model-value="modelValue.case_list_limit"
            size="small"
            style="width: 140px"
            :disabled="disabled"
            @update:model-value="(v: number) => emitLimit(Number(v))"
          >
            <el-option
              v-for="opt in limitOptions"
              :key="opt.value"
              :label="opt.label"
              :value="opt.value"
            />
          </el-select>
        </div>
        <div v-for="group in caseFieldGroups" :key="group.name" class="matrix-group">
          <div class="matrix-group-head">
            <span>{{ group.name }}</span>
            <span class="matrix-group-count">{{ group.items.filter((i) => modelValue.case_fields.includes(i.key)).length }} / {{ group.items.length }}</span>
          </div>
          <div class="matrix-grid">
            <div
              v-for="item in group.items"
              :key="item.key"
              class="matrix-option field-option"
              :class="{ checked: modelValue.case_fields.includes(item.key), locked: disabled }"
            >
              <div class="field-top">
                <label class="field-main">
                  <input
                    type="checkbox"
                    :checked="modelValue.case_fields.includes(item.key)"
                    :disabled="disabled || item.always"
                    @change="toggle('case_fields', item.key)"
                  />
                  <span class="option-title">
                    {{ item.label }}
                    <span v-if="item.always" class="field-always">必选</span>
                    <span v-else-if="item.sensitive" class="field-sensitive">敏感</span>
                  </span>
                </label>
                <label
                  v-if="item.sensitive && !item.always"
                  class="mask-toggle"
                  :class="{ active: modelValue.case_masked_fields.includes(item.key), disabled: disabled || !modelValue.case_fields.includes(item.key) }"
                  :title="modelValue.case_fields.includes(item.key) ? '仅展示部分内容' : '请先开放该字段'"
                >
                  <input
                    type="checkbox"
                    :checked="modelValue.case_masked_fields.includes(item.key)"
                    :disabled="disabled || !modelValue.case_fields.includes(item.key)"
                    @change="toggle('case_masked_fields', item.key)"
                  />
                  脱敏
                </label>
              </div>
              <span class="option-desc" :title="item.desc">{{ item.desc }}</span>
            </div>
          </div>
        </div>
      </template>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from "vue";
import type { CatalogItem, LimitOption, PermissionPolicy } from "@/types/ip";

const props = defineProps<{
  modelValue: PermissionPolicy;
  pages: CatalogItem[];
  features: CatalogItem[];
  caseFields: CatalogItem[];
  limitOptions: LimitOption[];
  disabled?: boolean;
  viewerLocked?: boolean;
  initialTab?: "pages" | "features" | "fields";
}>();

const emit = defineEmits<{
  "update:modelValue": [value: PermissionPolicy];
}>();

const MATRIX_TABS = [
  { key: "pages", label: "页面权限" },
  { key: "features", label: "功能权限" },
  { key: "fields", label: "案件字段" },
] as const;

const activeTab = ref<"pages" | "features" | "fields">(props.initialTab ?? "pages");

function groupBy(items: CatalogItem[]): { name: string; items: CatalogItem[] }[] {
  const groups: { name: string; items: CatalogItem[] }[] = [];
  for (const item of items) {
    let group = groups.find((g) => g.name === item.group);
    if (!group) {
      group = { name: item.group, items: [] };
      groups.push(group);
    }
    group.items.push(item);
  }
  return groups;
}

const pageGroups = computed(() => groupBy(props.pages));
const featureGroups = computed(() => groupBy(props.features));
const caseFieldGroups = computed(() => groupBy(props.caseFields));

function countOf(key: "pages" | "features" | "fields"): number {
  if (key === "pages") return props.modelValue.pages.length;
  if (key === "features") return props.modelValue.features.length;
  return props.modelValue.case_fields.length;
}

function patch(partial: Partial<PermissionPolicy>) {
  emit("update:modelValue", { ...props.modelValue, ...partial });
}

function toggle(key: "pages" | "features" | "case_fields" | "case_masked_fields", itemKey: string) {
  const list = [...props.modelValue[key]];
  const index = list.indexOf(itemKey);
  const next = index >= 0 ? (list.splice(index, 1), list) : [...list, itemKey];
  if (key === "case_fields" && index >= 0) {
    patch({
      case_fields: next,
      case_masked_fields: props.modelValue.case_masked_fields.filter((k) => k !== itemKey),
    });
    return;
  }
  patch({ [key]: next } as Partial<PermissionPolicy>);
}

function emitLimit(value: number) {
  patch({ case_list_limit: value });
}

function toggleAll(selected: boolean) {
  if (activeTab.value === "pages") {
    // 至少保留概览页，防止误清空后账号无可用入口
    patch({ pages: selected ? props.pages.map((i) => i.key) : ["dashboard"] });
  } else if (activeTab.value === "features") {
    const allowed = props.viewerLocked
      ? props.features.filter((i) => i.key === "asset_export").map((i) => i.key)
      : props.features.map((i) => i.key);
    patch({ features: selected ? allowed : props.viewerLocked ? allowed : [] });
  } else {
    const always = props.caseFields.filter((i) => i.always).map((i) => i.key);
    patch({
      case_fields: selected ? props.caseFields.map((i) => i.key) : always,
      case_masked_fields: selected ? props.modelValue.case_masked_fields : [],
    });
  }
}
</script>

<style scoped>
.matrix {
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.matrix-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  border-bottom: 1px solid var(--line);
  padding: 0 2px;
}

.matrix-tabs {
  display: flex;
  gap: 4px;
}

.matrix-tab {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 11px 14px;
  border: none;
  border-bottom: 2px solid transparent;
  background: transparent;
  color: var(--muted-strong);
  font-size: var(--fs-sm);
  cursor: pointer;
}

.matrix-tab:hover {
  color: var(--primary);
}

.matrix-tab.active {
  border-bottom-color: var(--primary);
  color: var(--primary);
  font-weight: 600;
}

.matrix-tab-count {
  padding: 1px 7px;
  border-radius: var(--radius-pill);
  background: var(--surface-soft);
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
}

.matrix-tab.active .matrix-tab-count {
  background: var(--primary-soft);
  color: var(--primary);
}

.matrix-quick {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  font-size: var(--fs-xs);
  color: var(--muted);
}

.matrix-quick-btn {
  padding: 4px 9px;
  border: 1px solid transparent;
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--primary);
  font-size: var(--fs-xs);
  line-height: 1.2;
  cursor: pointer;
  transition: background 0.15s, border-color 0.15s;
}

.matrix-quick-btn:hover {
  border-color: #dce9de;
  background: var(--primary-soft);
}

.matrix-quick .sep {
  color: #c9cdc4;
  user-select: none;
}

.matrix-body {
  padding: 14px 2px 4px;
  overflow-y: auto;
}

.matrix-hint {
  margin: 0 0 14px;
  padding: 9px 12px;
  border-radius: var(--radius-sm);
  background: var(--surface-soft);
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  line-height: 1.6;
}

.matrix-hint-warn {
  background: var(--amber);
  color: var(--amber-ink);
}

.matrix-group {
  margin-bottom: 18px;
}

.matrix-group-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
  color: var(--ink);
  font-size: var(--fs-xs);
  font-weight: 600;
}

.matrix-group-count {
  color: var(--muted);
  font-weight: 400;
}

.matrix-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(208px, 1fr));
  gap: 8px;
}

.matrix-option {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  min-height: 62px;
  box-sizing: border-box;
  padding: 10px 11px;
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
  background: var(--surface);
  cursor: pointer;
  transition: border-color 0.15s, background 0.15s;
}

.matrix-option:hover {
  border-color: #c5d3c8;
}

.matrix-option.checked {
  border-color: #b8d0be;
  background: #fcfdfb;
}

.matrix-option.locked {
  cursor: default;
  opacity: 0.7;
}

.matrix-option input[type="checkbox"] {
  margin: 1px 0 0;
  accent-color: var(--primary);
  width: 14px;
  height: 14px;
  flex-shrink: 0;
}

.option-body {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
}

.option-title {
  color: var(--ink);
  font-size: var(--fs-sm);
  font-weight: 600;
  white-space: nowrap;
}

.option-desc {
  color: var(--muted);
  font-size: var(--fs-2xs);
  line-height: 1.4;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.field-option {
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 6px;
  cursor: default;
}

.field-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  min-width: 0;
}

.field-main {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  min-width: 0;
  cursor: pointer;
}

.field-main input[type="checkbox"] {
  margin: 0;
}

.field-always,
.field-sensitive {
  margin-left: 5px;
  padding: 1px 6px;
  border-radius: var(--radius-pill);
  font-size: var(--fs-2xs);
  font-weight: 500;
  vertical-align: 1px;
}

.field-always {
  background: var(--gray);
  color: var(--gray-ink);
}

.field-sensitive {
  background: var(--amber);
  color: var(--amber-ink);
}

.mask-toggle {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  flex-shrink: 0;
  margin-left: auto;
  padding: 2px 7px;
  border: 1px solid var(--line);
  border-radius: var(--radius-pill);
  background: var(--surface);
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
  line-height: 1.3;
  white-space: nowrap;
  cursor: pointer;
}

.mask-toggle input {
  accent-color: var(--amber-ink);
  width: 11px;
  height: 11px;
  margin: 0;
}

.mask-toggle:hover:not(.disabled) {
  border-color: #e7c08b;
}

.mask-toggle.active {
  border-color: #e7c08b;
  background: var(--amber);
  color: var(--amber-ink);
  font-weight: 600;
}

.mask-toggle.disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.limit-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 16px;
  padding: 12px 14px;
  border: 1px solid var(--line);
  border-radius: var(--radius-md);
  background: var(--surface-soft);
}

.limit-title {
  color: var(--ink);
  font-size: var(--fs-sm);
  font-weight: 600;
}

.limit-desc {
  margin-top: 2px;
  color: var(--muted);
  font-size: var(--fs-2xs);
}

@media (max-width: 640px) {
  .matrix-grid {
    grid-template-columns: 1fr;
  }
}
</style>
