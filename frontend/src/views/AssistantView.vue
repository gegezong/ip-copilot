<template>
  <div class="page">
    <section class="page-head">
      <div>
        <h1 class="page-title">AI 助手</h1>
        <p class="page-subtitle">围绕专利案件查资料、梳理流程、起草待办。</p>
      </div>
      <div class="model-chip">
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

        <p class="side-label">历史会话</p>
        <div class="conversation-list">
          <button
            v-for="item in conversations"
            :key="item.id"
            class="conversation"
            :class="{ active: activeId === item.id }"
            type="button"
            @click="openConversation(item.id)"
          >
            <span class="conversation-title">{{ item.title }}</span>
            <span class="conversation-preview">{{ item.preview }}</span>
            <span class="conversation-meta">
              {{ formatDateTime(item.updated_at) }} ·
              {{ item.message_count }} 条
            </span>
            <span
              class="delete"
              title="删除会话"
              @click.stop="removeConversation(item.id)"
            >
              <AppIcon name="close" :size="12" />
            </span>
          </button>
          <div v-if="!conversations.length" class="side-empty">
            暂无历史会话，点击上方新建。
          </div>
        </div>
      </div>

      <div class="card chat-card">
        <div class="chat-head">
          <div>
            <h2 class="card-title">{{ title }}</h2>
            <p class="card-subtitle">
              {{
                config?.configured
                  ? `模型 ${config.model} · 基于本地台账回答`
                  : "未配置模型密钥，使用本地规则回答"
              }}
            </p>
          </div>
          <span v-if="activeId" class="chip">{{ messages.length }} 条消息</span>
        </div>

        <div ref="messageBox" class="messages">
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
import { formatDateTime } from "@/utils/format";

const conversations = ref<ConversationSummary[]>([]);
const activeId = ref<number | null>(null);
const messages = ref<ConversationMessage[]>([]);
const title = ref("新的对话");
const question = ref("");
const sending = ref(false);
const creating = ref(false);
const config = ref<AiConfig | null>(null);
const messageBox = ref<HTMLElement | null>(null);

const prompts = [
  "本周有哪些即将到期的期限？",
  "哪些案件正在等待复核？",
  "总结一下进行中的案件和负责人",
  "新建专利案件需要注意什么？",
];

const modeLabel = computed(() => {
  if (!config.value) return "正在检测模型…";
  return config.value.configured
    ? `大模型 · ${config.value.model}`
    : "本地规则模式";
});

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

async function refreshList() {
  try {
    const data = await api.conversations();
    conversations.value = data.items;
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

    const result = await api.sendMessage(conversationId, content);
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

onMounted(async () => {
  try {
    config.value = await api.aiConfig();
  } catch {
    config.value = null;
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
  border-radius: 999px;
  background: var(--surface);
  color: var(--ink-2);
  font-size: var(--fs-xs);
}

.status-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #c9a45c;
}

.status-dot.online {
  background: #4f8a5f;
}

.assistant-grid {
  display: grid;
  grid-template-columns: 280px minmax(0, 1fr);
  gap: 20px;
  align-items: stretch;
  margin-top: 10px;
}

.side-card {
  display: flex;
  flex-direction: column;
  min-height: 610px;
  padding-bottom: 6px;
}

.new-chat {
  width: 100%;
}

.side-label {
  margin: 16px 0 8px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.conversation-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  overflow-y: auto;
}

.conversation {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 12px 28px 12px 14px;
  border: 1px solid var(--line);
  border-radius: 11px;
  background: var(--surface);
  text-align: left;
  cursor: pointer;
}

.conversation:hover {
  border-color: #d4dccf;
}

.conversation.active {
  border-color: #c9dbca;
  background: var(--primary-soft);
}

.conversation-title {
  overflow: hidden;
  color: var(--ink);
  font-size: var(--fs-xs);
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.conversation-preview {
  overflow: hidden;
  color: var(--ink-2);
  font-size: var(--fs-xs);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.conversation-meta {
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
}

.delete {
  position: absolute;
  top: 8px;
  right: 8px;
  display: grid;
  width: 20px;
  height: 20px;
  border-radius: 6px;
  color: var(--muted-strong);
  opacity: 0;
  place-items: center;
}

.conversation:hover .delete {
  opacity: 1;
}

.delete:hover {
  background: var(--red);
  color: var(--red-ink);
}

.side-empty {
  padding: 18px 4px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  line-height: 1.6;
}

.chat-card {
  display: flex;
  flex-direction: column;
  min-height: 610px;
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
  flex: 1;
  flex-direction: column;
  gap: 18px;
  max-height: 440px;
  padding: 20px 2px;
  overflow-y: auto;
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
  border-radius: 14px;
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
  border-radius: 10px;
  background: var(--surface-soft);
  color: var(--ink-2);
  font-size: var(--fs-xs);
  text-align: left;
  cursor: pointer;
}

.prompt:hover {
  border-color: #c9dbca;
  color: var(--primary);
}

.message.user {
  display: flex;
  justify-content: flex-end;
}

.bubble-user {
  max-width: 74%;
  padding: 11px 14px;
  border-radius: 12px;
  background: var(--primary-soft);
  color: var(--ink);
  font-size: var(--fs-xs);
  line-height: 1.6;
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
  border-radius: 12px;
  background: var(--surface-soft);
  font-size: var(--fs-xs);
  line-height: 1.75;
}

.answer {
  white-space: pre-wrap;
}

.markdown {
  font-size: var(--fs-xs);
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
  font-size: var(--fs-sm);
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
  background: #eef0ea;
  font-family: Consolas, monospace;
  font-size: var(--fs-xs);
}

.markdown :deep(pre) {
  padding: 10px 12px;
  overflow-x: auto;
  border-radius: 8px;
  background: #eef0ea;
}

.markdown :deep(pre code) {
  padding: 0;
  background: transparent;
}

.markdown :deep(blockquote) {
  margin: 8px 0;
  padding: 6px 12px;
  border-left: 3px solid #c9dbca;
  background: #f4f7f2;
  color: var(--ink-2);
}

.markdown :deep(table) {
  width: 100%;
  margin: 8px 0;
  border-collapse: collapse;
  font-size: var(--fs-xs);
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
  border-radius: 6px;
  background: var(--surface);
  color: var(--primary);
  font-size: var(--fs-xs);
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
  background: #a9b6a7;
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
  height: 42px;
  padding: 0 14px;
  border: 1px solid var(--line);
  border-radius: 10px;
  outline: 0;
  background: var(--surface);
  font-size: var(--fs-xs);
}

.composer input:focus {
  border-color: #b7cdbb;
}

@media (max-width: 1100px) {
  .assistant-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .side-card {
    min-height: auto;
  }

  .prompt-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
