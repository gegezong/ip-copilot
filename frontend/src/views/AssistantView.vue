<template>
  <div class="page">
    <section class="page-head">
      <div>
        <h1 class="page-title">AI 助手</h1>
        <p class="page-subtitle">围绕专利案件查资料、梳理流程、起草待办。</p>
      </div>
      <el-dropdown
        v-if="canSwitchModel"
        trigger="click"
        popper-class="assistant-model-menu"
        @command="selectModel"
      >
        <button class="model-chip switchable" type="button" title="切换大模型">
          <span class="status-dot online" />
          {{ modeLabel }}
          <AppIcon name="chevron-down" :size="12" />
        </button>
        <template #dropdown>
          <el-dropdown-menu>
            <el-dropdown-item
              v-for="option in config!.models"
              :key="option.id"
              :command="option.id"
              :disabled="!option.configured"
            >
              <span
                class="model-opt"
                :class="{ active: selectedModel === option.id }"
              >
                <span class="model-opt-main">
                  <span class="model-opt-label">{{ option.label }}</span>
                  <span
                    v-if="option.label !== option.id"
                    class="model-opt-id"
                    >{{ option.id }}</span
                  >
                </span>
                <AppIcon
                  v-if="selectedModel === option.id"
                  name="check"
                  :size="13"
                />
              </span>
            </el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>
      <div v-else class="model-chip">
        <span class="status-dot" :class="{ online: config?.configured }" />
        {{ modeLabel }}
      </div>
    </section>

    <section class="assistant-grid">
      <div class="card side-card">
        <button
          class="btn btn-primary new-chat"
          type="button"
          :disabled="creating"
          @click="newChat"
        >
          <AppIcon name="plus" :size="15" />
          {{ creating ? "创建中…" : "新建对话" }}
        </button>

        <div class="conversation-list" @scroll.passive="markScrolling">
          <template
            v-for="(section, sectionIndex) in listSections"
            :key="section.key"
          >
            <p
              v-if="
                sectionIndex === 0 ||
                section.label !== listSections[sectionIndex - 1].label
              "
              class="side-label"
              :class="{ 'group-section-label': section.label === '分组' }"
            >
              {{ section.label }}
            </p>
            <div v-if="section.group" class="group-head">
              <AppIcon name="folder" :size="14" />
              <span class="group-name">{{ section.group }}</span>
              <span class="group-count">{{ section.items.length }}</span>
            </div>
            <div
              v-for="item in section.items"
              :key="item.id"
              class="conversation-wrap"
            >
              <button
                class="conversation"
                :class="{ active: activeId === item.id, pinned: item.pinned }"
                type="button"
                @click="openConversation(item.id)"
              >
                <span class="conversation-title">
                  <AppIcon v-if="item.pinned" name="pin" :size="10" />
                  <span class="conversation-title-text">{{ item.title }}</span>
                </span>
                <span class="conversation-time">
                  {{ conversationTime(item.updated_at) }}
                </span>
              </button>
              <div class="conversation-actions" @click.stop>
                <button
                  class="icon-act pin"
                  :class="{ on: item.pinned }"
                  type="button"
                  :title="item.pinned ? '取消置顶' : '置顶会话'"
                  @click="togglePin(item)"
                >
                  <AppIcon name="pin" :size="14" />
                </button>
                <el-dropdown
                  trigger="click"
                  popper-class="conversation-menu-popper"
                  @command="(command: string) => onConversationCommand(command, item)"
                >
                  <button class="icon-act dots" type="button" title="更多">
                    <AppIcon name="more" :size="16" />
                  </button>
                  <template #dropdown>
                    <el-dropdown-menu>
                      <el-dropdown-item command="rename">重命名</el-dropdown-item>
                      <el-dropdown-item command="group">移至分组</el-dropdown-item>
                      <el-dropdown-item command="delete" class="danger">
                        删除
                      </el-dropdown-item>
                    </el-dropdown-menu>
                  </template>
                </el-dropdown>
              </div>
            </div>
          </template>
          <div v-if="!conversations.length" class="side-empty">
            暂无历史会话，点击上方新建。
          </div>
        </div>
      </div>

      <div class="card chat-card" @wheel="onChatWheel">
        <div class="chat-head">
          <div>
            <h2 class="card-title">{{ title }}</h2>
            <p class="card-subtitle">
              {{
                config?.configured
                  ? `模型 ${selectedModel || config.model} · 基于本地台账回答`
                  : "未配置模型密钥，使用本地规则回答"
              }}
            </p>
          </div>
          <span v-if="activeId" class="chip">{{ messages.length }} 条消息</span>
        </div>

        <div
          ref="messageBox"
          class="messages"
          @scroll.passive="markScrolling"
        >
          <div v-if="!messages.length" class="welcome">
            <div class="welcome-mark">
              <AppIcon name="sparkle" :size="20" />
            </div>
            <h3>今天想先了解什么？</h3>
            <p>
              我可以读取当前台账中的案件、阶段、负责人和期限，回答后会保存到历史会话。
            </p>
            <div class="prompt-grid">
              <button
                v-for="item in prompts"
                :key="item"
                class="prompt"
                type="button"
                :disabled="sending"
                @click="send(item)"
              >
                {{ item }}
              </button>
            </div>
          </div>

          <div
            v-for="message in messages"
            :key="message.id"
            class="message"
            :class="message.role"
          >
            <template v-if="message.role === 'user'">
              <div class="bubble-user">{{ message.content }}</div>
            </template>
            <template v-else>
              <div class="assistant-label">
                <AppIcon name="sparkle" :size="14" />
                AI 助手
              </div>
              <div class="bubble-assistant">
                <div
                  class="markdown"
                  v-html="renderMarkdown(message.content)"
                />
                <div v-if="message.sources.length" class="sources">
                  <router-link
                    v-for="source in message.sources"
                    :key="source.asset_id"
                    class="source"
                    :to="`/assets/${source.asset_id}`"
                  >
                    引用：{{ source.label }}
                    <AppIcon name="arrow-up-right" :size="12" />
                  </router-link>
                </div>
              </div>
            </template>
          </div>

          <div v-if="sending" class="message assistant">
            <div class="assistant-label">AI 助手</div>
            <div class="bubble-assistant typing"><span /><span /><span /></div>
          </div>
        </div>

        <form class="composer" @submit.prevent="send()">
          <input
            v-model="question"
            type="text"
            placeholder="输入问题，例如：哪些案件本周到期？"
            :disabled="sending"
            maxlength="500"
          />
          <button
            class="btn btn-primary"
            type="submit"
            :disabled="sending || !question.trim()"
          >
            发送
          </button>
        </form>
      </div>
    </section>

    <el-dialog
      v-model="moveOpen"
      title="移至分组"
      width="400px"
      @closed="moveTarget = null"
    >
      <p class="move-tip">选择已有分组，或直接输入名称创建新分组。</p>
      <el-select
        v-model="moveGroup"
        filterable
        allow-create
        default-first-option
        clearable
        placeholder="未分组"
        style="width: 100%"
      >
        <el-option label="未分组" value="" />
        <el-option
          v-for="group in groups"
          :key="group"
          :label="group"
          :value="group"
        />
      </el-select>
      <template #footer>
        <button class="btn" type="button" @click="moveOpen = false">取消</button>
        <button class="btn btn-primary" type="button" @click="submitMove">
          确定移动
        </button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, ref } from "vue";
import { ElMessage, ElMessageBox } from "element-plus";
import DOMPurify from "dompurify";
import { marked } from "marked";
import AppIcon from "@/components/AppIcon.vue";
import { api } from "@/api/client";
import type {
  AiConfig,
  ConversationMessage,
  ConversationSummary,
} from "@/types/ip";

const conversations = ref<ConversationSummary[]>([]);
const groups = ref<string[]>([]);
const activeId = ref<number | null>(null);
const messages = ref<ConversationMessage[]>([]);
const title = ref("新的对话");
const question = ref("");
const sending = ref(false);
const creating = ref(false);
const config = ref<AiConfig | null>(null);
const selectedModel = ref("");
const moveOpen = ref(false);
const moveTarget = ref<ConversationSummary | null>(null);
const moveGroup = ref("");
const messageBox = ref<HTMLElement | null>(null);
const MODEL_STORAGE_KEY = "ipc.ai.model";

// 滚动条仅在滚动过程中短暂浮现，停止后淡出，避免长期占用视觉注意力
const scrollTimers = new WeakMap<HTMLElement, number>();
function markScrolling(event: Event) {
  const el = event.currentTarget as HTMLElement | null;
  if (!el) return;
  el.classList.add("is-scrolling");
  const prev = scrollTimers.get(el);
  if (prev) window.clearTimeout(prev);
  scrollTimers.set(
    el,
    window.setTimeout(() => {
      el.classList.remove("is-scrolling");
      scrollTimers.delete(el);
    }, 720),
  );
}

const prompts = [
  "本周有哪些即将到期的期限？",
  "哪些案件正在等待复核？",
  "总结一下进行中的案件和负责人",
  "新建专利案件需要注意什么？",
];

const selectedLabel = computed(() => {
  const option = config.value?.models.find(
    (item) => item.id === selectedModel.value,
  );
  return option?.label || selectedModel.value || config.value?.model || "";
});

const canSwitchModel = computed(
  () =>
    Boolean(config.value?.configured) && (config.value?.models.length ?? 0) > 1,
);

interface ConversationSection {
  key: string;
  label: string;
  group: string | null;
  items: ConversationSummary[];
}

// 参照截图：未分组会话放在「最近」，有分组的会话按文件夹分组展示。
// 组内保持接口返回的「置顶优先、最近更新在前」顺序。
const listSections = computed<ConversationSection[]>(() => {
  const sections: ConversationSection[] = [];
  const recent = conversations.value.filter((item) => !item.group);
  if (recent.length) {
    sections.push({ key: "recent", label: "最近", group: null, items: recent });
  }

  const groupNames = [
    ...new Set(
      conversations.value
        .map((item) => item.group)
        .filter((name): name is string => Boolean(name)),
    ),
  ].sort((a, b) => a.localeCompare(b, "zh-CN"));
  for (const name of groupNames) {
    sections.push({
      key: `group-${name}`,
      label: "分组",
      group: name,
      items: conversations.value.filter((item) => item.group === name),
    });
  }
  return sections;
});

function conversationTime(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  const now = new Date();
  const today = new Date(
    now.getFullYear(),
    now.getMonth(),
    now.getDate(),
  ).getTime();
  const day = new Date(
    date.getFullYear(),
    date.getMonth(),
    date.getDate(),
  ).getTime();
  const diffDays = Math.round((today - day) / 86400000);
  if (diffDays === 0) return "今天";
  if (diffDays === 1) return "昨天";
  if (diffDays > 1 && diffDays < 7) return `${diffDays}天前`;
  return `${date.getMonth() + 1}月${date.getDate()}日`;
}

const modeLabel = computed(() => {
  if (!config.value) return "正在检测模型…";
  return config.value.configured
    ? `大模型 · ${selectedLabel.value || config.value.model}`
    : "本地规则模式";
});

function selectModel(modelId: string) {
  selectedModel.value = modelId;
  try {
    localStorage.setItem(MODEL_STORAGE_KEY, modelId);
  } catch {
    /* 隐私模式下无法持久化，忽略即可 */
  }
  ElMessage.success(`已切换到 ${selectedLabel.value}`);
}

function renderMarkdown(text: string): string {
  const html = marked.parse(text, { breaks: true, gfm: true }) as string;
  return DOMPurify.sanitize(html);
}

async function scrollDown() {
  await nextTick();
  if (messageBox.value) {
    messageBox.value.scrollTop = messageBox.value.scrollHeight;
  }
}

// 鼠标在聊天卡片内滚动时，只滚动消息区域，避免带动整个系统页面。
function onChatWheel(event: WheelEvent) {
  if (Math.abs(event.deltaX) > Math.abs(event.deltaY)) return;
  event.preventDefault();
  const box = messageBox.value;
  if (!box) return;
  const factor =
    event.deltaMode === 1 ? 16 : event.deltaMode === 2 ? box.clientHeight : 1;
  box.scrollTop += event.deltaY * factor;
}

async function refreshList() {
  try {
    const data = await api.conversations();
    conversations.value = data.items;
    groups.value = data.groups || [];
  } catch {
    /* 列表刷新失败不阻断对话 */
  }
}

async function openConversation(id: number) {
  if (sending.value) return;
  activeId.value = id;
  messages.value = [];
  try {
    const detail = await api.conversation(id);
    title.value = detail.title;
    messages.value = detail.messages;
    await scrollDown();
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "加载对话失败");
  }
}

async function newChat() {
  if (creating.value || sending.value) return;
  if (activeId.value && !messages.value.length) return;
  creating.value = true;
  try {
    const created = await api.createConversation({});
    conversations.value.unshift(created);
    activeId.value = created.id;
    title.value = created.title;
    messages.value = [];
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "创建对话失败");
  } finally {
    creating.value = false;
  }
}

async function ensureConversation(): Promise<number> {
  if (activeId.value) return activeId.value;
  const created = await api.createConversation({});
  activeId.value = created.id;
  title.value = created.title;
  conversations.value.unshift(created);
  return created.id;
}

async function send(text?: string) {
  const content = (text ?? question.value).trim();
  if (!content || sending.value) return;
  sending.value = true;
  question.value = "";

  let conversationId: number | null = activeId.value;
  try {
    conversationId = await ensureConversation();
    const optimistic: ConversationMessage = {
      id: -Date.now(),
      role: "user",
      content,
      sources: [],
      created_at: new Date().toISOString(),
    };
    messages.value.push(optimistic);
    await scrollDown();

    const result = await api.sendMessage(
      conversationId,
      content,
      selectedModel.value || undefined,
    );
    const index = messages.value.findIndex((item) => item.id === optimistic.id);
    if (index >= 0) {
      messages.value.splice(index, 1, result.user);
    }
    messages.value.push(result.assistant);
    title.value = result.title;
    await refreshList();
    await scrollDown();
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "对话失败");
    sending.value = false;
    if (conversationId) {
      await refreshList();
      await openConversation(conversationId);
    }
  } finally {
    sending.value = false;
  }
}

async function removeConversation(id: number) {
  try {
    await ElMessageBox.confirm(
      "删除后该会话的全部消息将不可恢复，确定删除吗？",
      "删除会话",
      {
        confirmButtonText: "删除",
        cancelButtonText: "取消",
        type: "warning",
      },
    );
  } catch {
    return;
  }
  try {
    await api.deleteConversation(id);
    conversations.value = conversations.value.filter((item) => item.id !== id);
    if (activeId.value === id) {
      activeId.value = null;
      messages.value = [];
      title.value = "新的对话";
      if (conversations.value.length) {
        await openConversation(conversations.value[0].id);
      }
    }
    ElMessage.success("会话已删除");
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "删除失败");
  }
}

async function renameConversation(item: ConversationSummary) {
  try {
    const { value } = await ElMessageBox.prompt(
      "给这个会话一个容易辨认的名称",
      "重命名会话",
      {
        confirmButtonText: "保存",
        cancelButtonText: "取消",
        inputValue: item.title,
        inputPattern: /\S/,
        inputErrorMessage: "会话标题不能为空",
      },
    );
    const next = (value || "").trim();
    if (!next || next === item.title) return;
    await api.updateConversation(item.id, { title: next });
    if (activeId.value === item.id) title.value = next;
    await refreshList();
    ElMessage.success("会话已重命名");
  } catch (error) {
    if (error !== "cancel" && error !== "close") {
      ElMessage.error(error instanceof Error ? error.message : "重命名失败");
    }
  }
}

async function togglePin(item: ConversationSummary) {
  try {
    await api.updateConversation(item.id, { pinned: !item.pinned });
    await refreshList();
    ElMessage.success(item.pinned ? "已取消置顶" : "已置顶会话");
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "操作失败");
  }
}

function openMoveDialog(item: ConversationSummary) {
  moveTarget.value = item;
  moveGroup.value = item.group || "";
  moveOpen.value = true;
}

async function submitMove() {
  if (!moveTarget.value) return;
  const next = (moveGroup.value || "").trim().slice(0, 64);
  if (next === (moveTarget.value.group || "")) {
    moveOpen.value = false;
    return;
  }
  try {
    await api.updateConversation(moveTarget.value.id, { group: next });
    await refreshList();
    moveOpen.value = false;
    ElMessage.success(next ? `已移至「${next}」` : "已移回未分组");
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "移动失败");
  }
}

function onConversationCommand(command: string, item: ConversationSummary) {
  if (command === "rename") void renameConversation(item);
  else if (command === "delete") void removeConversation(item.id);
  else if (command === "group") openMoveDialog(item);
}

onMounted(async () => {
  try {
    const cfg = await api.aiConfig();
    config.value = cfg;
    const usable = cfg.models.filter((item) => item.configured);
    let stored = "";
    try {
      stored = localStorage.getItem(MODEL_STORAGE_KEY) || "";
    } catch {
      stored = "";
    }
    if (stored && usable.some((item) => item.id === stored)) {
      selectedModel.value = stored;
    } else if (usable.some((item) => item.id === cfg.model)) {
      selectedModel.value = cfg.model;
    } else {
      selectedModel.value = usable[0]?.id || cfg.model;
    }
  } catch {
    config.value = null;
    selectedModel.value = "";
  }
  await refreshList();
  if (conversations.value.length) {
    await openConversation(conversations.value[0].id);
  }
});
</script>

<style scoped>
.model-chip {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  height: 30px;
  padding: 0 12px;
  border: 1px solid var(--line);
  border-radius: var(--radius-pill);
  background: var(--surface);
  color: var(--ink-2);
  font-size: var(--fs-xs);
  white-space: nowrap;
}
.model-chip.switchable {
  padding-right: 9px;
  font-family: inherit;
  cursor: pointer;
  transition:
    border-color 0.14s ease,
    color 0.14s ease,
    background-color 0.14s ease;
}
.model-chip.switchable:hover {
  border-color: var(--primary);
  background: var(--primary-soft);
  color: var(--primary);
}
.model-chip.switchable :deep(svg) {
  color: var(--muted-strong);
}
.model-chip.switchable:hover :deep(svg) {
  color: var(--primary);
}

.model-chip.switchable:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: 1px;
}

.model-chip.switchable:disabled {
  cursor: not-allowed;
  opacity: 0.5;
}

.status-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--amber-ink);
}

.status-dot.online {
  background: var(--green-ink);
}

.assistant-grid {
  display: grid;
  grid-template-columns: 280px minmax(0, 1fr);
  gap: 20px;
  align-items: stretch;
  height: clamp(520px, calc(100vh - 190px), 920px);
  margin-top: 10px;
}

.side-card {
  display: flex;
  flex-direction: column;
  min-height: 0;
  height: 100%;
  padding-bottom: 6px;
}

.new-chat {
  width: 100%;
}

.side-label {
  margin: 14px 0 6px;
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
  font-weight: 600;
}
.side-label.group-section-label {
  margin-top: 18px;
}

.conversation-list {
  display: flex;
  flex: 1 1 auto;
  flex-direction: column;
  gap: 2px;
  min-height: 0;
  overflow-y: auto;
  overscroll-behavior: contain;
}

.group-head {
  display: flex;
  align-items: center;
  gap: 6px;
  margin: 8px 0 2px;
  padding: 0 8px;
  color: var(--muted-strong);
}
.group-head:first-child {
  margin-top: 0;
}
.group-name {
  overflow: hidden;
  color: var(--ink-2);
  font-size: var(--fs-xs);
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.group-count {
  min-width: 18px;
  margin-left: auto;
  padding: 0 5px;
  border-radius: var(--radius-pill);
  background: var(--surface-soft);
  font-size: var(--fs-2xs);
  text-align: center;
}

.conversation-wrap {
  position: relative;
}

.conversation {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  height: 34px;
  padding: 0 10px;
  border: 0;
  border-radius: var(--radius-sm);
  background: transparent;
  text-align: left;
  cursor: pointer;
  transition: background-color 0.14s ease;
}

.conversation:hover {
  background: var(--surface-soft);
}

.conversation:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: -2px;
}

.conversation.active {
  background: var(--primary-soft);
}

.conversation-title {
  display: flex;
  flex: 1;
  min-width: 0;
  align-items: center;
  gap: 4px;
  overflow: hidden;
  color: var(--ink);
  font-size: var(--fs-xs);
  font-weight: 500;
}
.conversation-title-text {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.conversation.active .conversation-title {
  font-weight: 600;
}
.conversation-title svg {
  flex: none;
  color: var(--primary);
}

.conversation-time {
  flex: none;
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
}
.conversation-wrap:hover .conversation-time,
.conversation-wrap:focus-within .conversation-time {
  visibility: hidden;
}

/* 悬浮操作：图钉 + 更多，与截图一致，不显示方框底色 */
.conversation-actions {
  position: absolute;
  top: 50%;
  right: 6px;
  display: flex;
  align-items: center;
  gap: 2px;
  opacity: 0;
  transform: translateY(-50%);
  transition: opacity 0.14s ease;
}
.conversation-wrap:hover .conversation-actions,
.conversation-actions:focus-within {
  opacity: 1;
}
.icon-act {
  display: grid;
  width: 22px;
  height: 22px;
  padding: 0;
  border: 0;
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--muted-strong);
  cursor: pointer;
  place-items: center;
  transition:
    background-color 0.14s ease,
    color 0.14s ease;
}
.icon-act:hover:not(:disabled) {
  background: var(--primary-soft);
  color: var(--primary);
}
.icon-act:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: 1px;
}
.icon-act:disabled {
  cursor: not-allowed;
  opacity: 0.5;
}
.icon-act.pin.on {
  color: var(--primary);
}
.icon-act.dots {
  stroke-width: 2.2;
}

.side-empty {
  padding: 18px 4px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  line-height: 1.6;
}

.move-tip {
  margin: 0 0 10px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  line-height: 1.6;
}

.chat-card {
  display: flex;
  flex-direction: column;
  min-height: 0;
  height: 100%;
  padding-bottom: 6px;
}

.chat-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  padding-bottom: 16px;
  border-bottom: 1px solid var(--line);
}

.messages {
  display: flex;
  flex: 1 1 auto;
  flex-direction: column;
  gap: 18px;
  min-height: 0;
  padding: 20px 2px;
  overflow-y: auto;
  overscroll-behavior: contain;
}

/* 滚动条：静置时隐藏，滚动时浮现，暖绿胶囊滑块贴合系统视觉 */
.conversation-list,
.messages {
  --scroll-thumb: rgba(46, 91, 69, 0.32);
  --scroll-thumb-hover: rgba(46, 91, 69, 0.52);
  /* 非 Chromium 浏览器不预留滚动条宽度，避免挤压内容 */
  scrollbar-width: none;
  scrollbar-color: transparent transparent;
}

@supports selector(::-webkit-scrollbar) {
  .conversation-list,
  .messages {
    scrollbar-width: auto;
    scrollbar-color: auto;
  }

  /* 负外边距抵消 6px 滚动条槽宽：滑块落在卡片留白区，内容宽度保持原样、不随滚动跳动 */
  .conversation-list,
  .messages {
    margin-right: -6px;
  }

  :deep(.conversation-list::-webkit-scrollbar),
  :deep(.messages::-webkit-scrollbar) {
    width: 6px;
    height: 6px;
    background: transparent;
  }

  :deep(.conversation-list::-webkit-scrollbar-track),
  :deep(.messages::-webkit-scrollbar-track) {
    margin: 4px 0;
    background: transparent;
  }

  :deep(.conversation-list::-webkit-scrollbar-thumb),
  :deep(.messages::-webkit-scrollbar-thumb) {
    border: 1px solid transparent;
    border-radius: var(--radius-pill);
    background: transparent;
    background-clip: padding-box;
  }

  :deep(.conversation-list.is-scrolling::-webkit-scrollbar-thumb),
  :deep(.messages.is-scrolling::-webkit-scrollbar-thumb) {
    background: var(--scroll-thumb);
  }

  :deep(.conversation-list.is-scrolling::-webkit-scrollbar-thumb:hover),
  :deep(.messages.is-scrolling::-webkit-scrollbar-thumb:hover) {
    background: var(--scroll-thumb-hover);
  }
}

.welcome {
  margin: auto 0;
  padding: 8px 24px;
  text-align: center;
}

.welcome-mark {
  display: grid;
  width: 46px;
  height: 46px;
  margin: 0 auto 14px;
  border-radius: var(--radius-lg);
  background: var(--primary-soft);
  color: var(--primary);
  place-items: center;
}

.welcome h3 {
  font-size: var(--fs-lg);
  font-weight: 700;
}

.welcome p {
  max-width: 440px;
  margin: 8px auto 20px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  line-height: 1.7;
}

.prompt-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
  max-width: 520px;
  margin: 0 auto;
}

.prompt {
  padding: 10px 12px;
  border: 1px solid var(--line);
  border-radius: var(--radius-md);
  background: var(--surface-soft);
  color: var(--ink-2);
  font-size: var(--fs-xs);
  text-align: left;
  cursor: pointer;
  transition:
    border-color 0.14s ease,
    background-color 0.14s ease,
    color 0.14s ease;
}

.prompt:hover:not(:disabled) {
  border-color: var(--primary);
  background: var(--primary-soft);
  color: var(--primary);
}

.prompt:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: 1px;
}

.prompt:disabled {
  cursor: not-allowed;
  opacity: 0.5;
}

.message.user {
  display: flex;
  justify-content: flex-end;
}

.bubble-user {
  max-width: 74%;
  padding: 11px 14px;
  border-radius: var(--radius-lg);
  background: var(--primary-soft);
  color: var(--ink);
  font-size: var(--fs-sm);
  line-height: 1.65;
  white-space: pre-wrap;
}

.assistant-label {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 8px;
  color: var(--primary);
  font-size: var(--fs-xs);
  font-weight: 600;
}

.bubble-assistant {
  max-width: 92%;
  padding: 14px 16px;
  border: 1px solid var(--line);
  border-radius: var(--radius-lg);
  background: var(--surface-soft);
  font-size: var(--fs-sm);
  line-height: 1.75;
}

.answer {
  white-space: pre-wrap;
}

.markdown {
  font-size: var(--fs-sm);
  line-height: 1.75;
  word-break: break-word;
}

.markdown :deep(p) {
  margin: 0 0 8px;
}

.markdown :deep(p:last-child) {
  margin-bottom: 0;
}

.markdown :deep(h1),
.markdown :deep(h2),
.markdown :deep(h3),
.markdown :deep(h4) {
  margin: 12px 0 6px;
  font-size: var(--fs-base);
  font-weight: 700;
}

.markdown :deep(ul),
.markdown :deep(ol) {
  margin: 6px 0;
  padding-left: 20px;
}

.markdown :deep(li) {
  margin: 3px 0;
}

.markdown :deep(strong) {
  color: var(--ink);
  font-weight: 600;
}

.markdown :deep(code) {
  padding: 1px 5px;
  border-radius: 4px;
  background: var(--line);
  font-family: Consolas, monospace;
  font-size: var(--fs-sm);
}

.markdown :deep(pre) {
  padding: 10px 12px;
  overflow-x: auto;
  border-radius: var(--radius-sm);
  background: var(--line);
}

.markdown :deep(pre code) {
  padding: 0;
  background: transparent;
}

.markdown :deep(blockquote) {
  margin: 8px 0;
  padding: 6px 12px;
  border-left: 3px solid var(--green-ink);
  background: var(--primary-soft);
  color: var(--ink-2);
}

.markdown :deep(table) {
  width: 100%;
  margin: 8px 0;
  border-collapse: collapse;
  font-size: var(--fs-sm);
}

.markdown :deep(th),
.markdown :deep(td) {
  padding: 6px 8px;
  border: 1px solid var(--line);
  text-align: left;
}

.markdown :deep(th) {
  background: var(--surface-soft);
  color: var(--muted-strong);
  font-weight: 500;
}

.markdown :deep(a) {
  color: var(--primary);
  text-decoration: underline;
}

.markdown :deep(hr) {
  margin: 10px 0;
  border: 0;
  border-top: 1px solid var(--line);
}

.sources {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 12px;
}

.source {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 9px;
  border-radius: var(--radius-sm);
  background: var(--surface);
  color: var(--primary);
  font-size: var(--fs-sm);
  transition: background-color 0.14s ease;
}

.source:hover {
  background: var(--primary-soft);
}

.typing {
  display: flex;
  gap: 5px;
  width: 64px;
  align-items: center;
}

.typing span {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--muted);
  animation: blink 1.2s infinite ease-in-out;
}

.typing span:nth-child(2) {
  animation-delay: 0.2s;
}

.typing span:nth-child(3) {
  animation-delay: 0.4s;
}

@keyframes blink {
  0%,
  80%,
  100% {
    opacity: 0.3;
  }
  40% {
    opacity: 1;
  }
}

.composer {
  display: flex;
  gap: 10px;
  margin-top: 10px;
}

.composer input {
  flex: 1;
  min-width: 0;
  height: 42px;
  padding: 0 14px;
  border: 1px solid var(--line);
  border-radius: var(--radius-md);
  background: var(--surface);
  font-size: var(--fs-sm);
  outline: none;
  transition:
    border-color 0.14s ease,
    box-shadow 0.14s ease;
}

.composer input:focus {
  border-color: var(--primary);
  box-shadow: var(--focus-ring);
}

.composer input:disabled {
  cursor: not-allowed;
  opacity: 0.6;
}

@media (max-width: 1100px) {
  .assistant-grid {
    grid-template-columns: minmax(0, 1fr);
    height: auto;
  }

  .side-card,
  .chat-card {
    min-height: 0;
    height: auto;
  }

  .conversation-list {
    max-height: 320px;
  }

  .messages {
    max-height: 60vh;
  }

  .prompt-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

/* 触屏与窄屏没有 hover：会话操作常显，并为标题预留空间 */
@media (hover: none), (max-width: 900px) {
  .conversation-actions {
    opacity: 1;
  }

  .conversation-time {
    visibility: hidden;
  }

  .conversation {
    padding-right: 58px;
  }
}

@media (max-width: 640px) {
  .page-head {
    align-items: flex-start;
  }

  .chat-head {
    flex-wrap: wrap;
  }

  .messages {
    padding: 16px 0;
  }

  .composer {
    flex-wrap: wrap;
  }

  .composer input {
    flex: 1 1 100%;
  }

  .composer .btn {
    flex: 1 1 100%;
    justify-content: center;
  }
}
</style>

<style>
.assistant-model-menu.el-popper {
  border-radius: var(--radius-lg);
  padding: 0;
  border-color: var(--line);
  box-shadow: 0 10px 28px rgba(31, 45, 35, 0.12);
}
.assistant-model-menu .el-dropdown-menu {
  min-width: 230px;
  padding: 6px;
  border-radius: var(--radius-lg);
}
.assistant-model-menu .el-dropdown-menu__item {
  min-height: 34px;
  padding: 4px 10px;
  border-radius: var(--radius-sm);
  font-size: var(--fs-xs);
  line-height: 1.4;
}
.assistant-model-menu .el-dropdown-menu__item:not(.is-disabled):hover {
  background: var(--primary-soft);
  color: var(--primary);
}
.model-opt {
  display: flex;
  flex: 1;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  min-width: 0;
}
.model-opt-main {
  display: flex;
  flex-direction: column;
  min-width: 0;
}
.model-opt-label {
  overflow: hidden;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.model-opt-id {
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
  font-weight: 400;
}
.model-opt.active .model-opt-label {
  color: var(--primary);
}
.model-opt.active svg {
  color: var(--primary);
}
.conversation-menu-popper.el-popper {
  border-radius: var(--radius-md);
  border-color: var(--line);
  box-shadow: 0 8px 24px rgba(31, 45, 35, 0.12);
}
.conversation-menu-popper .el-popper__arrow,
.conversation-menu-popper .el-popper__arrow::before {
  display: none !important;
}
.conversation-menu-popper .el-dropdown-menu {
  width: 92px;
  min-width: 92px;
  padding: 4px;
  border-radius: var(--radius-md);
}
.conversation-menu-popper .el-dropdown-menu__item {
  min-height: 28px;
  padding: 0 10px;
  border-radius: var(--radius-sm);
  font-size: var(--fs-xs);
  line-height: 28px;
}
.conversation-menu-popper .el-dropdown-menu__item:not(.is-disabled):hover {
  background: var(--primary-soft);
  color: var(--primary);
}
.conversation-menu-popper .el-dropdown-menu__item.danger {
  color: var(--red-ink);
}
.conversation-menu-popper .el-dropdown-menu__item.danger:hover {
  background: var(--red);
  color: var(--red-ink);
}
</style>
