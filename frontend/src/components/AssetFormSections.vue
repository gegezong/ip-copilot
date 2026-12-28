<template>
  <div class="form-sections" :class="{ embedded }">
    <!-- 01 基本信息 -->
    <section class="card group-card">
      <div class="form-group-head">
        <span class="form-group-index">01</span>
        <div>
          <h2 class="form-group-title">基本信息</h2>
          <p class="form-group-hint">案件名称、专利类型与申请号是案件的核心标识。</p>
        </div>
      </div>

      <div :class="rowClass('name', 'case_no')">
        <div v-if="visible('name')" class="field">
          <label>案件名称 <span class="required">*</span></label>
          <el-input
            v-model="form.name"
            placeholder="如：一种基于……的方法及装置"
            maxlength="200"
            clearable
          />
        </div>
        <div
          v-if="mode === 'edit' ? visible('case_no') : true"
          class="field"
        >
          <label>
            案件编号
            <span v-if="mode === 'edit'" class="required">*</span>
          </label>
          <el-input
            v-if="mode === 'edit'"
            v-model="form.case_no"
            maxlength="64"
            placeholder="内部案卷号，例如 DY-002"
          />
          <el-input v-else model-value="" placeholder="创建后自动生成" disabled />
        </div>
      </div>

      <div :class="rowClass('application_no', 'ip_type')">
        <div v-if="visible('application_no')" class="field">
          <label>申请号</label>
          <el-input v-model="form.application_no" placeholder="如：CN202410000000.0" clearable />
        </div>
        <div v-if="visible('ip_type')" class="field">
          <label>专利类型 <span class="required">*</span></label>
          <el-select v-model="form.ip_type" placeholder="选择专利类型">
            <el-option v-for="item in types" :key="item" :label="item" :value="item" />
          </el-select>
        </div>
      </div>

      <div :class="rowClass('grant_no', 'pledge_status')">
        <div v-if="visible('grant_no')" class="field">
          <label>授权号 / 登记号</label>
          <el-input v-model="form.grant_no" placeholder="授权后补充，如：CN1123..." clearable />
        </div>
        <div v-if="visible('pledge_status')" class="field">
          <label>是否质押</label>
          <el-select v-model="form.pledge_status">
            <el-option label="否" value="否" />
            <el-option label="是" value="是" />
          </el-select>
        </div>
      </div>

      <div class="field-row">
        <div v-if="visible('rd_code')" class="field">
          <label>RD 编号</label>
          <el-input v-model="form.rd_code" placeholder="内部研发项目编号（选填）" clearable />
        </div>
        <div class="field field-placeholder" aria-hidden="true" />
      </div>
    </section>

    <!-- 02 人员与组织归属 -->
    <section class="card group-card">
      <div class="form-group-head">
        <span class="form-group-index">02</span>
        <div>
          <h2 class="form-group-title">人员与组织归属</h2>
          <p class="form-group-hint">发明人、申请主体与公司内部分属不同口径，分开记录。</p>
        </div>
      </div>

      <div :class="rowClass('first_inventor', 'applicant')">
        <div v-if="visible('first_inventor')" class="field">
          <label>第一发明人 <span class="required">*</span></label>
          <el-input v-model="form.first_inventor" placeholder="如：陈思远" clearable />
        </div>
        <div v-if="visible('applicant')" class="field">
          <label>申请人 / 申请单位 <span class="required">*</span></label>
          <el-input v-model="form.applicant" placeholder="如：某某科技有限公司" clearable />
        </div>
      </div>

      <div v-if="visible('inventors')" class="field-row">
        <div class="field field-inventors">
          <label>
            发明人
            <span class="field-sublabel">（全部的人）</span>
          </label>
          <InventorInput
            v-model="form.inventors"
            single-line
            placeholder="输入姓名后回车，可继续添加"
          />
        </div>
      </div>

      <div :class="rowClass('company', 'center')">
        <div v-if="visible('company')" class="field">
          <label>所属公司 <span class="required">*</span></label>
          <el-select v-model="form.company" placeholder="请选择所属公司">
            <el-option v-for="item in companies" :key="item" :label="item" :value="item" />
          </el-select>
        </div>
        <div v-if="visible('center')" class="field">
          <label>
            {{ centersOf(form.company).length ? "申请中心" : "所属中心 / 部门" }}
            <span v-if="centersOf(form.company).length" class="required">*</span>
          </label>
          <el-select
            v-if="centersOf(form.company).length"
            v-model="form.center"
            placeholder="选择申请中心"
          >
            <el-option
              v-for="item in centersOf(form.company)"
              :key="item"
              :label="item"
              :value="item"
            />
          </el-select>
          <el-input v-else v-model="form.center" placeholder="如：研发中心（选填）" clearable />
        </div>
      </div>

      <div :class="rowClass('agency', 'owner')">
        <div v-if="visible('agency')" class="field">
          <label>代理公司</label>
          <el-select
            v-model="form.agency"
            placeholder="未委托 / 选择代理机构"
            clearable
            filterable
            allow-create
            default-first-option
          >
            <el-option v-for="item in agencies" :key="item" :label="item" :value="item" />
          </el-select>
        </div>
        <div v-if="visible('owner')" class="field">
          <label>案件负责人 <span class="required">*</span></label>
          <el-select v-model="form.owner" filterable placeholder="请选择负责人">
            <el-option v-for="item in owners" :key="item" :label="item" :value="item" />
          </el-select>
        </div>
      </div>
    </section>

    <!-- 03 时间与流程进度 -->
    <section class="card group-card">
      <div class="form-group-head">
        <span class="form-group-index">03</span>
        <div>
          <h2 class="form-group-title">时间与流程进度</h2>
          <p class="form-group-hint">关键日期、案件阶段、法律状态与流程模板按时间线维护。</p>
        </div>
      </div>

      <div class="lifecycle-note" :class="{ 'is-event': !!eventDateField }">
        <AppIcon name="info" :size="15" />
        <div>
          <strong>当前法律状态：{{ effectiveLegalStatus }}</strong>
          <p>{{ eventDateHint }}</p>
        </div>
      </div>

      <div :class="rowClass('filed_on', 'granted_on')">
        <div v-if="visible('filed_on')" class="field">
          <label>申请日</label>
          <el-date-picker
            v-model="form.filed_on"
            type="date"
            value-format="YYYY-MM-DD"
            placeholder="选择日期"
            style="width: 100%"
          />
        </div>
        <div v-if="visible('granted_on')" class="field">
          <label>授权日期</label>
          <el-date-picker
            v-model="form.granted_on"
            type="date"
            value-format="YYYY-MM-DD"
            placeholder="选择日期"
            style="width: 100%"
          />
        </div>
      </div>

      <div v-if="eventDateField && eventAllowed" class="field-row event-date-row">
        <div class="field">
          <label>
            {{ eventDateField === "rejected_on" ? "驳回通知日期" : "终止 / 失效日期" }}
            <span class="required">*</span>
          </label>
          <el-date-picker
            v-model="eventDateValue"
            type="date"
            value-format="YYYY-MM-DD"
            placeholder="选择日期"
            style="width: 100%"
          />
          <span class="field-hint">
            {{
              eventDateField === "rejected_on"
                ? "收到驳回通知书之日，复审恢复后保留为历史节点"
                : "撤回、放弃、终止或保护期届满之日；保存后停止年费提醒"
            }}
          </span>
        </div>
        <div class="field">
          <label>字段说明</label>
          <p class="field-hint fee-hint">
            {{
              eventDateField === "rejected_on"
                ? "驳回不属于终态，答复 / 复审类期限仍会正常提醒；可在流程中发起复审恢复。"
                : "法律状态决定该字段的含义；填写后不会自动改变法律状态，避免覆盖公示口径。"
            }}
          </p>
        </div>
      </div>

      <div :class="rowClass('stage', 'legal_status')">
        <div v-if="visible('stage')" class="field">
          <label>生命周期状态 <span class="required">*</span></label>
          <template v-if="mode === 'edit'">
            <div class="stage-lock-bar">
              <StatusTag :status="form.stage" class="stage-lock-tag" />
              <span class="stage-lock-sep" aria-hidden="true" />
              <AppIcon name="lock" :size="13" class="stage-lock-icon" />
              <span class="stage-lock-text">受控字段，需由专利管理员在「案件状态流程」中变更</span>
              <button type="button" class="stage-lock-link" @click="emit('go-flow')">
                前往变更
                <AppIcon name="arrow-right" :size="13" />
              </button>
            </div>
            <span class="field-hint">阶段变更会留痕，不能在本表单直接改写</span>
          </template>
          <template v-else>
            <el-select v-model="form.stage" placeholder="选择生命周期状态">
              <el-option v-for="item in stages" :key="item" :label="item" :value="item" />
            </el-select>
            <span class="field-hint">法律状态默认按阶段带出建议值，可在右侧单独指定</span>
          </template>
        </div>
        <div v-if="visible('legal_status')" class="field">
          <label>法律状态</label>
          <el-select
            v-model="form.legal_status"
            placeholder="默认按阶段带出建议值"
            clearable
            filterable
          >
            <el-option v-for="item in legalStatusOptions" :key="item" :label="item" :value="item" />
          </el-select>
          <span class="field-hint">已与阶段解耦，可按国知局公示口径直接指定</span>
        </div>
      </div>

      <div class="field-row">
        <div class="field">
          <label>流程模板</label>
          <el-select
            v-model="form.template_id"
            placeholder="选择流程模板（可选）"
            clearable
            style="width: 100%"
          >
            <el-option
              v-for="item in templates"
              :key="item.id"
              :label="item.name"
              :value="item.id"
            >
              <div class="tpl-option">
                <span>{{ item.name }}</span>
                <span class="tpl-option-hint">{{ item.stages.length }} 个阶段</span>
              </div>
            </el-option>
          </el-select>
          <p class="field-hint">
            {{ templateHint || "选择后案件详情页将按模板阶段展示流程，可在「系统设置」维护模板。" }}
          </p>
        </div>
        <div v-if="visible('due_on')" class="field">
          <label class="field-label-tip">
            下一截止日期
            <el-tooltip
              v-if="mode === 'edit'"
              content="通常取最近一条未完成期限的到期日；期限办结或延期时自动同步，也可在此手动指定。"
              placement="top"
              :show-after="120"
            >
              <button
                type="button"
                class="label-tip-btn"
                aria-label="下一截止日期取值说明"
              >
                <AppIcon name="info" :size="13" />
              </button>
            </el-tooltip>
          </label>
          <el-date-picker
            v-model="form.due_on"
            type="date"
            value-format="YYYY-MM-DD"
            placeholder="YYYY-MM-DD"
            style="width: 100%"
          />
        </div>
      </div>
    </section>

    <!-- 04 年费信息 -->
    <section class="card group-card">
      <div class="form-group-head">
        <span class="form-group-index">04</span>
        <div>
          <h2 class="form-group-title">年费信息</h2>
          <p class="form-group-hint">年费金额、缴纳截止日与缴纳状态单独维护，用于到期提醒。</p>
        </div>
      </div>

      <div :class="rowClass('fee_due', 'fee_amount')">
        <div v-if="visible('fee_due')" class="field">
          <label>年费缴纳截止日</label>
          <el-date-picker
            v-model="form.fee_due"
            type="date"
            value-format="YYYY-MM-DD"
            placeholder="选择日期"
            style="width: 100%"
          />
        </div>
        <div v-if="visible('fee_amount')" class="field">
          <label>年费金额（元）</label>
          <el-input-number
            v-model="form.fee_amount"
            :min="0"
            :precision="2"
            :step="100"
            :controls="false"
            style="width: 100%"
            placeholder="0"
          />
        </div>
      </div>

      <div class="field-row">
        <div v-if="visible('fee_status')" class="field">
          <label>年费状态</label>
          <el-select v-model="form.fee_status" placeholder="未设置">
            <el-option label="未设置" value="" />
            <el-option label="待缴纳" value="待处理" />
            <el-option label="已缴纳" value="已完成" />
          </el-select>
        </div>
        <div class="field">
          <label>年费提醒</label>
          <p class="field-hint fee-hint">
            填写截止日后会自动生成一条「年费缴纳」期限，并按系统设置中的预警规则在概览与期限页提醒。
          </p>
        </div>
      </div>
    </section>

    <!-- 备注：普通字段独立成块，不设小标题 -->
    <div v-if="visible('note')" class="card note-block" :class="{ embedded }">
      <div class="field">
        <label>备注</label>
        <el-input
          v-model="form.note"
          type="textarea"
          :rows="3"
          maxlength="500"
          placeholder="填写保密要求、特殊期限或代理交接说明"
        />
      </div>
    </div>

    <!-- 05 关联材料：独立色块卡片，标题与 01-04 同步 -->
    <section v-if="showMaterials" class="card group-card materials-card">
      <div class="form-group-head">
        <span class="form-group-index">05</span>
        <div>
          <h2 class="form-group-title">关联材料</h2>
          <p class="form-group-hint">{{ materialsHint }}</p>
        </div>
      </div>
      <slot name="materials" />
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed } from "vue";
import AppIcon from "@/components/AppIcon.vue";
import InventorInput from "@/components/InventorInput.vue";
import StatusTag from "@/components/StatusTag.vue";
import { useSettingsStore } from "@/stores/settings";
import type { AssetFormModel } from "@/utils/assetForm";
import { lifecycleDateField, lifecycleDateHint } from "@/utils/lifecycle";

const props = withDefaults(
  defineProps<{
    form: AssetFormModel;
    mode: "create" | "edit";
    owners: string[];
    embedded?: boolean;
    canField?: (key: string) => boolean;
    isMasked?: (key: string) => boolean;
    /** 详情页编辑态已有独立「关联材料」卡片，隐藏组件内 05 分组避免重复 */
    showMaterials?: boolean;
    materialsHint?: string;
  }>(),
  {
    embedded: false,
    canField: () => true,
    isMasked: () => false,
    showMaterials: true,
    materialsHint: "文件会在案件创建成功后自动上传归档，也可创建后在案件详情页补充。",
  },
);

const emit = defineEmits<{ "go-flow": [] }>();
const settingsStore = useSettingsStore();

function visible(key: string): boolean {
  if (props.mode === "create") return true;
  return props.canField(key) && !props.isMasked(key);
}

function rowClass(a: string, b: string) {
  return { "field-row": true, "field-row-single": !(visible(a) && visible(b)) };
}

const FALLBACK_TYPES = ["发明专利", "实用新型", "外观设计", "软件著作权"];
const FALLBACK_STAGES = ["草稿", "撰写中", "审核中", "待提交", "提交跟进", "已受理", "待答复", "已授权"];
const types = computed(() => (settingsStore.ipTypes.length ? settingsStore.ipTypes : FALLBACK_TYPES));
const stages = computed(() => {
  const names = (settingsStore.settings?.dicts.stage ?? [])
    .filter((item) => item.enabled)
    .map((item) => item.name);
  return names.length ? names : FALLBACK_STAGES;
});
const legalStatusOptions = computed(() =>
  (settingsStore.settings?.dicts.legal_status ?? [])
    .filter((item) => item.enabled)
    .map((item) => item.name),
);
const templates = computed(() => settingsStore.settings?.templates ?? []);
const companies = computed(() => settingsStore.companies);
const agencies = computed(() => settingsStore.agencies);
function centersOf(company: string): string[] {
  return settingsStore.companyChildren[company] ?? [];
}
const templateHint = computed(() => {
  const tpl = templates.value.find((item) => item.id === props.form.template_id);
  if (!tpl) return "";
  return tpl.description || `阶段：${tpl.stages.join(" → ")}`;
});

const effectiveLegalStatus = computed(
  () =>
    props.form.legal_status ||
    settingsStore.settings?.workflow_policy?.stage_status_map?.[props.form.stage] ||
    "未提交",
);
const eventDateField = computed(() =>
  lifecycleDateField(props.form.legal_status, settingsStore.settings?.lifecycle_date_rules),
);
const eventDateHint = computed(() =>
  lifecycleDateHint(props.form.legal_status, settingsStore.settings?.lifecycle_date_rules),
);
const eventAllowed = computed(() =>
  eventDateField.value ? visible(eventDateField.value) : false,
);
const eventDateValue = computed({
  get: () =>
    eventDateField.value === "rejected_on"
      ? props.form.rejected_on
      : props.form.terminated_on,
  set: (value: string | null) => {
    if (eventDateField.value === "rejected_on") props.form.rejected_on = value;
    else if (eventDateField.value === "terminated_on") props.form.terminated_on = value;
  },
});
</script>

<style scoped>
.form-sections {
  display: flex;
  flex-direction: column;
  gap: 22px;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-top: 18px;
}

.field label {
  color: var(--ink-2);
  font-size: var(--fs-xs);
  font-weight: 500;
}

.field-placeholder {
  pointer-events: none;
}

.field-sublabel {
  color: var(--muted-strong);
  font-weight: 400;
}

.field-row {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 18px;
}

.field-row-single {
  grid-template-columns: minmax(0, 1fr);
}

/* 发明人（全部的人）占两列，但高度与单行输入框保持一致 */
.field-inventors {
  grid-column: 1 / -1;
}

.field :deep(.el-select),
.field :deep(.el-date-editor) {
  width: 100%;
}

.field-hint {
  margin: 0;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  line-height: 1.6;
}

.fee-hint {
  min-height: 32px;
  padding: 7px 10px;
  border-radius: 8px;
  background: var(--surface-soft);
}

.lifecycle-note {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  margin: 14px 0 18px;
  padding: 10px 12px;
  border: 1px solid var(--line);
  border-radius: 9px;
  background: var(--surface-soft);
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  line-height: 1.55;
}

.lifecycle-note :deep(svg) {
  flex-shrink: 0;
  margin-top: 2px;
  color: var(--primary);
}

.lifecycle-note strong {
  color: var(--ink);
  font-size: var(--fs-sm);
}

.lifecycle-note p {
  margin: 3px 0 0;
}

.lifecycle-note.is-event {
  border-color: #d8c39b;
  background: #fdf8ef;
}

.lifecycle-note.is-event :deep(svg) {
  color: #a9762c;
}

.event-date-row {
  margin-top: 18px;
  padding: 12px 14px;
  border: 1px solid #ead9b8;
  border-radius: 10px;
  background: #fffcf6;
}

.event-date-row > .field {
  margin-top: 0;
}

.tpl-option {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.tpl-option-hint {
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.required {
  color: var(--red-ink);
}

.field-label-tip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.label-tip-btn {
  display: inline-grid;
  width: 18px;
  height: 18px;
  padding: 0;
  border: 0;
  background: transparent;
  color: var(--muted);
  cursor: pointer;
  place-items: center;
}

.label-tip-btn:hover {
  color: var(--primary);
}

.stage-lock-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  min-height: 32px;
  padding: 5px 10px;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: var(--surface-soft);
  font-size: var(--fs-xs);
}

.stage-lock-sep {
  width: 1px;
  height: 14px;
  background: var(--line-strong);
}

.stage-lock-icon {
  color: var(--muted);
}

.stage-lock-text {
  color: var(--muted-strong);
}

.stage-lock-link {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  margin-left: auto;
  padding: 0;
  border: 0;
  background: transparent;
  color: var(--primary);
  font-size: var(--fs-xs);
  font-weight: 600;
  cursor: pointer;
}

.stage-lock-link:hover {
  text-decoration: underline;
}

/* 备注：独立白底块，无小标题 */
.note-block > .field {
  margin-top: 0;
}

/* 嵌入详情页时以扁平分组呈现，不重复套卡片阴影 */
.form-sections.embedded {
  gap: 0;
}

.form-sections.embedded .group-card {
  padding: 6px 0 0;
  border: 0;
  border-radius: 0;
  background: transparent;
  box-shadow: none;
}

.form-sections.embedded .group-card + .group-card {
  margin-top: 18px;
  padding-top: 18px;
  border-top: 1px solid var(--line);
}

.form-sections.embedded .form-group-head {
  padding-bottom: 12px;
}

/* 备注嵌入编辑态：与分组之间用分隔线衔接，不套卡片 */
.note-block.embedded {
  margin-top: 18px;
  padding: 18px 0 0;
  border: 0;
  border-top: 1px solid var(--line);
  border-radius: 0;
  background: transparent;
  box-shadow: none;
}

@media (max-width: 640px) {
  .field-row {
    grid-template-columns: minmax(0, 1fr);
    gap: 0;
  }

  .field-placeholder {
    display: none;
  }
}
</style>
