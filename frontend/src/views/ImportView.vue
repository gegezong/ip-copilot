<template>
  <div class="page import-page">
    <router-link class="back-link" :to="backLink.to">
      <AppIcon name="chevron-left" :size="14" />
      {{ backLink.label }}
    </router-link>

    <div class="import-head">
      <div class="head-copy">
        <h1 class="page-title">Excel 数据导入</h1>
        <p class="page-subtitle">上传历史专利台账，核对解析结果后批量写入，无法识别的行不会提交</p>
      </div>
      <div class="steps" aria-label="导入步骤">
        <div class="step" :class="{ 'is-active': step === 1, 'is-done': step > 1 }">
          <span class="step-no">
            <AppIcon v-if="step > 1" name="check" :size="13" />
            <template v-else>1</template>
          </span>
          <span>选择文件</span>
        </div>
        <span class="step-line" :class="{ 'is-done': step > 1 }"></span>
        <div class="step" :class="{ 'is-active': step === 2, 'is-done': step > 2 }">
          <span class="step-no">
            <AppIcon v-if="step > 2" name="check" :size="13" />
            <template v-else>2</template>
          </span>
          <span>数据预览</span>
        </div>
        <span class="step-line" :class="{ 'is-done': step > 2 }"></span>
        <div class="step" :class="{ 'is-active': step === 3 }">
          <span class="step-no">3</span>
          <span>导入结果</span>
        </div>
      </div>
    </div>

    <!-- 步骤 1：选择文件 -->
    <section v-if="step === 1" class="card upload-card">
      <div class="card-head">
        <div>
          <h2 class="card-title">选择 Excel 文件</h2>
          <p class="card-subtitle">
            支持 .xls / .xlsx / .xlt / .xltx，单个文件不超过 20MB，系统会自动识别分表与字段
          </p>
        </div>
      </div>

      <div
        class="drop-zone"
        :class="{ 'is-dragging': dragging, 'has-file': !!file }"
        @click="fileInput?.click()"
        @dragover.prevent="dragging = true"
        @dragleave.prevent="dragging = false"
        @drop.prevent="onDrop"
      >
        <span class="drop-icon"><AppIcon name="upload" :size="26" /></span>
        <strong>点击或拖拽 Excel 文件到此区域</strong>
        <span class="drop-hint">文件不会被保存，仅在本地解析后提交勾选的专利数据</span>
      </div>
      <input
        ref="fileInput"
        type="file"
        accept=".xls,.xlsx,.xlt,.xltx"
        class="hidden-input"
        @change="onPick"
      />

      <div v-if="file" class="file-chip">
        <span class="file-icon"><AppIcon name="doc" :size="16" /></span>
        <span class="file-name" :title="file.name">{{ file.name }}</span>
        <span class="file-size">{{ formatSize(file.size) }}</span>
        <button class="file-remove" type="button" aria-label="移除文件" @click.stop="clearFile">
          <AppIcon name="close" :size="13" />
        </button>
      </div>

      <div class="inline-hint">
        <AppIcon name="note" :size="14" />
        常见分表：知识产权汇总表 / 申请中专利 / 被驳回 / 无效专利 / 质押专利
      </div>

      <div class="card-actions">
        <button
          class="btn btn-primary"
          type="button"
          :disabled="!file || parsing"
          @click="runParse"
        >
          <AppIcon name="doc" :size="15" />
          {{ parsing ? "正在解析…" : "解析 Excel" }}
        </button>
        <button v-if="file" class="btn btn-ghost" type="button" :disabled="parsing" @click="clearFile">
          重新选择文件
        </button>
      </div>
    </section>

    <!-- 步骤 2：数据预览 -->
    <template v-if="step === 2 && preview">
      <section class="card sheet-card">
        <div class="card-head">
          <div>
            <h2 class="card-title">分表汇总</h2>
            <p class="card-subtitle">已按工作表拆解，软著等非专利行与无法识别类型的行不会参与导入</p>
          </div>
          <span class="head-count">共识别 {{ preview.total_rows }} 行专利数据</span>
        </div>
        <div class="sheet-grid">
          <div v-for="sheet in preview.sheets" :key="sheet.name" class="sheet-item">
            <div class="sheet-top">
              <strong :title="sheet.name">{{ sheet.name }}</strong>
              <span>共 {{ sheet.rows }} 行</span>
            </div>
            <div class="sheet-tags">
              <span class="mini-tag ok">可导入 {{ sheet.importable }}</span>
              <span class="mini-tag warn">需确认 {{ sheet.needs_confirm }}</span>
              <span class="mini-tag bad">无法导入 {{ sheet.invalid }}</span>
              <span class="mini-tag muted">已跳过 {{ sheet.skipped }}</span>
            </div>
          </div>
          <p v-if="!preview.sheets.length" class="empty-hint">未识别到可导入的工作表</p>
        </div>
        <p v-if="preview.warnings.length" class="warning-line">
          <AppIcon name="note" :size="13" />
          {{ preview.warnings.join("；") }}
        </p>
        <p v-if="preview.discovered_columns?.length" class="discovered-fields-line">
          <AppIcon name="grid" :size="13" />
          识别到 {{ preview.discovered_columns.length }} 个新增列名（{{
            preview.discovered_columns.map((c) => c.label).slice(0, 6).join("、")
          }}{{ preview.discovered_columns.length > 6 ? "…" : "" }}），确认导入后将自动加入「专利案件列表字段」。
        </p>
      </section>

      <section class="card preview-card">
        <div class="card-head preview-head">
          <div>
            <h2 class="card-title">数据预览</h2>
            <p class="card-subtitle">逐行核对解析结果，仅为「可导入 / 需确认」的行可勾选提交</p>
          </div>
          <button class="btn btn-ghost btn-small" type="button" @click="restart">重新选择文件</button>
        </div>

        <div class="preview-toolbar">
          <el-input v-model="filters.keyword" class="tool-search" placeholder="搜索名称 / 专利号" clearable>
            <template #prefix><AppIcon name="search" :size="14" /></template>
          </el-input>
          <el-select v-model="filters.sheet" class="tool-select" placeholder="全部分表" clearable>
            <el-option v-for="s in preview.sheets" :key="s.name" :label="s.name" :value="s.name" />
          </el-select>
          <el-select v-model="filters.verdict" class="tool-select" placeholder="全部判定" clearable>
            <el-option v-for="v in verdictOptions" :key="v" :label="v" :value="v" />
          </el-select>
          <span class="tool-spacer"></span>
          <button class="tool-link" type="button" @click="toggleAllVisible(true)">全选当前</button>
          <button class="tool-link" type="button" @click="toggleAllVisible(false)">取消当前</button>
        </div>

        <div class="table-scroll preview-scroll">
          <table class="preview-table">
            <thead>
              <tr>
                <th class="col-check"><span class="sr-only">勾选</span></th>
                <th class="col-sheet">分表</th>
                <th class="col-row">Excel 行</th>
                <th class="col-name">专利名称</th>
                <th class="col-no">专利号</th>
                <th class="col-type">类型</th>
                <th class="col-status">状态</th>
                <th class="col-date">申请日</th>
                <th class="col-date">授权日</th>
                <th class="col-agency">代理机构</th>
                <th class="col-date">年费日期</th>
                <th class="col-verdict">判定</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="row in visibleRows"
                :key="row.key"
                :class="{
                  'is-off': !row.selected,
                  'is-blocked': !canSelect(row),
                }"
              >
                <td class="col-check">
                  <input
                    type="checkbox"
                    class="row-check"
                    :checked="row.selected"
                    :disabled="!canSelect(row)"
                    :aria-label="`选择 ${row.name}`"
                    @change="setSelected(row, ($event.target as HTMLInputElement).checked)"
                  />
                </td>
                <td class="col-sheet" :title="row.sheet">{{ row.sheet }}</td>
                <td class="col-row">{{ row.excel_row }}</td>
                <td
                  class="col-name"
                  :class="{ 'empty-dash': !row.name }"
                  :title="row.name"
                >
                  {{ row.name || "–" }}
                  <span v-if="row.duplicate" class="dup-flag" title="系统中已存在相同专利号或名称">已存在</span>
                </td>
                <td
                  class="col-no"
                  :class="{ 'empty-dash': !row.patent_no }"
                  :title="row.patent_no"
                >
                  {{ row.patent_no || "–" }}
                </td>
                <td><span class="tag" :class="typeTone(row)">{{ row.raw_type || "未识别" }}</span></td>
                <td :class="{ 'empty-dash': !(row.stage || row.legal_status) }">
                  <span v-if="row.stage || row.legal_status" class="tag" :class="statusTone(row)">{{
                    row.stage || row.legal_status
                  }}</span>
                  <span v-else>–</span>
                </td>
                <td class="col-date" :class="{ 'empty-dash': !row.filed_on }">{{ fmtDate(row.filed_on) }}</td>
                <td class="col-date" :class="{ 'empty-dash': !row.granted_on }">{{ fmtDate(row.granted_on) }}</td>
                <td
                  class="col-agency"
                  :class="{ 'empty-dash': !row.agency }"
                >
                  {{ row.agency || "–" }}
                </td>
                <td class="col-date" :class="{ 'empty-dash': !row.fee_due }">{{ fmtDate(row.fee_due) }}</td>
                <td class="col-verdict">
                  <span class="tag" :class="verdictTone(row)" :title="row.reason">{{ row.verdict }}</span>
                </td>
              </tr>
              <tr v-if="!visibleRows.length">
                <td colspan="12" class="empty-cell">没有符合条件的行，试试调整筛选条件</td>
              </tr>
            </tbody>
          </table>
        </div>

        <div class="preview-footer">
          <div class="footer-copy">
            <p class="footer-count">
              已选 <strong>{{ selectedCount }}</strong> 条 / 共 {{ preview.total_rows }} 条
            </p>
            <p class="footer-hint">
              其中「可导入 / 需确认」{{ preview.submittable }} 条；类型无法识别或已跳过的行不会被提交<span
                v-if="duplicateCount"
              >
                · {{ duplicateCount }} 条在系统中已存在</span
              >
            </p>
          </div>
          <div class="footer-actions">
            <label class="dup-label" for="dup-select">已存在案件</label>
            <el-select id="dup-select" v-model="duplicateStrategy" class="dup-select">
              <el-option label="跳过（不写入）" value="skip" />
              <el-option label="更新已有案件" value="update" />
            </el-select>
            <button
              class="btn btn-primary"
              type="button"
              :disabled="!selectedCount || committing"
              @click="runCommit"
            >
              <AppIcon name="upload" :size="15" />
              {{ committing ? "正在导入…" : `确认导入 ${selectedCount} 条` }}
            </button>
          </div>
        </div>
      </section>
    </template>

    <!-- 步骤 3：导入结果 -->
    <template v-if="step === 3 && result">
      <section class="result-stats">
        <div class="result-stat">
          <span class="result-label">提交记录</span>
          <strong class="result-value">{{ result.submitted }}</strong>
          <span class="result-note">本次勾选提交的专利数据</span>
        </div>
        <div class="result-stat">
          <span class="result-label">成功导入</span>
          <strong class="result-value is-success">{{ result.created + result.updated }}</strong>
          <span class="result-note">已写入专利台账，可在专利列表中查看</span>
        </div>
        <div class="result-stat">
          <span class="result-label">跳过</span>
          <strong class="result-value is-warn">{{ result.skipped }}</strong>
          <span class="result-note">已存在或缺少必要字段，未写入</span>
        </div>
      </section>

      <p v-if="result.deadlines" class="result-extra">
        <AppIcon name="bell" :size="14" />
        本次同时生成 {{ result.deadlines }} 条年费缴纳提醒，可在「期限管理」中查看
      </p>

      <section class="card detail-card">
        <div class="card-head">
          <div>
            <h2 class="card-title">导入结果明细</h2>
            <p class="card-subtitle">以下记录未能写入，可按原因回到 Excel 中修正后再次导入</p>
          </div>
          <span class="head-count">{{ result.failures.length }} 条未写入</span>
        </div>

        <div v-if="result.failures.length" class="table-scroll">
          <table class="detail-table">
            <thead>
              <tr>
                <th class="col-row">Excel 行</th>
                <th class="col-name">专利名称</th>
                <th class="col-sheet">分表</th>
                <th class="col-reason">失败原因</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(item, index) in result.failures" :key="`${item.sheet}-${item.excel_row}-${index}`">
                <td class="col-row">{{ item.excel_row }}</td>
                <td
                  class="col-name"
                  :class="{ 'empty-dash': !item.name }"
                  :title="item.name"
                >
                  {{ item.name || "–" }}
                </td>
                <td
                  class="col-sheet"
                  :class="{ 'empty-dash': !item.sheet }"
                  :title="item.sheet"
                >
                  {{ item.sheet || "–" }}
                </td>
                <td class="col-reason fail-reason">{{ item.reason }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-else class="success-empty">
          <span class="success-icon"><AppIcon name="check" :size="22" /></span>
          <strong>全部记录已成功写入</strong>
          <span>没有需要修正的行，可直接返回案件列表查看</span>
        </div>
      </section>

      <div class="result-actions">
        <router-link class="btn btn-primary" to="/assets">返回案件列表</router-link>
        <button class="btn btn-ghost" type="button" @click="restart">再次导入</button>
      </div>
    </template>

    <transition name="toast">
      <div v-if="toast" class="toast-success" role="status">
        <span class="toast-icon"><AppIcon name="check" :size="14" /></span>
        <div>
          <strong>{{ toast.title }}</strong>
          <span>{{ toast.detail }}</span>
        </div>
      </div>
    </transition>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, reactive, ref } from "vue";
import { ElMessage } from "element-plus";

import AppIcon from "@/components/AppIcon.vue";
import { api } from "@/api/client";
import type {
  DuplicateStrategy,
  ImportCommitResult,
  ImportPreview,
  ImportRow,
  ImportVerdict,
} from "@/types/import";
import { formatSize } from "@/utils/format";
import { useBackLink } from "@/utils/breadcrumb";

// 「返回」沿访问路径原路返回；直接打开导入页时兜底回案件列表
const backLink = useBackLink({ label: "返回案件列表", to: "/assets" });

const step = ref<1 | 2 | 3>(1);
const file = ref<File | null>(null);
const fileInput = ref<HTMLInputElement | null>(null);
const dragging = ref(false);
const parsing = ref(false);
const committing = ref(false);
const preview = ref<ImportPreview | null>(null);
const result = ref<ImportCommitResult | null>(null);
const duplicateStrategy = ref<DuplicateStrategy>("skip");
const filters = reactive({ keyword: "", sheet: "", verdict: "" });
const verdictOptions: ImportVerdict[] = ["可导入", "需确认", "无法导入", "已跳过"];
const toast = ref<{ title: string; detail: string } | null>(null);
let toastTimer: ReturnType<typeof setTimeout> | null = null;

function showToast(title: string, detail: string) {
  toast.value = { title, detail };
  if (toastTimer) clearTimeout(toastTimer);
  toastTimer = setTimeout(() => (toast.value = null), 4200);
}

onBeforeUnmount(() => {
  if (toastTimer) clearTimeout(toastTimer);
});

function acceptFile(picked: File) {
  if (!/\.(xls|xlsx|xlt|xltx)$/i.test(picked.name)) {
    ElMessage.warning("仅支持 .xls / .xlsx / .xlt / .xltx 文件");
    return;
  }
  if (picked.size > 20 * 1024 * 1024) {
    ElMessage.warning("文件不能超过 20 MB");
    return;
  }
  file.value = picked;
}

function onPick(event: Event) {
  const input = event.target as HTMLInputElement;
  const picked = input.files?.[0];
  if (picked) acceptFile(picked);
  input.value = "";
}

function onDrop(event: DragEvent) {
  dragging.value = false;
  const picked = event.dataTransfer?.files?.[0];
  if (picked) acceptFile(picked);
}

function clearFile() {
  file.value = null;
  if (fileInput.value) fileInput.value.value = "";
}

async function runParse() {
  if (!file.value || parsing.value) return;
  parsing.value = true;
  try {
    const data = await api.previewImport(file.value);
    preview.value = data;
    filters.keyword = "";
    filters.sheet = "";
    filters.verdict = "";
    duplicateStrategy.value = "skip";
    step.value = 2;
    showToast("解析完成", `共识别 ${data.total_rows} 行专利数据，可提交 ${data.submittable} 行`);
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "解析失败");
  } finally {
    parsing.value = false;
  }
}

function canSelect(row: ImportRow): boolean {
  return row.verdict === "可导入" || row.verdict === "需确认";
}

const visibleRows = computed<ImportRow[]>(() => {
  if (!preview.value) return [];
  const keyword = filters.keyword.trim().toLowerCase();
  return preview.value.rows.filter((row) => {
    if (filters.sheet && row.sheet !== filters.sheet) return false;
    if (filters.verdict && row.verdict !== filters.verdict) return false;
    if (
      keyword &&
      !`${row.name} ${row.patent_no} ${row.sheet}`.toLowerCase().includes(keyword)
    )
      return false;
    return true;
  });
});

const selectedRows = computed(() => (preview.value?.rows ?? []).filter((row) => row.selected));
const selectedCount = computed(() => selectedRows.value.length);
const duplicateCount = computed(() => preview.value?.duplicates ?? 0);

function setSelected(row: ImportRow, value: boolean) {
  if (!canSelect(row)) return;
  row.selected = value;
}

function toggleAllVisible(value: boolean) {
  for (const row of visibleRows.value) {
    if (canSelect(row)) row.selected = value;
  }
}

async function runCommit() {
  if (!selectedCount.value || committing.value) return;
  committing.value = true;
  try {
    const data = await api.commitImport(selectedRows.value, duplicateStrategy.value);
    result.value = data;
    step.value = 3;
    showToast(
      "导入完成",
      `成功 ${data.created + data.updated} 条，跳过 ${data.skipped} 条`,
    );
    window.scrollTo({ top: 0, behavior: "smooth" });
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "导入失败");
  } finally {
    committing.value = false;
  }
}

function restart() {
  step.value = 1;
  file.value = null;
  preview.value = null;
  result.value = null;
  filters.keyword = "";
  filters.sheet = "";
  filters.verdict = "";
  if (fileInput.value) fileInput.value.value = "";
}

function fmtDate(value: string): string {
  return value ? value.replaceAll("-", "/") : "–";
}

function typeTone(row: ImportRow): string {
  const value = row.raw_type || row.ip_type || "";
  if (!value || value.includes("未识别")) return "tag-gray";
  if (value.includes("发明")) return "tag-blue";
  if (value.includes("实用新型")) return "tag-amber";
  if (value.includes("外观")) return "tag-violet";
  if (value.includes("软") || value.includes("著作权")) return "tag-cyan";
  return "tag-gray";
}

function statusTone(row: ImportRow): string {
  const value = `${row.stage} ${row.legal_status}`;
  if (value.includes("驳回")) return "tag-red";
  if (value.includes("失效")) return "tag-gray";
  if (value.includes("授权") || value.includes("有效")) return "tag-green";
  if (value.includes("申请中") || value.includes("待核实")) return "tag-beige";
  return "tag-green";
}

function verdictTone(row: ImportRow): string {
  if (row.verdict === "可导入") return "tag-green";
  if (row.verdict === "需确认") return "tag-amber";
  if (row.verdict === "无法导入") return "tag-red";
  return "tag-gray";
}
</script>

<style scoped>
.import-page {
  gap: 18px;
  max-width: 1400px;
}

.back-link {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  width: fit-content;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.back-link:hover {
  color: var(--primary);
}

.import-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 24px;
  margin-top: 2px;
}

.head-copy {
  min-width: 0;
}

.steps {
  display: flex;
  align-items: center;
  flex-shrink: 0;
  padding-top: 6px;
}

.step {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  white-space: nowrap;
}

.step-no {
  display: grid;
  place-items: center;
  width: 26px;
  height: 26px;
  border-radius: 50%;
  background: var(--gray);
  color: var(--gray-ink);
  font-size: var(--fs-xs);
  font-weight: 700;
}

.step.is-active {
  color: var(--ink);
  font-weight: 600;
}

.step.is-active .step-no {
  background: var(--primary);
  color: #fff;
}

.step.is-done {
  color: var(--primary);
}

.step.is-done .step-no {
  background: var(--primary-soft);
  color: var(--primary);
}

.step-line {
  width: 46px;
  height: 1px;
  margin: 0 14px;
  background: var(--line);
}

.step-line.is-done {
  background: #cfe0d1;
}

/* 步骤 1 */
.upload-card {
  padding-bottom: 20px;
}

.drop-zone {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 10px;
  min-height: 196px;
  padding: 24px;
  border: 1px dashed #cdd5cb;
  border-radius: 12px;
  background: var(--surface-soft);
  color: var(--ink-2);
  cursor: pointer;
  transition: border-color 0.16s ease, background 0.16s ease;
}

.drop-zone:hover,
.drop-zone.is-dragging {
  border-color: var(--primary);
  background: var(--primary-soft);
}

.drop-zone.has-file {
  min-height: 168px;
}

.drop-icon {
  display: grid;
  place-items: center;
  width: 46px;
  height: 46px;
  border-radius: 12px;
  background: var(--surface);
  color: var(--primary);
  border: 1px solid var(--line);
}

.drop-zone strong {
  font-size: var(--fs-base);
  font-weight: 600;
  color: var(--ink);
}

.drop-hint {
  font-size: var(--fs-xs);
  color: var(--muted-strong);
  text-align: center;
}

.hidden-input {
  display: none;
}

.file-chip {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 14px;
  padding: 12px 14px;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: var(--surface);
}

.file-icon {
  display: grid;
  place-items: center;
  width: 28px;
  height: 28px;
  border-radius: 7px;
  background: var(--primary-soft);
  color: var(--primary);
  flex-shrink: 0;
}

.file-name {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: var(--fs-sm);
  font-weight: 500;
}

.file-size {
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  white-space: nowrap;
}

.file-remove {
  display: grid;
  place-items: center;
  width: 24px;
  height: 24px;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: var(--muted-strong);
  cursor: pointer;
}

.file-remove:hover {
  background: var(--gray);
  color: var(--ink);
}

.inline-hint {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 14px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.card-actions {
  display: flex;
  gap: 10px;
  margin-top: 18px;
}

/* 步骤 2：分表汇总 */
.head-count {
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  white-space: nowrap;
}

.sheet-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}

.sheet-item {
  padding: 14px 15px;
  border: 1px solid var(--line);
  border-radius: 11px;
  background: var(--surface-soft);
}

.sheet-top {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 10px;
}

.sheet-top strong {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: var(--fs-sm);
  font-weight: 600;
}

.sheet-top span {
  flex-shrink: 0;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.sheet-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.mini-tag {
  padding: 3px 8px;
  border-radius: 6px;
  font-size: var(--fs-xs);
  white-space: nowrap;
}

.mini-tag.ok {
  background: var(--green);
  color: var(--green-ink);
}

.mini-tag.warn {
  background: var(--amber);
  color: var(--amber-ink);
}

.mini-tag.bad {
  background: var(--red);
  color: var(--red-ink);
}

.mini-tag.muted {
  background: var(--gray);
  color: var(--gray-ink);
}

.empty-hint,
.warning-line {
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.warning-line {
  display: flex;
  align-items: center;
  gap: 6px;
  margin: 14px 0 0;
}

.discovered-fields-line {
  display: flex;
  align-items: center;
  gap: 6px;
  margin: 10px 0 0;
  padding: 8px 12px;
  border-radius: 8px;
  background: var(--primary-soft);
  color: var(--primary);
  font-size: var(--fs-xs);
}

/* 步骤 2：数据预览 */
.preview-card {
  padding-bottom: 0;
  overflow: hidden;
}

.preview-head {
  margin-bottom: 14px;
}

.preview-toolbar {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 14px;
}

.tool-search {
  width: 230px;
}

.tool-select {
  width: 168px;
}

.tool-spacer {
  flex: 1;
}

.tool-link {
  border: none;
  background: transparent;
  color: var(--primary);
  font-size: var(--fs-xs);
  cursor: pointer;
  white-space: nowrap;
}

.tool-link:hover {
  text-decoration: underline;
}

.table-scroll {
  overflow-x: auto;
  border: 1px solid var(--line);
  border-radius: 10px;
}

.preview-table,
.detail-table {
  width: 100%;
  min-width: 1180px;
  border-collapse: collapse;
  font-size: var(--fs-xs);
}

.preview-scroll {
  max-height: 460px;
  overflow-y: auto;
}

.preview-table th,
.detail-table th {
  position: sticky;
  top: 0;
  z-index: 1;
  padding: 11px 12px;
  background: var(--surface-soft);
  color: var(--muted-strong);
  font-weight: 500;
  text-align: left;
  white-space: nowrap;
  border-bottom: 1px solid var(--line);
}

.preview-table td,
.detail-table td {
  padding: 10px 12px;
  border-bottom: 1px solid var(--line);
  color: var(--ink-2);
  white-space: nowrap;
}

.preview-table tbody tr:last-child td,
.detail-table tbody tr:last-child td {
  border-bottom: none;
}

.preview-table td.empty-dash,
.detail-table td.empty-dash {
  color: var(--empty-dash);
  font-weight: 400;
  text-align: center;
}

.preview-table tbody tr:hover {
  background: var(--surface-soft);
}

.preview-table tbody tr.is-off {
  color: var(--muted-strong);
}

.preview-table tbody tr.is-blocked {
  background: rgba(140, 145, 140, 0.04);
}

.col-check {
  width: 42px;
  text-align: center !important;
}

.row-check {
  width: 15px;
  height: 15px;
  accent-color: var(--primary);
  cursor: pointer;
}

.row-check:disabled {
  cursor: not-allowed;
  opacity: 0.5;
}

.col-sheet {
  max-width: 160px;
  overflow: hidden;
  text-overflow: ellipsis;
}

.col-row {
  width: 70px;
}

.col-name {
  max-width: 230px;
  overflow: hidden;
  text-overflow: ellipsis;
  font-weight: 500;
  color: var(--ink) !important;
}

.col-no {
  max-width: 170px;
  overflow: hidden;
  text-overflow: ellipsis;
}

.col-type,
.col-status {
  width: 96px;
}

.col-date {
  width: 100px;
}

.col-agency {
  width: 96px;
}

.col-verdict {
  width: 88px;
}

.dup-flag {
  margin-left: 6px;
  padding: 1px 6px;
  border-radius: 5px;
  background: var(--beige);
  color: var(--beige-ink);
  font-size: var(--fs-xs);
  font-weight: 500;
}

.empty-cell {
  padding: 32px !important;
  text-align: center;
  color: var(--muted-strong) !important;
}

.preview-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 20px;
  margin: 0 -24px;
  padding: 16px 24px;
  border-top: 1px solid var(--line);
  background: var(--surface-soft);
}

.footer-copy {
  min-width: 0;
}

.footer-count {
  font-size: var(--fs-sm);
  color: var(--ink);
}

.footer-count strong {
  color: var(--primary);
  font-size: var(--fs-md);
}

.footer-hint {
  margin-top: 4px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.footer-actions {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-shrink: 0;
}

.dup-label {
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  white-space: nowrap;
}

.dup-select {
  width: 150px;
}

/* 步骤 3 */
.result-stats {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16px;
}

.result-stat {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 20px 22px;
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--surface);
  box-shadow: var(--shadow);
}

.result-label {
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.result-value {
  font-size: var(--fs-4xl);
  font-weight: 700;
  line-height: 1.1;
  color: var(--ink);
}

.result-value.is-success {
  color: var(--primary);
}

.result-value.is-warn {
  color: var(--amber-ink);
}

.result-note {
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.result-extra {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: -6px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.detail-card {
  overflow: hidden;
}

.detail-table {
  min-width: 720px;
}

.detail-table .col-reason {
  width: 46%;
  white-space: normal;
}

.fail-reason {
  color: var(--red-ink) !important;
}

.success-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  padding: 44px 20px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.success-empty strong {
  color: var(--ink);
  font-size: var(--fs-md);
}

.success-icon {
  display: grid;
  place-items: center;
  width: 44px;
  height: 44px;
  border-radius: 50%;
  background: var(--green);
  color: var(--green-ink);
}

.result-actions {
  display: flex;
  gap: 10px;
}

/* 解析完成提示 */
.toast-success {
  position: fixed;
  top: 22px;
  left: 50%;
  z-index: 60;
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 240px;
  padding: 12px 18px;
  border: 1px solid var(--green-ink);
  border-radius: var(--radius-lg);
  background: var(--green);
  color: var(--green-ink);
  box-shadow: 0 8px 24px rgba(29, 33, 30, 0.1);
  transform: translateX(-50%);
}

.toast-icon {
  display: grid;
  place-items: center;
  width: 22px;
  height: 22px;
  border-radius: 50%;
  background: var(--surface);
}

.toast-success div {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.toast-success strong {
  font-size: var(--fs-sm);
}

.toast-success span {
  font-size: var(--fs-xs);
}

.toast-enter-active,
.toast-leave-active {
  transition: opacity 0.24s ease, transform 0.24s ease;
}

.toast-enter-from,
.toast-leave-to {
  opacity: 0;
  transform: translate(-50%, -12px);
}

.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  white-space: nowrap;
}

@media (max-width: 1180px) {
  .sheet-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .import-head {
    flex-direction: column;
    gap: 14px;
  }

  .steps {
    padding-top: 0;
  }
}

@media (max-width: 900px) {
  .sheet-grid,
  .result-stats {
    grid-template-columns: minmax(0, 1fr);
  }

  .preview-toolbar {
    flex-wrap: wrap;
  }

  .tool-search,
  .tool-select {
    width: 100%;
  }

  .tool-spacer {
    display: none;
  }

  .preview-footer {
    flex-direction: column;
    align-items: stretch;
    gap: 12px;
    margin: 0 -16px;
    padding: 14px 16px;
  }

  .footer-actions {
    flex-wrap: wrap;
  }

  .step-line {
    width: 24px;
    margin: 0 8px;
  }
}
</style>
