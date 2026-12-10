<template>
  <div class="page">
    <section class="page-head">
      <div>
        <h1 class="page-title">专利案件</h1>
        <p class="page-subtitle">从创意交底到申请提交，集中管理每一份专利文件。</p>
      </div>
      <div class="head-actions">
        <router-link v-if="session.isAdmin" class="btn btn-ghost" to="/assets/import">
          <AppIcon name="upload" :size="15" />
          导入数据
        </router-link>
        <button class="btn btn-ghost" type="button" @click="openExport">
          <AppIcon name="download" :size="15" />
          导出列表
        </button>
        <router-link v-if="session.isAdmin" class="btn btn-primary" to="/assets/new">
          <AppIcon name="plus" :size="15" />
          新建专利案件
        </router-link>
      </div>
    </section>

    <section class="card">
      <div class="filter-block">
        <div class="filter-row">
          <el-input
            v-model="filters.search"
            class="filter-search"
            placeholder="搜索名称 / 编号 / 发明人"
            clearable
          >
            <template #prefix>
              <AppIcon name="search" :size="15" />
            </template>
          </el-input>

          <el-select v-model="filters.ip_type" placeholder="全部类型" clearable>
            <el-option v-for="item in options.types" :key="item" :label="item" :value="item" />
          </el-select>
          <el-select v-model="filters.stage" placeholder="全部阶段" clearable>
            <el-option v-for="item in options.stages" :key="item" :label="item" :value="item" />
            <el-option
              label="已归档"
              :value="ARCHIVED_STAGE_FILTER"
              :style="{ position: 'relative', color: 'var(--primary)' }"
            >
              <span
                :style="{
                  position: 'absolute',
                  top: '0',
                  left: '7.5%',
                  width: '85%',
                  height: '1px',
                  background: 'var(--line)',
                }"
              ></span>
              <span>已归档</span>
            </el-option>
          </el-select>
          <el-cascader
            ref="companyCascaderRef"
            v-model="companyCascade"
            class="filter-company"
            :options="companyOptions"
            :props="{ checkStrictly: true, emitPath: true, expandTrigger: 'hover' }"
            :show-all-levels="false"
            placeholder="全部公司"
            popper-class="company-cascader-popper"
            clearable
            @change="onCompanyChange"
          />
          <el-select v-model="filters.agency" placeholder="全部代理公司" clearable>
            <el-option v-for="item in options.agencies" :key="item" :label="item" :value="item" />
          </el-select>
          <el-select v-model="filters.owner" placeholder="全部负责人" clearable>
            <el-option v-for="item in options.owners" :key="item" :label="item" :value="item" />
          </el-select>

          <div class="filter-tail">
            <button v-if="hasFilters" class="btn btn-ghost filter-reset" type="button" @click="reset">
              <span class="reset-icon">↺</span>
              重置
            </button>
            <button
              v-if="session.isAdmin"
              class="btn filter-batch"
              :class="{ 'is-on': selectMode }"
              type="button"
              :aria-pressed="selectMode"
              @click="toggleSelectMode"
            >
              <AppIcon :name="selectMode ? 'close' : 'checkbox'" :size="15" />
              {{ selectMode ? "退出批量" : "批量处理" }}
            </button>
          </div>
        </div>

        <p v-if="hasFilters" class="filter-hint">
          已筛选 {{ activeCount }} 项 · 共 {{ total }} 件
        </p>
      </div>

      <transition name="batch-fade" @before-leave="onBarBeforeLeave" @after-leave="onBarAfterLeave">
        <div v-if="selectMode" class="batch-bar">
          <span class="batch-count">
            <AppIcon name="check" :size="14" />
            <template v-if="selectedIds.length">
              已选 <strong>{{ selectedIds.length }}</strong> 件案件
            </template>
            <template v-else-if="items.length">勾选行首方框，或全选本页 {{ items.length }} 件</template>
            <template v-else>当前没有可选择的案件</template>
          </span>
          <div class="batch-actions">
            <button class="btn btn-soft btn-small" type="button" :disabled="!canBatch" @click="openBatch('advance')">
              批量推进
            </button>
            <button class="btn btn-ghost btn-small" type="button" :disabled="!canBatch" @click="openBatch('set_stage')">
              指定阶段
            </button>
            <button class="btn btn-ghost btn-small" type="button" :disabled="!canBatch" @click="openBatch('set_type')">
              指定类型
            </button>
            <button class="btn btn-ghost btn-small danger" type="button" :disabled="!canBatch" @click="batchDelete">
              批量删除
            </button>
          </div>
          <div class="batch-tail">
            <button
              v-if="selectedIds.length"
              class="btn btn-ghost btn-small batch-clear"
              type="button"
              @click="selectedIds = []"
            >
              清空选择
            </button>
            <span v-if="!isAdmin" class="batch-no-perm">当前操作员无管理员权限</span>
          </div>
        </div>
      </transition>

      <div class="table-wrap">
        <table class="data-table">
          <colgroup>
            <col v-if="selectMode" class="col-check" />
            <col class="col-name" />
            <col class="col-no" />
            <col class="col-type" />
            <col class="col-inventor" />
            <col class="col-company" />
            <col class="col-agency" />
            <col class="col-owner" />
            <col class="col-date" />
            <col class="col-stage" />
            <col class="col-fee" />
            <col class="col-op" />
          </colgroup>
          <thead>
            <tr>
              <th v-if="selectMode" class="check-col">
                <input
                  type="checkbox"
                  class="row-check"
                  :checked="allPageSelected"
                  :indeterminate.prop="somePageSelected"
                  aria-label="全选本页"
                  @change="toggleSelectPage"
                />
              </th>
              <th>专利名称</th>
              <th>专利号</th>
              <th class="type-col">申请类型</th>
              <th>发明人</th>
              <th class="company-col">公司</th>
              <th class="agency-col">代理公司</th>
              <th class="owner-col">负责人</th>
              <th>申请日</th>
              <th>案件阶段</th>
              <th>年费</th>
              <th class="op-col">操作</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="item in items"
              :key="item.id"
              class="row"
              :class="{ selected: selectedIds.includes(item.id) }"
            >
              <td v-if="selectMode" class="check-col">
                <input
                  type="checkbox"
                  class="row-check"
                  :checked="selectedIds.includes(item.id)"
                  :aria-label="`选择 ${item.name}`"
                  @change="toggleSelect(item.id)"
                />
              </td>
              <td class="name-col">
                <button class="case-link" type="button" @click="open(item.id)">
                  <el-tooltip
                    :content="item.name"
                    :disabled="!nameOverflow[item.id]"
                    placement="bottom-end"
                    popper-class="case-name-popper"
                    :show-after="120"
                  >
                    <span class="case-name" :ref="(el) => setCaseName(item.id, el)">{{ item.name }}</span>
                  </el-tooltip>
                  <span class="case-meta mono">{{ item.case_no }}</span>
                </button>
              </td>
              <td :title="item.application_no || item.grant_no || ''">
                {{ item.application_no || item.grant_no || "—" }}
              </td>
              <td class="type-col">
                <span class="type-badge" :class="typeTone(item.ip_type)">
                  {{ item.ip_type }}
                </span>
              </td>
              <td :title="item.first_inventor || ''">{{ item.first_inventor || "—" }}</td>
              <td class="company-col" :title="displayCompany(item)">{{ displayCompany(item) }}</td>
              <td class="agency-col" :title="item.agency || ''">{{ item.agency || "—" }}</td>
              <td class="owner-col" :title="item.owner || ''">{{ item.owner || "—" }}</td>
              <td>{{ formatDate(item.filed_on) }}</td>
              <td><StatusTag :status="item.stage" /></td>
              <td>
                <span
                  class="fee-amount"
                  :class="{ zero: !item.fee_amount }"
                  :title="item.fee_status === '已完成' ? '已缴纳' : item.fee_status ? '待缴纳' : ''"
                >
                  ¥{{ formatMoney(item.fee_amount) }}
                </span>
              </td>
              <td class="op-col">
                <el-dropdown
                  trigger="click"
                  placement="bottom-end"
                  popper-class="row-menu-popper"
                  @command="(command: string) => handleRowCommand(command, item)"
                >
                  <button class="row-btn dots" type="button" title="更多操作">
                    <span class="dot"></span>
                    <span class="dot"></span>
                    <span class="dot"></span>
                  </button>
                  <template #dropdown>
                    <el-dropdown-menu>
                      <el-dropdown-item command="view">
                        <AppIcon name="eye" :size="14" />
                        查看
                      </el-dropdown-item>
                      <template v-if="session.isAdmin">
                        <el-dropdown-item command="edit">
                          <AppIcon name="pencil" :size="14" />
                          编辑
                        </el-dropdown-item>
                        <el-dropdown-item command="delete" divided class="danger-item">
                          <AppIcon name="trash" :size="14" />
                          删除
                        </el-dropdown-item>
                      </template>
                    </el-dropdown-menu>
                  </template>
                </el-dropdown>
              </td>
            </tr>
            <tr v-if="!loading && !items.length">
              <td :colspan="selectMode ? 14 : 13" class="empty">没有符合条件的案件</td>
            </tr>
            <tr v-if="loading">
              <td :colspan="selectMode ? 14 : 13" class="empty">正在加载案件…</td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="table-foot">
        <span class="muted">按案件编号倒序 · 共 {{ total }} 件</span>
        <div class="pager">
          <button class="pager-link" :disabled="page <= 1" type="button" @click="go(page - 1)">
            <AppIcon name="chevron-left" :size="13" />
            上一页
          </button>
          <span class="pager-jump">
            <input
              v-model="pageInput"
              class="page-input"
              inputmode="numeric"
              type="text"
              @keydown.enter.prevent="jumpToPage"
              @blur="jumpToPage"
            />
            / {{ totalPages }}
          </span>
          <button
            class="pager-link"
            :disabled="page >= totalPages"
            type="button"
            @click="go(page + 1)"
          >
            下一页
            <AppIcon name="chevron-right" :size="13" />
          </button>
        </div>
      </div>
    </section>

    <!-- 导出列表：选择字段后打包下载 -->
    <el-dialog
      v-model="exportOpen"
      title="导出列表"
      width="580px"
      :close-on-click-modal="false"
      append-to-body
    >
      <p class="export-tip">
        将按当前筛选导出 <strong>{{ total }}</strong> 件案件。勾选需要包含的字段，
        压缩包内含：Excel 数据表（带原生图表）、可视化报告（HTML，含交互图表）与图表图片（PNG）。
      </p>
      <div class="export-mode">
        <label>导出模式</label>
        <div class="mode-options">
          <label class="mode-item" :class="{ active: !exportUseAi }">
            <input v-model="exportUseAi" type="radio" :value="false" name="export-mode" />
            <span class="mode-text">
              <span class="mode-title">标准导出</span>
              <span class="mode-desc">数据表 + 可视化图表，速度快</span>
            </span>
          </label>
          <label class="mode-item" :class="{ active: exportUseAi }">
            <input v-model="exportUseAi" type="radio" :value="true" name="export-mode" />
            <span class="mode-text">
              <span class="mode-title">AI 分析导出</span>
              <span class="mode-desc">额外生成 AI 分析报告（约 30~90 秒）</span>
            </span>
          </label>
        </div>
      </div>
      <div v-if="exportUseAi" class="export-ai">
        <label>AI 分析要求（可选）</label>
        <el-input
          v-model="exportAiPrompt"
          type="textarea"
          :rows="3"
          maxlength="500"
          show-word-limit
          placeholder="不填则默认生成核心总结、关键洞察与来年推进建议；填写后追加你的要求，例如：重点分析各申请中心年费压力，给出明年预算优先级；再按负责人画一张案件数量柱状图"
        />
      </div>
      <div class="export-toolbar">
        <button class="btn btn-ghost btn-small" type="button" @click="toggleExportFields(true)">
          全选
        </button>
        <button class="btn btn-ghost btn-small" type="button" @click="toggleExportFields(false)">
          清空
        </button>
        <span class="export-count">已选 {{ exportSelectedCount }} / {{ EXPORT_FIELDS.length }} 项</span>
      </div>
      <div class="export-grid">
        <label v-for="field in EXPORT_FIELDS" :key="field.key" class="export-item">
          <input v-model="exportFields[field.key]" type="checkbox" />
          {{ field.label }}
        </label>
      </div>
      <template #footer>
        <span class="dialog-footer">
          <button class="btn btn-ghost" type="button" @click="exportOpen = false">取消</button>
          <button
            class="btn btn-primary"
            type="button"
            :disabled="exportLoading || !exportSelectedCount"
            @click="confirmExport"
          >
            {{ exportLoading ? (exportUseAi ? "导出中…（含 AI 分析，约 30~90 秒）" : "导出中…") : "确认导出" }}
          </button>
        </span>
      </template>
    </el-dialog>

    <!-- 批量状态 / 工作流变更 -->
    <el-dialog
      v-model="batchOpen"
      title="批量变更状态与流程"
      width="520px"
      :close-on-click-modal="false"
      append-to-body
      @closed="batchResult = null"
    >
      <template v-if="!batchResult">
        <p class="batch-tip">
          将对已选的 <strong>{{ selectedIds.length }}</strong> 件案件执行同一操作；单件不符合规则时会被跳过，不影响其它案件。
        </p>
        <div class="batch-form">
          <div class="field">
            <label>操作类型</label>
            <el-radio-group v-model="batchForm.action" class="batch-radios">
              <el-radio value="advance">推进到下一阶段</el-radio>
              <el-radio value="set_stage">指定阶段</el-radio>
              <el-radio value="set_type">指定类型</el-radio>
            </el-radio-group>
          </div>
          <div v-if="batchNeedsStage" class="field">
            <label>目标阶段 <span class="required">*</span></label>
            <el-select v-model="batchForm.target" placeholder="选择目标阶段">
              <el-option v-for="stage in batchStageChoices" :key="stage" :label="stage" :value="stage" />
            </el-select>
            <p class="field-hint">
              法律状态随目标阶段自动推导；选择「已授权 / 已驳回 / 已失效」会归档该案件。
            </p>
          </div>
          <div v-if="batchForm.action === 'set_type'" class="field">
            <label>目标类型 <span class="required">*</span></label>
            <el-select v-model="batchForm.ip_type" placeholder="选择申请类型">
              <el-option v-for="item in options.types" :key="item" :label="item" :value="item" />
            </el-select>
          </div>
          <div class="field">
            <label>操作人</label>
            <div class="field-static">{{ currentOperator || "—" }}</div>
          </div>
          <div class="field">
            <label>
              变更说明
              <span v-if="workflowPolicy.require_note" class="required">*</span>
              <span v-else class="optional">（选填）</span>
            </label>
            <el-input
              v-model="batchForm.note"
              type="textarea"
              :rows="2"
              maxlength="200"
              placeholder="例如：本批次材料已齐备，统一推进"
            />
          </div>
        </div>
      </template>
      <template v-else>
        <div class="batch-summary">
          <div class="batch-stat ok">
            <em>成功</em><strong>{{ batchResult.updated.length }}</strong>
          </div>
          <div class="batch-stat warn">
            <em>跳过</em><strong>{{ batchResult.skipped.length }}</strong>
          </div>
          <div class="batch-stat bad">
            <em>失败</em><strong>{{ batchResult.failed.length }}</strong>
          </div>
        </div>
        <ul v-if="batchResult.failed.length" class="batch-fail-list">
          <li v-for="item in batchResult.failed" :key="item.asset_id">
            #{{ item.asset_id }}：{{ item.reason }}
          </li>
        </ul>
      </template>

      <template #footer>
        <template v-if="!batchResult">
          <button class="btn btn-ghost" type="button" @click="batchOpen = false">取消</button>
          <button
            class="btn btn-primary"
            type="button"
            :disabled="batchSaving"
            @click="submitBatch"
          >
            {{ batchSaving ? "提交中…" : "确认批量变更" }}
          </button>
        </template>
        <button v-else class="btn btn-primary" type="button" @click="batchOpen = false">完成</button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { ElMessage, ElMessageBox } from "element-plus";
import AppIcon from "@/components/AppIcon.vue";
import StatusTag from "@/components/StatusTag.vue";
import { api } from "@/api/client";
import { useSettingsStore } from "@/stores/settings";
import { useSessionStore } from "@/stores/session";
import type { AssetBrief, BatchTransitionResult, TransitionAction } from "@/types/ip";
import { formatDate, formatMoney } from "@/utils/format";

const route = useRoute();
const router = useRouter();
const settingsStore = useSettingsStore();
const session = useSessionStore();

const filters = reactive({
  search: "",
  stage: "",
  ip_type: "",
  company: "",
  center: "",
  agency: "",
  owner: "",
});
// 与后端约定：筛选「已归档（全部）」时匹配所有归档终态
const ARCHIVED_STAGE_FILTER = "__closed__";
const options = reactive({
  stages: [] as string[],
  types: [] as string[],
  companies: [] as string[],
  agencies: [] as string[],
  owners: [] as string[],
});
const items = ref<AssetBrief[]>([]);
// 仅当名称被省略号截断时才开启悬浮提示
const nameOverflow = reactive<Record<number, boolean>>({});
const nameEls = new Map<number, HTMLElement>();
function setCaseName(id: number, el: unknown) {
  if (el instanceof HTMLElement) nameEls.set(id, el);
  else nameEls.delete(id);
}
function measureNameOverflow() {
  nameEls.forEach((el, id) => {
    nameOverflow[id] = el.scrollWidth > el.clientWidth + 1;
  });
}
const total = ref(0);
const page = ref(1);
const pageSize = 10;
const loading = ref(false);
const deletingId = ref<number | null>(null);

// ---------------------------------------------------------------------------
// 批量状态 / 工作流变更
// ---------------------------------------------------------------------------
const selectedIds = ref<number[]>([]);
const selectMode = ref(false);
const isAdmin = computed(() => session.isAdmin);
const canBatch = computed(() => isAdmin.value && selectedIds.value.length > 0);
const workflowPolicy = computed(() => settingsStore.workflowPolicy);
const currentOperator = computed(() => settingsStore.currentOperator);
const allStages = computed(() =>
  (settingsStore.settings?.dicts.stage ?? []).map((item) => item.name),
);

const allPageSelected = computed(
  () => items.value.length > 0 && items.value.every((item) => selectedIds.value.includes(item.id)),
);
const somePageSelected = computed(
  () => !allPageSelected.value && items.value.some((item) => selectedIds.value.includes(item.id)),
);

function toggleSelect(id: number) {
  const index = selectedIds.value.indexOf(id);
  if (index >= 0) selectedIds.value.splice(index, 1);
  else selectedIds.value.push(id);
}

function toggleSelectMode() {
  selectMode.value = !selectMode.value;
  if (!selectMode.value) selectedIds.value = [];
}

function exitSelectMode() {
  if (!selectMode.value) return;
  selectMode.value = false;
  selectedIds.value = [];
}

function onSelectModeKeydown(event: KeyboardEvent) {
  if (event.key === "Escape" && selectMode.value && !batchOpen.value) exitSelectMode();
}

// 退出前把真实高度写进变量，离开过渡从「当前高度」直接收到 0，不留空档
function onBarBeforeLeave(el: Element) {
  const node = el as HTMLElement;
  node.style.setProperty("--bar-h", `${Math.ceil(node.getBoundingClientRect().height)}px`);
  node.style.overflow = "hidden";
  // 读一次布局，保证过渡起点是测量到的高度
  void node.offsetHeight;
}

function onBarAfterLeave(el: Element) {
  const node = el as HTMLElement;
  node.style.removeProperty("--bar-h");
  node.style.overflow = "";
}

function toggleSelectPage() {
  if (allPageSelected.value) {
    const ids = new Set(items.value.map((item) => item.id));
    selectedIds.value = selectedIds.value.filter((id) => !ids.has(id));
  } else {
    const merged = new Set([...selectedIds.value, ...items.value.map((item) => item.id)]);
    selectedIds.value = [...merged];
  }
}

const batchOpen = ref(false);
const batchSaving = ref(false);
const batchResult = ref<BatchTransitionResult | null>(null);
const batchForm = reactive({
  action: "advance" as TransitionAction,
  target: "",
  ip_type: "",
  operator: "",
  note: "",
});
const batchNeedsStage = computed(() => batchForm.action === "set_stage");
const batchStageChoices = computed(() => allStages.value);

function openBatch(action: TransitionAction) {
  batchForm.action = action;
  batchForm.target = "";
  batchForm.ip_type = "";
  batchForm.operator = currentOperator.value;
  batchForm.note = "";
  batchResult.value = null;
  batchOpen.value = true;
}

async function submitBatch() {
  if (batchNeedsStage.value && !batchForm.target) {
    ElMessage.warning("请选择目标阶段");
    return;
  }
  if (batchForm.action === "set_type" && !batchForm.ip_type) {
    ElMessage.warning("请选择目标类型");
    return;
  }
  if (!batchForm.operator.trim()) {
    ElMessage.warning("未获取到当前登录账号，请重新登录");
    return;
  }
  if (workflowPolicy.value.require_note && !batchForm.note.trim()) {
    ElMessage.warning("系统设置要求填写变更说明");
    return;
  }
  batchSaving.value = true;
  try {
    const result = await api.batchTransition({
      action: batchForm.action,
      target: batchNeedsStage.value ? batchForm.target : "",
      ip_type: batchForm.action === "set_type" ? batchForm.ip_type : "",
      operator: batchForm.operator.trim(),
      note: batchForm.note.trim(),
      asset_ids: [...selectedIds.value],
    });
    batchResult.value = result;
    exitSelectMode();
    await load();
    ElMessage.success(`批量变更完成：成功 ${result.updated.length} 件`);
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "批量变更失败");
  } finally {
    batchSaving.value = false;
  }
}

const TYPE_TONES: Record<string, string> = {
  发明专利: "tone-forest",
  实用新型: "tone-sage",
  外观设计: "tone-sand",
  软件著作权: "tone-mist",
};

function typeTone(type: string) {
  return TYPE_TONES[type] ?? "tone-mist";
}
const totalPages = computed(() => Math.max(1, Math.ceil(total.value / pageSize)));
const pageInput = ref("1");

watch(page, (value) => {
  pageInput.value = String(value);
});

function jumpToPage() {
  const raw = Number(pageInput.value);
  if (!Number.isFinite(raw)) {
    pageInput.value = String(page.value);
    return;
  }
  const target = Math.min(totalPages.value, Math.max(1, Math.floor(raw)));
  pageInput.value = String(target);
  if (target !== page.value) go(target);
}
const hasFilters = computed(() =>
  Boolean(
    filters.search ||
      filters.stage ||
      filters.ip_type ||
      filters.company ||
      filters.center ||
      filters.agency ||
      filters.owner,
  ),
);
const activeCount = computed(
  () =>
    [
      filters.search,
      filters.stage,
      filters.ip_type,
      filters.company,
      filters.center,
      filters.agency,
      filters.owner,
    ].filter(Boolean).length,
);

/** 公司级联筛选：达利悬停展开申请中心二级（AT/GB/KN），其它公司一级直选 */
const DARLI_CENTERS = ["AT", "GB", "KN"];
const companyOptions = computed(() =>
  options.companies.map((item) =>
    item === "达利"
      ? {
          value: item,
          label: item,
          children: DARLI_CENTERS.map((center) => ({ value: center, label: center })),
        }
      : { value: item, label: item },
  ),
);
const companyCascade = ref<string[]>([]);
const companyCascaderRef = ref<{
  close?: () => void;
  togglePopperVisible?: (visible: boolean) => void;
} | null>(null);

function onCompanyChange(value: string[] | null) {
  // 同步更新筛选值后再查询（watch 异步会导致查询读到旧值）
  filters.company = value?.[0] ?? "";
  filters.center = value && value.length > 1 ? value[1] : "";
  search();
  // 叶子节点（达峪/誉依/具体中心）选中后收起；父级「达利」保持展开以便继续浏览申请中心
  const isLeaf = !(filters.company === "达利" && !filters.center);
  if (isLeaf) {
    if (companyCascaderRef.value?.close) {
      companyCascaderRef.value.close();
    } else {
      companyCascaderRef.value?.togglePopperVisible?.(false);
    }
  }
}

async function load() {
  loading.value = true;
  try {
    const data = await api.assets({
      search: filters.search,
      stage: filters.stage,
      ip_type: filters.ip_type,
      company: filters.company,
      center: filters.center,
      agency: filters.agency,
      owner: filters.owner,
      page: page.value,
      page_size: pageSize,
    });
    items.value = data.items;
    total.value = data.total;
    options.stages = data.filters.stages;
    options.types = data.filters.types;
    options.companies = data.filters.companies;
    options.agencies = data.filters.agencies;
    options.owners = data.filters.owners;
  } finally {
    loading.value = false;
    void nextTick(measureNameOverflow);
  }
}

function search() {
  page.value = 1;
  load();
}

function reset() {
  filters.search = "";
  filters.stage = "";
  filters.ip_type = "";
  filters.company = "";
  filters.center = "";
  filters.agency = "";
  filters.owner = "";
  companyCascade.value = [];
  page.value = 1;
  load();
}

function go(next: number) {
  if (next < 1 || next > totalPages.value) return;
  page.value = next;
  load();
}

function open(id: number) {
  router.push(`/assets/${id}`);
}

function openAndEdit(id: number) {
  router.push({ path: `/assets/${id}`, query: { edit: "1" } });
}

function handleRowCommand(command: string, item: AssetBrief) {
  if (command === "view") {
    open(item.id);
  } else if (command === "edit") {
    openAndEdit(item.id);
  } else if (command === "delete") {
    remove(item);
  }
}

async function remove(item: AssetBrief) {
  try {
    await ElMessageBox.confirm(
      `确认删除案件「${item.name}」？该操作会同时删除全部关联材料和历史记录，且无法恢复。`,
      "删除案件",
      {
        confirmButtonText: "删除",
        cancelButtonText: "取消",
        confirmButtonClass: "el-button--danger",
        type: "warning",
      },
    );
  } catch {
    return;
  }
  deletingId.value = item.id;
  try {
    await api.deleteAsset(item.id);
    ElMessage.success("案件已删除");
    await load();
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "删除失败");
  } finally {
    deletingId.value = null;
  }
}

async function batchDelete() {
  if (!selectedIds.value.length) return;
  const count = selectedIds.value.length;
  let confirmed = false;
  try {
    await ElMessageBox.confirm(
      `确认批量删除 ${count} 件案件？此操作不可恢复。`,
      "批量删除",
      {
        confirmButtonText: "全部删除",
        cancelButtonText: "取消",
        confirmButtonClass: "el-button--danger",
        type: "warning",
      },
    );
    confirmed = true;
  } catch {
    return;
  }
  if (!confirmed) return;
  loading.value = true;
  let ok = 0, fail = 0;
  for (const id of [...selectedIds.value]) {
    try {
      await api.deleteAsset(id);
      ok++;
    } catch {
      fail++;
    }
  }
  selectedIds.value = [];
  selectMode.value = false;
  const failMsg = fail ? `，失败 ${fail} 件` : "";
  ElMessage.success(`已删除 ${ok} 件${failMsg}`);
  await load();
}

/** 导出字段目录（与后端 export_service.FIELD_CATALOG 一致） */
const EXPORT_FIELDS: { key: string; label: string }[] = [
  { key: "case_no", label: "案件编号" },
  { key: "name", label: "专利名称" },
  { key: "ip_type", label: "申请类型" },
  { key: "inventors", label: "发明人" },
  { key: "stage", label: "案件阶段" },
  { key: "legal_status", label: "法律状态" },
  { key: "company", label: "公司" },
  { key: "center", label: "申请中心" },
  { key: "agency", label: "代理公司" },
  { key: "owner", label: "负责人" },
  { key: "filed_on", label: "申请日" },
  { key: "granted_on", label: "授权日" },
  { key: "application_no", label: "申请号" },
  { key: "grant_no", label: "授权号" },
  { key: "fee_amount", label: "年费金额（元）" },
  { key: "fee_status", label: "年费状态" },
  { key: "due_on", label: "下一截止日期" },
  { key: "pledge_status", label: "是否质押" },
  { key: "rd_code", label: "RD编号" },
  { key: "note", label: "备注" },
  { key: "document_count", label: "文件数" },
];

const exportOpen = ref(false);
const exportLoading = ref(false);
const exportFields = ref<Record<string, boolean>>({});
const exportAiPrompt = ref("");
const exportUseAi = ref(false);

function openExport() {
  for (const field of EXPORT_FIELDS) exportFields.value[field.key] = true;
  exportOpen.value = true;
}

const exportSelectedCount = computed(
  () => EXPORT_FIELDS.filter((field) => exportFields.value[field.key]).length,
);

function toggleExportFields(value: boolean) {
  for (const field of EXPORT_FIELDS) exportFields.value[field.key] = value;
}

async function confirmExport() {
  if (!exportSelectedCount.value) {
    ElMessage.warning("请至少选择一个导出字段");
    return;
  }
  exportLoading.value = true;
  try {
    const { aiReport } = await api.exportAssets({
      fields: EXPORT_FIELDS.filter((field) => exportFields.value[field.key]).map((f) => f.key),
      search: filters.search,
      stage: filters.stage,
      ip_type: filters.ip_type,
      company: filters.company,
      center: filters.center,
      owner: filters.owner,
      agency: filters.agency,
      use_ai: exportUseAi.value,
      ai_prompt: exportAiPrompt.value.trim(),
    });
    exportOpen.value = false;
    if (exportUseAi.value && !aiReport) {
      ElMessage.warning("导出成功，但 AI 分析未生成（未配置或调用失败），已导出数据与图表");
    } else if (exportUseAi.value) {
      ElMessage.success("导出成功（含 AI 分析报告），压缩包已开始下载");
    } else {
      ElMessage.success("导出成功，压缩包已开始下载");
    }
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "导出失败");
  } finally {
    exportLoading.value = false;
  }
}

/** 公司列显示：达利附带申请中心，如「达利（AT）」 */
function displayCompany(item: { company: string; center: string }): string {
  if (!item.company) return "—";
  if (item.company === "达利" && item.center) return `达利（${item.center}）`;
  return item.company;
}

let searchTimer: ReturnType<typeof setTimeout> | undefined;
let syncingFromRoute = false;

// 选择分类后立即查询
watch(
  () => [filters.stage, filters.ip_type, filters.company, filters.agency, filters.owner],
  () => {
    if (!syncingFromRoute) search();
  },
  { flush: "sync" },
);

// 关键词输入防抖查询
watch(
  () => filters.search,
  () => {
    if (syncingFromRoute) return;
    clearTimeout(searchTimer);
    searchTimer = setTimeout(search, 300);
  },
  { flush: "sync" },
);

onMounted(() => {
  void settingsStore.load();
  window.addEventListener("keydown", onSelectModeKeydown);
  window.addEventListener("resize", measureNameOverflow);
  void nextTick(measureNameOverflow);
});

onBeforeUnmount(() => {
  clearTimeout(searchTimer);
  window.removeEventListener("keydown", onSelectModeKeydown);
  window.removeEventListener("resize", measureNameOverflow);
});

watch(
  () => route.query,
  (value) => {
    syncingFromRoute = true;
    filters.search = String(value.search ?? "");
    filters.stage = String(value.stage ?? "");
    filters.owner = String(value.owner ?? "");
    syncingFromRoute = false;
    page.value = 1;
    load();
  },
  { immediate: true },
);
</script>

<style scoped>
/* 批量选择 */
.col-check {
  width: 40px;
}

.check-col {
  text-align: center !important;
}

.row-check {
  width: 15px;
  height: 15px;
  margin: 0;
  border: 1.5px solid #c4cbc0;
  border-radius: 4px;
  background: var(--surface);
  cursor: pointer;
  accent-color: var(--primary);
  vertical-align: middle;
}

.row-check:checked {
  border-color: var(--primary);
  background: var(--primary);
}

.data-table tbody tr.row.selected {
  background: var(--primary-soft);
}

.batch-bar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  margin: 0 0 12px;
  padding: 9px 12px;
  border: 1px solid #cde2ca;
  border-radius: 10px;
  background: #f2f8ee;
  /* 退出时按实际高度收拢，--bar-h 由 before-leave 钩子写入 */
  max-height: var(--bar-h, 240px);
}

.batch-fade-enter-active {
  transition: opacity 0.16s ease, transform 0.16s ease;
}

.batch-fade-enter-from {
  opacity: 0;
  transform: translateY(-4px);
}

/*
 * 退出：透明度和高度同时收，条子看不见的同一时刻也不再占位，
 * 避免「绿条已消失但下方仍空着一块」。
 */
.batch-fade-leave-active {
  overflow: hidden;
  transition:
    max-height 0.16s ease,
    opacity 0.1s ease,
    margin-bottom 0.16s ease,
    padding-top 0.16s ease,
    padding-bottom 0.16s ease,
    border-top-width 0.16s ease,
    border-bottom-width 0.16s ease;
}

.batch-fade-leave-to {
  max-height: 0;
  opacity: 0;
  margin-bottom: 0;
  padding-top: 0;
  padding-bottom: 0;
  border-top-width: 0;
  border-bottom-width: 0;
}

.batch-tail {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-left: auto;
}

.batch-count {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: var(--primary);
  font-size: var(--fs-xs);
  font-weight: 600;
}

.batch-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.batch-clear {
  color: var(--muted-strong);
}

.batch-no-perm {
  color: var(--red-ink);
  font-size: var(--fs-xs);
}

.batch-tip {
  margin: 0 0 12px;
  color: var(--ink-2);
  font-size: var(--fs-xs);
  line-height: 1.7;
}

.batch-form .field {
  display: flex;
  flex-direction: column;
  gap: 7px;
  margin-top: 14px;
}

.batch-form .field label {
  color: var(--ink-2);
  font-size: var(--fs-xs);
  font-weight: 500;
}

.batch-form .field :deep(.el-select) {
  width: 100%;
}

.batch-form .field-static {
  min-height: 34px;
  display: flex;
  align-items: center;
  padding: 0 12px;
  border-radius: 9px;
  background: var(--surface-soft);
  color: var(--ink-2);
  font-size: var(--fs-sm);
}

.batch-form .field-hint {
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  line-height: 1.6;
}

.batch-radios {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 18px;
}

.required {
  color: #b4544a;
}

.optional {
  color: var(--muted-strong);
  font-weight: 400;
}

.batch-summary {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
}

.batch-stat {
  padding: 14px;
  border-radius: 10px;
  background: var(--surface-soft);
}

.batch-stat em {
  display: block;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  font-style: normal;
}

.batch-stat strong {
  display: block;
  margin-top: 4px;
  font-size: var(--fs-2xl);
  font-weight: 700;
}

.batch-stat.ok strong {
  color: var(--primary);
}

.batch-stat.warn strong {
  color: var(--beige-ink);
}

.batch-stat.bad strong {
  color: var(--red-ink);
}

.batch-fail-list {
  margin: 14px 0 0;
  padding-left: 18px;
  color: var(--red-ink);
  font-size: var(--fs-xs);
  line-height: 1.8;
}

.head-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.page-head {
  align-items: flex-end;
}

.filter-block {
  margin: 0 0 16px;
}

.filter-row :deep(.el-input__wrapper),
.filter-row :deep(.el-select__wrapper) {
  box-shadow: 0 0 0 1px #d2d6cb inset;
}

.filter-row :deep(.el-input__wrapper:hover),
.filter-row :deep(.el-select__wrapper:hover) {
  box-shadow: 0 0 0 1px #b9c0b1 inset;
}

.filter-row :deep(.el-input__wrapper.is-focus),
.filter-row :deep(.el-select__wrapper.is-focused) {
  box-shadow: 0 0 0 1px var(--primary) inset;
}

.filter-row :deep(.el-input__inner::placeholder),
.filter-row :deep(.el-select__placeholder.is-transparent) {
  color: #8b928a;
  font-weight: 400;
}

.filter-row :deep(.el-input__inner:not(:placeholder-shown)),
.filter-row :deep(.el-select__placeholder:not(.is-transparent)) {
  color: #343a35;
  font-weight: 600;
}

.type-badge {
  display: inline-flex;
  align-items: center;
  padding: 2px 8px;
  border: none;
  border-radius: 6px;
  font-size: var(--fs-xs);
  font-weight: 600;
  white-space: nowrap;
}

.type-badge.tone-forest {
  background: #dbe4ee;
  color: #52667f;
}

.type-badge.tone-sage {
  background: #d3ebda;
  color: #3d6b50;
}

.type-badge.tone-sand {
  background: #f0e0e1;
  color: #8a6366;
}

.type-badge.tone-mist {
  background: #f0e5d6;
  color: #8a6b47;
}

.filter-row {
  display: flex;
  flex-wrap: nowrap;
  align-items: center;
  gap: 9px;
}

.filter-search {
  flex: 2 1 180px;
  min-width: 176px;
  max-width: 300px;
}

.filter-company {
  width: 148px;
}

.filter-row :deep(.el-select) {
  flex: 1 1 96px;
  width: auto;
  min-width: 92px;
  max-width: 150px;
}

.filter-row .btn {
  flex: 0 0 auto;
}

.filter-tail {
  display: flex;
  align-items: center;
  gap: 8px;
  flex: 0 0 auto;
  margin-left: auto;
  padding-left: 5px;
}

.filter-batch {
  height: 38px;
  padding: 0 14px;
  border-color: transparent;
  background: var(--primary-soft);
  color: var(--primary);
  white-space: nowrap;
  transition: background 0.16s ease, color 0.16s ease;
}

.filter-batch:hover {
  background: #dbe8dc;
}

.filter-batch.is-on {
  background: var(--primary);
  color: #fff;
}

.filter-batch.is-on:hover {
  background: var(--primary-dark);
}

.filter-reset {
  padding: 0 10px;
  color: var(--ink-2);
}

.reset-icon {
  font-size: var(--fs-sm);
  line-height: 1;
}

.filter-hint {
  margin-top: 9px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.table-wrap {
  overflow-x: auto;
}

.data-table {
  width: 100%;
  min-width: 1000px;
  table-layout: fixed;
  border-collapse: collapse;
  font-size: var(--fs-base);
}

.col-name {
  width: 186px;
}

.col-no {
  width: 144px;
}

.col-inventor {
  width: 68px;
}

.col-type {
  width: 116px;
}

.col-stage {
  width: 92px;
}

.col-company {
  width: 94px;
}

.col-agency {
  width: 102px;
}

.col-owner {
  width: 104px;
}

.col-date {
  width: 92px;
}

.col-fee {
  width: 70px;
}

.col-op {
  width: 50px;
}

.data-table th {
  padding: 10px 8px;
  border-bottom: 1px solid var(--line);
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  font-weight: 600;
  letter-spacing: 0.2px;
  text-align: left;
  white-space: nowrap;
}

.data-table td {
  padding: 14px 8px;
  border-bottom: 1px solid var(--line);
  color: var(--ink-2);
  vertical-align: middle;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

/* 申请类型与发明人之间多留一点空隙，避免徽标贴住下一列 */
.data-table th.type-col,
.data-table td.type-col {
  padding-right: 22px;
}

/* 公司与代理公司、负责人与申请日之间收窄一点空隙 */
.data-table th.company-col,
.data-table td.company-col,
.data-table th.owner-col,
.data-table td.owner-col {
  padding-right: 3px;
}

.data-table td.mono {
  font-size: var(--fs-xs);
}

.data-table tbody tr {
  cursor: default;
  transition: background 0.14s ease;
}

.data-table tbody tr.row:hover {
  background: var(--surface-soft);
}

.case-link {
  display: block;
  width: 100%;
  padding: 0;
  border: none;
  background: transparent;
  text-align: left;
  cursor: pointer;
}

.case-name {
  display: block;
  font-size: var(--fs-base);
  font-weight: 600;
  color: var(--ink);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  transition: color 0.14s ease;
}

.case-link:hover .case-name,
.case-link:focus-visible .case-name {
  color: var(--primary);
}

.case-meta {
  display: block;
  margin-top: 4px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.table-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 16px;
  font-size: var(--fs-xs);
}

.export-tip {
  margin: 0 0 14px;
  font-size: 13px;
  line-height: 1.7;
  color: var(--ink-2, #4c554d);
}

.export-tip strong {
  color: var(--ink, #1d211e);
}

.export-mode {
  margin-bottom: 14px;
}

.export-mode > label {
  display: block;
  font-size: 12px;
  color: #8b9388;
  margin-bottom: 6px;
}

.mode-options {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
}

.mode-item {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  border: 1px solid #e3e8de;
  border-radius: 10px;
  padding: 10px 12px;
  cursor: pointer;
  transition: border-color 0.15s, background-color 0.15s, box-shadow 0.15s;
}

.mode-item:hover {
  border-color: var(--primary, #5a9e6f);
}

.mode-item.active {
  border-color: var(--primary, #5a9e6f);
  background: var(--primary-soft, #f2f7ef);
  box-shadow: 0 0 0 1px var(--primary, #5a9e6f) inset;
}

.mode-item input {
  margin-top: 3px;
  accent-color: var(--primary, #5a9e6f);
}

.mode-text {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.mode-title {
  font-size: 13px;
  font-weight: 600;
  color: #1d211e;
}

.mode-desc {
  font-size: 12px;
  color: #8b9388;
  line-height: 1.4;
}

.export-ai {
  margin-bottom: 14px;
}

.export-ai label {
  display: block;
  font-size: 12px;
  color: #8b9388;
  margin-bottom: 6px;
}

.export-toolbar {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 10px;
}

.export-count {
  margin-left: auto;
  font-size: 12px;
  color: #8b9388;
}

.export-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 6px 14px;
  max-height: 260px;
  overflow-y: auto;
  border: 1px solid #e3e8de;
  border-radius: 10px;
  padding: 12px 14px;
}

.export-item {
  display: flex;
  align-items: center;
  gap: 7px;
  font-size: 13px;
  cursor: pointer;
  white-space: nowrap;
}

.export-item input {
  accent-color: #2e5b45;
}

.dialog-footer {
  display: inline-flex;
  gap: 10px;
}

.pager {
  display: flex;
  align-items: center;
  gap: 4px;
}

.pager-link {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  padding: 4px 6px;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: var(--ink-2);
  font-size: var(--fs-xs);
  cursor: pointer;
  transition: color 0.14s ease, background 0.14s ease;
}

.pager-link:hover:not(:disabled) {
  background: var(--surface-soft);
  color: var(--primary);
}

.pager-link:disabled {
  color: #c3c7bf;
  cursor: not-allowed;
}

.pager-jump {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 0 4px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.page-input {
  width: 42px;
  height: 26px;
  padding: 0 4px;
  border: 1px solid var(--line);
  border-radius: 6px;
  background: var(--surface);
  color: var(--ink-2);
  font-family: inherit;
  font-size: var(--fs-xs);
  text-align: center;
  outline: none;
  transition: border-color 0.14s ease;
}

.page-input:focus {
  border-color: var(--primary);
}

.page-input::-webkit-outer-spin-button,
.page-input::-webkit-inner-spin-button {
  margin: 0;
  -webkit-appearance: none;
}

.empty {
  padding: 30px 0;
  color: var(--muted-strong);
  text-align: center;
}

.op-col {
  white-space: nowrap;
  text-align: center;
}

.data-table th.op-col,
.data-table th.agency-col,
.data-table td.agency-col {
  text-align: center;
}

.fee-amount {
  font-size: var(--fs-sm);
  font-variant-numeric: tabular-nums;
  color: var(--ink-2);
}

.fee-amount.zero {
  color: var(--muted-strong);
}

.row-actions {
  display: inline-flex;
  gap: 4px;
}

.row-btn {
  display: grid;
  width: 28px;
  height: 28px;
  padding: 0;
  border: 1px solid transparent;
  border-radius: 7px;
  background: transparent;
  color: var(--muted-strong);
  cursor: pointer;
  place-items: center;
  transition: background 0.14s, border-color 0.14s, color 0.14s;
}

.row-btn:hover:not(:disabled) {
  background: var(--surface-soft);
  border-color: var(--line);
  color: var(--ink);
}

.row-btn.danger:hover:not(:disabled) {
  background: rgba(180, 84, 74, 0.08);
  border-color: #f2d7d3;
  color: #b4544a;
}

.row-btn.dots {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 3px;
  width: 30px;
  height: 30px;
  border-radius: 8px;
  color: var(--ink-2);
}

.row-btn.dots .dot {
  width: 3.5px;
  height: 3.5px;
  border-radius: 50%;
  background: currentColor;
}

.row-btn.dots:hover {
  border-color: transparent;
  background: transparent;
  color: var(--ink);
}

.row-btn:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}
</style>

<style>
/* 公司级联下拉：面板高度自适应内容（两列各 3 项），去掉默认的大面积留白 */
.company-cascader-popper.el-popper .el-cascader-panel {
  height: auto;
}

.company-cascader-popper.el-popper .el-cascader-menu {
  height: auto;
  min-height: 0;
  max-height: 246px;
}

.company-cascader-popper.el-popper .el-cascader-menu .el-scrollbar__wrap {
  height: auto;
}

/* 悬浮查看完整专利名称：浅色圆角卡片 + 柔和阴影，替代原生黑框提示 */
.case-name-popper.el-popper {
  background: var(--surface);
  color: var(--ink);
  border: 1px solid var(--line);
  border-radius: 10px;
  padding: 9px 13px;
  box-shadow: 0 10px 28px rgba(29, 33, 30, 0.12);
  font-size: var(--fs-sm);
  font-weight: 500;
  line-height: 1.55;
  max-width: 340px;
  word-break: break-word;
}

.case-name-popper.el-popper .el-popper__arrow::before {
  background: var(--surface);
  border-color: var(--line);
  border-width: 1px;
}

.row-menu-popper .el-dropdown-menu__item {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: var(--fs-sm);
}

.row-menu-popper .el-dropdown-menu__item.danger-item {
  color: #b4544a;
}

.row-menu-popper .el-dropdown-menu__item.danger-item:hover {
  background: rgba(180, 84, 74, 0.08);
  color: #b4544a;
}
</style>
