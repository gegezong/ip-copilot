<template>
  <div class="page">
    <div>
      <router-link class="back-link" :to="backLink.to">
        <AppIcon name="chevron-left" :size="14" />
        {{ backLink.label }}
      </router-link>
    </div>

    <section class="page-head">
      <div>
        <h1 class="page-title">新建案件</h1>
        <p class="page-subtitle">
          按分组录入案件档案，带 <span class="required">*</span> 的字段为必填项；创建后可在详情页由专利管理员推进状态与流程。
        </p>
      </div>
    </section>

    <div class="create-grid">
      <div class="stack">
        <!-- 01 基本信息 -->
        <section class="card group-card">
          <div class="group-head">
            <span class="group-index">01</span>
            <div>
              <h2 class="group-title">基本信息</h2>
              <p class="group-hint">案件名称、专利类型、发明人与申请主体为必填项。</p>
            </div>
          </div>

          <div class="field">
            <label>案件名称 <span class="required">*</span></label>
            <el-input
              v-model="form.name"
              placeholder="如：一种基于……的方法及装置"
              maxlength="200"
              clearable
            />
          </div>

          <div class="field-row">
            <div class="field">
              <label>申请号</label>
              <el-input v-model="form.application_no" placeholder="如：CN202410000000.0" clearable />
            </div>
            <div class="field">
              <label>专利类型 <span class="required">*</span></label>
              <el-select v-model="form.ip_type" placeholder="选择专利类型">
                <el-option v-for="item in types" :key="item" :label="item" :value="item" />
              </el-select>
            </div>
          </div>

          <div class="field-row">
            <div class="field">
              <label>发明人 <span class="required">*</span></label>
              <InventorInput v-model="form.inventors" placeholder="输入姓名后回车，可继续添加" />
            </div>
            <div class="field">
              <label>申请人 / 申请单位 <span class="required">*</span></label>
              <el-input v-model="form.applicant" placeholder="如：某某科技有限公司" clearable />
            </div>
          </div>

          <div class="field-row">
            <div class="field">
              <label>所属公司 <span class="required">*</span></label>
              <el-select v-model="form.company" placeholder="请选择所属公司">
                <el-option v-for="item in companies" :key="item" :label="item" :value="item" />
              </el-select>
            </div>
            <div class="field">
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

          <div class="field-row">
            <div class="field">
              <label>代理机构</label>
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
            <div class="field">
              <label>授权号 / 登记号</label>
              <el-input v-model="form.grant_no" placeholder="授权后补充，如：CN1123..." clearable />
            </div>
          </div>

          <div class="field-row">
            <div class="field">
              <label>是否质押</label>
              <el-select v-model="form.pledge_status">
                <el-option label="否" value="否" />
                <el-option label="是" value="是" />
              </el-select>
            </div>
            <div class="field">
              <label>RD 编号</label>
              <el-input v-model="form.rd_code" placeholder="内部研发项目编号（选填）" clearable />
            </div>
          </div>
        </section>

        <!-- 02 时间与费用 -->
        <section class="card group-card">
          <div class="group-head">
            <span class="group-index">02</span>
            <div>
              <h2 class="group-title">时间与费用</h2>
              <p class="group-hint">申请日决定年费周期，缴费截止日用于到期提醒。</p>
            </div>
          </div>

          <div class="lifecycle-note" :class="{ 'is-event': !!eventDateField }">
            <AppIcon name="info" :size="15" />
            <div>
              <strong>当前法律状态：{{ effectiveLegalStatus }}</strong>
              <p>{{ eventDateHint }}</p>
            </div>
          </div>

          <div class="field-row">
            <div class="field">
              <label>申请日</label>
              <el-date-picker
                v-model="form.filed_on"
                type="date"
                value-format="YYYY-MM-DD"
                placeholder="选择日期"
                style="width: 100%"
              />
            </div>
            <div class="field">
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

          <div v-if="eventDateField" class="field-row event-date-row">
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

          <div class="field-row">
            <div class="field">
              <label>年费缴纳截止日</label>
              <el-date-picker
                v-model="form.fee_due"
                type="date"
                value-format="YYYY-MM-DD"
                placeholder="选择日期"
                style="width: 100%"
              />
            </div>
            <div class="field">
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
            <div class="field">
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

        <!-- 03 流程与归属 -->
        <section class="card group-card">
          <div class="group-head">
            <span class="group-index">03</span>
            <div>
              <h2 class="group-title">流程与归属</h2>
              <p class="group-hint">
                指定初始生命周期状态与流程模板；后续阶段推进、回退与归档由专利管理员在案件详情页操作。
              </p>
            </div>
          </div>

          <div class="field-row">
            <div class="field">
              <label>生命周期状态 <span class="required">*</span></label>
              <el-select v-model="form.stage" placeholder="选择生命周期状态">
                <el-option v-for="item in stages" :key="item" :label="item" :value="item" />
              </el-select>
              <span class="field-hint">法律状态默认按阶段带出建议值，可在下方单独指定</span>
            </div>
            <div class="field">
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
          </div>

          <div class="field-row">
            <div class="field">
              <label>案件负责人 <span class="required">*</span></label>
              <el-select v-model="form.owner" filterable placeholder="请选择负责人">
                <el-option v-for="item in owners" :key="item" :label="item" :value="item" />
              </el-select>
            </div>
            <div class="field">
              <label>下一截止日期</label>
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

        <!-- 04 交底材料与备注 -->
        <section class="card group-card">
          <div class="group-head">
            <span class="group-index">04</span>
            <div>
              <h2 class="group-title">交底材料与备注</h2>
              <p class="group-hint">文件会在案件创建成功后自动上传归档，也可创建后在案件详情页补充。</p>
            </div>
          </div>

          <!-- 交底书文本辅助填充 -->
          <div class="ai-box">
            <button class="ai-toggle" type="button" @click="aiOpen = !aiOpen">
              <AppIcon name="sparkle" :size="14" />
              粘贴技术交底书文本，辅助识别字段
              <AppIcon :name="aiOpen ? 'chevron-down' : 'chevron-right'" :size="13" class="ai-chev" />
            </button>
            <div v-if="aiOpen" class="ai-body">
              <el-input
                v-model="aiText"
                type="textarea"
                :rows="4"
                maxlength="4000"
                placeholder="可粘贴交底书或立项文本，例如：&#10;发明名称：一种自适应储能控制方法&#10;发明人：陈思远、林悦&#10;申请人：某某科技有限公司&#10;申请号：CN202610000000.0"
              />
              <div class="ai-actions">
                <span class="ai-note">仅按关键词辅助识别并填入空白字段，结果请人工核对。</span>
                <button class="btn btn-soft btn-small" type="button" @click="parseDisclosure">
                  识别并填充
                </button>
              </div>
              <p v-if="aiResult" class="ai-result">{{ aiResult }}</p>
            </div>
          </div>

          <div
            class="upload-box"
            :class="{ dragging: dragActive }"
            role="button"
            tabindex="0"
            @click="fileInput?.click()"
            @keydown.enter.prevent="fileInput?.click()"
            @dragover.prevent="dragActive = true"
            @dragleave.prevent="dragActive = false"
            @drop.prevent="onDrop"
          >
            <span class="upload-icon">
              <AppIcon name="upload" :size="20" />
            </span>
            <div class="upload-text">
              <div class="upload-title">点击选择，或把文件拖到这里</div>
              <div class="upload-hint">支持 PDF / Word / 图片 / ZIP，单个文件不超过 50 MB，可多选</div>
            </div>
            <input
              ref="fileInput"
              type="file"
              multiple
              hidden
              :accept="acceptTypes"
              @change="onPick"
            />
          </div>

          <ul v-if="files.length" class="file-list">
            <li
              v-for="(item, index) in files"
              :key="`${item.name}-${item.size}-${index}`"
              class="file-row"
            >
              <AppIcon name="doc" :size="15" class="file-icon" />
              <span class="file-name">{{ item.name }}</span>
              <span class="file-size">{{ formatSize(item.size) }}</span>
              <button
                class="file-remove"
                type="button"
                title="移除文件"
                @click.stop="removeFile(index)"
              >
                <AppIcon name="close" :size="12" />
              </button>
            </li>
          </ul>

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
        </section>
      </div>

      <aside class="card tips">
        <h2 class="section-title">填写指引</h2>
        <div class="tip-item">
          <span class="tip-index">01</span>
          <div>
            <div class="tip-title">核对申请主体</div>
            <p>「申请人 / 申请单位」为官方登记全称，与「所属公司」内部归属分开记录。</p>
          </div>
        </div>
        <div class="tip-item">
          <span class="tip-index">02</span>
          <div>
            <div class="tip-title">补全时间与费用</div>
            <p>申请日、授权日与年费截止日会进入期限提醒，金额与状态可留待后续补充。</p>
          </div>
        </div>
        <div class="tip-item">
          <span class="tip-index">03</span>
          <div>
            <div class="tip-title">明确流程归属</div>
            <p>生命周期状态与流程模板决定详情页的阶段序列，负责人用于分派跟进。</p>
          </div>
        </div>
        <div class="divider" />
        <p class="tip-foot">案件编号在创建后自动生成；状态变更需在详情页由专利管理员操作并留痕。</p>
      </aside>
    </div>

    <div class="card footer-bar">
      <span class="muted">
        创建后进入「{{ submitStage }}」环节 · 带 <span class="required">*</span> 为必填
      </span>
      <div class="footer-actions">
        <button class="btn btn-ghost" type="button" @click="router.back()">取消</button>
        <button class="btn btn-ghost" type="button" :disabled="submitting" @click="saveDraft">
          保存草稿
        </button>
        <button class="btn btn-primary" type="button" :disabled="submitting" @click="submit">
          {{ submitting ? "创建中…" : "创建案件" }}
        </button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from "vue";
import { useRouter } from "vue-router";
import { ElMessage } from "element-plus";
import AppIcon from "@/components/AppIcon.vue";
import InventorInput from "@/components/InventorInput.vue";
import { api } from "@/api/client";
import { useSettingsStore } from "@/stores/settings";
import type { AssetCreateInput } from "@/types/ip";
import { formatInventors, formatSize, splitInventors } from "@/utils/format";
import { lifecycleDateField, lifecycleDateHint } from "@/utils/lifecycle";
import { useBackLink } from "@/utils/breadcrumb";

const router = useRouter();
// 「返回」沿访问路径原路返回；直接打开新建页时兜底回案件列表
const backLink = useBackLink({ label: "返回案件列表", to: "/assets" });
const settingsStore = useSettingsStore();
const submitting = ref(false);

// 字典与模板均取自系统设置（管理员可维护），加载前用兜底值
const FALLBACK_TYPES = ["发明专利", "实用新型", "外观设计", "软件著作权"];
const FALLBACK_STAGES = ["草稿", "撰写中", "审核中", "待提交", "提交跟进", "已受理", "待答复", "已授权"];
const types = computed(() => settingsStore.ipTypes.length ? settingsStore.ipTypes : FALLBACK_TYPES);
const stages = computed(() => {
  const names = (settingsStore.settings?.dicts.stage ?? [])
    .filter((item) => item.enabled)
    .map((item) => item.name);
  return names.length ? names : FALLBACK_STAGES;
});
const legalStatusOptions = computed(
  () =>
    (settingsStore.settings?.dicts.legal_status ?? [])
      .filter((item) => item.enabled)
      .map((item) => item.name),
);
const templates = computed(() => settingsStore.settings?.templates ?? []);
const templateHint = computed(() => {
  const tpl = templates.value.find((item) => item.id === form.template_id);
  if (!tpl) return "";
  return tpl.description || `阶段：${tpl.stages.join(" → ")}`;
});
// 公司 / 二级公司 / 代理机构均由系统设置中的字段字典驱动
const companies = computed(() => settingsStore.companies);
const agencies = computed(() => settingsStore.agencies);
function centersOf(company: string): string[] {
  return settingsStore.companyChildren[company] ?? [];
}
const owners = ref(["Alex Morgan", "陈思远", "林悦", "周宁", "许知行", "沈嘉"]);

const form = reactive({
  name: "",
  ip_type: "发明专利",
  application_no: "",
  grant_no: "",
  inventors: "",
  applicant: "",
  company: "达利",
  center: "",
  agency: "",
  pledge_status: "否",
  rd_code: "",
  filed_on: "" as string | null,
  granted_on: "" as string | null,
  rejected_on: "" as string | null,
  terminated_on: "" as string | null,
  fee_due: "" as string,
  fee_amount: 0 as number,
  fee_status: "",
  stage: "撰写中",
  legal_status: "",
  template_id: null as number | null,
  owner: "陈思远",
  due_on: "" as string,
  note: "",
});

const submitStage = computed(() => form.stage || "撰写中");
const effectiveLegalStatus = computed(() =>
  form.legal_status || settingsStore.settings?.workflow_policy?.stage_status_map?.[form.stage] || "未提交",
);
const eventDateField = computed(() =>
  lifecycleDateField(form.legal_status, settingsStore.settings?.lifecycle_date_rules),
);
const eventDateHint = computed(() =>
  lifecycleDateHint(form.legal_status, settingsStore.settings?.lifecycle_date_rules),
);
const eventDateValue = computed({
  get: () => (eventDateField.value === "rejected_on" ? form.rejected_on : form.terminated_on),
  set: (value: string | null) => {
    if (eventDateField.value === "rejected_on") form.rejected_on = value;
    else if (eventDateField.value === "terminated_on") form.terminated_on = value;
  },
});

// 有二级公司的公司必须指定申请中心：默认取第一项；切到其它公司时清掉误选的中心代码
watch(
  [() => form.company, () => settingsStore.settings],
  ([company]) => {
    if (settingsStore.companies.length && !settingsStore.companies.includes(company)) {
      form.company = settingsStore.companies[0];
      return;
    }
    const children = centersOf(company);
    if (children.length) {
      if (!children.includes(form.center)) form.center = children[0];
    } else {
      const belongsToOther = Object.values(settingsStore.companyChildren).some((list) =>
        list.includes(form.center),
      );
      if (belongsToOther) form.center = "";
    }
  },
  { immediate: true },
);

onMounted(async () => {
  void settingsStore.load();
  // 负责人优先使用团队成员，加载失败时保留兜底名单
  try {
    const team = await api.team();
    const names = team.members.map((member) => member.name).filter(Boolean);
    if (names.length) owners.value = names;
    if (!owners.value.includes(form.owner) && owners.value.length) {
      form.owner = owners.value[0];
    }
  } catch {
    /* 团队接口失败时保留默认负责人列表 */
  }
});

// 设置加载后若默认值不在字典中（例如被重命名/停用），切换到第一个可用值
watch(types, (list) => {
  if (list.length && !list.includes(form.ip_type)) form.ip_type = list[0];
});
watch(stages, (list) => {
  if (list.length && !list.includes(form.stage)) {
    form.stage = list.includes("撰写中") ? "撰写中" : list[0];
  }
});

const MAX_FILE_BYTES = 50 * 1024 * 1024;
const acceptTypes = ".pdf,.doc,.docx,.png,.jpg,.jpeg,.zip";
const files = ref<File[]>([]);
const fileInput = ref<HTMLInputElement | null>(null);
const dragActive = ref(false);

function addFiles(list: FileList | File[]) {
  for (const file of Array.from(list)) {
    if (file.size > MAX_FILE_BYTES) {
      ElMessage.warning(`「${file.name}」超过 50 MB，已跳过`);
      continue;
    }
    if (files.value.some((item) => item.name === file.name && item.size === file.size)) {
      continue;
    }
    files.value.push(file);
  }
}

function onPick(event: Event) {
  const input = event.target as HTMLInputElement;
  if (input.files?.length) addFiles(input.files);
  input.value = "";
}

function onDrop(event: DragEvent) {
  dragActive.value = false;
  if (event.dataTransfer?.files.length) addFiles(event.dataTransfer.files);
}

function removeFile(index: number) {
  files.value.splice(index, 1);
}

// 交底书文本辅助识别（纯前端规则，仅填充空白字段）
const aiOpen = ref(false);
const aiText = ref("");
const aiResult = ref("");

function normalizeDate(raw: string): string {
  const match = raw.match(/(\d{4})\D+(\d{1,2})\D+(\d{1,2})/);
  if (!match) return "";
  return `${match[1]}-${match[2].padStart(2, "0")}-${match[3].padStart(2, "0")}`;
}

function parseDisclosure() {
  const text = aiText.value.trim();
  if (!text) {
    ElMessage.warning("请先粘贴交底书文本");
    return;
  }
  const pick = (patterns: RegExp[]): string => {
    for (const pattern of patterns) {
      const matched = text.match(pattern);
      const value = matched?.[1]?.split(/\n/)[0]?.trim();
      if (value) return value;
    }
    return "";
  };
  const found = {
    name: pick([/(?:专利|发明|案件|技术)名称\s*[:：]\s*([^\n]+)/, /名称\s*[:：]\s*([^\n]+)/]),
    inventors: pick([/发明(?:人|者)\s*[:：]\s*([^\n]+)/]),
    applicant: pick([/(?:申请人|申请单位|申请主体)\s*[:：]\s*([^\n]+)/]),
    application_no: pick([/(?:申请号|专利号)\s*[:：]\s*([^\n]+)/]),
    agency: pick([/(?:代理机构|代理公司|专利代理)\s*[:：]\s*([^\n]+)/]),
    filed_on: normalizeDate(pick([/申请日\s*[:：]\s*([^\n]+)/])),
  };
  let count = 0;
  if (found.name && !form.name.trim()) { form.name = found.name; count += 1; }
  if (found.inventors && !form.inventors.trim()) { form.inventors = formatInventors(found.inventors); count += 1; }
  if (found.applicant && !form.applicant.trim()) { form.applicant = found.applicant; count += 1; }
  if (found.application_no && !form.application_no.trim()) {
    form.application_no = found.application_no;
    count += 1;
  }
  if (found.agency && !form.agency.trim()) { form.agency = found.agency; count += 1; }
  if (found.filed_on && !form.filed_on) { form.filed_on = found.filed_on; count += 1; }
  aiResult.value = count
    ? `已识别并填充 ${count} 项（仅填入空白字段），请逐项核对后再提交。`
    : "未识别到可填充的空白字段，可尝试补齐「名称：」「发明人：」等标签后重试。";
}

function firstInventor(): string {
  return splitInventors(form.inventors)[0] ?? "";
}

function validateForm(requireAll: boolean): string {
  if (!form.name.trim()) return "请填写案件名称";
  if (requireAll) {
    if (!form.ip_type) return "请选择专利类型";
    if (!form.inventors.trim()) return "请填写发明人";
    if (!form.applicant.trim()) return "请填写申请人 / 申请单位";
    if (!form.company) return "请选择所属公司";
    const children = centersOf(form.company);
    if (children.length && !children.includes(form.center)) {
      return `${form.company} 必须选择二级公司（申请中心）`;
    }
    if (!form.owner) return "请选择案件负责人";
    if (!form.stage) return "请选择生命周期状态";
  }
  if (form.filed_on && form.granted_on && form.granted_on < form.filed_on) {
    return "授权日期不能早于申请日";
  }
  if (form.fee_due && form.filed_on && form.fee_due < form.filed_on) {
    return "年费缴纳截止日不能早于申请日";
  }
  const eventKey = eventDateField.value;
  const eventValue = eventDateValue.value;
  const eventLabel = eventKey === "rejected_on" ? "驳回通知日期" : "终止 / 失效日期";
  if (requireAll && eventKey && !eventValue) {
    return `请填写${eventLabel}`;
  }
  if (eventValue && form.filed_on && eventValue < form.filed_on) {
    return `${eventLabel}不能早于申请日`;
  }
  if (eventKey === "terminated_on" && eventValue && form.granted_on && eventValue < form.granted_on) {
    return "终止 / 失效日期不能早于授权日期";
  }
  return "";
}

function buildPayload(draft: boolean): AssetCreateInput {
  return {
    name: form.name.trim(),
    ip_type: form.ip_type,
    company: form.company,
    center: form.center.trim(),
    agency: form.agency,
    first_inventor: firstInventor(),
    inventors: formatInventors(form.inventors),
    applicant: form.applicant.trim(),
    owner: form.owner,
    application_no: form.application_no.trim(),
    grant_no: form.grant_no.trim(),
    filed_on: form.filed_on || null,
    granted_on: form.granted_on || null,
    rejected_on: eventDateField.value === "rejected_on" ? form.rejected_on || null : null,
    terminated_on: eventDateField.value === "terminated_on" ? form.terminated_on || null : null,
    rd_code: form.rd_code.trim(),
    pledge_status: form.pledge_status,
    due_on: form.due_on || null,
    note: form.note.trim(),
    stage: draft ? "草稿" : form.stage,
    legal_status: form.legal_status || "",
    template_id: form.template_id ?? null,
    fee_due: form.fee_due || null,
    fee_amount: Number(form.fee_amount) || 0,
    fee_status: form.fee_status,
  };
}

async function create(draft: boolean) {
  const message = validateForm(!draft);
  if (message) {
    ElMessage.warning(message);
    return;
  }
  if (draft && !form.name.trim()) {
    ElMessage.warning("请先填写案件名称");
    return;
  }
  submitting.value = true;
  try {
    const created = await api.createAsset(buildPayload(draft));
    let uploaded = 0;
    for (const file of files.value) {
      try {
        await api.uploadDocument(created.id, file);
        uploaded += 1;
      } catch {
        ElMessage.warning(`附件「${file.name}」上传失败，可在案件详情页重新补充`);
      }
    }
    const label = draft ? "草稿已保存" : "案件已创建";
    ElMessage.success(uploaded ? `${label}，${uploaded} 个附件已归档` : label);
    router.push(`/assets/${created.id}`);
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "创建失败");
  } finally {
    submitting.value = false;
  }
}

function submit() {
  void create(false);
}

function saveDraft() {
  void create(true);
}
</script>

<style scoped>
.back-link {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.create-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 300px;
  gap: 22px;
  align-items: start;
}

.stack {
  display: flex;
  flex-direction: column;
  gap: 22px;
}

.section-title {
  font-size: var(--fs-md);
  font-weight: 700;
}

.required {
  color: var(--red-ink);
}

/* 分组卡片 */
.group-head {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding-bottom: 16px;
  margin-bottom: 4px;
  border-bottom: 1px solid var(--line);
}

.group-index {
  display: grid;
  flex: 0 0 30px;
  height: 30px;
  border-radius: 9px;
  background: var(--primary-soft);
  color: var(--primary);
  font-size: var(--fs-xs);
  font-weight: 700;
  place-items: center;
}

.group-title {
  font-size: var(--fs-md);
  font-weight: 700;
  line-height: 1.4;
}

.group-hint {
  margin-top: 4px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  line-height: 1.6;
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

.field-row {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 18px;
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
  margin-top: 4px;
  padding: 12px 14px;
  border: 1px solid #ead9b8;
  border-radius: 10px;
  background: #fffcf6;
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

/* 交底书辅助识别 */
.ai-box {
  margin-top: 18px;
  border: 1px solid var(--line);
  border-radius: 12px;
  background: var(--surface-soft);
  overflow: hidden;
}

.ai-toggle {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  padding: 11px 14px;
  border: 0;
  background: transparent;
  color: var(--primary);
  font-size: var(--fs-xs);
  font-weight: 600;
  text-align: left;
  cursor: pointer;
}

.ai-toggle:hover {
  background: var(--primary-soft);
}

.ai-chev {
  margin-left: auto;
}

.ai-body {
  padding: 0 14px 14px;
}

.ai-actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-top: 10px;
}

.ai-note {
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  line-height: 1.5;
}

.ai-result {
  margin: 10px 0 0;
  padding: 8px 10px;
  border-radius: 8px;
  background: var(--primary-soft);
  color: var(--primary);
  font-size: var(--fs-xs);
  line-height: 1.6;
}

.upload-box {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 24px 22px;
  margin-top: 18px;
  border: 1px dashed var(--line);
  border-radius: var(--radius-lg);
  background: var(--surface-soft);
  color: var(--primary);
  cursor: pointer;
  transition: border-color 0.16s ease, background 0.16s ease;
}

.upload-box:focus-within {
  border-color: var(--primary);
  box-shadow: var(--focus-ring);
}

.upload-box:hover,
.upload-box.dragging {
  border-color: var(--primary);
  background: var(--primary-soft);
}

.upload-icon {
  display: grid;
  flex: 0 0 42px;
  height: 42px;
  border-radius: 11px;
  background: var(--primary-soft);
  color: var(--primary);
  place-items: center;
}

.upload-box.dragging .upload-icon {
  background: var(--surface);
}

.upload-title {
  color: var(--ink);
  font-size: var(--fs-sm);
  font-weight: 600;
}

.upload-hint {
  margin-top: 5px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  line-height: 1.5;
}

.file-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin: 14px 0 0;
  padding: 0;
  list-style: none;
}

.file-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 11px 14px;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: var(--surface);
}

.file-icon {
  color: var(--primary);
}

.file-name {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  color: var(--ink);
  font-size: var(--fs-xs);
  font-weight: 500;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.file-size {
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  white-space: nowrap;
}

.file-remove {
  display: grid;
  width: 24px;
  height: 24px;
  padding: 0;
  border: 0;
  border-radius: 7px;
  background: transparent;
  color: var(--muted-strong);
  cursor: pointer;
  place-items: center;
}

.file-remove:hover {
  background: var(--red);
  color: var(--red-ink);
}

.tips {
  position: sticky;
  top: 20px;
}

.tip-item {
  display: flex;
  gap: 12px;
  margin-top: 20px;
}

.tip-index {
  color: var(--primary);
  font-size: var(--fs-xs);
  font-weight: 700;
}

.tip-title {
  font-size: var(--fs-xs);
  font-weight: 600;
}

.tip-item p {
  margin-top: 4px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  line-height: 1.6;
}

.divider {
  margin: 20px 0 12px;
}

.tip-foot {
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  line-height: 1.7;
}

.footer-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 18px 24px;
  margin-top: 22px;
}

.footer-actions {
  display: flex;
  gap: 10px;
}

@media (max-width: 1100px) {
  .create-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .tips {
    position: static;
  }
}

@media (max-width: 640px) {
  .field-row {
    grid-template-columns: minmax(0, 1fr);
    gap: 0;
  }

  .field-placeholder {
    display: none;
  }

  .footer-bar {
    flex-direction: column;
    align-items: flex-start;
  }
}
</style>
