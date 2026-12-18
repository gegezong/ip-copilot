<template>
  <el-dialog
    :model-value="modelValue"
    :title="isEdit ? '编辑进展记录' : '登记新进展'"
    width="680px"
    append-to-body
    class="pe-dialog"
    @update:model-value="onDialogVisibleChange"
    @closed="onClosed"
  >
    <el-form label-position="top" class="pe-form">
      <div class="pe-grid">
        <el-form-item required>
          <template #label>
            <span class="pe-label">事件类型</span>
          </template>
          <el-select
            v-model="form.event_type"
            filterable
            allow-create
            default-first-option
            placeholder="选择常用类型，或直接输入自定义类型"
            style="width: 100%"
          >
            <el-option-group
              v-for="group in EVENT_TYPE_GROUPS"
              :key="group.label"
              :label="group.label"
            >
              <el-option
                v-for="item in group.options"
                :key="item"
                :label="item"
                :value="item"
              />
            </el-option-group>
          </el-select>
        </el-form-item>

        <el-form-item required>
          <template #label>
            <span class="pe-label">发生时间</span>
          </template>
          <el-date-picker
            v-model="form.occurred_local"
            type="datetime"
            format="YYYY-MM-DD HH:mm"
            value-format="YYYY-MM-DD HH:mm:ss"
            placeholder="选择事件实际发生时间"
            :clearable="false"
            style="width: 100%"
          />
        </el-form-item>

        <el-form-item>
          <template #label>
            <span class="pe-label">来源渠道</span>
          </template>
          <el-select
            v-model="form.source"
            filterable
            allow-create
            default-first-option
            placeholder="官方 / 代理机构 / 客户 / 自定义"
            style="width: 100%"
          >
            <el-option v-for="item in SOURCE_OPTIONS" :key="item" :label="item" :value="item" />
          </el-select>
        </el-form-item>

        <el-form-item>
          <template #label>
            <span class="pe-label">来源说明 / 文号</span>
          </template>
          <el-input
            v-model="form.source_detail"
            maxlength="128"
            placeholder="例如：国家知识产权局 · 第一次审查意见通知书"
          />
        </el-form-item>

        <el-form-item>
          <template #label>
            <span class="pe-label">当前处理方</span>
          </template>
          <el-select
            v-model="form.handler"
            filterable
            allow-create
            default-first-option
            clearable
            placeholder="谁在跟进这件事（个人 / 机构）"
            style="width: 100%"
          >
            <el-option v-for="name in handlerOptions" :key="name" :label="name" :value="name" />
          </el-select>
        </el-form-item>

        <el-form-item>
          <template #label>
            <span class="pe-label">阶段变更</span>
          </template>
          <el-select
            v-model="form.stage_to"
            clearable
            filterable
            placeholder="本次事件是否推动阶段变化（可不选）"
            style="width: 100%"
          >
            <el-option
              v-for="stage in stageOptions"
              :key="stage"
              :label="stage"
              :value="stage"
            />
          </el-select>
        </el-form-item>
      </div>

      <el-form-item>
        <template #label>
          <span class="pe-label">源材料</span>
          <span class="pe-label-hint">输入名称后回车或点「添加」；也可直接点选案件已归档文件</span>
        </template>
        <div class="mat-editor">
          <div v-if="form.materials.length" class="mat-chips">
            <span v-for="(name, index) in form.materials" :key="`${name}-${index}`" class="mat-chip">
              <AppIcon name="doc" :size="12" />
              <span class="mat-chip-name" :title="name">{{ name }}</span>
              <button
                class="mat-chip-x"
                type="button"
                title="移除"
                @click="removeMaterial(index)"
              >
                <AppIcon name="close" :size="11" />
              </button>
            </span>
          </div>
          <div class="mat-input-row">
            <el-input
              v-model="materialDraft"
              maxlength="128"
              placeholder="例如：审查意见通知书.pdf、对比文件1"
              @keyup.enter="addMaterial()"
            />
            <button class="btn btn-ghost mat-add-btn" type="button" @click="addMaterial()">
              添加
            </button>
          </div>
          <div v-if="materialSuggestions.length" class="mat-suggest">
            <span class="mat-suggest-label">已归档文件：</span>
            <button
              v-for="name in materialSuggestions"
              :key="name"
              class="mat-suggest-chip"
              type="button"
              :title="`添加 ${name}`"
              @click="addMaterial(name)"
            >
              <AppIcon name="plus" :size="11" />
              {{ name }}
            </button>
          </div>
        </div>
      </el-form-item>

      <el-form-item>
        <template #label>
          <span class="pe-label">沟通内容 / 进展说明</span>
        </template>
        <el-input
          v-model="form.content"
          type="textarea"
          :rows="5"
          maxlength="4000"
          show-word-limit
          placeholder="记录沟通要点、官方意见、答复思路、待办约定等；时间线会自动呈现这段内容"
        />
      </el-form-item>
    </el-form>

    <template #footer>
      <div class="pe-footer">
        <span class="pe-footer-hint">提交后自动生成进展时间线，阶段变更会同步到案件主阶段</span>
        <span class="pe-footer-actions">
          <button class="btn btn-ghost" type="button" :disabled="submitting" @click="emit('close')">
            取消
          </button>
          <button class="btn btn-primary" type="button" :disabled="submitting" @click="submit">
            {{ submitting ? "保存中…" : isEdit ? "保存修改" : "登记进展" }}
          </button>
        </span>
      </div>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { computed, reactive, ref, watch } from "vue";
import { ElMessage } from "element-plus";
import AppIcon from "@/components/AppIcon.vue";
import { api } from "@/api/client";
import type { AssetDetail, ProgressEvent } from "@/types/ip";
import { parseServerDateTime } from "@/utils/format";

const props = defineProps<{
  modelValue: boolean;
  asset: AssetDetail;
  event?: ProgressEvent | null;
  stageOptions?: string[];
  owners?: string[];
}>();

const emit = defineEmits<{
  (e: "close"): void;
  (e: "saved"): void;
}>();

const EVENT_TYPE_GROUPS: { label: string; options: string[] }[] = [
  {
    label: "官方文书",
    options: [
      "受理通知",
      "第一次审查意见",
      "第N次审查意见",
      "审查意见答复",
      "补正通知",
      "驳回决定",
      "复审请求",
      "授权通知",
      "办理登记手续通知",
      "缴费通知",
      "年费缴纳",
    ],
  },
  {
    label: "沟通协作",
    options: [
      "代理机构沟通",
      "客户沟通",
      "电话会议",
      "内部评审",
      "复核意见",
      "材料交接",
    ],
  },
  {
    label: "其他",
    options: ["检索报告", "市场 / 竞品动态", "其他进展"],
  },
];

const SOURCE_OPTIONS = ["官方（国知局）", "代理机构", "客户（申请人）", "内部记录", "其他来源"];

const FALLBACK_STAGES = [
  "草稿",
  "撰写中",
  "审核中",
  "待提交",
  "提交跟进",
  "已受理",
  "待答复",
  "已授权",
  "已驳回",
  "已失效",
];

const isEdit = computed(() => Boolean(props.event?.id));
const submitting = ref(false);

const form = reactive({
  event_type: "",
  occurred_local: "",
  source: "代理机构",
  source_detail: "",
  handler: "",
  stage_to: "",
  materials: [] as string[],
  content: "",
});

const stageOptions = computed(() =>
  props.stageOptions?.length ? props.stageOptions : FALLBACK_STAGES,
);

const materialOptions = computed(() => {
  const names = (props.asset.documents ?? []).map((doc) => doc.name).filter(Boolean);
  return [...new Set(names)];
});

// 自研标签输入：避免 allow-create 下拉中输入未确认即提交导致材料丢失
const materialDraft = ref("");
const materialSuggestions = computed(() =>
  materialOptions.value.filter((name) => !form.materials.includes(name)).slice(0, 8),
);

function addMaterial(raw?: string) {
  const name = (raw ?? materialDraft.value).trim();
  if (!name) return;
  if (!form.materials.includes(name)) form.materials.push(name);
  materialDraft.value = "";
}

function removeMaterial(index: number) {
  form.materials.splice(index, 1);
}

const handlerOptions = computed(() => {
  const candidates = [
    props.asset.owner,
    props.asset.agency,
    ...(props.owners ?? []),
    ...(props.asset.tasks ?? []).map((task) => task.assignee),
  ];
  return [...new Set(candidates.map((name) => (name || "").trim()).filter(Boolean))];
});

function nowLocalPicker(): string {
  const d = new Date();
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`;
}

function toLocalPicker(value?: string | null): string {
  const date = parseServerDateTime(value);
  if (!date) return nowLocalPicker();
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}:${pad(date.getSeconds())}`;
}

watch(
  () => props.modelValue,
  (open) => {
    if (!open) return;
    const event = props.event;
    form.event_type = event?.event_type ?? "";
    form.occurred_local = event ? toLocalPicker(event.occurred_at) : nowLocalPicker();
    form.source = event?.source || "代理机构";
    form.source_detail = event?.source_detail ?? "";
    form.handler = event?.handler || props.asset.owner || "";
    form.stage_to = event?.stage_to ?? "";
    form.materials = [...(event?.materials ?? [])];
    materialDraft.value = "";
    form.content = event?.content ?? "";
  },
);

function onClosed() {
  submitting.value = false;
}

// el-dialog 的 X / 遮罩 / Esc 都会把 modelValue 置为 false
function onDialogVisibleChange(visible: boolean) {
  if (!visible) emit("close");
}

async function submit() {
  if (!form.event_type.trim()) {
    ElMessage.warning("请选择或填写事件类型");
    return;
  }
  if (!form.occurred_local) {
    ElMessage.warning("请选择发生时间");
    return;
  }
  // 用户输入材料名后若未回车，提交时自动收入，避免静默丢失
  if (materialDraft.value.trim()) addMaterial();
  const occurredDate = new Date(form.occurred_local.replace(" ", "T"));
  if (Number.isNaN(occurredDate.getTime())) {
    ElMessage.warning("发生时间格式不正确");
    return;
  }

  const payload = {
    event_type: form.event_type.trim(),
    occurred_at: occurredDate.toISOString(),
    source: form.source.trim() || "内部记录",
    source_detail: form.source_detail.trim(),
    handler: form.handler.trim(),
    stage_to: form.stage_to ?? "",
    content: form.content.trim(),
    materials: form.materials.map((m) => m.trim()).filter(Boolean),
  };

  submitting.value = true;
  try {
    if (props.event?.id) {
      await api.updateProgressEvent(props.asset.id, props.event.id, payload);
      ElMessage.success("进展记录已更新");
    } else {
      await api.createProgressEvent(props.asset.id, payload);
      ElMessage.success("进展已登记，地图已更新");
    }
    emit("saved");
    emit("close");
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "保存失败，请重试");
  } finally {
    submitting.value = false;
  }
}
</script>

<style scoped>
.pe-form :deep(.el-form-item__label) {
  padding-bottom: 6px;
  line-height: 1.4;
}

.pe-label {
  color: var(--ink);
  font-size: var(--fs-sm);
  font-weight: 600;
}

.pe-label-hint {
  margin-left: 8px;
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
  font-weight: 400;
}

.pe-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0 16px;
}

/* 源材料标签编辑器 */
.mat-editor {
  display: flex;
  flex-direction: column;
  gap: 8px;
  width: 100%;
}

.mat-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.mat-chip {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  max-width: 100%;
  padding: 4px 6px 4px 9px;
  border: 1px solid rgba(46, 91, 69, 0.18);
  border-radius: var(--radius-sm);
  background: var(--primary-soft);
  color: var(--green-ink);
  font-size: var(--fs-2xs);
  line-height: 1.4;
}

.mat-chip-name {
  max-width: 320px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.mat-chip-x {
  display: inline-flex;
  flex: none;
  align-items: center;
  justify-content: center;
  width: 16px;
  height: 16px;
  padding: 0;
  border: none;
  border-radius: 50%;
  background: transparent;
  color: inherit;
  cursor: pointer;
  opacity: 0.6;
  transition:
    opacity 0.15s ease,
    background 0.15s ease;
}

.mat-chip-x:hover {
  background: rgba(46, 91, 69, 0.12);
  opacity: 1;
}

.mat-chip-x:focus-visible {
  opacity: 1;
  outline: 2px solid var(--primary);
  outline-offset: 1px;
}

.mat-chip-x:disabled {
  cursor: not-allowed;
  opacity: 0.5;
}

.mat-input-row {
  display: flex;
  gap: 8px;
}

.mat-input-row .el-input {
  flex: 1;
}

.mat-add-btn {
  flex: none;
  height: 32px;
}

.mat-suggest {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}

.mat-suggest-label {
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
}

.mat-suggest-chip {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  max-width: 260px;
  padding: 3px 9px;
  border: 1px dashed var(--line);
  border-radius: 999px;
  background: var(--surface);
  color: var(--ink-2);
  font-family: inherit;
  font-size: var(--fs-2xs);
  cursor: pointer;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  transition:
    border-color 0.15s ease,
    color 0.15s ease,
    background 0.15s ease;
}

.mat-suggest-chip:hover {
  border-color: var(--primary);
  background: var(--primary-soft);
  color: var(--primary);
}

.mat-suggest-chip:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: 1px;
}

.mat-suggest-chip:disabled {
  cursor: not-allowed;
  opacity: 0.5;
}

.pe-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}

.pe-footer-hint {
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
  line-height: 1.5;
  text-align: left;
}

.pe-footer-actions {
  display: inline-flex;
  flex: 0 0 auto;
  gap: 8px;
}

@media (max-width: 640px) {
  .pe-grid {
    grid-template-columns: minmax(0, 1fr);
  }
  .pe-footer {
    flex-direction: column;
    align-items: stretch;
  }
  .pe-footer-actions {
    justify-content: flex-end;
  }
}
</style>
