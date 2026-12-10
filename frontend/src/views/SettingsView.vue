<template>
  <div class="page">
    <section class="page-head">
      <div>
        <h1 class="page-title">系统设置</h1>
        <p class="page-subtitle">统一管理字段字典、流程阶段与预警规则，修改即时生效。</p>
      </div>
    </section>

    <div v-if="loading" class="state-panel" role="status" aria-live="polite">正在加载…</div>
    <div v-else-if="error" class="state-panel" role="alert">
      <span>设置加载失败</span>
      <button class="btn btn-ghost btn-small" type="button" @click="load">重试</button>
    </div>
    <div v-else-if="!settings" class="state-panel" role="status">暂无设置数据</div>

    <template v-else>
      <!-- 字段字典：产权类别 / 法律状态 -->
      <section class="card">
        <div class="card-head">
          <div>
            <h2 class="card-title">字段字典</h2>
            <p class="card-subtitle">
              管理案件录入时可选择的字段取值；重命名会自动同步已有案件数据。
            </p>
          </div>
          <span class="tag tag-beige">{{ dictRows.length }} 项</span>
        </div>

        <div class="seg-tabs" role="tablist">
          <button
            v-for="tab in dictTabs"
            :key="tab.key"
            class="seg-tab"
            :class="{ active: dictTab === tab.key }"
            type="button"
            role="tab"
            :aria-selected="dictTab === tab.key"
            @click="switchDictTab(tab.key)"
          >
            {{ tab.label }}
          </button>
        </div>

        <div class="row-toolbar">
          <button class="btn btn-soft btn-small" type="button" @click="addDictRow">
            <AppIcon name="plus" :size="13" />
            新增选项
          </button>
          <span class="row-note">停用或删除仍被案件引用的选项时会被系统拒绝，请先迁移案件。</span>
        </div>

        <ul class="opt-list">
          <li v-for="(row, index) in dictRows" :key="row.key" class="opt-row">
            <span class="opt-index">{{ index + 1 }}</span>
            <el-color-picker
              v-if="dictTab === 'ip_type'"
              v-model="row.color"
              size="small"
              :teleported="false"
            />
            <el-input
              v-model="row.name"
              size="small"
              class="opt-name"
              placeholder="选项名称"
              maxlength="64"
            />
            <span class="opt-usage" :class="{ used: row.usage_count > 0 }">
              {{ row.usage_count > 0 ? `${row.usage_count} 件在用` : "未被使用" }}
            </span>
            <el-switch v-model="row.enabled" size="small" />
            <button
              class="icon-action"
              type="button"
              :disabled="row.usage_count > 0"
              :title="row.usage_count > 0 ? '仍被案件引用，无法删除' : '删除选项'"
              @click="removeDictRow(index)"
            >
              <AppIcon name="trash" :size="14" />
            </button>
          </li>
          <li v-if="!dictRows.length" class="opt-empty">暂无选项，点击「新增选项」添加。</li>
        </ul>

        <div class="card-actions">
          <button
            class="btn btn-primary btn-small"
            type="button"
            :disabled="dictSaving || !dictDirty"
            @click="saveDict"
          >
            {{ dictSaving ? "保存中…" : "保存字段字典" }}
          </button>
          <button class="btn btn-ghost btn-small" type="button" :disabled="dictSaving" @click="resetDict">
            还原
          </button>
        </div>
      </section>

      <!-- 流程阶段 -->
      <section class="card">
        <div class="card-head">
          <div>
            <h2 class="card-title">工作流程阶段</h2>
            <p class="card-subtitle">
              定义专利从撰写到授权的生命周期阶段与顺序，驱动流程看板与概览漏斗。
            </p>
          </div>
          <span class="tag tag-beige">{{ stageRows.length }} 个阶段</span>
        </div>

        <div class="row-toolbar">
          <button class="btn btn-soft btn-small" type="button" @click="addStageRow">
            <AppIcon name="plus" :size="13" />
            新增阶段
          </button>
          <span class="row-note">
            「已授权 / 已驳回 / 已失效」为系统保留的归档阶段，不可重命名，但可调整顺序与说明。
          </span>
        </div>

        <ul class="opt-list stage-list">
          <li v-for="(row, index) in stageRows" :key="row.key" class="opt-row stage-row">
            <span class="opt-index">{{ index + 1 }}</span>
            <div class="stage-move">
              <button
                class="icon-action"
                type="button"
                :disabled="index === 0"
                title="上移"
                @click="moveStage(index, -1)"
              >
                <AppIcon name="chevron-down" :size="13" class="flip" />
              </button>
              <button
                class="icon-action"
                type="button"
                :disabled="index === stageRows.length - 1"
                title="下移"
                @click="moveStage(index, 1)"
              >
                <AppIcon name="chevron-down" :size="13" />
              </button>
            </div>
            <el-input
              v-model="row.name"
              size="small"
              class="opt-name"
              placeholder="阶段名称"
              maxlength="64"
            />
            <el-input
              v-model="row.hint"
              size="small"
              class="stage-hint"
              placeholder="阶段说明（展示在流程看板）"
              maxlength="128"
            />
            <span class="opt-usage" :class="{ used: row.usage_count > 0 }">
              {{ row.usage_count > 0 ? `${row.usage_count} 件在用` : "未被使用" }}
            </span>
            <el-switch v-model="row.enabled" size="small" />
            <button
              class="icon-action"
              type="button"
              :disabled="row.usage_count > 0 || isProtectedStage(row.name)"
              :title="
                isProtectedStage(row.name)
                  ? '系统保留阶段，无法删除'
                  : row.usage_count > 0
                    ? '仍被案件引用，无法删除'
                    : '删除阶段'
              "
              @click="removeStageRow(index)"
            >
              <AppIcon name="trash" :size="14" />
            </button>
          </li>
        </ul>

        <div class="card-actions">
          <button
            class="btn btn-primary btn-small"
            type="button"
            :disabled="stageSaving || !stageDirty"
            @click="saveStages"
          >
            {{ stageSaving ? "保存中…" : "保存流程阶段" }}
          </button>
          <button
            class="btn btn-ghost btn-small"
            type="button"
            :disabled="stageSaving"
            @click="resetStages"
          >
            还原
          </button>
        </div>
      </section>

      <!-- 流程模板管理 -->
      <section class="card">
        <div class="card-head">
          <div>
            <h2 class="card-title">流程模板</h2>
            <p class="card-subtitle">
              命名的阶段序列，可指定给专利生命周期；新建案件时选择模板，详情页将按模板展示流程。
            </p>
          </div>
          <button class="btn btn-soft btn-small" type="button" @click="openTemplateDialog()">
            <AppIcon name="plus" :size="13" />
            新建模板
          </button>
        </div>

        <ul class="tpl-list">
          <li class="tpl-row tpl-row-default">
            <div class="tpl-main">
              <div class="tpl-name">
                系统默认流程
                <span class="opt-usage">系统内置</span>
              </div>
              <div class="tpl-desc">未选择流程模板的案件按此阶段序列流转，不可编辑或删除。</div>
              <div class="tpl-stages">
                <span v-for="(stage, index) in systemStages" :key="stage" class="tpl-stage">
                  <template v-if="index">{{ index }} → </template>
                  {{ stage }}
                </span>
              </div>
            </div>
          </li>
          <li v-for="tpl in templates" :key="tpl.id" class="tpl-row">
            <div class="tpl-main">
              <div class="tpl-name">
                {{ tpl.name }}
                <span class="opt-usage" :class="{ used: tpl.usage_count > 0 }">
                  {{ tpl.usage_count > 0 ? `${tpl.usage_count} 件在用` : "未被使用" }}
                </span>
              </div>
              <div v-if="tpl.description" class="tpl-desc">{{ tpl.description }}</div>
              <div class="tpl-stages">
                <span v-for="(stage, index) in tpl.stages" :key="stage" class="tpl-stage">
                  <template v-if="index">{{ index }} → </template>
                  {{ stage }}
                </span>
              </div>
            </div>
            <div class="tpl-actions">
              <button class="btn btn-ghost btn-small" type="button" @click="openTemplateDialog(tpl)">
                编辑
              </button>
              <button
                class="btn btn-danger-ghost btn-small"
                type="button"
                :disabled="tpl.usage_count > 0"
                :title="tpl.usage_count > 0 ? '仍被案件使用，无法删除' : '删除模板'"
                @click="removeTemplate(tpl)"
              >
                删除
              </button>
            </div>
          </li>
          <li v-if="!templates.length" class="opt-empty">暂无模板，点击「新建模板」创建。</li>
        </ul>
      </section>

      <!-- 年费预警规则 -->
      <section class="card fee-card">
        <div class="card-head">
          <div>
            <h2 class="card-title">年费预警规则</h2>
            <p class="card-subtitle">
              控制概览与期限页的年费提醒口径：提前天数、紧急阈值与逾期项处理。
            </p>
          </div>
          <el-switch v-model="feeForm.enabled" size="small" />
        </div>

        <div class="fee-grid">
          <label class="fee-field">
            <span class="fee-label">提前预警天数</span>
            <el-input-number v-model="feeForm.warning_days" :min="1" :max="365" size="small" />
            <span class="fee-desc">距离缴费截止还剩多少天时开始提醒</span>
          </label>
          <label class="fee-field">
            <span class="fee-label">紧急提醒阈值（天）</span>
            <el-input-number v-model="feeForm.urgent_days" :min="1" :max="90" size="small" />
            <span class="fee-desc">剩余天数低于该值时标记为紧急，需小于提前预警天数</span>
          </label>
          <div class="fee-field">
            <span class="fee-label">提醒渠道</span>
            <span class="fee-desc">
              年费预警随「期限临期/逾期」事件，通过系统设置页底部的「群机器人提醒」渠道推送。
            </span>
          </div>
          <div class="fee-field">
            <span class="fee-label">逾期项处理</span>
            <el-switch
              v-model="feeForm.include_overdue"
              size="small"
              active-text="在提醒中显示已逾期项"
            />
            <span class="fee-desc">关闭后概览仅展示未逾期与临期年费</span>
          </div>
        </div>

        <div class="card-actions">
          <button
            class="btn btn-primary btn-small"
            type="button"
            :disabled="feeSaving || !feeDirty"
            @click="saveFee"
          >
            {{ feeSaving ? "保存中…" : "保存预警规则" }}
          </button>
          <button class="btn btn-ghost btn-small" type="button" :disabled="feeSaving" @click="resetFee">
            还原
          </button>
        </div>
      </section>

      <!-- 工作流与权限 -->
      <section class="card policy-card">
        <div class="card-head">
          <div>
            <h2 class="card-title">工作流与权限</h2>
            <p class="card-subtitle">
              指定可变更案件阶段与法律状态的专利管理员，配置流转规则与归档状态映射；后端会强校验权限。
            </p>
          </div>
          <span class="tag tag-beige">{{ policyForm.admins.length || "不限制" }}</span>
        </div>

        <div class="policy-grid">
          <div class="policy-field">
            <span class="policy-label">专利管理员名单</span>
            <div class="policy-readonly">
              <span v-if="policyForm.admins.length" class="readonly-tags">
                <span v-for="name in policyForm.admins" :key="name" class="readonly-tag">{{ name }}</span>
              </span>
              <span v-else class="muted">未设置（不限制）</span>
              <router-link class="btn btn-ghost btn-tiny" to="/team">
                前往人员管理
                <AppIcon name="arrow-right" :size="12" />
              </router-link>
            </div>
            <span class="policy-desc">
              由成员的系统角色自动推导，请到「人员管理」页调整。当前操作员会跟随登录用户同步，无需单独设置。
            </span>
          </div>
        </div>

        <div class="policy-switches">
          <label class="policy-switch">
            <span>
              <strong>允许阶段回退</strong>
              <em>关闭后管理员不能把案件退回上一阶段</em>
            </span>
            <el-switch v-model="policyForm.allow_back" size="small" />
          </label>
          <label class="policy-switch">
            <span>
              <strong>变更必须填写说明</strong>
              <em>开启后每次状态流转都要求填写变更说明</em>
            </span>
            <el-switch v-model="policyForm.require_note" size="small" />
          </label>
          <label class="policy-switch">
            <span>
              <strong>变更必须填写说明</strong>
              <em>开启后每次状态流转都要求填写变更说明</em>
            </span>
            <el-switch v-model="policyForm.require_note" size="small" />
          </label>
        </div>

        <div class="policy-map">
          <h3 class="policy-map-title">流程阶段 → 法律状态映射</h3>
          <p class="policy-map-desc">
            法律状态不再手动指定，统一由案件所处的流程阶段自动推导。调整映射后点击「按映射校准全部案件」即可回填存量数据。
          </p>
          <div class="policy-map-grid">
            <div v-for="stage in policyStages" :key="stage" class="policy-map-row">
              <span class="policy-map-stage">{{ stage }}</span>
              <AppIcon name="arrow-right" :size="13" class="policy-map-arrow" />
              <el-select
                v-model="policyForm.stage_status_map[stage]"
                placeholder="未配置（保持原状态）"
                size="small"
                clearable
              >
                <el-option
                  v-for="status in legalStatusOptions"
                  :key="status"
                  :label="status"
                  :value="status"
                />
              </el-select>
            </div>
          </div>
        </div>

        <div class="card-actions">
          <button
            class="btn btn-primary btn-small"
            type="button"
            :disabled="policySaving || !policyDirty"
            @click="savePolicy"
          >
            {{ policySaving ? "保存中…" : "保存工作流规则" }}
          </button>
          <button
            class="btn btn-ghost btn-small"
            type="button"
            :disabled="policySaving"
            @click="resetPolicy"
          >
            还原
          </button>
          <button
            class="btn btn-soft btn-small"
            type="button"
            :disabled="policySyncing"
            @click="syncLegalStatus"
          >
            {{ policySyncing ? "校准中…" : "按映射校准全部案件" }}
          </button>
        </div>
      </section>

      <!-- 消息通知：企业微信 / 钉钉群机器人 -->
      <NotifySettingsPanel />
    </template>

    <!-- 流程模板编辑对话框 -->
    <el-dialog
      v-model="tplDialogVisible"
      :title="tplEditingId ? '编辑流程模板' : '新建流程模板'"
      width="560px"
      :close-on-click-modal="false"
      append-to-body
    >
      <div class="tpl-form">
        <div class="field">
          <label>模板名称</label>
          <el-input v-model="tplForm.name" placeholder="例如：PCT 国际申请流程" maxlength="64" />
        </div>
        <div class="field">
          <label>模板说明</label>
          <el-input
            v-model="tplForm.description"
            placeholder="适用范围或说明（可选）"
            maxlength="256"
          />
        </div>
        <div class="field">
          <label>阶段序列（按顺序排列）</label>
          <ul class="tpl-edit-list">
            <li
              v-for="(stage, index) in tplForm.stages"
              :key="stage"
              class="tpl-edit-row"
              :class="{
                dragging: dragIndex === index,
                'drop-target': dragOverIndex === index && dragIndex !== index,
              }"
              draggable="true"
              @dragstart="onStageDragStart(index, $event)"
              @dragover.prevent="onStageDragOver(index)"
              @drop.prevent="onStageDrop(index)"
              @dragend="onStageDragEnd"
            >
              <span class="opt-index">{{ index + 1 }}</span>
              <span class="drag-handle" aria-hidden="true">⋮⋮</span>
              <span class="tpl-edit-name">{{ stage }}</span>
              <span class="tpl-edit-move">
                <button
                  class="icon-action"
                  type="button"
                  :disabled="index === 0"
                  title="上移"
                  @click="moveTplStage(index, -1)"
                >
                  <AppIcon name="chevron-down" :size="13" class="flip" />
                </button>
                <button
                  class="icon-action"
                  type="button"
                  :disabled="index === tplForm.stages.length - 1"
                  title="下移"
                  @click="moveTplStage(index, 1)"
                >
                  <AppIcon name="chevron-down" :size="13" />
                </button>
              </span>
              <button class="icon-action" type="button" title="移除阶段" @click="removeTplStage(index)">
                <AppIcon name="close" :size="13" />
              </button>
            </li>
            <li v-if="!tplForm.stages.length" class="opt-empty">尚未选择任何阶段。</li>
          </ul>
          <el-select
            v-model="tplStageDraft"
            class="tpl-add-select"
            placeholder="选择或输入自定义阶段名"
            size="small"
            filterable
            allow-create
            default-first-option
          >
            <el-option
              v-for="name in addableStages"
              :key="name"
              :label="name"
              :value="name"
            />
          </el-select>
          <button
            class="btn btn-soft btn-small"
            type="button"
            :disabled="!tplStageDraft"
            @click="appendTplStage"
          >
            追加阶段
          </button>
          <p class="tpl-add-hint">可从系统阶段中选择，也可直接输入新的阶段名后追加。</p>
        </div>
      </div>
      <template #footer>
        <span class="dialog-footer">
          <button class="btn btn-ghost" type="button" @click="tplDialogVisible = false">
            取消
          </button>
          <button
            class="btn btn-primary"
            type="button"
            :disabled="tplSaving || !tplForm.name.trim() || !tplForm.stages.length"
            @click="saveTemplate"
          >
            {{ tplSaving ? "保存中…" : "保存模板" }}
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
import NotifySettingsPanel from "@/components/NotifySettingsPanel.vue";
import { api } from "@/api/client";
import { useSettingsStore } from "@/stores/settings";
import type {
  DictGroup,
  DictOption,
  SystemSettings,
  WorkflowPolicy,
  WorkflowTemplate,
} from "@/types/system";

const PROTECTED_STAGES = ["已授权", "已驳回", "已失效"];
const FALLBACK_COLOR = "#2e5b45";

interface EditableRow {
  key: string;
  id: number | null;
  name: string;
  color: string;
  hint: string;
  enabled: boolean;
  usage_count: number;
}

const settingsStore = useSettingsStore();
const settings = ref<SystemSettings | null>(null);
const loading = ref(true);
const error = ref(false);

const dictTabs = [
  { key: "ip_type" as DictGroup, label: "产权类别" },
  { key: "legal_status" as DictGroup, label: "法律状态" },
];
const dictTab = ref<DictGroup>("ip_type");
const dictRows = ref<EditableRow[]>([]);
const dictSaving = ref(false);

const stageRows = ref<EditableRow[]>([]);
const stageSaving = ref(false);

const feeForm = reactive({
  enabled: true,
  warning_days: 30,
  urgent_days: 7,
  include_overdue: true,
  notify_email: "",
});
const feeSaving = ref(false);

// 工作流与权限
const teamNames = ref<string[]>([]);
const policySaving = ref(false);
const policySyncing = ref(false);
const policyForm = reactive({
  admins: [] as string[],
  allow_back: true,
  require_note: false,
  stage_status_map: {} as Record<string, string>,
});

/** 映射配置覆盖全部阶段（含归档阶段） */
const policyStages = computed(() =>
  (settings.value?.dicts.stage ?? []).map((item) => item.name),
);

const legalStatusOptions = computed(() =>
  (settings.value?.dicts.legal_status ?? [])
    .filter((item) => item.enabled)
    .map((item) => item.name),
);
function policySnapshot(): WorkflowPolicy {
  const policy = settings.value?.workflow_policy;
  return {
    admins: [...(policy?.admins ?? [])],
    allow_back: policy?.allow_back ?? true,
    require_note: policy?.require_note ?? false,
    stage_status_map: { ...(policy?.stage_status_map ?? {}) },
  };
}

function policyComparable(value: WorkflowPolicy) {
  return JSON.stringify({
    admins: [...value.admins].map((item) => item.trim()).filter(Boolean).sort(),
    allow_back: value.allow_back,
    require_note: value.require_note,
    map: policyStages.value.map((stage) => value.stage_status_map[stage] || ""),
  });
}

const policyDirty = computed(
  () =>
    policyComparable({
      ...policyForm,
      admins: [...policyForm.admins],
      stage_status_map: { ...policyForm.stage_status_map },
    }) !== policyComparable(policySnapshot()),
);

function resetPolicy() {
  const snapshot = policySnapshot();
  policyForm.admins = [...snapshot.admins];
  policyForm.allow_back = snapshot.allow_back;
  policyForm.require_note = snapshot.require_note;
  policyForm.stage_status_map = { ...snapshot.stage_status_map };
}

async function loadTeamNames() {
  try {
    const team = await api.team();
    teamNames.value = team.members.map((member) => member.name).filter(Boolean);
  } catch {
    teamNames.value = [];
  }
}

async function savePolicy() {
  const admins = [...new Set(policyForm.admins.map((item) => item.trim()).filter(Boolean))];
  const statusMap: Record<string, string> = {};
  for (const stage of policyStages.value) {
    const value = (policyForm.stage_status_map[stage] || "").trim();
    if (value) statusMap[stage] = value;
  }
  policySaving.value = true;
  try {
    const saved = await api.updateWorkflowPolicy({
      admins,
      allow_back: policyForm.allow_back,
      require_note: policyForm.require_note,
      stage_status_map: statusMap,
    });
    if (settings.value) settings.value.workflow_policy = saved;
    resetPolicy();
    await settingsStore.load(true);
    ElMessage.success("工作流与权限规则已保存");
  } catch (exc) {
    ElMessage.error(exc instanceof Error ? exc.message : "保存失败");
  } finally {
    policySaving.value = false;
  }
}

/** 按当前「阶段 → 法律状态」映射回填全部案件 */
async function syncLegalStatus() {
  policySyncing.value = true;
  try {
    const result = await api.syncLegalStatus();
    const extra = result.unmapped_stages.length
      ? `；未配置映射的阶段：${result.unmapped_stages.join("、")}`
      : "";
    ElMessage.success(`已按阶段校准 ${result.updated} 件案件的法律状态${extra}`);
  } catch (exc) {
    ElMessage.error(exc instanceof Error ? exc.message : "校准失败");
  } finally {
    policySyncing.value = false;
  }
}

// 流程模板
const templates = computed<WorkflowTemplate[]>(() => settings.value?.templates ?? []);
const systemStages = computed(() =>
  (settings.value?.dicts.stage ?? []).map((item) => item.name),
);
const tplDialogVisible = ref(false);
const tplEditingId = ref<number | null>(null);
const tplSaving = ref(false);
const tplStageDraft = ref("");
const tplForm = reactive({
  name: "",
  description: "",
  stages: [] as string[],
});

const addableStages = computed(() => {
  const all = (settings.value?.dicts.stage ?? []).map((item) => item.name);
  return all.filter((name) => !tplForm.stages.includes(name));
});

let rowSeq = 0;

function toEditable(item: DictOption): EditableRow {
  rowSeq += 1;
  return {
    key: `row-${rowSeq}`,
    id: item.id,
    name: item.name,
    color: item.color || "",
    hint: item.hint || "",
    enabled: item.enabled,
    usage_count: item.usage_count,
  };
}

function snapshot(group: DictGroup): EditableRow[] {
  const items = settings.value?.dicts[group] ?? [];
  return items.map(toEditable);
}

function sameRows(a: EditableRow[], b: EditableRow[]): boolean {
  if (a.length !== b.length) return false;
  return a.every((row, index) => {
    const other = b[index];
    return (
      row.id === other.id &&
      row.name === other.name &&
      row.color === other.color &&
      row.hint === other.hint &&
      row.enabled === other.enabled
    );
  });
}

const dictSnapshot = computed(() => snapshot(dictTab.value));
const dictDirty = computed(() => !sameRows(dictRows.value, dictSnapshot.value));

const stageSnapshot = computed(() => snapshot("stage"));
const stageDirty = computed(() => !sameRows(stageRows.value, stageSnapshot.value));

const feeSnapshot = computed(() => ({
  enabled: settings.value?.annual_fee.enabled ?? true,
  warning_days: settings.value?.annual_fee.warning_days ?? 30,
  urgent_days: settings.value?.annual_fee.urgent_days ?? 7,
  include_overdue: settings.value?.annual_fee.include_overdue ?? true,
  notify_email: settings.value?.annual_fee.notify_email ?? "",
}));
const feeDirty = computed(() => {
  const snap = feeSnapshot.value;
  return (
    feeForm.enabled !== snap.enabled ||
    feeForm.warning_days !== snap.warning_days ||
    feeForm.urgent_days !== snap.urgent_days ||
    feeForm.include_overdue !== snap.include_overdue ||
    feeForm.notify_email !== snap.notify_email
  );
});

function switchDictTab(group: DictGroup) {
  if (dictDirty.value) {
    ElMessage.warning("当前分组有未保存的修改，请先保存或还原");
    return;
  }
  dictTab.value = group;
  resetDict();
}

function resetDict() {
  dictRows.value = snapshot(dictTab.value);
}

function resetStages() {
  stageRows.value = snapshot("stage");
}

function resetFee() {
  const snap = feeSnapshot.value;
  feeForm.enabled = snap.enabled;
  feeForm.warning_days = snap.warning_days;
  feeForm.urgent_days = snap.urgent_days;
  feeForm.include_overdue = snap.include_overdue;
  feeForm.notify_email = snap.notify_email;
}

function addDictRow() {
  rowSeq += 1;
  dictRows.value.push({
    key: `row-${rowSeq}`,
    id: null,
    name: "",
    color: FALLBACK_COLOR,
    hint: "",
    enabled: true,
    usage_count: 0,
  });
}

function addStageRow() {
  rowSeq += 1;
  stageRows.value.push({
    key: `row-${rowSeq}`,
    id: null,
    name: "",
    color: "",
    hint: "",
    enabled: true,
    usage_count: 0,
  });
}

function removeDictRow(index: number) {
  dictRows.value.splice(index, 1);
}

function removeStageRow(index: number) {
  stageRows.value.splice(index, 1);
}

function isProtectedStage(name: string): boolean {
  return PROTECTED_STAGES.includes(name);
}

function moveStage(index: number, delta: number) {
  const target = index + delta;
  if (target < 0 || target >= stageRows.value.length) return;
  const rows = stageRows.value;
  [rows[index], rows[target]] = [rows[target], rows[index]];
}

function payloadOf(rows: EditableRow[]) {
  return rows.map((row) => ({
    id: row.id,
    name: row.name.trim(),
    color: row.color || "",
    hint: row.hint.trim(),
    enabled: row.enabled,
  }));
}

function validateRows(rows: EditableRow[]): string {
  const names = rows.map((row) => row.name.trim());
  if (names.some((name) => !name)) return "选项名称不能为空";
  if (new Set(names).size !== names.length) return "选项名称不能重复";
  return "";
}

async function saveDict() {
  const message = validateRows(dictRows.value);
  if (message) {
    ElMessage.warning(message);
    return;
  }
  dictSaving.value = true;
  try {
    const result = await api.updateDict(dictTab.value, payloadOf(dictRows.value));
    if (settings.value) {
      settings.value.dicts[dictTab.value] = result.items;
    }
    dictRows.value = result.items.map(toEditable);
    await settingsStore.load(true);
    ElMessage.success("字段字典已保存");
  } catch (exc) {
    ElMessage.error(exc instanceof Error ? exc.message : "保存失败");
  } finally {
    dictSaving.value = false;
  }
}

async function saveStages() {
  const message = validateRows(stageRows.value);
  if (message) {
    ElMessage.warning(message);
    return;
  }
  stageSaving.value = true;
  try {
    const result = await api.updateDict("stage", payloadOf(stageRows.value));
    if (settings.value) {
      settings.value.dicts.stage = result.items;
    }
    stageRows.value = result.items.map(toEditable);
    await settingsStore.load(true);
    ElMessage.success("流程阶段已保存");
  } catch (exc) {
    ElMessage.error(exc instanceof Error ? exc.message : "保存失败");
  } finally {
    stageSaving.value = false;
  }
}

async function saveFee() {
  if (feeForm.urgent_days >= feeForm.warning_days) {
    ElMessage.warning("紧急提醒阈值必须小于提前预警天数");
    return;
  }
  feeSaving.value = true;
  try {
    const rule = await api.updateAnnualFee({ ...feeForm });
    if (settings.value) {
      settings.value.annual_fee = rule;
    }
    resetFee();
    await settingsStore.load(true);
    ElMessage.success("年费预警规则已保存");
  } catch (exc) {
    ElMessage.error(exc instanceof Error ? exc.message : "保存失败");
  } finally {
    feeSaving.value = false;
  }
}

async function load() {
  loading.value = true;
  error.value = false;
  try {
    const data = await api.settings();
    settings.value = data;
    dictRows.value = snapshot("ip_type");
    stageRows.value = snapshot("stage");
    const rule = data.annual_fee;
    feeForm.enabled = rule.enabled;
    feeForm.warning_days = rule.warning_days;
    feeForm.urgent_days = rule.urgent_days;
    feeForm.include_overdue = rule.include_overdue;
    feeForm.notify_email = rule.notify_email;
    resetPolicy();
    void loadTeamNames();
  } catch {
    settings.value = null;
    error.value = true;
  } finally {
    loading.value = false;
  }
}

// ---------------------------------------------------------------------------
// 流程模板
// ---------------------------------------------------------------------------

function openTemplateDialog(tpl?: WorkflowTemplate) {
  tplEditingId.value = tpl?.id ?? null;
  tplForm.name = tpl?.name ?? "";
  tplForm.description = tpl?.description ?? "";
  tplForm.stages = tpl ? [...(tpl.stages ?? [])] : [...systemStages.value];
  tplStageDraft.value = "";
  tplDialogVisible.value = true;
}

function appendTplStage() {
  const name = tplStageDraft.value.trim();
  if (!name) return;
  if (!tplForm.stages.includes(name)) tplForm.stages.push(name);
  tplStageDraft.value = "";
}

function removeTplStage(index: number) {
  tplForm.stages.splice(index, 1);
}

function moveTplStage(index: number, delta: number) {
  const target = index + delta;
  if (target < 0 || target >= tplForm.stages.length) return;
  const stages = tplForm.stages;
  [stages[index], stages[target]] = [stages[target], stages[index]];
}

const dragIndex = ref<number | null>(null);
const dragOverIndex = ref<number | null>(null);

function onStageDragStart(index: number, event: DragEvent) {
  dragIndex.value = index;
  dragOverIndex.value = index;
  if (event.dataTransfer) {
    event.dataTransfer.effectAllowed = "move";
    event.dataTransfer.setData("text/plain", String(index));
  }
}

function onStageDragOver(index: number) {
  if (dragIndex.value === null) return;
  dragOverIndex.value = index;
}

function onStageDrop(index: number) {
  const from = dragIndex.value;
  if (from !== null && from !== index) {
    const [moved] = tplForm.stages.splice(from, 1);
    tplForm.stages.splice(index, 0, moved);
  }
  onStageDragEnd();
}

function onStageDragEnd() {
  dragIndex.value = null;
  dragOverIndex.value = null;
}

async function saveTemplate() {
  if (!tplForm.name.trim()) {
    ElMessage.warning("请填写模板名称");
    return;
  }
  if (!tplForm.stages.length) {
    ElMessage.warning("请至少追加一个阶段");
    return;
  }
  tplSaving.value = true;
  const payload = {
    name: tplForm.name.trim(),
    description: tplForm.description.trim(),
    stages: [...tplForm.stages],
  };
  try {
    if (tplEditingId.value) {
      await api.updateTemplate(tplEditingId.value, payload);
      ElMessage.success("模板已更新");
    } else {
      await api.createTemplate(payload);
      ElMessage.success("模板已创建");
    }
    tplDialogVisible.value = false;
    await reloadSettings();
  } catch (exc) {
    ElMessage.error(exc instanceof Error ? exc.message : "保存失败");
  } finally {
    tplSaving.value = false;
  }
}

async function removeTemplate(tpl: WorkflowTemplate) {
  try {
    await ElMessageBox.confirm(`确认删除模板「${tpl.name}」？`, "删除确认", {
      confirmButtonText: "删除",
      cancelButtonText: "取消",
      type: "warning",
    });
  } catch {
    return;
  }
  try {
    await api.deleteTemplate(tpl.id);
    ElMessage.success("模板已删除");
    await reloadSettings();
  } catch (exc) {
    ElMessage.error(exc instanceof Error ? exc.message : "删除失败");
  }
}

async function reloadSettings() {
  const data = await api.settings();
  settings.value = data;
  dictRows.value = snapshot(dictTab.value);
  stageRows.value = snapshot("stage");
  void settingsStore.load(true);
}

onMounted(() => {
  void load();
  void settingsStore.load();
});
</script>

<style scoped>
.state-panel {
  display: flex;
  min-height: 220px;
  align-items: center;
  justify-content: center;
  gap: 14px;
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--surface);
  color: var(--muted-strong);
  font-size: var(--fs-sm);
}

.seg-tabs {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 3px;
  max-width: 240px;
  margin-bottom: 14px;
  padding: 3px;
  border-radius: 10px;
  background: var(--surface-soft);
}

.seg-tab {
  padding: 6px 4px;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  cursor: pointer;
  transition: background 0.16s ease, color 0.16s ease, box-shadow 0.16s ease;
}

.seg-tab:hover {
  color: var(--ink);
}

.seg-tab.active {
  background: var(--surface);
  color: var(--primary);
  font-weight: 600;
  box-shadow: 0 1px 3px rgba(46, 91, 69, 0.14);
}

.row-toolbar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  margin-bottom: 10px;
}

.row-note {
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.opt-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.opt-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 10px;
  border-radius: 10px;
  background: var(--surface-soft);
}

.opt-row:hover {
  background: #f1f3ee;
}

.opt-index {
  flex: 0 0 20px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  font-variant-numeric: tabular-nums;
  text-align: center;
}

.opt-name {
  flex: 1 1 160px;
  max-width: 260px;
}

.stage-hint {
  flex: 1 1 200px;
}

.stage-move {
  display: flex;
  flex: 0 0 auto;
  gap: 2px;
}

.stage-move .icon-action:first-child {
  transform: none;
}

.icon-action {
  display: grid;
  flex: 0 0 30px;
  width: 30px;
  height: 30px;
  align-items: center;
  justify-content: center;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: var(--muted-strong);
  cursor: pointer;
  place-items: center;
  transition: background 0.14s ease, color 0.14s ease;
}

.icon-action:hover:not(:disabled) {
  background: #ecece6;
  color: var(--ink-2);
}

.icon-action:disabled {
  color: #c3c6bf;
  cursor: not-allowed;
}

.icon-action .flip {
  transform: rotate(180deg);
}

.opt-usage {
  flex: 0 0 auto;
  min-width: 76px;
  padding: 3px 8px;
  border-radius: 999px;
  background: var(--gray);
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  text-align: center;
  white-space: nowrap;
}

.opt-usage.used {
  background: var(--primary-soft);
  color: var(--primary);
}

.opt-empty {
  padding: 22px 0;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  text-align: center;
}

.card-actions {
  display: flex;
  gap: 10px;
  margin-top: 16px;
  padding-top: 14px;
  border-top: 1px solid var(--line);
}

/* 流程模板 */
.tpl-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.tpl-row {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 14px;
  padding: 12px 14px;
  border-radius: 10px;
  background: var(--surface-soft);
}

.tpl-main {
  flex: 1;
  min-width: 0;
}

.tpl-name {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  color: var(--ink);
  font-size: var(--fs-sm);
  font-weight: 600;
}

.tpl-desc {
  margin-top: 4px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  line-height: 1.5;
}

.tpl-stages {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 0;
  margin-top: 8px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  line-height: 1.7;
}

.tpl-stage {
  white-space: nowrap;
}

.tpl-actions {
  display: flex;
  flex: 0 0 auto;
  gap: 8px;
}

.tpl-row-default {
  background: var(--surface, #fbfcfa);
  border: 1px dashed var(--line);
}

.tpl-add-hint {
  margin: 8px 0 0;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  line-height: 1.5;
}

/* 模板对话框 */
.tpl-form .field {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-bottom: 16px;
}

.tpl-form .field > label {
  color: var(--ink-2);
  font-size: var(--fs-xs);
  font-weight: 600;
}

.tpl-edit-list {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.tpl-edit-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 7px 10px;
  border-radius: 8px;
  background: var(--surface-soft);
  cursor: grab;
  transition: box-shadow 0.15s ease, opacity 0.15s ease;
}

.tpl-edit-row.dragging {
  opacity: 0.45;
}

.tpl-edit-row.drop-target {
  box-shadow: inset 0 2px 0 var(--primary);
}

.drag-handle {
  color: var(--muted);
  font-size: 12px;
  line-height: 1;
  letter-spacing: -2px;
  cursor: grab;
  user-select: none;
}

.tpl-edit-name {
  flex: 1;
  font-size: var(--fs-xs);
}

.tpl-edit-move {
  display: flex;
  gap: 2px;
}

.tpl-add-select {
  width: 220px;
  margin-right: 10px;
}

.dialog-footer {
  display: flex;
  gap: 10px;
}

/* 工作流与权限 */
.policy-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 18px;
  margin-top: 18px;
}

.policy-field {
  display: flex;
  flex-direction: column;
  gap: 8px;
  min-width: 0;
}

.policy-field :deep(.el-select) {
  width: 100%;
}

.policy-label {
  color: var(--ink-2);
  font-size: var(--fs-xs);
  font-weight: 600;
}

.policy-desc {
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  line-height: 1.6;
}

.policy-readonly {
  display: flex;
  align-items: center;
  min-height: 32px;
  padding: 5px 10px;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: var(--surface-soft);
  color: var(--ink);
  font-size: var(--fs-xs);
}

.policy-readonly strong {
  font-weight: 600;
}

.readonly-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
}

.readonly-tag {
  padding: 2px 8px;
  border-radius: 9px;
  background: var(--primary-soft);
  color: var(--primary);
  font-size: var(--fs-xs);
}
.btn-tiny {
  margin-left: auto;
  padding: 3px 9px;
  font-size: 12px;
  line-height: 1.3;
  flex-shrink: 0;
}

.policy-switches {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
  margin-top: 20px;
}

.policy-switch {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 12px 14px;
  border: 1px solid var(--line);
  border-radius: 11px;
  background: var(--surface-soft);
  cursor: pointer;
}

.policy-switch strong {
  display: block;
  color: var(--ink);
  font-size: var(--fs-xs);
  font-weight: 600;
}

.policy-switch em {
  display: block;
  margin-top: 4px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  font-style: normal;
  line-height: 1.5;
}

.policy-map {
  margin-top: 20px;
  padding: 16px;
  border: 1px dashed var(--line);
  border-radius: 12px;
  background: var(--surface-soft);
}

.policy-map-title {
  margin: 0 0 12px;
  font-size: var(--fs-xs);
  font-weight: 700;
}

.policy-map-desc {
  margin: -6px 0 12px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  line-height: 1.6;
}

.policy-map-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}

.policy-map-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.policy-map-stage {
  color: var(--ink-2);
  font-size: var(--fs-xs);
  font-weight: 600;
  white-space: nowrap;
}

.policy-map-arrow {
  flex-shrink: 0;
  color: var(--muted-strong);
}

.policy-map-row :deep(.el-select) {
  flex: 1;
  min-width: 0;
}

/* 年费规则 */
.fee-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px 20px;
}

.fee-field {
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.fee-label {
  color: var(--ink-2);
  font-size: var(--fs-xs);
  font-weight: 600;
}

.fee-desc {
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  line-height: 1.5;
}

.fee-card :deep(.el-switch__label) {
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

@media (max-width: 900px) {
  .fee-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .policy-grid,
  .policy-switches,
  .policy-map-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

@media (max-width: 620px) {
  .opt-row {
    flex-wrap: wrap;
  }

  .opt-name,
  .stage-hint {
    flex: 1 1 100%;
    max-width: none;
  }

  .opt-usage {
    order: 5;
  }
}
</style>
