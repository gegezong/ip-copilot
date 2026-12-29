<template>
  <el-dialog
    v-model="visible"
    :title="dialogTitle"
    width="520px"
    :close-on-click-modal="false"
    append-to-body
  >
    <div class="form-grid">
      <div class="form-field span-2">
        <div class="form-category-hint" :class="form.category">
          <AppIcon :name="form.category === 'fee' ? 'wallet' : 'route'" :size="14" />
          <span>
            {{
              form.category === "fee"
                ? "缴费期限：登记年费 / 官费缴纳节点与预计金额"
                : "案件流程：登记流程节点、审查答复与内部办理节点"
            }}
          </span>
        </div>
      </div>
      <div class="form-field span-2">
        <label>关联案件 <span class="req">*</span></label>
        <div v-if="editingId || presetAsset" class="asset-readonly">{{ assetLabel }}</div>
        <el-select
          v-else
          v-model="form.asset_id"
          filterable
          remote
          clearable
          placeholder="输入案件名称 / 编号搜索"
          :remote-method="searchAssets"
          :loading="assetSearching"
          style="width: 100%"
        >
          <el-option
            v-for="item in assetOptions"
            :key="item.id"
            :label="`${item.name}（${item.case_no}）`"
            :value="item.id"
          />
        </el-select>
      </div>
      <div class="form-field span-2">
        <label>{{ form.category === "fee" ? "费用事项" : "流程事项" }} <span class="req">*</span></label>
        <el-input
          v-model="form.title"
          :placeholder="form.category === 'fee' ? '例如：第 3 年年费缴纳' : '例如：第一次审查意见答复'"
          maxlength="128"
        />
      </div>
      <div class="form-field">
        <label>{{ form.category === "fee" ? "费用类别" : "流程节点类型" }}</label>
        <el-select v-model="form.kind" style="width: 100%">
          <el-option v-for="item in formKinds" :key="item" :label="item" :value="item" />
        </el-select>
      </div>
      <div class="form-field">
        <label>截止日期 <span class="req">*</span></label>
        <el-date-picker
          v-model="form.due_on"
          type="date"
          value-format="YYYY-MM-DD"
          placeholder="YYYY-MM-DD"
          style="width: 100%"
        />
      </div>
      <div v-if="form.category === 'fee'" class="form-field">
        <label>预计金额（元） <span class="req">*</span></label>
        <div class="amount-field">
          <span class="amount-prefix">¥</span>
          <el-input-number
            v-model="form.amount"
            :min="0"
            :step="100"
            :precision="2"
            :controls="false"
            class="amount-number"
          />
        </div>
      </div>
      <div class="form-field">
        <label>状态</label>
        <el-select v-model="form.status" style="width: 100%">
          <el-option label="待处理" value="待处理" />
          <el-option label="已完成" value="已完成" />
        </el-select>
      </div>
      <div class="form-field span-2">
        <label>备注</label>
        <el-input
          v-model="form.note"
          type="textarea"
          :rows="2"
          maxlength="256"
          placeholder="来源、核实情况或其他说明（可选）"
        />
      </div>
      <div class="form-field span-2">
        <div class="form-effect-hint" :class="form.category">
          <AppIcon name="info" :size="14" />
          <span>{{ formEffectHint }}</span>
        </div>
      </div>
    </div>
    <template #footer>
      <span class="dialog-footer">
        <button class="btn btn-ghost" type="button" @click="visible = false">
          取消
        </button>
        <button class="btn btn-primary" type="button" :disabled="creating" @click="submit">
          {{ creating ? "保存中…" : editingId ? "保存修改" : "保存期限" }}
        </button>
      </span>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { computed, reactive, ref, watch } from "vue";
import { ElMessage } from "element-plus";
import AppIcon from "@/components/AppIcon.vue";
import { api } from "@/api/client";
import type { AssetBrief, DeadlineItem } from "@/types/ip";
import { requestNoticeRefresh } from "@/utils/notifications";

type DeadlineCategory = "workflow" | "fee";

const FEE_KINDS = ["年费缴纳", "官费缴纳"];
const WORKFLOW_KINDS = ["审查意见答复", "内部节点", "其他"];
function categoryFromKind(kind?: string): DeadlineCategory {
  return kind && FEE_KINDS.includes(kind) ? "fee" : "workflow";
}

const props = defineProps<{
  modelValue: boolean;
  /** 创建模式下锁定的关联案件（案件详情页内新增期限时传入） */
  presetAsset?: { id: number; label: string } | null;
  /** 创建模式的默认分类 */
  initialCategory?: DeadlineCategory;
  /** 创建模式的默认截止日期（如日历页选中的日期） */
  initialDueOn?: string;
  /** 传入则为编辑模式 */
  editItem?: DeadlineItem | null;
}>();

const emit = defineEmits<{
  (e: "update:modelValue", value: boolean): void;
  (e: "saved", item: DeadlineItem): void;
}>();

const visible = computed({
  get: () => props.modelValue,
  set: (value: boolean) => emit("update:modelValue", value),
});

const creating = ref(false);
const editingId = ref<number | null>(null);
const editingAssetLabel = ref("");
const assetSearching = ref(false);
const assetOptions = ref<AssetBrief[]>([]);

const formKinds = computed(() => (form.category === "fee" ? FEE_KINDS : WORKFLOW_KINDS));
const formEffectHint = computed(() => {
  if (form.category === "fee") {
    return form.status === "已完成"
      ? "保存为已完成：不会生成提醒待办，费用管理会记录为已缴费。"
      : "保存后会同步生成一条「缴费提醒」待办，并在「费用管理」登记对应待缴费用；办结期限时两处同步完成。";
  }
  return form.status === "已完成"
    ? "保存为已完成：不会生成提醒待办。"
    : "保存后会同步生成一条「流程提醒」待办；勾选完成提醒会同步办结该期限。";
});
const dialogTitle = computed(() =>
  editingId.value
    ? "编辑期限"
    : form.category === "fee"
      ? "添加缴费期限"
      : "添加流程期限",
);
const assetLabel = computed(() => {
  if (editingId.value) return editingAssetLabel.value;
  return props.presetAsset?.label ?? "";
});

const form = reactive({
  asset_id: null as number | null,
  title: "",
  kind: "内部节点",
  category: "workflow" as DeadlineCategory,
  due_on: "",
  status: "待处理",
  amount: 0,
  note: "",
});

// 每次打开时按模式初始化：编辑回填 / 新建按预设案件与分类初始化
watch(
  () => props.modelValue,
  (open) => {
    if (!open) return;
    const item = props.editItem;
    if (item) {
      editingId.value = item.id;
      editingAssetLabel.value = `${item.asset_name}${
        item.case_no ? `（${item.case_no}）` : ""
      }`;
      form.asset_id = item.asset_id;
      form.title = item.title;
      form.category = item.category ?? categoryFromKind(item.kind);
      form.kind = item.kind;
      form.due_on = item.due_on.slice(0, 10);
      form.status = item.status;
      form.amount = item.amount ?? 0;
      form.note = item.note ?? "";
      // 编辑历史数据时若类别与当前可选类型不一致，自动校正
      if (!formKinds.value.includes(form.kind)) {
        form.kind = form.category === "fee" ? "年费缴纳" : "内部节点";
      }
      return;
    }
    editingId.value = null;
    editingAssetLabel.value = "";
    form.asset_id = props.presetAsset?.id ?? null;
    form.title = "";
    form.category = props.initialCategory ?? "workflow";
    form.kind = form.category === "fee" ? "年费缴纳" : "内部节点";
    form.due_on = props.initialDueOn ?? "";
    form.status = "待处理";
    form.amount = 0;
    form.note = "";
    if (!props.presetAsset && !assetOptions.value.length) {
      void searchAssets("");
    }
  },
);

async function searchAssets(keyword: string) {
  assetSearching.value = true;
  try {
    const page = await api.assets({ search: keyword.trim(), page: 1, page_size: 20 });
    assetOptions.value = page.items;
  } catch {
    assetOptions.value = [];
  } finally {
    assetSearching.value = false;
  }
}

async function submit() {
  if (!editingId.value && !form.asset_id) {
    ElMessage.warning("请选择关联案件");
    return;
  }
  if (!form.title.trim()) {
    ElMessage.warning("请填写期限标题");
    return;
  }
  if (!form.due_on) {
    ElMessage.warning("请选择截止日期");
    return;
  }
  if (!formKinds.value.includes(form.kind)) {
    ElMessage.warning(`请选择${form.category === "fee" ? "费用类别" : "流程节点类型"}`);
    return;
  }
  if (form.category === "fee" && !(form.amount > 0)) {
    ElMessage.warning("请填写预计金额");
    return;
  }
  creating.value = true;
  try {
    let saved: DeadlineItem;
    if (editingId.value) {
      saved = await api.updateDeadline(editingId.value, {
        title: form.title.trim(),
        kind: form.kind,
        category: form.category,
        due_on: form.due_on,
        status: form.status,
        amount: form.category === "fee" ? form.amount : 0,
        note: form.note.trim(),
      });
      ElMessage.success(`期限已更新：${saved.title}（${saved.due_label}）`);
    } else {
      saved = await api.createDeadline({
        asset_id: form.asset_id as number,
        title: form.title.trim(),
        kind: form.kind,
        category: form.category,
        due_on: form.due_on,
        status: form.status,
        amount: form.category === "fee" ? form.amount : 0,
        note: form.note.trim(),
      });
      ElMessage.success(`期限已添加：${saved.title}（${saved.due_label}）`);
    }
    // 期限变化后通知铃铛立即刷新未读角标与提醒列表
    requestNoticeRefresh();
    visible.value = false;
    emit("saved", saved);
  } catch (exc) {
    ElMessage.error(exc instanceof Error ? exc.message : editingId.value ? "保存失败" : "添加失败");
  } finally {
    creating.value = false;
  }
}
</script>

<style scoped>
.form-category-hint {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 10px;
  border-radius: 9px;
  font-size: var(--fs-xs);
}

.form-category-hint.workflow {
  background: var(--primary-soft);
  color: var(--primary);
}

.form-category-hint.fee {
  background: #fff0dc;
  color: #c45d08;
}

/* 添加期限表单 */
.form-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px 16px;
}

.form-field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.form-field.span-2 {
  grid-column: span 2;
}

.form-field label {
  color: var(--ink-2);
  font-size: var(--fs-xs);
  font-weight: 600;
}

.form-field .req {
  color: var(--red-ink);
}

.asset-readonly {
  display: flex;
  align-items: center;
  min-height: 32px;
  padding: 6px 11px;
  border: 1px solid var(--line);
  border-radius: var(--radius-sm);
  background: var(--surface-soft);
  color: var(--ink-2);
  font-size: var(--fs-sm);
}

.form-effect-hint {
  display: flex;
  align-items: flex-start;
  gap: 7px;
  padding: 8px 10px;
  border-radius: 9px;
  background: var(--surface-soft);
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  line-height: 1.55;
}

.form-effect-hint :deep(svg) {
  flex: none;
  margin-top: 2px;
}

.form-effect-hint.fee {
  background: #fff7ec;
  color: #9a5b1c;
}

.amount-field {
  position: relative;
  display: flex;
  align-items: center;
  width: 100%;
}

.amount-prefix {
  position: absolute;
  left: 11px;
  z-index: 1;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  pointer-events: none;
}

.amount-field :deep(.amount-number) {
  width: 100%;
}

.amount-field :deep(.amount-number .el-input__wrapper) {
  padding-left: 24px;
  padding-right: 10px;
}

.amount-field :deep(.amount-number .el-input__inner) {
  text-align: left;
  font-variant-numeric: tabular-nums;
}

.dialog-footer {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
}

@media (max-width: 640px) {
  .form-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .form-field.span-2 {
    grid-column: span 1;
  }
}
</style>
