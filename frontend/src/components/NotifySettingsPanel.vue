<template>
  <div class="notify-root setting-card">
    <div v-if="loading" class="card notify-state">正在加载通知配置…</div>

    <template v-else>
      <!-- 卡片一：群机器人提醒（渠道 + 策略） -->
      <section class="card notify-card">
        <div class="card-head">
          <div class="card-heading">
            <span class="card-badge">
              <AppIcon name="bell" :size="17" />
            </span>
            <div>
              <h2 class="card-title">群机器人提醒</h2>
              <p class="card-subtitle">
                把期限到期、待复核提醒发送到企业微信 / 钉钉群。发到哪个群完全由下面渠道的 Webhook 决定；这里不会读取或同步聊天内容。
              </p>
            </div>
          </div>
          <el-switch v-model="policy.enabled" size="small" @change="savePolicy" />
        </div>
      <!-- 渠道 -->
      <div class="notify-block">
        <div class="notify-block-head">
          <h3 class="notify-block-title">推送渠道</h3>
          <button class="btn btn-soft btn-small" type="button" @click="openChannelDialog()">
            <AppIcon name="plus" :size="13" />
            新增渠道
          </button>
        </div>

        <ul class="channel-list">
          <li v-for="channel in channels" :key="channel.id" class="channel-row">
            <div class="channel-main">
              <div class="channel-name">
                {{ channel.name }}
                <span class="tag tag-beige">{{ channel.kind_label }}</span>
                <span v-if="channel.has_secret" class="tag tag-green">已加签</span>
                <span v-if="isLocalWebhook(channel.webhook)" class="tag tag-amber">本地测试地址</span>
              </div>
              <div class="channel-webhook">{{ channel.webhook }}</div>
            </div>
            <el-switch
              :model-value="channel.enabled"
              size="small"
              @change="(value: any) => toggleChannel(channel, Boolean(value))"
            />
            <button
              class="btn btn-ghost btn-small"
              type="button"
              :disabled="testingId === channel.id"
              @click="testChannel(channel)"
            >
              {{ testingId === channel.id ? "发送中…" : "测试" }}
            </button>
            <button class="btn btn-ghost btn-small" type="button" @click="openChannelDialog(channel)">
              编辑
            </button>
            <button
              class="btn btn-danger-ghost btn-small"
              type="button"
              @click="removeChannel(channel)"
            >
              删除
            </button>
          </li>
          <li v-if="!channels.length" class="notify-empty">
            还没有渠道。在企业微信或钉钉群里添加机器人，把 Webhook 地址填进来即可。
          </li>
        </ul>
      </div>

      <!-- 策略 -->
      <div class="notify-block">
        <div class="notify-block-head">
          <div>
            <h3 class="notify-block-title">推送策略</h3>
            <p class="block-desc">控制什么时候、哪些事项需要提醒。</p>
          </div>
          <button class="btn btn-primary btn-small" type="button" :disabled="policySaving" @click="savePolicy">
            {{ policySaving ? "保存中…" : "保存策略" }}
          </button>
        </div>
        <div class="policy-grid">
          <label class="policy-field">
            <span class="policy-label">提前提醒天数</span>
            <el-input-number v-model="policy.deadline_days" :min="0" :max="90" size="small" />
            <span class="policy-desc">距离截止还剩多少天内的期限会进入推送范围</span>
          </label>
          <label class="policy-field">
            <span class="policy-label">轮询间隔（分钟）</span>
            <el-input-number v-model="policy.interval_minutes" :min="5" :max="1440" size="small" />
            <span class="policy-desc">开启自动推送后，后台每隔多久扫描一次</span>
          </label>
          <div class="policy-field">
            <span class="policy-label">自动定时推送</span>
            <el-switch v-model="policy.auto_dispatch" size="small" />
            <span class="policy-desc">关闭时只能手动点「立即推送」</span>
          </div>
          <div class="policy-field">
            <span class="policy-label">包含已逾期事项</span>
            <el-switch v-model="policy.include_overdue" size="small" />
            <span class="policy-desc">关闭后只提醒未逾期与临期事项</span>
          </div>
          <div class="policy-field">
            <span class="policy-label">包含待复核事项</span>
            <el-switch v-model="policy.review_enabled" size="small" />
            <span class="policy-desc">把「待复核」状态的复核任务一并推送</span>
          </div>
        </div>
      </div>

      <!-- 到期闹钟提醒 -->
      <div class="notify-block">
        <div class="notify-block-head">
          <div>
            <h3 class="notify-block-title">到期闹钟提醒</h3>
            <p class="block-desc">在指定时刻精确推送一条「到期提醒」，到点只推一次；未单独设置的期限与待办沿用这里的默认规则。</p>
          </div>
          <el-switch v-model="policy.alarm_enabled" size="small" @change="savePolicy" />
        </div>
        <div class="policy-grid">
          <label class="policy-field">
            <span class="policy-label">默认提醒时机</span>
            <el-select v-model="alarmDaysText" :disabled="!policy.alarm_enabled" style="width: 100%">
              <el-option
                v-for="option in ALARM_DAYS_OPTIONS"
                :key="option.value"
                :label="option.label"
                :value="option.value"
              />
            </el-select>
            <span class="policy-desc">默认在截止日的当天或提前若干天提醒</span>
          </label>
          <label class="policy-field">
            <span class="policy-label">默认提醒时刻</span>
            <el-time-select
              v-model="policy.alarm_time"
              start="00:00"
              step="00:30"
              end="23:30"
              :disabled="!policy.alarm_enabled"
              style="width: 100%"
            />
            <span class="policy-desc">到点即推送，例如当天 09:00</span>
          </label>
          <div class="policy-field">
            <span class="policy-label">在群里 @负责人</span>
            <el-switch
              v-model="policy.alarm_at_assignee"
              size="small"
              :disabled="!policy.alarm_enabled"
            />
            <span class="policy-desc">按成员的钉钉手机号圈人，需在人员管理中填写</span>
          </div>
        </div>
      </div>
      </section>

      <!-- 卡片二：待推送内容 -->
      <section id="sec-push" class="card push-card setting-card">
        <div class="card-head">
          <div class="card-heading">
            <span class="card-badge">
              <AppIcon name="doc" :size="17" />
            </span>
            <div>
              <h2 class="card-title">待推送内容</h2>
              <p class="card-subtitle">
                实时预览即将推送的事项；点「刷新预览」重新计算，同一事项每天只推送一次。
              </p>
            </div>
          </div>
          <span class="tag tag-beige">待推送 {{ previewTotal }} 条</span>
        </div>
        <div class="notify-actions">
          <button class="btn btn-ghost btn-small" type="button" :disabled="previewLoading" @click="loadPreview(true)">
            {{ previewLoading ? "刷新中…" : "刷新预览" }}
          </button>
          <button
            class="btn btn-primary btn-small"
            type="button"
            :disabled="dispatching || !enabledChannels.length"
            @click="runDispatch"
          >
            {{ dispatching ? "推送中…" : "立即推送" }}
          </button>
          <span v-if="!channels.length" class="muted">需要先配置至少一个渠道</span>
          <span v-else class="notify-actions-hint">
            将发送到 {{ enabledChannels.length }} 个已启用渠道
          </span>
        </div>

        <div class="scroll-box preview-box">
          <ul v-if="previewItems.length" class="preview-list">
            <li v-for="(item, index) in previewItems" :key="index" class="preview-row">
              <span class="tag tag-gray">{{ item.event_label }}</span>
              <span class="preview-title" :title="item.body">{{ item.title }}</span>
            </li>
          </ul>
          <div v-else class="notify-empty">当前没有需要推送的事项。</div>
        </div>

        <div v-if="dispatchResult" class="dispatch-result">
          <strong>本次推送：</strong>
          成功 {{ dispatchResult.sent }} 条，失败 {{ dispatchResult.failed }} 条，
          已推送过跳过 {{ dispatchResult.skipped }} 条
          <span v-if="dispatchResult.message">（{{ dispatchResult.message }}）</span>
        </div>
      </section>

      <!-- 卡片三：投递日志 -->
      <section id="sec-log" class="card log-card setting-card">
        <div class="card-head">
          <div class="card-heading">
            <span class="card-badge">
              <AppIcon name="list" :size="17" />
            </span>
            <div>
              <h2 class="card-title">投递日志</h2>
              <p class="card-subtitle">
                记录每次发送的结果，仅用于排查“群里为什么没收到”；可单条删除。
              </p>
            </div>
          </div>
          <div class="log-actions">
            <button class="btn btn-ghost btn-small" type="button" @click="loadDeliveries">刷新</button>
            <button
              class="btn btn-danger-ghost btn-small"
              type="button"
              :disabled="!deliveries.length || clearingLogs"
              @click="clearAllDeliveries"
            >
              {{ clearingLogs ? "清空中…" : "清空日志" }}
            </button>
          </div>
        </div>
        <div class="scroll-box log-box">
          <ul v-if="deliveries.length" class="log-list">
            <li v-for="row in deliveries" :key="row.id" class="log-row">
              <span class="tag" :class="row.status === 'sent' ? 'tag-green' : 'tag-red'">
                {{ row.status === "sent" ? "成功" : "失败" }}
              </span>
              <div class="log-main">
                <div class="log-title" :title="row.title">{{ row.title }}</div>
                <div class="log-sub">
                  {{ row.channel_name }} · {{ row.event_label }} · {{ formatTime(row.created_at) }}
                </div>
                <div v-if="row.error" class="log-error">{{ row.error }}</div>
              </div>
              <button
                class="icon-btn danger"
                type="button"
                title="删除这条日志"
                @click="removeDelivery(row)"
              >
                <AppIcon name="trash" :size="14" />
              </button>
            </li>
          </ul>
          <div v-else class="notify-empty">暂无投递记录。</div>
        </div>
      </section>
    </template>

    <!-- 渠道编辑对话框 -->
    <el-dialog
      v-model="dialogVisible"
      :title="editingId ? '编辑推送渠道' : '新增推送渠道'"
      width="520px"
      :close-on-click-modal="false"
      append-to-body
    >
      <div class="channel-form">
        <div class="field">
          <label>渠道名称</label>
          <el-input v-model="form.name" placeholder="例如：IP 提醒群" maxlength="64" />
        </div>
        <div class="field">
          <label>渠道类型</label>
          <el-select v-model="form.kind" style="width: 100%">
            <el-option label="企业微信群机器人" value="wecom_bot" />
            <el-option label="钉钉自定义机器人" value="dingtalk_bot" />
          </el-select>
        </div>
        <div class="field">
          <label>Webhook 地址</label>
          <el-input
            v-model="form.webhook"
            placeholder="https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=..."
            maxlength="512"
          />
          <span class="field-hint">在群设置 → 添加机器人里复制</span>
        </div>
        <div class="field">
          <label>加签密钥（可选）</label>
          <el-input
            v-model="form.secret"
            :placeholder="editingId ? '留空表示保持原密钥不变' : '钉钉机器人开启加签时填写'"
            maxlength="256"
          />
          <span class="field-hint">钉钉安全设置选「加签」时必须填写；企业微信机器人留空</span>
        </div>
        <div class="field field-inline">
          <label>启用</label>
          <el-switch v-model="form.enabled" size="small" />
        </div>
      </div>
      <template #footer>
        <span class="dialog-footer">
          <button class="btn btn-ghost" type="button" @click="dialogVisible = false">取消</button>
          <button
            class="btn btn-primary"
            type="button"
            :disabled="saving || !form.name.trim() || !form.webhook.trim()"
            @click="saveChannel"
          >
            {{ saving ? "保存中…" : "保存渠道" }}
          </button>
        </span>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from "vue";
import { ElMessage, ElMessageBox } from "element-plus";
import AppIcon from "@/components/AppIcon.vue";
import { notifyApi } from "@/api/client";
import { formatDateTime } from "@/utils/format";
import type {
  NotifyChannel,
  NotifyChannelInput,
  NotifyChannelKind,
  NotifyDelivery,
  NotifyDispatchResult,
  NotifyEventPreview,
  NotifyPolicy,
} from "@/types/notify";

const loading = ref(true);
const channels = ref<NotifyChannel[]>([]);
const deliveries = ref<NotifyDelivery[]>([]);
const previewItems = ref<NotifyEventPreview[]>([]);
const previewTotal = ref(0);
const previewLoading = ref(false);
const dispatching = ref(false);
const dispatchResult = ref<NotifyDispatchResult | null>(null);
const testingId = ref<number | null>(null);
const clearingLogs = ref(false);
const policySaving = ref(false);
const enabledChannels = computed(() => channels.value.filter((channel) => channel.enabled));

function isLocalWebhook(url: string): boolean {
  return /^https?:\/\/(localhost|127\.0\.0\.1|0\.0\.0\.0)(:\d+)?(\/|$)/i.test(url || "");
}

const policy = reactive<NotifyPolicy>({
  enabled: true,
  auto_dispatch: false,
  interval_minutes: 30,
  deadline_days: 7,
  include_overdue: true,
  review_enabled: true,
  alarm_enabled: true,
  alarm_days_before: 0,
  alarm_time: "09:00",
  alarm_at_assignee: true,
});

const ALARM_DAYS_OPTIONS = [
  { value: "0", label: "当天" },
  { value: "1", label: "提前 1 天" },
  { value: "2", label: "提前 2 天" },
  { value: "3", label: "提前 3 天" },
  { value: "5", label: "提前 5 天" },
  { value: "7", label: "提前 7 天" },
];
const alarmDaysText = computed({
  get: () => String(policy.alarm_days_before),
  set: (value: string) => {
    policy.alarm_days_before = Number(value);
  },
});

const dialogVisible = ref(false);
const editingId = ref<number | null>(null);
const saving = ref(false);
const form = reactive<NotifyChannelInput>({
  name: "",
  kind: "wecom_bot" as NotifyChannelKind,
  webhook: "",
  secret: "",
  enabled: true,
});

function formatTime(value: string): string {
  if (!value) return "";
  return formatDateTime(value);
}

async function loadChannels() {
  channels.value = (await notifyApi.channels()).items;
}

async function loadDeliveries() {
  deliveries.value = (await notifyApi.deliveries(20)).items;
}

async function loadPolicy() {
  Object.assign(policy, await notifyApi.policy());
}

async function loadPreview(showToast = false) {
  previewLoading.value = true;
  try {
    const data = await notifyApi.preview();
    previewItems.value = data.items;
    previewTotal.value = data.total;
    if (showToast) {
      ElMessage.success(`已刷新，当前待推送 ${data.total} 条`);
    }
  } catch (error) {
    ElMessage.error((error as Error).message || "预览失败");
  } finally {
    previewLoading.value = false;
  }
}

async function savePolicy() {
  policySaving.value = true;
  try {
    Object.assign(policy, await notifyApi.updatePolicy({ ...policy }));
    ElMessage.success("推送策略已保存");
  } catch (error) {
    ElMessage.error((error as Error).message || "保存失败");
  } finally {
    policySaving.value = false;
  }
}

function openChannelDialog(channel?: NotifyChannel) {
  editingId.value = channel?.id ?? null;
  form.name = channel?.name ?? "";
  form.kind = channel?.kind ?? "wecom_bot";
  form.webhook = channel?.webhook ?? "";
  form.secret = "";
  form.enabled = channel?.enabled ?? true;
  dialogVisible.value = true;
}

async function saveChannel() {
  saving.value = true;
  try {
    if (editingId.value) {
      await notifyApi.updateChannel(editingId.value, { ...form });
    } else {
      await notifyApi.createChannel({ ...form });
    }
    dialogVisible.value = false;
    await loadChannels();
    ElMessage.success("渠道已保存");
  } catch (error) {
    ElMessage.error((error as Error).message || "保存失败");
  } finally {
    saving.value = false;
  }
}

async function toggleChannel(channel: NotifyChannel, enabled: boolean) {
  try {
    await notifyApi.updateChannel(channel.id, {
      name: channel.name,
      kind: channel.kind,
      webhook: channel.webhook,
      secret: "",
      enabled,
    });
    await loadChannels();
  } catch (error) {
    ElMessage.error((error as Error).message || "更新失败");
    await loadChannels();
  }
}

async function testChannel(channel: NotifyChannel) {
  testingId.value = channel.id;
  try {
    const result = await notifyApi.testChannel(channel.id);
    if (result.ok) {
      ElMessage.success(`已发送到「${channel.name}」，请到群里确认`);
    } else {
      ElMessage.error(`发送失败：${result.error}`);
    }
  } catch (error) {
    ElMessage.error((error as Error).message || "测试失败");
  } finally {
    testingId.value = null;
    await loadDeliveries();
  }
}

async function removeChannel(channel: NotifyChannel) {
  try {
    await ElMessageBox.confirm(`确定删除渠道「${channel.name}」？历史投递记录会一并移除。`, "删除渠道", {
      type: "warning",
      confirmButtonText: "删除",
      cancelButtonText: "取消",
    });
  } catch {
    return;
  }
  try {
    await notifyApi.deleteChannel(channel.id);
    await loadChannels();
    ElMessage.success("渠道已删除");
  } catch (error) {
    ElMessage.error((error as Error).message || "删除失败");
  }
}

async function runDispatch() {
  dispatching.value = true;
  try {
    dispatchResult.value = await notifyApi.dispatch();
    await loadDeliveries();
    await loadPreview();
    if (dispatchResult.value.failed) {
      ElMessage.warning(`有 ${dispatchResult.value.failed} 条推送失败，详见投递日志`);
    } else {
      ElMessage.success("推送完成");
    }
  } catch (error) {
    ElMessage.error((error as Error).message || "推送失败");
  } finally {
    dispatching.value = false;
  }
}

async function removeDelivery(row: NotifyDelivery) {
  try {
    await ElMessageBox.confirm(
      `确认删除这条投递日志？删除后不影响已经发到群里的消息。`,
      "删除日志",
      { type: "warning", confirmButtonText: "删除", cancelButtonText: "取消" },
    );
  } catch {
    return;
  }
  try {
    await notifyApi.deleteDelivery(row.id);
    await loadDeliveries();
    ElMessage.success("日志已删除");
  } catch (error) {
    ElMessage.error((error as Error).message || "删除失败");
  }
}

async function clearAllDeliveries() {
  try {
    await ElMessageBox.confirm(
      `确认清空全部投递日志？当前共 ${deliveries.value.length} 条记录。已发到群里的消息不会受影响。`,
      "清空日志",
      { type: "warning", confirmButtonText: "全部清空", cancelButtonText: "取消" },
    );
  } catch {
    return;
  }
  clearingLogs.value = true;
  try {
    const result = await notifyApi.deleteAllDeliveries();
    await loadDeliveries();
    ElMessage.success(`已清空 ${result.deleted} 条日志`);
  } catch (error) {
    ElMessage.error((error as Error).message || "清空失败");
  } finally {
    clearingLogs.value = false;
  }
}

onMounted(async () => {
  try {
    await Promise.all([loadChannels(), loadPolicy(), loadDeliveries()]);
    await loadPreview();
  } catch (error) {
    ElMessage.error((error as Error).message || "通知配置加载失败");
  } finally {
    loading.value = false;
  }
});
</script>

<style scoped>
/* 三张卡片纵向排列，间距与设置页其它区块一致 */
.notify-root {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.notify-state,
.notify-empty {
  padding: 14px 2px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.notify-block {
  padding-top: 14px;
  margin-top: 14px;
  border-top: 1px solid var(--line);
}

/* card-head 紧接的第一个分区不再加分隔线 */
.notify-card .card-head + .notify-block {
  padding-top: 4px;
  margin-top: 0;
  border-top: none;
}

/* 拆出的两张卡片：head 与内容之间的呼吸 */
.push-card .notify-actions,
.log-card .scroll-box {
  margin-top: 2px;
}

.notify-block-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 10px;
}

.notify-block-title {
  margin: 0;
  font-size: var(--fs-sm);
  font-weight: 600;
}

.block-desc {
  margin: 4px 0 0;
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
}

.channel-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.channel-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 12px 14px;
  border: 1px solid var(--line);
  border-radius: 12px;
  background: var(--surface);
}

.channel-main {
  flex: 1 1 auto;
  min-width: 0;
}

.channel-name {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: var(--fs-sm);
  font-weight: 600;
}

.channel-webhook {
  margin-top: 4px;
  overflow: hidden;
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.policy-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px 20px;
}

.policy-field {
  display: flex;
  flex-direction: column;
  gap: 6px;
  align-items: flex-start;
}

.policy-label {
  font-size: var(--fs-xs);
  font-weight: 600;
}

.policy-desc {
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
  line-height: 1.5;
}

.notify-actions {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 10px;
}

.notify-actions-hint {
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
}

.scroll-box {
  overflow-y: auto;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: var(--surface);
}

.preview-box {
  max-height: 196px;
}

.log-box {
  max-height: 268px;
}

.preview-list {
  display: flex;
  flex-direction: column;
  margin: 0;
  padding: 0;
  list-style: none;
}

.preview-row {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  border-bottom: 1px solid var(--line);
  font-size: var(--fs-xs);
}

.preview-row:last-child {
  border-bottom: none;
}

.preview-title {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.preview-box .notify-empty {
  padding: 16px 12px;
}

.dispatch-result {
  margin-top: 10px;
  padding: 10px 12px;
  border-radius: 10px;
  background: var(--surface-soft);
  font-size: var(--fs-xs);
}

.log-list {
  display: flex;
  flex-direction: column;
  margin: 0;
  padding: 0;
  list-style: none;
}

.log-row {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 10px 12px;
  border-bottom: 1px solid var(--line);
}

.log-row:last-child {
  border-bottom: none;
}

.log-main {
  flex: 1 1 auto;
  min-width: 0;
}

.log-title {
  overflow: hidden;
  color: var(--ink);
  font-size: var(--fs-xs);
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.log-sub {
  margin-top: 2px;
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
}

.log-error {
  margin-top: 4px;
  color: var(--red-ink);
  font-size: var(--fs-2xs);
  word-break: break-all;
}

.log-box .notify-empty {
  padding: 16px 12px;
}

.icon-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  flex: 0 0 auto;
  padding: 0;
  border: 1px solid transparent;
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--muted-strong);
  cursor: pointer;
  transition:
    background-color 0.14s ease,
    color 0.14s ease;
}

.icon-btn:hover:not(:disabled) {
  background: var(--surface-soft);
  color: var(--ink);
}

.icon-btn:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: 1px;
}

.icon-btn.danger:hover:not(:disabled) {
  background: var(--red);
  color: var(--red-ink);
}

.icon-btn:disabled {
  cursor: not-allowed;
  opacity: 0.5;
}

.log-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.channel-form {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.field label {
  font-size: var(--fs-xs);
  font-weight: 600;
}

.field-hint {
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
}

.field-inline {
  flex-direction: row;
  align-items: center;
  gap: 10px;
}

@media (max-width: 1180px) {
  .policy-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
