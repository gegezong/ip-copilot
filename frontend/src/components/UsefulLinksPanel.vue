<template>
  <section class="card links-editor setting-card">
    <div class="card-head">
      <div class="card-heading">
        <span class="card-badge">
          <AppIcon name="grid" :size="17" />
        </span>
        <div>
          <h2 class="card-title">常用工具与网站</h2>
          <p class="card-subtitle">
            管理概览页「常用工具与网站」版块的分组、站点名称、链接与鼠标悬浮提示，保存后立即生效。
          </p>
        </div>
      </div>
      <span class="tag tag-beige">{{ linkCount }} 个站点</span>
    </div>

    <div v-if="loading" class="links-state" role="status">
      正在加载站点配置…
    </div>
    <template v-else>
      <!-- 与「字段字典」一致的滑块：每个分类一个页签；右侧两个按钮控制当前滑块左右移动 -->
      <div class="seg-tabs-row">
        <div class="seg-tabs" role="tablist" ref="segTabsEl">
          <span
            class="seg-thumb"
            :style="{
              transform: `translate(${thumbX}px, ${thumbY}px)`,
              width: `${thumbW}px`,
              height: `${thumbH}px`,
              opacity: thumbReady ? 1 : 0,
            }"
            aria-hidden="true"
          />
          <button
            v-for="(group, index) in groups"
            :key="group.uid"
            class="seg-tab"
            :class="{ active: activeGroupIndex === index }"
            type="button"
            role="tab"
            :aria-selected="activeGroupIndex === index"
            @click="activeGroupIndex = index"
          >
            {{ group.title || `未命名 ${index + 1}` }}
          </button>
          <button
            class="seg-tab add-tab"
            type="button"
            title="新增分类"
            @click="addGroup"
          >
            <AppIcon name="plus" :size="12" />
            新分类
          </button>
        </div>
        <div class="seg-move">
          <button
            class="seg-move-btn"
            type="button"
            :disabled="activeGroupIndex === 0"
            title="左移当前分类"
            @click="moveGroup(activeGroupIndex, -1)"
          >
            <AppIcon name="chevron-left" :size="15" />
          </button>
          <button
            class="seg-move-btn"
            type="button"
            :disabled="activeGroupIndex === groups.length - 1"
            title="右移当前分类"
            @click="moveGroup(activeGroupIndex, 1)"
          >
            <AppIcon name="chevron-right" :size="15" />
          </button>
        </div>
      </div>

      <template v-if="activeGroup">
        <div class="row-toolbar"></div>

        <div class="group-editor">
          <div class="group-editor-head">
            <span
              class="group-head-icon"
              :style="toneChipStyle(activeGroup.tone)"
              :title="iconLabel(activeGroup.icon)"
            >
              <AppIcon :name="activeGroup.icon" :size="21" />
            </span>
            <el-input
              v-model="activeGroup.title"
              size="small"
              class="group-title"
              placeholder="分类名称"
              maxlength="40"
            />
            <el-input
              v-model="activeGroup.subtitle"
              size="small"
              class="group-subtitle"
              placeholder="分类说明（可选）"
              maxlength="120"
            />
            <el-popover
              v-model:visible="iconPickerVisible"
              placement="bottom-start"
              :width="140"
              trigger="click"
              popper-class="link-picker-popper"
            >
              <template #reference>
                <button
                  class="picker-trigger picker-icon-trigger"
                  type="button"
                  title="分类图标"
                >
                  <span class="picker-icon" :style="toneChipStyle(activeGroup.tone)">
                    <AppIcon :name="activeGroup.icon" :size="15" />
                  </span>
                  <span class="picker-text">{{
                    iconLabel(activeGroup.icon)
                  }}</span>
                  <AppIcon
                    name="chevron-down"
                    :size="12"
                    class="picker-caret"
                  />
                </button>
              </template>
              <div class="picker-menu">
                <button
                  v-for="opt in iconChoices"
                  :key="opt.value"
                  class="picker-option"
                  :class="{ active: activeGroup.icon === opt.value }"
                  type="button"
                  @click="selectIcon(opt.value)"
                >
                  <span class="opt-icon"
                    ><AppIcon :name="opt.value" :size="16"
                  /></span>
                  <span class="opt-label">{{ opt.label }}</span>
                  <AppIcon
                    v-if="activeGroup.icon === opt.value"
                    name="check"
                    :size="14"
                    class="opt-check"
                  />
                </button>
              </div>
            </el-popover>

            <el-popover
              v-model:visible="tonePickerVisible"
              placement="bottom-start"
              :width="160"
              trigger="click"
              popper-class="link-picker-popper"
            >
              <template #reference>
                <button
                  class="picker-trigger picker-tone-trigger"
                  type="button"
                  title="分类配色"
                >
                  <span
                    class="tone-dot"
                    :style="{ background: toneInk(activeGroup.tone) }"
                  ></span>
                  <span class="picker-text">{{
                    toneLabel(activeGroup.tone)
                  }}</span>
                  <AppIcon
                    name="chevron-down"
                    :size="12"
                    class="picker-caret"
                  />
                </button>
              </template>
              <div v-if="!tonePaletteOpen" class="picker-menu">
                <button
                  v-for="tone in PRESET_TONES"
                  :key="tone.value"
                  class="picker-option"
                  :class="{ active: activeGroup.tone === tone.value }"
                  type="button"
                  @click="selectTone(tone.value)"
                >
                  <span
                    class="tone-dot"
                    :style="{ background: toneInk(tone.value) }"
                  ></span>
                  <span class="opt-label">{{ tone.label }}</span>
                  <AppIcon
                    v-if="activeGroup.tone === tone.value"
                    name="check"
                    :size="14"
                    class="opt-check"
                  />
                </button>
                <div class="picker-divider"></div>
                <button
                  class="picker-option more-tone-btn"
                  type="button"
                  @click="openTonePalette"
                >
                  <span class="more-tone-icon"
                    ><AppIcon name="palette" :size="15"
                  /></span>
                  <span class="opt-label">更多颜色</span>
                  <AppIcon
                    name="chevron-right"
                    :size="13"
                    class="opt-arrow"
                  />
                </button>
              </div>
              <div v-else class="tone-palette">
                <div class="tone-palette-head">
                  <button
                    class="tone-palette-back"
                    type="button"
                    @click="tonePaletteOpen = false"
                  >
                    <AppIcon name="chevron-left" :size="13" />
                    更多颜色
                  </button>
                  <label class="tone-custom-btn" title="选择任意自定义颜色">
                    <input
                      type="color"
                      :value="customTone"
                      @change="onCustomToneChange"
                    />
                    <span>自定义</span>
                  </label>
                </div>
                <div class="tone-swatch-grid">
                  <button
                    v-for="tone in MORE_TONES"
                    :key="tone.value"
                    class="tone-swatch"
                    :class="{ active: activeGroup.tone === tone.value }"
                    :style="{ background: tone.value }"
                    :title="tone.label"
                    type="button"
                    @click="selectTone(tone.value)"
                  >
                    <AppIcon
                      v-if="activeGroup.tone === tone.value"
                      name="check"
                      :size="13"
                    />
                  </button>
                </div>
              </div>
            </el-popover>
            <button
              class="icon-action danger"
              type="button"
              title="删除当前分类及其站点"
              @click="removeGroup(activeGroupIndex)"
            >
              <AppIcon name="trash" :size="14" />
            </button>
          </div>

          <div class="link-editor-list">
            <div
              v-for="(link, linkIndex) in activeGroup.links"
              :key="link.uid"
              class="link-editor-row"
            >
              <span class="link-no">{{ linkIndex + 1 }}</span>
              <el-input
                v-model="link.name"
                size="small"
                class="link-name"
                placeholder="站点名称"
                maxlength="64"
              />
              <el-input
                v-model="link.url"
                size="small"
                class="link-url"
                placeholder="https://example.com"
                maxlength="500"
              />
              <el-input
                v-model="link.desc"
                size="small"
                class="link-desc"
                placeholder="鼠标悬浮提示"
                maxlength="200"
              />
              <div class="link-actions">
                <button
                  class="icon-action"
                  type="button"
                  :disabled="linkIndex === 0"
                  title="上移站点"
                  @click="moveLink(activeGroup, linkIndex, -1)"
                >
                  <AppIcon name="chevron-down" class="flip" :size="13" />
                </button>
                <button
                  class="icon-action"
                  type="button"
                  :disabled="linkIndex === activeGroup.links.length - 1"
                  title="下移站点"
                  @click="moveLink(activeGroup, linkIndex, 1)"
                >
                  <AppIcon name="chevron-down" :size="13" />
                </button>
                <span class="link-actions-divider"></span>
                <button
                  class="icon-action danger"
                  type="button"
                  title="删除站点"
                  @click="activeGroup.links.splice(linkIndex, 1)"
                >
                  <AppIcon name="trash" :size="14" />
                </button>
              </div>
            </div>
            <div v-if="!activeGroup.links.length" class="links-empty">
              该分类还没有站点。
            </div>
            <div class="add-link-row">
              <button
                class="btn btn-ghost add-link"
                type="button"
                @click="addLink(activeGroup)"
              >
                <AppIcon name="plus" :size="12" />
                新增站点
              </button>
              <span class="add-link-spacer grow-2"></span>
              <span class="add-link-spacer grow-1"></span>
              <span class="add-link-spacer act-spacer"></span>
            </div>
          </div>
        </div>
      </template>

      <div v-else class="links-empty empty-groups">
        暂无分类，点击滑块末尾的「新分类」开始配置。
      </div>

      <div class="card-actions">
        <button
          class="btn btn-primary btn-small"
          type="button"
          :disabled="saving || !dirty"
          @click="save"
        >
          {{ saving ? "保存中…" : "保存工具与网站" }}
        </button>
        <button
          class="btn btn-ghost btn-small"
          type="button"
          :disabled="saving"
          @click="reset"
        >
          还原
        </button>
      </div>
    </template>
  </section>
</template>

<script setup lang="ts">
import {
  computed,
  nextTick,
  onBeforeUnmount,
  onMounted,
  ref,
  watch,
} from "vue";
import { ElMessage, ElMessageBox } from "element-plus";

import AppIcon from "@/components/AppIcon.vue";
import { api } from "@/api/client";
import { useSettingsStore } from "@/stores/settings";
import type { LinkTone, UsefulLink, UsefulLinkGroup } from "@/types/system";
import {
  MORE_TONES,
  PRESET_TONES,
  isHexTone,
  toneInk,
  toneLabel,
  toneSoft,
} from "@/utils/linkTone";

interface EditableLink extends UsefulLink {
  uid: string;
}

interface EditableGroup extends Omit<UsefulLinkGroup, "links" | "tone"> {
  uid: string;
  tone: LinkTone;
  links: EditableLink[];
}

interface IconChoice {
  value: string;
  label: string;
}

/** 底层 value 与「常用工具与网站」现有的 icon 字段一致，不改动数据模型与接口。 */
const iconChoices: IconChoice[] = [
  { value: "doc", label: "文档" },
  { value: "search", label: "搜索" },
  { value: "overview", label: "概览" },
  { value: "folder", label: "文件夹" },
  { value: "calendar", label: "日历" },
  { value: "sparkle", label: "智能工具" },
  { value: "grid", label: "应用网格" },
  { value: "list", label: "列表" },
  { value: "note", label: "笔记" },
  { value: "clock", label: "时钟" },
  { value: "globe", label: "地球" },
  { value: "chart", label: "柱状图" },
  { value: "link", label: "链接" },
  { value: "toolbox", label: "工具箱" },
];

const settingsStore = useSettingsStore();
const groups = ref<EditableGroup[]>([]);
const activeGroupIndex = ref(0);
const activeGroup = computed(
  () => groups.value[activeGroupIndex.value] ?? null,
);

const loading = ref(true);
const saving = ref(false);
const iconPickerVisible = ref(false);
const tonePickerVisible = ref(false);
const tonePaletteOpen = ref(false);
const customTone = ref("#3c7a4a");
let uidSeq = 0;

watch(tonePickerVisible, (visible) => {
  if (!visible) tonePaletteOpen.value = false;
});

/* 分类页签滑块：测量 active 页签相对轨道的位置，切换时平滑滑动 */
const segTabsEl = ref<HTMLElement | null>(null);
const thumbX = ref(0);
const thumbY = ref(0);
const thumbW = ref(0);
const thumbH = ref(0);
const thumbReady = ref(false);

function updateThumb() {
  const wrap = segTabsEl.value;
  if (!wrap) return;
  const tabs = wrap.querySelectorAll<HTMLElement>(".seg-tab:not(.seg-thumb)");
  const active = tabs[activeGroupIndex.value];
  if (!active) {
    thumbReady.value = false;
    return;
  }
  thumbX.value = active.offsetLeft;
  thumbY.value = active.offsetTop;
  thumbW.value = active.offsetWidth;
  thumbH.value = active.offsetHeight;
  thumbReady.value = true;
}

watch(
  [loading, activeGroupIndex, groups],
  () => {
    void nextTick(updateThumb);
  },
  { flush: "post" },
);

/** 对业务用户只展示中文名，底层 icon 值保持原样。 */
function iconLabel(value: string): string {
  return (
    iconChoices.find((item) => item.value === value)?.label ?? "自定义图标"
  );
}

/** 分类图标底色 / 图标前景：预设取主题变量，自定义色派生浅底 */
function toneChipStyle(tone: string) {
  return { background: toneSoft(tone), color: toneInk(tone) };
}

function selectIcon(value: string) {
  if (activeGroup.value) activeGroup.value.icon = value;
  iconPickerVisible.value = false;
}

function selectTone(value: LinkTone) {
  if (activeGroup.value) activeGroup.value.tone = value;
  tonePickerVisible.value = false;
  tonePaletteOpen.value = false;
}

function openTonePalette() {
  const current = activeGroup.value?.tone ?? "green";
  customTone.value = isHexTone(current) ? current : "#3c7a4a";
  tonePaletteOpen.value = true;
}

function onCustomToneChange(event: Event) {
  const value = (event.target as HTMLInputElement).value;
  if (!isHexTone(value)) return;
  customTone.value = value;
  selectTone(value.toLowerCase() as LinkTone);
}

function nextUid(): string {
  uidSeq += 1;
  return `link-editor-${uidSeq}`;
}

function toEditable(items: UsefulLinkGroup[]): EditableGroup[] {
  return items.map((group) => ({
    ...group,
    uid: nextUid(),
    tone: group.tone || "green",
    links: group.links.map((link) => ({ ...link, uid: nextUid() })),
  }));
}

function payload(): UsefulLinkGroup[] {
  return groups.value.map((group) => ({
    key: group.key,
    title: group.title.trim(),
    subtitle: group.subtitle.trim(),
    icon: group.icon || "doc",
    tone: group.tone,
    links: group.links.map((link) => ({
      name: link.name.trim(),
      desc: link.desc.trim(),
      url: link.url.trim(),
    })),
  }));
}

const linkCount = computed(() =>
  groups.value.reduce((sum, group) => sum + group.links.length, 0),
);
let savedSnapshot = "";
const dirty = computed(() => JSON.stringify(payload()) !== savedSnapshot);

function clampTabIndex() {
  activeGroupIndex.value = Math.max(
    0,
    Math.min(activeGroupIndex.value, groups.value.length - 1),
  );
}

function reset() {
  groups.value = toEditable(settingsStore.usefulLinkGroups);
  savedSnapshot = JSON.stringify(payload());
  clampTabIndex();
}

function addGroup() {
  groups.value.push({
    uid: nextUid(),
    key: `group-${groups.value.length + 1}`,
    title: "",
    subtitle: "",
    icon: "doc",
    tone: "green",
    links: [],
  });
  activeGroupIndex.value = groups.value.length - 1;
}

function addLink(group: EditableGroup) {
  group.links.push({ uid: nextUid(), name: "", desc: "", url: "" });
}

function moveGroup(index: number, delta: number) {
  const target = index + delta;
  if (target < 0 || target >= groups.value.length) return;
  const [item] = groups.value.splice(index, 1);
  groups.value.splice(target, 0, item);
  if (index === activeGroupIndex.value) activeGroupIndex.value = target;
}

function moveLink(group: EditableGroup, index: number, delta: number) {
  const target = index + delta;
  if (target < 0 || target >= group.links.length) return;
  const [item] = group.links.splice(index, 1);
  group.links.splice(target, 0, item);
}

async function removeGroup(index: number) {
  const group = groups.value[index];
  if (!group) return;
  try {
    await ElMessageBox.confirm(
      `确认删除分组「${group.title || "未命名分组"}」及其中的 ${group.links.length} 个站点？保存后生效。`,
      "删除分组",
      { type: "warning", confirmButtonText: "删除", cancelButtonText: "取消" },
    );
  } catch {
    return;
  }
  groups.value.splice(index, 1);
  if (activeGroupIndex.value >= groups.value.length) {
    activeGroupIndex.value = groups.value.length - 1;
  }
  clampTabIndex();
}

function validate(): string {
  const titles = new Set<string>();
  for (const group of payload()) {
    if (!group.title) return "分组名称不能为空";
    if (titles.has(group.title)) return `分组名称「${group.title}」重复`;
    titles.add(group.title);
    const names = new Set<string>();
    for (const link of group.links) {
      if (!link.name) return `分组「${group.title}」内有站点名称为空`;
      if (names.has(link.name))
        return `分组「${group.title}」内站点名称「${link.name}」重复`;
      names.add(link.name);
      const url = link.url;
      if (!/^https?:\/\/[^\s/]+/i.test(url)) {
        return `站点「${link.name}」的网址需以 http:// 或 https:// 开头`;
      }
    }
  }
  return "";
}

async function save() {
  const message = validate();
  if (message) {
    ElMessage.warning(message);
    return;
  }
  saving.value = true;
  try {
    const result = await api.updateUsefulLinks(payload());
    if (settingsStore.settings) {
      settingsStore.settings.useful_links = result.groups;
    } else {
      void settingsStore.load(true);
    }
    groups.value = toEditable(result.groups);
    savedSnapshot = JSON.stringify(payload());
    clampTabIndex();
    ElMessage.success("常用工具与网站已保存");
  } catch (exc) {
    ElMessage.error(exc instanceof Error ? exc.message : "保存失败");
  } finally {
    saving.value = false;
  }
}

onMounted(async () => {
  await settingsStore.load(true);
  reset();
  loading.value = false;
  void nextTick(updateThumb);
  window.addEventListener("resize", updateThumb);
});

onBeforeUnmount(() => {
  window.removeEventListener("resize", updateThumb);
});
</script>

<style scoped>
.links-editor {
  margin-top: 0;
}

.seg-tabs-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  margin-bottom: 14px;
}

.seg-tabs {
  position: relative;
  display: flex;
  flex: 1 1 420px;
  flex-wrap: wrap;
  gap: 3px;
  max-width: 620px;
  padding: 4px;
  border: 1px solid var(--line);
  border-radius: 12px;
  background: var(--surface-soft);
}

/* 滑块条右侧的左右移动按钮：控制当前选中的分类 */
.seg-move {
  display: inline-flex;
  flex: none;
  gap: 4px;
}

.seg-move-btn {
  display: inline-flex;
  width: 34px;
  height: 35px;
  align-items: center;
  justify-content: center;
  padding: 0;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: var(--surface);
  color: var(--muted-strong);
  cursor: pointer;
  transition:
    border-color 0.16s ease,
    color 0.16s ease,
    background 0.16s ease;
}

.seg-move-btn:hover:not(:disabled) {
  border-color: var(--primary);
  background: var(--green);
  color: var(--primary);
}

.seg-move-btn:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

/* 白色滑块：绝对定位在轨道内，切换时平移到 active 页签位置 */
.seg-thumb {
  position: absolute;
  top: 0;
  left: 0;
  border-radius: 8px;
  background: var(--surface);
  box-shadow:
    0 1px 2px rgba(46, 91, 69, 0.1),
    0 3px 8px rgba(46, 91, 69, 0.13);
  pointer-events: none;
  z-index: 0;
  transition:
    transform 0.24s cubic-bezier(0.4, 0, 0.2, 1),
    width 0.24s cubic-bezier(0.4, 0, 0.2, 1),
    opacity 0.18s ease;
}

.seg-tab {
  position: relative;
  z-index: 1;
  display: inline-flex;
  flex: 1 1 88px;
  align-items: center;
  justify-content: center;
  min-height: 35px;
  padding: 3px 10px;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  cursor: pointer;
  transition: color 0.18s ease;
}

/* 键盘聚焦需可见：滑块表达选中态，内描边表达焦点态 */
.seg-tab:focus {
  outline: none;
}

.seg-tab:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: -2px;
  border-radius: var(--radius-sm);
}

.seg-tab:disabled {
  cursor: not-allowed;
  opacity: 0.5;
}

.seg-tab:hover {
  color: var(--ink);
}

.seg-tab.active {
  color: var(--primary);
  font-weight: 600;
}

.seg-tab.add-tab {
  display: inline-flex;
  flex: 0 0 auto;
  align-items: center;
  justify-content: center;
  gap: 4px;
}

.links-state,
.links-empty {
  padding: 18px 0;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  text-align: center;
}

.row-note {
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.group-editor {
  margin-bottom: 10px;
  padding: 12px 14px;
  border: 1px solid var(--line);
  border-radius: var(--radius-md);
  background: var(--surface-soft);
}

.group-editor-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-bottom: 10px;
}

.group-head-icon {
  display: inline-flex;
  width: 34px;
  height: 34px;
  flex: none;
  align-items: center;
  justify-content: center;
  border-radius: 9px;
}

.icon-action {
  display: inline-flex;
  flex: none;
  align-items: center;
  justify-content: center;
  width: 24px;
  height: 24px;
  padding: 0;
  border: 0;
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--muted-strong);
  cursor: pointer;
  transition:
    background-color 0.14s ease,
    color 0.14s ease;
}

.icon-action:hover:not(:disabled) {
  background: var(--surface);
  color: var(--primary);
}

.icon-action:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: 1px;
}

.icon-action.danger:hover:not(:disabled) {
  color: var(--red-ink);
}

.icon-action:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.icon-action .flip {
  transform: rotate(180deg);
}

.group-title {
  width: 180px;
  flex: 1 1 150px;
}

.group-subtitle {
  width: 240px;
  flex: 2 1 200px;
}

/* 分类图标 / 配色：自定义选择器（Folio 森林绿 + 暖灰白） */
.picker-trigger {
  display: inline-flex;
  flex: none;
  align-items: center;
  gap: 7px;
  height: 32px;
  padding: 0 9px;
  border: 1px solid var(--line);
  border-radius: 7px;
  background: var(--surface);
  color: var(--ink);
  font-size: var(--fs-xs);
  cursor: pointer;
  transition:
    border-color 0.16s ease,
    box-shadow 0.16s ease;
}

.picker-trigger:hover {
  border-color: var(--primary);
}

.picker-trigger:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: 1px;
}

.picker-trigger:disabled {
  cursor: not-allowed;
  opacity: 0.5;
}

.picker-icon-trigger {
  width: 128px;
}

.picker-tone-trigger {
  width: 112px;
}

.picker-text {
  flex: 1 1 auto;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  text-align: left;
}

.picker-caret {
  flex: none;
  color: var(--muted-strong);
}

.picker-icon {
  display: inline-flex;
  width: 20px;
  height: 20px;
  flex: none;
  align-items: center;
  justify-content: center;
  border-radius: 6px;
}

.tone-dot {
  display: inline-block;
  width: 9px;
  height: 9px;
  flex: none;
  border-radius: 50%;
}

.picker-menu {
  display: flex;
  flex-direction: column;
  gap: 2px;
  max-height: 320px;
  overflow-y: auto;
}

.picker-divider {
  height: 1px;
  margin: 4px 2px;
  background: var(--line);
}

.more-tone-btn {
  color: var(--primary);
}

.more-tone-icon {
  display: inline-flex;
  width: 20px;
  flex: none;
  justify-content: center;
  color: var(--primary);
}

.opt-arrow {
  flex: none;
  color: var(--muted-strong);
}

/* 「更多颜色」色盘：预设色块网格 + 任意自定义取色 */
.tone-palette {
  display: flex;
  flex-direction: column;
  gap: 9px;
}

.tone-palette-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
}

.tone-palette-back {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  padding: 2px 4px 2px 0;
  border: none;
  background: transparent;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  cursor: pointer;
}

.tone-palette-back:hover {
  color: var(--primary);
}

.tone-custom-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 6px;
  border: 1px solid var(--line);
  border-radius: 6px;
  background: var(--surface);
  color: var(--ink-2);
  font-size: var(--fs-xs);
  cursor: pointer;
}

.tone-custom-btn:hover {
  border-color: var(--primary);
  color: var(--primary);
}

.tone-custom-btn input[type="color"] {
  width: 16px;
  height: 16px;
  padding: 0;
  border: none;
  background: transparent;
  cursor: pointer;
}

.tone-swatch-grid {
  display: grid;
  grid-template-columns: repeat(4, var(--swatch, 28px));
  justify-content: space-between;
  gap: 6px 4px;
}

.tone-swatch {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  padding: 0;
  border: 2px solid transparent;
  border-radius: 8px;
  color: #fff;
  cursor: pointer;
  box-shadow: inset 0 0 0 1px rgba(0, 0, 0, 0.06);
  transition:
    transform 0.12s ease,
    box-shadow 0.12s ease;
}

.tone-swatch:hover {
  transform: translateY(-1px);
}

.tone-swatch.active {
  border-color: var(--ink);
  box-shadow: inset 0 0 0 2px var(--surface);
}

.picker-option {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  height: 34px;
  padding: 0 8px;
  border: 0;
  border-radius: 7px;
  background: transparent;
  color: var(--ink);
  font-size: var(--fs-xs);
  text-align: left;
  cursor: pointer;
}

.picker-option:hover {
  background: var(--surface-soft);
}

.picker-option.active {
  background: var(--green);
  color: var(--primary);
  font-weight: 600;
}

.opt-icon {
  display: inline-flex;
  width: 20px;
  flex: none;
  justify-content: center;
  color: var(--muted-strong);
}

.picker-option.active .opt-icon {
  color: var(--primary);
}

.opt-label {
  flex: 1 1 auto;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.opt-check {
  flex: none;
  color: var(--primary);
}

.link-editor-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.link-editor-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 7px 10px;
  border: 1px solid var(--line);
  border-radius: 9px;
  background: var(--surface);
  transition:
    border-color 0.16s ease,
    box-shadow 0.16s ease;
}

.link-editor-row:hover {
  border-color: color-mix(in srgb, var(--primary) 32%, var(--line));
  box-shadow: 0 2px 8px rgba(46, 91, 69, 0.06);
}

.link-no {
  display: inline-flex;
  width: 24px;
  height: 24px;
  flex: none;
  align-items: center;
  justify-content: center;
  border-radius: 7px;
  background: var(--surface-soft);
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  font-variant-numeric: tabular-nums;
  font-weight: 600;
}

.link-name {
  flex: 1 1 140px;
  min-width: 110px;
}

.link-url {
  flex: 2 1 220px;
  min-width: 150px;
}

.link-url :deep(.el-input__inner) {
  color: var(--muted-strong);
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: var(--fs-2xs);
}

.link-desc {
  flex: 1 1 160px;
  min-width: 130px;
}

/* 右侧操作组：三个动作收进一个带浅边框的小工具条 */
.link-actions {
  display: inline-flex;
  flex: none;
  align-items: center;
  gap: 2px;
  padding: 2px;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: var(--surface-soft);
}

.link-actions-divider {
  width: 1px;
  height: 14px;
  margin: 0 1px;
  background: var(--line);
}

/* 「新增站点」行：不带任何外框（含悬停态），按钮左对齐到行首，
   宽度按「序号列 24px + 间距 10px + 名称列 140px 基准」延伸到站点名称列右缘的对齐位置 */
.add-link-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 7px 10px;
}

.add-link {
  flex: 1 1 174px;
  min-width: 144px;
  justify-content: center;
}

.add-link-spacer {
  flex: 0 0 auto;
  pointer-events: none;
}

.add-link-spacer.grow-2 {
  flex: 2 1 220px;
  min-width: 150px;
}

.add-link-spacer.grow-1 {
  flex: 1 1 160px;
  min-width: 130px;
}

.add-link-spacer.act-spacer {
  flex: 0 0 87px;
  width: 87px;
}

.card-actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 14px;
}

.empty-groups {
  padding: 24px 0;
  border: 1px dashed var(--line);
  border-radius: var(--radius-md);
}

@media (max-width: 900px) {
  .group-title,
  .group-subtitle,
  .picker-icon-trigger,
  .picker-tone-trigger,
  .link-name,
  .link-url,
  .link-desc,
  .add-link {
    flex: 1 1 100%;
    width: auto;
  }

  .link-editor-row {
    flex-wrap: wrap;
  }

  .add-link-spacer {
    display: none;
  }

  .link-no {
    order: -1;
  }
}
</style>

<style>
/* 浮层外壳被 Teleport 到 body，需全局样式；下拉内容仍由上方 scoped 样式控制 */
.link-picker-popper.el-popover {
  padding: 6px !important;
  border: 1px solid var(--line) !important;
  border-radius: 10px !important;
  box-shadow: 0 8px 24px rgba(46, 91, 69, 0.14) !important;
}
</style>
