<template>
  <div class="page">
    <div>
      <router-link class="back-link" :to="backLink.to">
        <AppIcon name="chevron-left" :size="14" />
        {{ backLink.label }}
      </router-link>
    </div>

    <section v-if="asset" class="page-head flow-head">
      <div class="head-main">
        <h1 class="page-title">状态与流程操作</h1>
        <p class="page-subtitle">
          <span class="case-name">{{ asset.name }}</span>
          <span class="dot-sep">/</span>
          <span class="mono">{{ asset.case_no }}</span>
        </p>
      </div>
      <div class="head-side">
        <div class="operator-box">
          <span class="operator-label">当前操作员</span>
          <span class="operator-static">{{ currentOperator || "–" }}</span>
          <span class="admin-tag" :class="{ limited: !isAdmin }">
            <AppIcon name="user" :size="12" />
            {{ isAdmin ? "可操作" : "无权限" }}
          </span>
        </div>
        <StatusTag :status="asset.stage" />
      </div>
    </section>

    <div v-if="!asset && loadError" class="card loading">
      案件不存在或加载失败，请返回案件列表后重试。
    </div>
    <div v-else-if="!asset" class="card loading">正在加载案件流程…</div>

    <template v-if="asset && workflow">
      <section class="card">
        <div class="card-head">
          <div>
            <h2 class="card-title">当前阶段与操作</h2>
            <p class="card-subtitle">
              需具备「流程推进」功能权限才可变更阶段与法律状态；每次操作都会记录操作人、前后状态与说明。
            </p>
          </div>
          <span class="progress-pill">
            <template v-if="workflow.current_index === null"
              >未匹配流程</template
            >
            <template v-else
              >第 {{ workflow.current_index + 1 }} /
              {{ workflow.stages.length }} 阶段</template
            >
            <span v-if="workflow.is_closed" class="tag tag-gray">已归档</span>
          </span>
        </div>

        <div v-if="!isAdmin" class="admin-warning">
          <AppIcon name="bell" :size="14" />
          当前账号「{{
            session.displayName
          }}」未开放「流程推进」功能，仅可查看案件状态与流程，不能执行变更操作。
        </div>

        <div class="admin-summary">
          <div class="summary-item">
            <span class="summary-label">当前阶段</span>
            <span class="summary-value"
              ><StatusTag :status="workflow.current_stage"
            /></span>
          </div>
          <div class="summary-item">
            <span class="summary-label">法律状态</span>
            <span class="summary-value">{{
              workflow.current_status || "–"
            }}</span>
          </div>
          <div class="summary-item">
            <span class="summary-label">流程模板</span>
            <span class="summary-value">{{
              workflow.template_name || "系统默认流程"
            }}</span>
          </div>
        </div>

        <div class="admin-track">
          <span
            v-for="(stage, index) in workflow.stages"
            :key="`${stage}-${index}`"
            class="track-node"
            :class="{
              done:
                workflow.current_index !== null &&
                index < workflow.current_index,
              current: stage === workflow.current_stage,
              closed: workflow.close_stages.includes(stage),
            }"
          >
            <em>{{ index + 1 }}</em
            >{{ stage }}
          </span>
        </div>

        <div v-if="isAdmin" class="admin-actions">
          <button
            class="btn btn-ghost"
            type="button"
            :disabled="!workflow.can_back || !isAdmin"
            @click="openTransition('back')"
          >
            <AppIcon name="back" :size="14" />
            回退到「{{ workflow.prev_stage || "上一阶段" }}」
          </button>
          <button
            class="btn btn-primary"
            type="button"
            :disabled="!workflow.can_advance || !isAdmin"
            @click="openTransition('advance')"
          >
            <AppIcon name="arrow-right" :size="14" />
            推进到「{{ workflow.next_stage || "下一阶段" }}」
          </button>
          <button
            class="btn btn-ghost"
            type="button"
            :disabled="!isAdmin"
            @click="openTransition('set_stage')"
          >
            指定阶段
          </button>
          <button
            v-if="!workflow.is_closed"
            class="btn btn-soft"
            type="button"
            :disabled="!isAdmin"
            @click="openTransition('close')"
          >
            归档结案
          </button>
          <button
            v-else
            class="btn btn-soft"
            type="button"
            :disabled="!isAdmin"
            @click="openTransition('reopen')"
          >
            重新激活
          </button>
        </div>

        <p class="admin-rule">
          流转规则：
          {{ workflow.policy.allow_back ? "允许回退" : "禁止回退" }} ·
          {{ workflow.policy.require_note ? "变更须填说明" : "说明选填" }} ·
          法律状态独立维护，阶段推进仅带出建议值
          <span v-if="workflow.policy.admins.length">
            · 管理员 {{ workflow.policy.admins.join("、") }}</span
          >
        </p>
      </section>

      <section class="card">
        <div class="card-head">
          <h2 class="card-title">状态变更记录</h2>
          <span class="tag tag-beige">{{ asset.transitions.length }} 条</span>
        </div>
        <div v-if="asset.transitions.length" class="transition-list">
          <div
            v-for="item in asset.transitions"
            :key="item.id"
            class="transition-item"
          >
            <span
              class="transition-dot"
              :class="{ reopen: item.action === 'reopen' }"
            />
            <div class="transition-body">
              <div class="transition-title">
                {{ item.action_label }}
                <span class="transition-by">{{
                  item.operator || "未记录"
                }}</span>
                <span class="transition-time">{{
                  formatDateTime(item.created_at)
                }}</span>
              </div>
              <div class="transition-detail">
                <template v-if="item.from_stage !== item.to_stage">
                  阶段 {{ item.from_stage }} →
                  <strong>{{ item.to_stage }}</strong>
                </template>
                <template v-if="item.from_status !== item.to_status">
                  <span v-if="item.from_stage !== item.to_stage">；</span>
                  状态 {{ item.from_status }} →
                  <strong>{{ item.to_status }}</strong>
                </template>
              </div>
              <div v-if="item.note" class="transition-note">
                说明：{{ item.note }}
              </div>
            </div>
          </div>
        </div>
        <div v-else class="empty">
          尚无状态变更记录，管理员操作后将在此留痕。
        </div>
      </section>
    </template>

    <el-dialog
      v-model="transitionDialog.visible"
      :title="transitionTitle"
      width="520px"
      :close-on-click-modal="false"
    >
      <div v-if="workflow" class="tr-form">
        <p class="tr-intro">
          <span class="tr-from">{{ workflow.current_stage }}</span>
          <AppIcon name="arrow-right" :size="13" />
          <strong>{{ transitionTargetLabel }}</strong>
        </p>

        <div v-if="needsStageTarget" class="field">
          <label>
            {{
              transitionDialog.action === "close"
                ? "结案结果"
                : transitionDialog.action === "reopen"
                  ? "重新激活阶段"
                  : "目标阶段"
            }}
          </label>
          <el-select
            v-model="transitionDialog.target"
            placeholder="选择目标阶段"
          >
            <el-option
              v-for="stage in stageChoices"
              :key="stage"
              :label="stage"
              :value="stage"
            />
          </el-select>
          <span v-if="transitionDialog.target" class="field-hint">
            建议法律状态「{{
              statusMapLabel(transitionDialog.target)
            }}」，可在下方修改。
          </span>
        </div>

        <div class="field">
          <label>法律状态（可修改）</label>
          <el-select
            v-model="transitionDialog.legal_status"
            filterable
            placeholder="保持当前状态"
          >
            <el-option
              v-for="item in legalStatusOptions"
              :key="item"
              :label="item"
              :value="item"
            />
          </el-select>
        </div>

        <div class="field">
          <label>操作人</label>
          <div class="field-static">
            {{ transitionDialog.operator || currentOperator || "–" }}
          </div>
        </div>

        <div class="field">
          <label>
            变更说明
            <span v-if="workflow.policy.require_note" class="required">*</span>
          </label>
          <el-input
            v-model="transitionDialog.note"
            type="textarea"
            :rows="3"
            maxlength="200"
            show-word-limit
            placeholder="例如：审查意见已答复，材料齐全，进入下一阶段"
          />
        </div>

        <template v-if="transitionDialog.action === 'advance'">
          <div class="field">
            <label>下一截止日期</label>
            <el-date-picker
              v-model="transitionDialog.due_on"
              type="date"
              value-format="YYYY-MM-DD"
              placeholder="选填，推进后同步到案件"
              style="width: 100%"
            />
          </div>
          <div class="flow-two">
            <div class="field">
              <label>跟进人</label>
              <el-input
                v-model="transitionDialog.follow_up"
                maxlength="64"
                placeholder="选填"
              />
            </div>
            <div class="field">
              <label>对接人</label>
              <el-input
                v-model="transitionDialog.contact"
                maxlength="64"
                placeholder="选填"
              />
            </div>
          </div>
        </template>
      </div>

      <template #footer>
        <button
          class="btn btn-ghost"
          type="button"
          @click="transitionDialog.visible = false"
        >
          取消
        </button>
        <button
          class="btn btn-primary"
          type="button"
          :disabled="transitionSaving"
          @click="confirmTransition"
        >
          {{ transitionSaving ? "提交中…" : "确认变更" }}
        </button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from "vue";
import { useRoute } from "vue-router";
import { ElMessage } from "element-plus";
import AppIcon from "@/components/AppIcon.vue";
import StatusTag from "@/components/StatusTag.vue";
import { api } from "@/api/client";
import { useSettingsStore } from "@/stores/settings";
import { useSessionStore } from "@/stores/session";
import type { AssetDetail, TransitionAction } from "@/types/ip";
import { formatDateTime } from "@/utils/format";
import {
  ensureParentCrumb,
  previousCrumb,
  setCurrentLabel,
} from "@/utils/breadcrumb";

const route = useRoute();
const settingsStore = useSettingsStore();
const session = useSessionStore();

const assetId = computed(() => Number(route.params.id));
// 「返回」沿访问路径原路返回；上一站是所属案件时统一文案为「返回案件详情」
const backLink = computed(() => {
  const fallback = { label: "返回案件详情", to: `/assets/${assetId.value}` };
  const prev = previousCrumb();
  if (!prev?.to) return fallback;
  if (prev.to.split("?")[0] === `/assets/${assetId.value}`) return fallback;
  return { label: `返回${prev.label}`, to: prev.to };
});
const asset = ref<AssetDetail | null>(null);
const loadError = ref(false);
const workflow = computed(() => asset.value?.workflow ?? null);
// 以登录角色为唯一权限来源（旧的管理员名单仅供展示）
const isAdmin = computed(() => session.can("workflow_ops"));
const currentOperator = computed(() => session.displayName);

const transitionDialog = reactive({
  visible: false,
  action: "advance" as TransitionAction,
  target: "",
  legal_status: "",
  operator: "",
  note: "",
  due_on: "",
  follow_up: "",
  contact: "",
});
const transitionSaving = ref(false);

const ACTION_TITLES: Record<TransitionAction, string> = {
  advance: "推进到下一阶段",
  back: "回退到上一阶段",
  set_stage: "指定案件阶段",
  set_type: "指定申请类型",
  set_status: "仅修改法律状态",
  close: "归档结案",
  reopen: "重新激活案件",
};
const transitionTitle = computed(() => ACTION_TITLES[transitionDialog.action]);
const needsStageTarget = computed(() =>
  ["set_stage", "close", "reopen"].includes(transitionDialog.action),
);
const stageChoices = computed(() => {
  const wf = workflow.value;
  if (!wf) return [];
  if (transitionDialog.action === "close") return wf.close_stages;
  if (transitionDialog.action === "reopen") {
    return wf.stages.filter((stage) => !wf.close_stages.includes(stage));
  }
  if (transitionDialog.action === "set_stage") {
    return wf.all_stages.filter((stage) => !wf.close_stages.includes(stage));
  }
  return wf.all_stages;
});
const transitionTargetLabel = computed(() => {
  const wf = workflow.value;
  if (!wf) return "";
  switch (transitionDialog.action) {
    case "advance":
      return wf.next_stage || "下一阶段";
    case "back":
      return wf.prev_stage || "上一阶段";
    case "close":
      return transitionDialog.target || "已授权";
    case "reopen":
      return transitionDialog.target || wf.reopen_stage;
    default:
      return transitionDialog.target || "目标阶段";
  }
});

function statusMapLabel(stage: string): string {
  return workflow.value?.policy.stage_status_map[stage] || "保持当前状态";
}

/** 官方口径法律状态全集（字典驱动） */
const legalStatusOptions = computed(() =>
  (settingsStore.settings?.dicts.legal_status ?? [])
    .filter((item) => item.enabled)
    .map((item) => item.name),
);

function openTransition(action: TransitionAction) {
  const wf = workflow.value;
  if (!wf) return;
  transitionDialog.action = action;
  transitionDialog.operator = currentOperator.value;
  transitionDialog.note = "";
  transitionDialog.due_on = "";
  transitionDialog.follow_up = "";
  transitionDialog.contact = "";
  transitionDialog.target =
    action === "close" ? "已授权" : action === "reopen" ? wf.reopen_stage : "";
  // 法律状态与阶段解耦：默认带出目标阶段的建议值，可在弹窗中单独修改
  const suggestionStage =
    action === "advance"
      ? wf.next_stage
      : action === "back"
        ? wf.prev_stage
        : transitionDialog.target;
  transitionDialog.legal_status =
    (suggestionStage && wf.policy.stage_status_map[suggestionStage]) ||
    wf.current_status;
  transitionDialog.visible = true;
}

async function confirmTransition() {
  if (!asset.value || !workflow.value) return;
  const wf = workflow.value;
  if (needsStageTarget.value && !transitionDialog.target) {
    ElMessage.warning("请选择目标阶段");
    return;
  }
  if (!transitionDialog.operator.trim()) {
    ElMessage.warning("未获取到当前登录账号，请重新登录");
    return;
  }
  if (wf.policy.require_note && !transitionDialog.note.trim()) {
    ElMessage.warning("系统设置要求填写变更说明");
    return;
  }
  transitionSaving.value = true;
  try {
    const detail = await api.applyTransition(asset.value.id, {
      action: transitionDialog.action,
      target: needsStageTarget.value ? transitionDialog.target : "",
      legal_status: transitionDialog.legal_status || "",
      operator: transitionDialog.operator.trim(),
      note: transitionDialog.note.trim(),
      due_on:
        transitionDialog.action === "advance"
          ? transitionDialog.due_on || undefined
          : undefined,
      follow_up:
        transitionDialog.action === "advance"
          ? transitionDialog.follow_up.trim()
          : "",
      contact:
        transitionDialog.action === "advance"
          ? transitionDialog.contact.trim()
          : "",
    });
    asset.value = detail;
    transitionDialog.visible = false;
    ElMessage.success("状态变更已记录");
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "变更失败");
  } finally {
    transitionSaving.value = false;
  }
}

async function load() {
  try {
    asset.value = await api.asset(assetId.value);
    loadError.value = false;
    // 流程页挂在某个案件下：确保面包屑里有上级案件（直接打开时自动补上），末段是本页
    ensureParentCrumb(asset.value.name, `/assets/${assetId.value}`);
    setCurrentLabel("状态与流程操作", `/assets/${assetId.value}/flow`);
  } catch (error) {
    loadError.value = true;
    setCurrentLabel("状态与流程操作", `/assets/${assetId.value}/flow`);
    ElMessage.error(error instanceof Error ? error.message : "加载失败");
  }
}

onMounted(async () => {
  await settingsStore.load();
  await load();
});
</script>

<style scoped>
.page {
  display: block;
}

.page > * + * {
  margin-top: 20px;
}

.back-link {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.back-link:hover {
  color: var(--primary);
}

.flow-head {
  align-items: flex-end;
  gap: 16px;
}

.head-main {
  min-width: 0;
}

.case-name {
  display: inline-block;
  max-width: 460px;
  overflow: hidden;
  vertical-align: bottom;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.dot-sep {
  margin: 0 8px;
  color: var(--muted);
}

.head-side {
  display: flex;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
  justify-content: flex-end;
}

.operator-box {
  display: flex;
  align-items: center;
  gap: 8px;
}

.operator-label {
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  white-space: nowrap;
}

.operator-static {
  min-width: 96px;
  padding: 3px 10px;
  border-radius: 8px;
  background: var(--surface-soft);
  color: var(--ink-2);
  font-size: var(--fs-sm);
  font-weight: 600;
  white-space: nowrap;
}

.admin-tag {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 9px;
  border-radius: 999px;
  background: var(--primary-soft);
  color: var(--primary);
  font-size: var(--fs-xs);
  font-weight: 600;
  white-space: nowrap;
}

.admin-tag.limited {
  background: var(--red);
  color: var(--red-ink);
}

.loading {
  padding: 40px 0;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  text-align: center;
}

.card-head {
  align-items: flex-start;
}

.progress-pill {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 5px 12px;
  border-radius: 999px;
  background: var(--surface-soft);
  color: var(--ink-2);
  font-size: var(--fs-xs);
  font-weight: 600;
  white-space: nowrap;
}

.admin-warning {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  margin-top: 16px;
  padding: 10px 14px;
  border: 1px solid var(--red);
  border-radius: var(--radius-md);
  background: var(--red);
  color: var(--red-ink);
  font-size: var(--fs-xs);
  line-height: 1.7;
}

.admin-summary {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
  margin-top: 18px;
}

.summary-item {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 12px 14px;
  border: 1px solid var(--line);
  border-radius: var(--radius-md);
  background: var(--surface-soft);
}

.summary-label {
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.summary-value {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: var(--ink);
  font-size: var(--fs-sm);
  font-weight: 600;
}

.admin-track {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 16px;
  padding: 14px;
  border: 1px dashed var(--line);
  border-radius: var(--radius-md);
  background: var(--surface-soft);
}

.track-node {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 5px 10px;
  border: 1px solid var(--line);
  border-radius: var(--radius-pill);
  background: var(--surface);
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.track-node em {
  display: grid;
  width: 16px;
  height: 16px;
  border-radius: 50%;
  background: var(--gray);
  color: var(--gray-ink);
  font-size: var(--fs-xs);
  font-style: normal;
  font-weight: 700;
  place-items: center;
}

.track-node.done {
  border-color: var(--green);
  background: var(--green);
  color: var(--green-ink);
}

.track-node.done em,
.track-node.current em {
  background: var(--primary);
  color: var(--surface);
}

.track-node.current {
  border-color: var(--primary);
  background: var(--primary-soft);
  color: var(--primary);
  font-weight: 700;
  box-shadow: 0 0 0 2px rgba(46, 91, 69, 0.1);
}

.track-node.closed {
  border-style: dashed;
}

.admin-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 16px;
}

.admin-rule {
  margin-top: 12px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  line-height: 1.7;
}

.transition-list {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.transition-item {
  display: flex;
  gap: 12px;
}

.transition-dot {
  flex: 0 0 8px;
  width: 8px;
  height: 8px;
  margin-top: 5px;
  border-radius: 50%;
  background: var(--primary);
  box-shadow: 0 0 0 3px var(--primary-soft);
}

.transition-dot.reopen {
  background: var(--beige-ink);
  box-shadow: 0 0 0 3px var(--beige);
}

.transition-body {
  flex: 1;
  min-width: 0;
}

.transition-title {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 8px;
  font-size: var(--fs-xs);
  font-weight: 600;
}

.transition-by {
  color: var(--primary);
  font-size: var(--fs-xs);
  font-weight: 500;
}

.transition-time {
  margin-left: auto;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  font-weight: 400;
}

.transition-detail {
  margin-top: 4px;
  color: var(--ink-2);
  font-size: var(--fs-xs);
  line-height: 1.6;
}

.transition-detail strong {
  color: var(--ink);
}

.transition-note {
  margin-top: 3px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  line-height: 1.6;
}

.empty {
  padding: 26px 0;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  text-align: center;
}

.tr-form {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.flow-two {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 14px;
}

.tr-intro {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 14px;
  border-radius: 10px;
  background: var(--surface-soft);
  color: var(--ink-2);
  font-size: var(--fs-xs);
}

.tr-from {
  color: var(--muted-strong);
}

.field {
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.field label {
  color: var(--ink-2);
  font-size: var(--fs-xs);
  font-weight: 600;
}

.field-static {
  min-height: 34px;
  display: flex;
  align-items: center;
  padding: 0 12px;
  border-radius: 9px;
  background: var(--surface-soft);
  color: var(--ink-2);
  font-size: var(--fs-sm);
}

.required {
  margin-left: 2px;
  color: var(--red-ink);
}

@media (max-width: 900px) {
  .admin-summary {
    grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  }

  .case-name {
    max-width: 220px;
  }
}
</style>
