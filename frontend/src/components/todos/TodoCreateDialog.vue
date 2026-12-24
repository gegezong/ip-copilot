<template>
  <el-dialog
    :model-value="modelValue"
    title="新建待办"
    width="520px"
    @update:model-value="$emit('close')"
  >
    <el-form label-position="top">
      <el-form-item label="事项标题" required>
        <el-input
          v-model="form.title"
          placeholder="请输入待办事项标题，例如：补交客户签字文件"
          maxlength="128"
          @keyup.enter="submit"
        />
      </el-form-item>
      <el-form-item label="关联案件（可选）">
        <el-select
          v-model="form.asset_id"
          filterable
          clearable
          placeholder="搜索案件名称或案号"
          style="width: 100%"
          @focus="loadAssets"
        >
          <el-option
            v-for="asset in assets"
            :key="asset.id"
            :label="`${asset.name} · ${asset.case_no}`"
            :value="asset.id"
          />
        </el-select>
      </el-form-item>
      <div class="form-row">
        <el-form-item label="内部跟进人">
          <el-input v-model="form.assignee" placeholder="选填，留空默认跟随案件负责人" maxlength="64" />
        </el-form-item>
        <el-form-item label="外部对接人">
          <el-input v-model="form.external_owner" placeholder="选填，姓名" maxlength="64" />
        </el-form-item>
      </div>
      <div class="form-row">
        <el-form-item label="优先级">
          <el-select v-model="form.priority" style="width: 140px">
            <el-option label="高" value="高" />
            <el-option label="普通" value="普通" />
            <el-option label="低" value="低" />
          </el-select>
        </el-form-item>
        <el-form-item label="内部截止日">
          <el-date-picker
            v-model="form.due_on"
            type="date"
            value-format="YYYY-MM-DD"
            placeholder="选择日期"
          />
        </el-form-item>
      </div>
      <el-form-item label="标签">
        <el-select v-model="form.tags" multiple filterable allow-create placeholder="选择或输入标签" style="width: 100%">
          <el-option v-for="tag in tags" :key="tag.id" :label="tag.name" :value="tag.name" />
        </el-select>
      </el-form-item>
      <el-form-item label="备注">
        <el-input v-model="form.note" type="textarea" :rows="2" placeholder="补充说明（可选）" />
      </el-form-item>
      <el-form-item label="到期提醒">
        <div class="alarm-box">
          <el-select v-model="alarmMode" :disabled="!form.due_on" style="width: 160px">
            <el-option label="跟随系统默认" value="default" />
            <el-option label="开启（自定义）" value="on" />
            <el-option label="关闭" value="off" />
          </el-select>
          <template v-if="alarmMode === 'on'">
            <el-select v-model="form.reminder_days_before" style="width: 120px">
              <el-option label="当天" :value="0" />
              <el-option label="提前 1 天" :value="1" />
              <el-option label="提前 3 天" :value="3" />
              <el-option label="提前 7 天" :value="7" />
            </el-select>
            <el-time-select
              v-model="form.reminder_time"
              start="00:00"
              step="00:30"
              end="23:30"
              style="width: 110px"
            />
          </template>
          <span class="alarm-hint" :class="{ warn: alarmMode === 'on' && !form.due_on }">
            {{ alarmHint }}
          </span>
        </div>
      </el-form-item>
    </el-form>
    <template #footer>
      <button class="btn" type="button" @click="$emit('close')">取消</button>
      <button class="btn primary" type="button" :disabled="submitting" @click="submit">
        {{ submitting ? "创建中…" : "创建待办" }}
      </button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { computed, reactive, ref, watch } from "vue";
import { ElMessage } from "element-plus";
import { api } from "@/api/client";
import type { TodoCreateInput, TodoTag } from "@/types/todo";

const props = defineProps<{
  modelValue: boolean;
  tags: TodoTag[];
  submitting: boolean;
}>();
const emit = defineEmits<{
  (e: "close"): void;
  (e: "submit", payload: TodoCreateInput): void;
}>();

const form = reactive<TodoCreateInput>({
  title: "",
  asset_id: undefined,
  assignee: "",
  external_owner: "",
  priority: "普通",
  due_on: undefined,
  tags: [],
  note: "",
  reminder_enabled: null,
  reminder_days_before: 0,
  reminder_time: "09:00",
});
const assets = ref<{ id: number; name: string; case_no: string; owner: string }[]>([]);

type AlarmMode = "default" | "on" | "off";
const alarmMode = ref<AlarmMode>("default");

const alarmHint = computed(() => {
  if (!form.due_on) return "设置内部截止日后才可配置提醒";
  if (alarmMode.value === "default") return "按通知设置中的默认规则提醒";
  if (alarmMode.value === "off") return "不再按指定时刻提醒";
  return "到点在群里推送一条「到期提醒」，只推一次";
});

watch(
  () => props.modelValue,
  (open) => {
    if (open) {
      form.title = "";
      form.asset_id = undefined;
      form.assignee = "";
      form.external_owner = "";
      form.priority = "普通";
      form.due_on = undefined;
      form.tags = [];
      form.note = "";
      form.reminder_enabled = null;
      form.reminder_days_before = 0;
      form.reminder_time = "09:00";
      alarmMode.value = "default";
      loadAssets();
    }
  },
);

// 选择案件后若未填写跟进人，默认带出案件负责人（与后端兜底保持一致）
watch(
  () => form.asset_id,
  (id) => {
    if (!id || (form.assignee ?? "").trim()) return;
    const asset = assets.value.find((item) => item.id === id);
    if (asset?.owner) form.assignee = asset.owner;
  },
);

async function loadAssets() {
  if (assets.value.length) return;
  try {
    const data = await api.assets({ page_size: 200 });
    assets.value = data.items.map((item) => ({
      id: item.id,
      name: item.name,
      case_no: item.case_no,
      owner: item.owner || "",
    }));
  } catch {
    assets.value = [];
  }
}

function submit() {
  if (!form.title.trim()) {
    ElMessage.warning("请填写事项标题");
    return;
  }
  const payload: TodoCreateInput = { ...form, title: form.title.trim() };
  if (alarmMode.value === "on") {
    payload.reminder_enabled = true;
    payload.reminder_days_before = form.reminder_days_before ?? 0;
    payload.reminder_time = form.reminder_time || "09:00";
  } else if (alarmMode.value === "off") {
    payload.reminder_enabled = false;
  } else {
    payload.reminder_enabled = null;
  }
  emit("submit", payload);
}
</script>

<style scoped>
.form-row {
  display: flex;
  flex-wrap: wrap;
  gap: 0 16px;
}
.form-row > * {
  flex: 1 1 180px;
  min-width: 0;
}
.form-row :deep(.el-select),
.form-row :deep(.el-date-editor) {
  width: 100% !important;
}
.alarm-box {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  width: 100%;
}
.alarm-hint {
  flex: 1 1 auto;
  min-width: 0;
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
}
.alarm-hint.warn {
  color: var(--red-ink);
}
.btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  height: 38px;
  padding: 0 16px;
  border: 1px solid var(--line);
  border-radius: var(--radius-input);
  background: var(--surface);
  color: var(--ink-2);
  font-family: inherit;
  font-size: var(--fs-sm);
  font-weight: 600;
  cursor: pointer;
  transition:
    border-color 0.16s ease,
    background-color 0.16s ease,
    color 0.16s ease;
}
.btn:hover:not(:disabled) {
  border-color: var(--primary);
  color: var(--primary);
}
.btn.primary {
  border-color: var(--primary);
  background: var(--primary);
  color: #fff;
}
.btn.primary:hover:not(:disabled) {
  background: var(--primary-dark);
  color: #fff;
}
.btn:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: 2px;
}
.btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}
@media (max-width: 560px) {
  .form-row {
    flex-direction: column;
  }
  .form-row > * {
    flex: 1 1 auto;
    width: 100%;
  }
}
</style>
