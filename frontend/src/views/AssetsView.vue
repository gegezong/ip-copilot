<template>
  <div class="page">
    <section class="page-head">
      <div>
        <h1 class="page-title">专利案件</h1>
        <p class="page-subtitle">从创意交底到申请提交，集中管理每一份专利文件。</p>
      </div>
      <div class="head-actions">
        <router-link v-if="session.can('asset_import')" class="btn btn-ghost" to="/assets/import">
          <AppIcon name="upload" :size="15" />
          导入数据
        </router-link>
        <button v-if="session.can('asset_export')" class="btn btn-ghost" type="button" @click="openExport">
          <AppIcon name="download" :size="15" />
          导出列表
        </button>
        <router-link v-if="session.can('asset_create')" class="btn btn-primary" to="/assets/new">
          <AppIcon name="plus" :size="15" />
          新建案件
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

          <el-select v-model="filters.ip_type" class="filter-sel-sm" placeholder="全部类型" clearable>
            <el-option v-for="item in options.types" :key="item" :label="item" :value="item" />
          </el-select>
          <el-select v-model="filters.stage" class="filter-sel-sm" placeholder="全部阶段" clearable>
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
          <el-select v-model="filters.agency" class="filter-sel-md" placeholder="全部代理公司" clearable>
            <el-option v-for="item in options.agencies" :key="item" :label="item" :value="item" />
          </el-select>
          <el-select v-model="filters.owner" class="filter-sel-md" placeholder="全部负责人" clearable>
            <el-option v-for="item in options.owners" :key="item" :label="item" :value="item" />
          </el-select>
          <button
            class="filter-more"
            :class="{ 'is-open': advancedOpen, 'is-active': hasAdvancedFilters }"
            type="button"
            title="更多筛选"
            aria-label="更多筛选"
            :aria-expanded="advancedOpen"
            @click="advancedOpen = !advancedOpen"
          >
            <AppIcon class="more-icon" name="filter" :size="15" />
          </button>
          <button
            class="filter-refresh"
            :class="{ spinning: refreshing }"
            type="button"
            title="刷新并恢复默认排序"
            aria-label="刷新并恢复默认排序"
            :disabled="refreshing"
            @click="refreshList"
          >
            <AppIcon name="refresh" :size="15" />
          </button>

          <div class="filter-tail">
            <button
              v-if="hasFilters && !advancedVisible"
              class="btn btn-ghost filter-reset"
              type="button"
              @click="reset"
            >
              <span class="reset-icon">↺</span>
              重置
            </button>
            <button
              v-if="canSelectMode"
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

        <div v-show="advancedOpen || hasAdvancedFilters" class="filter-row filter-row-advanced">
          <el-select
            v-model="filters.legal_status"
            class="filter-legal"
            placeholder="全部法律状态"
            clearable
            filterable
          >
            <el-option
              v-for="item in legalStatusOptions"
              :key="item"
              :label="item"
              :value="item"
            />
          </el-select>
          <el-select
            v-model="filters.date_field"
            class="filter-date-field"
            placeholder="选择日期类型"
            clearable
            @change="onDateFieldChange"
          >
            <el-option label="受理日期" value="filed_on" />
            <el-option label="授权日期" value="granted_on" />
            <el-option label="缴费日期" value="fee_due" />
          </el-select>
          <el-date-picker
            v-model="filters.date_range"
            class="filter-date-range"
            type="daterange"
            value-format="YYYY-MM-DD"
            range-separator="→"
            :start-placeholder="filters.date_field ? '起始日期' : '请先选择日期类型'"
            :end-placeholder="filters.date_field ? '截止日期' : '请先选择日期类型'"
            :disabled="!filters.date_field"
            unlink-panels
            clearable
          />
          <TableViewToolbar
            v-model:group-by="groupBy"
            v-model:sort-rules="sortRules"
            v-model:filter-state="viewFilter"
            :group-fields="assetGroupFields"
            :sort-fields="assetSortFields"
            :filter-fields="assetFilterFields"
            :value-options="assetFilterOptions"
            v-model:search-text="searchText"
            v-model:search-selected="searchSelected"
            :search-fields="assetSearchFields"
            @clear-all="reset"
          />
          <button
            v-if="hasFilters && advancedVisible"
            class="btn btn-ghost filter-reset filter-reset-advanced"
            type="button"
            @click="reset"
          >
            <span class="reset-icon">↺</span>
            重置
          </button>
        </div>

        <p v-if="hasFilters" class="filter-hint">
          已应用 {{ activeCount }} 个筛选条件 · 匹配 {{ total }} 件案件
        </p>
      </div>

      <transition name="batch-fade" @before-leave="onBarBeforeLeave" @after-leave="onBarAfterLeave">
        <div v-if="selectMode" class="batch-bar">
          <span class="batch-count">
            <AppIcon name="check" :size="14" />
            <template v-if="allListSelected">
              已选全部 <strong>{{ total }}</strong> 件案件（含其它分页）
            </template>
            <template v-else-if="selectedIds.length">
              已选 <strong>{{ selectedIds.length }}</strong> 件案件
            </template>
            <template v-else-if="items.length">勾选行首方框，或全选本页 {{ items.length }} 件</template>
            <template v-else>当前没有可选择的案件</template>
          </span>
          <div class="batch-actions">
            <button
              class="btn btn-ghost btn-small"
              type="button"
              :disabled="!total || allListSelected || selectAllLoading"
              @click="selectAllList"
            >
              {{
                allListSelected
                  ? `已全选 ${total} 件`
                  : selectAllLoading
                    ? "正在获取…"
                    : `全选列表（${total} 件）`
              }}
            </button>
            <template v-if="session.can('workflow_ops')">
              <button class="btn btn-soft btn-small" type="button" :disabled="!canBatch" @click="openBatch('advance')">
                批量推进
              </button>
              <button class="btn btn-ghost btn-small" type="button" :disabled="!canBatch" @click="openBatch('set_stage')">
                指定阶段
              </button>
              <button class="btn btn-ghost btn-small" type="button" :disabled="!canBatch" @click="openBatch('set_type')">
                指定类型
              </button>
            </template>
            <button
              v-if="session.can('asset_delete')"
              class="btn btn-ghost btn-small danger"
              type="button"
              :disabled="!canBatch"
              @click="batchDelete"
            >
              批量删除
            </button>
            <button
              v-if="session.can('asset_export')"
              class="btn btn-ghost btn-small"
              type="button"
              :disabled="!selectedIds.length"
              @click="openSelectionExport"
            >
              局部导出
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
          </div>
        </div>
      </transition>

      <div class="table-wrap">
        <table class="data-table">
          <colgroup>
            <col v-if="selectMode" class="col-check" />
            <col class="col-index" />
            <col v-for="col in visibleColumns" :key="col.key" :class="col.colClass" />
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
              <th class="index-col">序号</th>
              <th v-for="col in visibleColumns" :key="col.key" :class="col.colClass">
                {{ col.label }}
              </th>
              <th class="op-col">操作</th>
            </tr>
          </thead>
          <tbody>
            <template v-for="group in displayGroups" :key="group.key || 'all'">
              <tr v-if="groupBy" class="group-row">
                <td :colspan="columnCount">
                  <span class="group-chip">
                    <AppIcon name="list" :size="13" />
                    <span class="group-name">{{ group.label }}</span>
                    <span class="group-count">{{ group.items.length }} 件</span>
                  </span>
                </td>
              </tr>
              <tr
                v-for="item in group.items"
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
              <td class="index-col">{{ rowIndexById.get(item.id) }}</td>
              <template v-for="col in visibleColumns" :key="col.key">
                <td v-if="col.key === 'name'" class="name-col">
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
                <td
                  v-else-if="col.key === 'grant_no'"
                  class="grant-col"
                  :class="{ 'empty-val': !item.grant_no }"
                  :title="item.grant_no || ''"
                >
                  {{ item.grant_no || "–" }}
                </td>
                <td v-else-if="col.key === 'ip_type'" class="type-col">
                  <span class="type-badge" :class="typeTone(item.ip_type)">
                    {{ item.ip_type }}
                  </span>
                </td>
                <td
                  v-else-if="col.key === 'first_inventor'"
                  class="first-inv-col"
                  :class="{ 'empty-val': !item.first_inventor }"
                  :title="item.first_inventor || ''"
                >{{ item.first_inventor || "–" }}</td>
                <td v-else-if="col.key === 'inventors'" :title="item.inventors || ''" class="inventor-col">
                  <span class="cell-wrap" :class="{ 'empty-val': !formatInventors(item.inventors) }">{{
                    formatInventors(item.inventors) || "–"
                  }}</span>
                </td>
                <td
                  v-else-if="col.key === 'company'"
                  class="company-col"
                  :class="{ 'empty-val': !item.company }"
                  :title="displayCompany(item)"
                >{{ displayCompany(item) }}</td>
                <td
                  v-else-if="col.key === 'agency'"
                  class="agency-col"
                  :class="{ 'empty-val': !item.agency }"
                  :title="item.agency || ''"
                >{{ item.agency || "–" }}</td>
                <td v-else-if="col.key === 'stage'" class="stage-col">
                  <StatusTag :status="item.stage" />
                </td>
                <td
                  v-else-if="col.key === 'owner'"
                  class="owner-col"
                  :class="{ 'empty-val': !item.owner }"
                  :title="item.owner || ''"
                >{{ item.owner || "–" }}</td>
                <td v-else-if="col.key === 'filed_on'" class="date-col" :class="{ 'empty-val': !item.filed_on }">
                  {{ formatDate(item.filed_on) }}
                </td>
                <td v-else-if="col.key === 'granted_on'" class="date-col" :class="{ 'empty-val': !item.granted_on }">
                  {{ formatDate(item.granted_on) }}
                </td>
                <td v-else-if="col.key === 'rejected_on'" class="date-col" :class="{ 'empty-val': !item.rejected_on }">
                  {{ formatDate(item.rejected_on) }}
                </td>
                <td v-else-if="col.key === 'terminated_on'" class="date-col" :class="{ 'empty-val': !item.terminated_on }">
                  {{ formatDate(item.terminated_on) }}
                </td>
                <td v-else-if="col.key === 'legal_status'" class="legal-col">
                  <span class="legal-badge" :style="legalBadgeStyle(item.legal_status)">
                    {{ item.legal_status }}
                  </span>
                </td>
                <td v-else-if="col.key === 'fee_due'" class="date-col" :class="{ 'empty-val': !item.fee_due }">
                  {{ formatDate(item.fee_due) }}
                </td>
                <td v-else-if="col.key === 'fee_amount'" class="fee-col">
                  <span
                    class="fee-amount"
                    :class="{ zero: !item.fee_amount }"
                    :title="item.fee_status === '已完成' ? '已缴纳' : item.fee_status ? '待缴纳' : ''"
                  >
                    ¥{{ formatMoney(item.fee_amount) }}
                  </span>
                </td>
                <td v-else-if="col.key === 'note'" class="note-col">
                  <span class="cell-wrap" :class="{ 'empty-val': !item.note }">{{ item.note || "–" }}</span>
                </td>
                <td
                  v-else
                  :class="[
                    col.colClass,
                    col.key.startsWith('cf_') ? 'custom-col' : 'placeholder-col',
                    col.field_type === 'number' ? 'is-num-col' : '',
                  ]"
                  :title="col.key.startsWith('cf_') ? customValue(item, col) : builtinTextValue(item, col.key)"
                >
                  <span
                    v-if="col.key.startsWith('cf_')"
                    class="cell-wrap"
                    :class="{ 'empty-val': !customValue(item, col) }"
                  >{{ customValue(item, col) || "–" }}</span>
                  <template v-else>{{ builtinTextValue(item, col.key) || "–" }}</template>
                </td>
              </template>
              <td class="op-col">
                <el-dropdown
                  trigger="click"
                  placement="bottom-end"
                  popper-class="row-menu-popper"
                  @command="(command: string) => handleRowCommand(command, item)"
                >
                  <button class="row-btn dots" type="button" title="更多操作">
                    <AppIcon name="more" :size="20" :stroke-width="3.4" />
                  </button>
                  <template #dropdown>
                    <el-dropdown-menu>
                      <el-dropdown-item command="view">
                        <AppIcon name="eye" :size="14" />
                        详情
                      </el-dropdown-item>
                      <el-dropdown-item
                        v-if="item.overdue && session.can('workflow_ops')"
                        command="overdue"
                      >
                        <AppIcon name="clock" :size="14" />
                        逾期处理
                      </el-dropdown-item>
                      <el-dropdown-item
                        v-if="session.can('asset_delete')"
                        command="delete"
                        class="danger-item"
                      >
                        <AppIcon name="trash" :size="14" />
                        删除
                      </el-dropdown-item>
                    </el-dropdown-menu>
                  </template>
                </el-dropdown>
              </td>
            </tr>
            </template>
          </tbody>
        </table>
        <div v-if="loading" class="empty-state" role="status">
          <span>正在加载案件…</span>
        </div>
        <div v-else-if="!items.length" class="empty-state" role="status">
          <AppIcon name="filter" :size="15" />
          <span>没有符合条件的案件</span>
        </div>
      </div>

      <div class="table-foot">
        <span class="muted">
          {{ footSummary }} · 共 {{ total }} 件
          <template v-if="session.caseListLimit > 0">（当前账号最多查看 {{ session.caseListLimit }} 件）</template>
        </span>
        <TablePager
          :page="page"
          :page-size="effectivePageSize"
          :total="total"
          :page-size-options="pageSizeOptions"
          @page-change="go"
          @size-change="onPageSizeChange"
        />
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
        <span class="export-count">已选 {{ exportSelectedCount }} / {{ exportFieldDefs.length }} 项</span>
      </div>
      <div class="export-grid">
        <label v-for="field in exportFieldDefs" :key="field.key" class="export-item">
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

    <!-- 局部导出：仅导出勾选案件的纯 Excel 表格 -->
    <el-dialog
      v-model="selExportOpen"
      title="局部导出"
      width="560px"
      :close-on-click-modal="false"
      append-to-body
    >
      <p class="export-tip">
        将导出已选的 <strong>{{ selectedIds.length }}</strong> 件案件为单纯的
        Excel 表格（不含图表与 AI 分析）。勾选需要包含的字段：
      </p>
      <div class="export-toolbar">
        <button class="btn btn-ghost btn-small" type="button" @click="toggleSelExportFields(true)">
          全选
        </button>
        <button class="btn btn-ghost btn-small" type="button" @click="toggleSelExportFields(false)">
          清空
        </button>
        <span class="export-count">已选 {{ selExportCount }} / {{ exportFieldDefs.length }} 项</span>
      </div>
      <div class="export-grid">
        <label v-for="field in exportFieldDefs" :key="field.key" class="export-item">
          <input v-model="selExportFields[field.key]" type="checkbox" />
          {{ field.label }}
        </label>
      </div>
      <template #footer>
        <span class="dialog-footer">
          <button class="btn btn-ghost" type="button" @click="selExportOpen = false">取消</button>
          <button
            class="btn btn-primary"
            type="button"
            :disabled="selExportLoading || !selExportCount"
            @click="confirmSelectionExport"
          >
            {{ selExportLoading ? "导出中…" : "确认导出" }}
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
              <el-radio value="set_status">仅修改法律状态</el-radio>
            </el-radio-group>
          </div>
          <div v-if="batchNeedsStage" class="field">
            <label>目标阶段 <span class="required">*</span></label>
            <el-select v-model="batchForm.target" placeholder="选择目标阶段">
              <el-option v-for="stage in batchStageChoices" :key="stage" :label="stage" :value="stage" />
            </el-select>
            <p class="field-hint">
              法律状态默认按阶段带出建议值，可在下方单独指定；选择「已授权 / 已驳回 / 已失效」会归档该案件。
            </p>
          </div>
          <div v-if="batchForm.action === 'set_type'" class="field">
            <label>目标类型 <span class="required">*</span></label>
            <el-select v-model="batchForm.ip_type" placeholder="选择申请类型">
              <el-option v-for="item in options.types" :key="item" :label="item" :value="item" />
            </el-select>
          </div>
          <div class="field">
            <label>
              法律状态
              <span v-if="batchNeedsStatus" class="required">*</span>
              <span v-else class="optional">（选填）</span>
            </label>
            <el-select
              v-model="batchForm.legal_status"
              clearable
              filterable
              :placeholder="batchNeedsStatus ? '选择官方法律状态' : '留空则按阶段带出建议值'"
            >
              <el-option v-for="item in legalStatusOptions" :key="item" :label="item" :value="item" />
            </el-select>
            <p class="field-hint">
              法律状态已与案件阶段解耦，对齐国知局公示口径；仅修改法律状态时不改变案件阶段。
            </p>
          </div>
          <div class="field">
            <label>操作人</label>
            <div
              class="field-static"
              :class="{ 'empty-dash': !currentOperator }"
            >
              {{ currentOperator || "–" }}
            </div>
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

    <AssetOverdueDialog
      :model-value="!!overdueTarget"
      :asset="overdueTarget"
      :owners="options.owners"
      @close="overdueTarget = null"
      @submitted="onOverdueSubmitted"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { ElMessage, ElMessageBox } from "element-plus";
import AppIcon from "@/components/AppIcon.vue";
import TablePager from "@/components/TablePager.vue";
import AssetOverdueDialog from "@/components/AssetOverdueDialog.vue";
import StatusTag from "@/components/StatusTag.vue";
import TableViewToolbar from "@/components/TableViewToolbar.vue";
import { api } from "@/api/client";
import { useSettingsStore } from "@/stores/settings";
import { useSessionStore } from "@/stores/session";
import type { AssetBrief, BatchTransitionResult, TransitionAction } from "@/types/ip";
import { formatDate, formatInventors, formatMoney } from "@/utils/format";
import { lifecycleDateField } from "@/utils/lifecycle";
import {
  effectiveConditions,
  emptyViewFilter,
  parseViewFilter,
  parseSortRules,
  serializeSortRules,
  serializeViewFilter,
  type FilterFieldDef,
  type SortFieldDef,
  type SortRule,
} from "@/utils/viewFilter";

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
  legal_status: "",
  date_field: "",
  date_range: [] as string[],
});
function onDateFieldChange(value: string) {
  if (!value) filters.date_range = [];
}
/** 未选择日期类型时不施加日期条件，避免隐式按受理日期过滤 */
function dateFilterParams() {
  const active = Boolean(filters.date_field && filters.date_range.length);
  return {
    date_field: active ? filters.date_field : "",
    date_from: active ? filters.date_range[0] || "" : "",
    date_to: active ? filters.date_range[1] || "" : "",
  };
}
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
const overdueTarget = ref<AssetBrief | null>(null);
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
const pageSizeOptions = [10, 20, 50, 100];
const savedPageSize = Number(localStorage.getItem("ipc_assets_page_size"));
const pageSize = ref(
  pageSizeOptions.includes(savedPageSize) ? savedPageSize : 10,
);

// ---------------------------------------------------------------------------
// 分组 / 排序（视图设置，随 localStorage 保留，不影响筛选口径）
// ---------------------------------------------------------------------------
const ASSET_GROUP_FIELDS = [
  { value: "company", label: "公司" },
  { value: "owner", label: "负责人" },
  { value: "ip_type", label: "申请类型" },
  { value: "stage", label: "案件阶段" },
  { value: "legal_status", label: "法律状态" },
  { value: "agency", label: "代理公司" },
];
const ASSET_SORT_FIELDS: SortFieldDef[] = [
  { value: "case_no", label: "案件编号", kind: "text" },
  { value: "name", label: "知识产权名称", kind: "text" },
  { value: "filed_on", label: "申请日期", kind: "date" },
  { value: "granted_on", label: "授权日期", kind: "date" },
  { value: "rejected_on", label: "驳回通知日期", kind: "date" },
  { value: "terminated_on", label: "终止 / 失效日期", kind: "date" },
  { value: "grant_no", label: "授权号", kind: "text" },
  { value: "stage", label: "案件阶段", kind: "option" },
  { value: "legal_status", label: "法律状态", kind: "option" },
  { value: "ip_type", label: "申请类型", kind: "option" },
];
const ASSET_FILTER_FIELDS: FilterFieldDef[] = [
  { value: "name", label: "案件名称" },
  { value: "case_no", label: "案件编号" },
  { value: "ip_type", label: "申请类型" },
  { value: "stage", label: "案件阶段" },
  { value: "legal_status", label: "法律状态" },
  { value: "company", label: "公司" },
  { value: "agency", label: "代理公司" },
  { value: "owner", label: "负责人" },
  { value: "first_inventor", label: "第一发明人" },
  { value: "application_no", label: "申请号" },
  { value: "grant_no", label: "授权号" },
  { value: "filed_on", label: "申请日期", kind: "date" },
  { value: "granted_on", label: "授权日期", kind: "date" },
  { value: "rejected_on", label: "驳回通知日期", kind: "date" },
  { value: "terminated_on", label: "终止 / 失效日期", kind: "date" },
  { value: "due_on", label: "下一截止日期", kind: "date" },
  { value: "note", label: "备注" },
];
const assetFilterOptions = computed<Record<string, string[]>>(() => ({
  ip_type: options.types,
  stage: options.stages,
  company: options.companies,
  agency: options.agencies,
  owner: options.owners,
  legal_status: (settingsStore.settings?.dicts.legal_status ?? []).map((d) => d.name),
}));
/** 工具条「搜索」支持的字段范围（与流程管理同款交互，字段适配专利案件列表） */
const ASSET_SEARCH_FIELDS = [
  { value: "name", label: "案件名称", icon: "text" },
  { value: "case_no", label: "案件编号", icon: "hash" },
  { value: "stage", label: "案件阶段", icon: "list" },
  { value: "legal_status", label: "法律状态", icon: "checkbox" },
  { value: "owner", label: "负责人", icon: "user" },
  { value: "due_on", label: "下一截止日期", icon: "calendar" },
  { value: "ip_type", label: "申请类型", icon: "tag" },
];

/** 系统设置中登记的自定义字段（含 Excel 导入新增列） */
const customColumnDefs = computed(() =>
  (settingsStore.settings?.asset_columns?.columns ?? []).filter(
    (col) => !col.builtin && col.key.startsWith("cf_"),
  ),
);
const assetGroupFields = computed(() => [
  ...ASSET_GROUP_FIELDS,
  ...customColumnDefs.value.map((col) => ({ value: col.key, label: col.label })),
]);
const assetSortFields = computed<SortFieldDef[]>(() => [
  ...ASSET_SORT_FIELDS,
  ...customColumnDefs.value.map((col) => ({
    value: col.key,
    label: col.label,
    kind: (col.field_type === "date" || col.field_type === "number"
      ? col.field_type
      : "text") as SortFieldDef["kind"],
  })),
]);
const assetFilterFields = computed<FilterFieldDef[]>(() => [
  ...ASSET_FILTER_FIELDS,
  ...customColumnDefs.value.map((col) => ({
    value: col.key,
    label: col.label,
    kind: col.field_type === "date" ? ("date" as const) : ("text" as const),
  })),
]);
const assetSearchFields = computed(() => [
  ...ASSET_SEARCH_FIELDS,
  ...customColumnDefs.value.map((col) => ({
    value: col.key,
    label: col.label,
    icon: col.field_type === "date" ? "calendar" : col.field_type === "number" ? "hash" : "text",
  })),
]);
const groupFieldsLabels = computed(
  () => new Map(assetGroupFields.value.map((f) => [f.value, f.label])),
);

const searchText = ref("");
const searchSelected = ref<string[]>(ASSET_SEARCH_FIELDS.map((f) => f.value));
watch(customColumnDefs, (cols) => {
  for (const col of cols) {
    if (!searchSelected.value.includes(col.key)) searchSelected.value.push(col.key);
  }
});
const searchParams = computed(() => ({
  search_text: searchText.value.trim(),
  search_fields: searchSelected.value.join(","),
}));
const viewFilter = ref(parseViewFilter(localStorage.getItem("ipc_assets_view_filter")));

const savedGroupBy = localStorage.getItem("ipc_assets_group_by") || "";
const groupBy = ref(
  assetGroupFields.value.some((f) => f.value === savedGroupBy) ? savedGroupBy : "",
);
const savedSortRules = parseSortRules(localStorage.getItem("ipc_assets_sort_rules"));
const sortRules = ref<SortRule[]>(
  savedSortRules.length
    ? savedSortRules.filter((r) => assetSortFields.value.some((f) => f.value === r.field))
    : (() => {
        const legacy = localStorage.getItem("ipc_assets_sort_key") || "";
        return assetSortFields.value.some((f) => f.value === legacy)
          ? [{ field: legacy, dir: localStorage.getItem("ipc_assets_sort_dir") === "asc" ? "asc" : "desc" }]
          : [];
      })(),
);
const sortKey = ref(sortRules.value[0]?.field ?? "");
const sortDir = ref<"asc" | "desc">(sortRules.value[0]?.dir ?? "desc");

// 分组只影响当前展示，不需重新请求；排序走服务端，需重查并回到第一页
watch(groupBy, (value) => {
  localStorage.setItem("ipc_assets_group_by", value);
});
watch(
  sortRules,
  (rules) => {
    const valid = rules.filter((r) => Boolean(r.field));
    sortKey.value = valid[0]?.field ?? "";
    sortDir.value = valid[0]?.dir ?? "desc";
    localStorage.setItem("ipc_assets_sort_rules", serializeSortRules(valid));
    localStorage.setItem("ipc_assets_sort_key", sortKey.value);
    localStorage.setItem("ipc_assets_sort_dir", sortDir.value);
    page.value = 1;
    load();
  },
  { deep: true },
);
watch(
  viewFilter,
  (value) => {
    localStorage.setItem("ipc_assets_view_filter", serializeViewFilter(value));
    page.value = 1;
    load();
  },
  { deep: true },
);
const loading = ref(false);
const deletingId = ref<number | null>(null);

// ---------------------------------------------------------------------------
// 批量状态 / 工作流变更
// ---------------------------------------------------------------------------
const selectedIds = ref<number[]>([]);
const selectMode = ref(false);
// 批量处理入口：具备任一可批量执行的功能即可进入选择模式
const canSelectMode = computed(
  () =>
    session.can("workflow_ops") ||
    session.can("asset_delete") ||
    session.can("asset_export"),
);
// 驳回状态的案件才显示「驳回通知时间 / 是否复审」两列
const hasRejected = computed(
  () =>
    items.value.some((item) => item.stage.includes("驳回")) ||
    items.value.some((item) =>
      lifecycleDateField(item.legal_status, settingsStore.settings?.lifecycle_date_rules) ===
      "rejected_on",
    ),
);
const hasTerminated = computed(() =>
  items.value.some(
    (item) =>
      lifecycleDateField(item.legal_status, settingsStore.settings?.lifecycle_date_rules) ===
      "terminated_on",
  ),
);

interface AssetColumnDef {
  key: string;
  label: string;
  visible: boolean;
  fixed: boolean;
  builtin?: boolean;
  field_type?: "text" | "date" | "number";
  colClass: string;
}

const COLUMN_CLASS_MAP: Record<string, string> = {
  name: "col-name",
  ip_type: "col-type",
  first_inventor: "col-first-inventor",
  inventors: "col-inventor",
  company: "col-company",
  agency: "col-agency",
  stage: "col-stage",
  owner: "col-owner",
  filed_on: "col-date",
  granted_on: "col-date",
  rejected_on: "col-date",
  terminated_on: "col-date",
  legal_status: "col-legal",
  fee_due: "col-date",
  fee_amount: "col-fee",
  fee_item: "col-fee-item",
  note: "col-note",
  case_no: "col-no",
  center: "col-company",
  application_no: "col-no",
  grant_no: "col-no",
  applicant: "col-agency",
  rd_code: "col-no",
  pledge_status: "col-type",
  due_on: "col-date",
  fee_status: "col-type",
  document_count: "col-fee",
  rejected_time: "col-date",
  review: "col-review",
};

/** 设置数据尚未加载 / 旧缓存缺字段时的首屏兜底列，与后端内置列的默认可见项一致 */
const FALLBACK_COLUMN_LABELS: [string, string][] = [
  ["name", "知识产权名称"],
  ["grant_no", "授权号"],
  ["ip_type", "申请类型"],
  ["first_inventor", "第一发明人"],
  ["inventors", "发明人"],
  ["company", "公司"],
  ["agency", "代理公司"],
  ["stage", "案件阶段"],
  ["owner", "负责人"],
  ["filed_on", "受理日期"],
  ["granted_on", "授权日期"],
  ["rejected_on", "驳回通知日期"],
  ["terminated_on", "终止 / 失效日期"],
  ["legal_status", "法律状态"],
  ["fee_due", "缴费日期"],
  ["fee_amount", "缴费金额"],
  ["fee_item", "费用项目"],
  ["note", "备注"],
];

const configuredColumns = computed<AssetColumnDef[]>(() => {
  const stored = settingsStore.settings?.asset_columns?.columns ?? [];
  const source: AssetColumnDef[] = stored.length
    ? stored.map((col) => ({ ...col, colClass: COLUMN_CLASS_MAP[col.key] ?? "col-custom" }))
    : FALLBACK_COLUMN_LABELS.map(([key, label]) => ({
        key,
        label,
        visible: true,
        fixed: key === "name",
        builtin: true,
        colClass: COLUMN_CLASS_MAP[key] ?? "col-custom",
      }));
  return source;
});

const COLUMN_FIELD_ALIAS: Record<string, string> = {
  fee_item: "fee_status",
};

/** 实际渲染的列表列：系统设置驱动，并受当前账号的案件字段权限约束 */
const visibleColumns = computed<AssetColumnDef[]>(() => {
  const configured = configuredColumns.value;
  const list = configured
    .filter((col) => col.visible && (col.key.startsWith("cf_") || session.canCaseField(COLUMN_FIELD_ALIAS[col.key] ?? col.key)))
    .map((col) => ({ ...col }));
  const dynamicKeys: string[] = [];
  if (hasRejected.value) dynamicKeys.push("rejected_on");
  if (hasTerminated.value) dynamicKeys.push("terminated_on");
  for (const key of dynamicKeys) {
    if (!session.canCaseField(key) || list.some((col) => col.key === key)) continue;
    const base = configured.find((col) => col.key === key);
    const def: AssetColumnDef = {
      key,
      label: base?.label ?? (key === "rejected_on" ? "驳回通知日期" : "终止 / 失效日期"),
      visible: true,
      fixed: false,
      colClass: COLUMN_CLASS_MAP[key] ?? "col-date",
    };
    const noteIndex = list.findIndex((col) => col.key === "note");
    if (noteIndex >= 0) list.splice(noteIndex, 0, def);
    else list.push(def);
  }
  return list;
});

const columnCount = computed(
  () => visibleColumns.value.length + (selectMode.value ? 1 : 0) + 2,
);

function customValue(item: AssetBrief, col: AssetColumnDef): string {
  const raw = String(item.custom_fields?.[col.key] ?? "");
  if (!raw) return "";
  if (col.field_type === "date" && /^\d{4}-\d{2}-\d{2}/.test(raw)) return formatDate(raw);
  return raw;
}

function builtinTextValue(item: AssetBrief, key: string): string {
  switch (key) {
    case "case_no": return item.case_no;
    case "application_no": return item.application_no;
    case "grant_no": return item.grant_no;
    case "applicant": return item.applicant;
    case "center": return item.center;
    case "rd_code": return item.rd_code;
    case "pledge_status": return item.pledge_status;
    case "rejected_on": return formatDate(item.rejected_on);
    case "terminated_on": return formatDate(item.terminated_on);
    case "due_on": return formatDate(item.due_on);
    case "fee_status": return item.fee_status;
    case "document_count": return String(item.document_count ?? 0);
    default: return "";
  }
}
const canBatch = computed(() => session.can("workflow_ops") && selectedIds.value.length > 0);
const workflowPolicy = computed(() => settingsStore.workflowPolicy);
const currentOperator = computed(() => settingsStore.currentOperator);
const allStages = computed(() =>
  (settingsStore.settings?.dicts.stage ?? []).map((item) => item.name),
);
const legalStatusOptions = computed(
  () =>
    (settingsStore.settings?.dicts.legal_status ?? [])
      .filter((item) => item.enabled)
      .map((item) => item.name),
);

// 法律状态徽标配色：优先取基础字典中的状态色（与字典维护页一致），未加载时用内置兜底
const LEGAL_FALLBACK_COLORS: Record<string, string> = {
  未提交: "#94a298",
  申请中: "#c2a878",
  已受理: "#4a7796",
  公开: "#5f8fae",
  实质审查: "#6f7fae",
  授权: "#3f8a63",
  驳回: "#b4544a",
  视为撤回: "#b4845c",
  主动撤回: "#a08c78",
  放弃: "#8f8a80",
  未缴年费终止: "#c9cdc4",
  期限届满终止: "#9aa39b",
  无效: "#8b5e52",
};
const legalDictColors = computed(() => {
  const map: Record<string, string> = {};
  (settingsStore.settings?.dicts.legal_status ?? []).forEach((item) => {
    if (item.color) map[item.name] = item.color;
  });
  return map;
});

function legalBadgeStyle(status: string): Record<string, string> {
  const color = legalDictColors.value[status] || LEGAL_FALLBACK_COLORS[status] || "#8a9188";
  return {
    background: `${color}1f`,
    color,
    borderColor: `${color}45`,
  };
}

const allPageSelected = computed(
  () => items.value.length > 0 && items.value.every((item) => selectedIds.value.includes(item.id)),
);
const somePageSelected = computed(
  () => !allPageSelected.value && items.value.some((item) => selectedIds.value.includes(item.id)),
);
// 已选中当前筛选条件下的全部案件（跨分页）
const allListSelected = computed(
  () => total.value > 0 && selectedIds.value.length >= total.value,
);
const selectAllLoading = ref(false);

async function selectAllList() {
  if (!total.value || selectAllLoading.value) return;
  selectAllLoading.value = true;
  try {
    const data = await api.assetIds({
      search: filters.search,
      stage: filters.stage,
      ip_type: filters.ip_type,
      company: filters.company,
      center: filters.center,
      agency: filters.agency,
      owner: filters.owner,
      legal_status: filters.legal_status,
      ...dateFilterParams(),
      conditions: serializeViewFilter(viewFilter.value),
      ...searchParams.value,
    });
    selectedIds.value = data.ids;
    ElMessage.success(`已选中当前筛选下的全部 ${data.total} 件案件`);
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "获取列表失败");
  } finally {
    selectAllLoading.value = false;
  }
}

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
  legal_status: "",
  operator: "",
  note: "",
});
const batchNeedsStage = computed(() => batchForm.action === "set_stage");
const batchNeedsStatus = computed(() => batchForm.action === "set_status");
const batchStageChoices = computed(() => allStages.value);

function openBatch(action: TransitionAction) {
  batchForm.action = action;
  batchForm.target = "";
  batchForm.ip_type = "";
  batchForm.legal_status = "";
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
  if (batchNeedsStatus.value && !batchForm.legal_status) {
    ElMessage.warning("请选择目标法律状态");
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
      legal_status: batchForm.legal_status || "",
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
const effectivePageSize = computed(() =>
  session.caseListLimit > 0 ? Math.min(pageSize.value, session.caseListLimit) : pageSize.value,
);
const totalPages = computed(() => Math.max(1, Math.ceil(total.value / effectivePageSize.value)));

/** 按分组字段把当前页案件分桶；未开启分组时返回单一组 */
const displayGroups = computed(() => {
  if (!groupBy.value) {
    return [{ key: "", label: "", items: items.value }];
  }
  const buckets = new Map<string, typeof items.value>();
  for (const item of items.value) {
    const raw = String(
      (item as unknown as Record<string, unknown>)[groupBy.value] ?? "",
    ).trim();
    const key = raw || "未填写";
    const list = buckets.get(key);
    if (list) list.push(item);
    else buckets.set(key, [item]);
  }
  return [...buckets.entries()].map(([key, list]) => ({ key, label: key, items: list }));
});

/** 展示序号：跨分组连续编号（本页内），保证与分页序号一致 */
const rowIndexById = computed(() => {
  const out = new Map<number, number>();
  let index = (page.value - 1) * effectivePageSize.value;
  for (const group of displayGroups.value) {
    for (const item of group.items) {
      out.set(item.id, ++index);
    }
  }
  return out;
});

const sortFieldLabel = computed(
  () => assetSortFields.value.find((f) => f.value === sortKey.value)?.label || "",
);
const footSummary = computed(() => {
  if (groupBy.value) {
    return `按${groupFieldsLabels.value.get(groupBy.value)}分组`;
  }
  if (sortFieldLabel.value) {
    return `按${sortFieldLabel.value}${sortDir.value === "asc" ? "升序" : "降序"}`;
  }
  return "按申请日期倒序";
});

const hasFilters = computed(() =>
  Boolean(
    filters.search ||
      filters.stage ||
      filters.ip_type ||
      filters.company ||
      filters.center ||
      filters.agency ||
      filters.owner ||
      filters.legal_status ||
      (filters.date_field && filters.date_range.length) ||
      searchText.value.trim() ||
      effectiveConditions(viewFilter.value).length,
  ),
);
// 第二行高级筛选（法律状态 / 日期）：存在已生效值时保持展开，避免筛选条件被隐藏
const advancedOpen = ref(false);
const hasAdvancedFilters = computed(() =>
  Boolean(
    filters.legal_status ||
      (filters.date_field && filters.date_range.length) ||
      groupBy.value ||
      sortKey.value ||
      effectiveConditions(viewFilter.value).length,
  ),
);
const advancedVisible = computed(() => advancedOpen.value || hasAdvancedFilters.value);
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
      filters.legal_status,
      filters.date_field && filters.date_range.length ? filters.date_field : "",
      searchText.value.trim(),
    ].filter(Boolean).length + effectiveConditions(viewFilter.value).length,
);

/** 公司级联筛选：有二级公司的公司展开子公司，其它公司一级直选 */
const companyOptions = computed(() =>
  options.companies.map((item) => {
    const children = settingsStore.companyChildren[item] ?? [];
    return children.length
      ? {
          value: item,
          label: item,
          children: children.map((center) => ({ value: center, label: center })),
        }
      : { value: item, label: item };
  }),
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
  // 有二级公司的父级保持展开以便继续浏览，其余叶子节点选中后收起
  const hasChildren = (settingsStore.companyChildren[filters.company] ?? []).length > 0;
  const isLeaf = !(hasChildren && !filters.center);
  if (isLeaf) {
    if (companyCascaderRef.value?.close) {
      companyCascaderRef.value.close();
    } else {
      companyCascaderRef.value?.togglePopperVisible?.(false);
    }
  }
}

let loadSeq = 0;
async function load() {
  const seq = ++loadSeq;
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
      legal_status: filters.legal_status,
      ...dateFilterParams(),
      page: page.value,
      page_size: effectivePageSize.value,
      order_by: sortKey.value,
      order_dir: sortDir.value,
      sort_rules: serializeSortRules(sortRules.value),
      conditions: serializeViewFilter(viewFilter.value),
      ...searchParams.value,
    });
    if (seq !== loadSeq) return;
    items.value = data.items;
    total.value = data.total;
    options.stages = data.filters.stages;
    options.types = data.filters.types;
    options.companies = data.filters.companies;
    options.agencies = data.filters.agencies;
    options.owners = data.filters.owners;
  } catch (error) {
    if (seq === loadSeq) {
      ElMessage.error(error instanceof Error ? error.message : "获取列表失败，请重试");
    }
  } finally {
    if (seq === loadSeq) {
      loading.value = false;
      void nextTick(measureNameOverflow);
    }
  }
}

function search() {
  page.value = 1;
  load();
}

// 刷新：重新拉取列表，并清除本地保存的自定义排序，回到默认（申请日期倒序）
const refreshing = ref(false);
function refreshList() {
  if (refreshing.value) return;
  refreshing.value = true;
  if (sortRules.value.length) {
    // 清空排序规则会触发 watch：写回 localStorage、回到第一页并重新查询
    sortRules.value = [];
  } else {
    page.value = 1;
    void load();
  }
  window.setTimeout(() => (refreshing.value = false), 600);
}

function reset() {
  // 同步清空期间抑制每个筛选字段的即时查询，避免带着旧条件发出多次请求并发生竞态覆盖
  syncingFromRoute = true;
  clearTimeout(searchTimer);
  filters.search = "";
  filters.stage = "";
  filters.ip_type = "";
  filters.company = "";
  filters.center = "";
  filters.agency = "";
  filters.owner = "";
  filters.legal_status = "";
  filters.date_field = "";
  filters.date_range = [];
  companyCascade.value = [];
  searchText.value = "";
  searchSelected.value = assetSearchFields.value.map((f) => f.value);
  viewFilter.value = emptyViewFilter();
  page.value = 1;
  advancedOpen.value = false;
  syncingFromRoute = false;
  load();
}

function go(next: number) {
  if (next < 1 || next > totalPages.value) return;
  page.value = next;
  load();
}

function onPageSizeChange() {
  localStorage.setItem("ipc_assets_page_size", String(pageSize.value));
  page.value = 1;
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
  } else if (command === "overdue") {
    overdueTarget.value = item;
  } else if (command === "delete") {
    remove(item);
  }
}

async function onOverdueSubmitted() {
  overdueTarget.value = null;
  await load();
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

/** 导出字段目录（内置字段，与后端 export_service.FIELD_CATALOG 一致） */
const BASE_EXPORT_FIELDS: { key: string; label: string }[] = [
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
  { key: "rejected_on", label: "驳回通知日期" },
  { key: "terminated_on", label: "终止 / 失效日期" },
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
/** 导出字段 = 内置字段 + 自定义字段，并受账号可见案件字段限制 */
const exportFieldDefs = computed(() => [
  ...BASE_EXPORT_FIELDS.filter((item) => session.canCaseField(item.key)),
  ...customColumnDefs.value.map((col) => ({ key: col.key, label: col.label })),
]);

const exportOpen = ref(false);
const exportLoading = ref(false);
const exportFields = ref<Record<string, boolean>>({});
const exportAiPrompt = ref("");
const exportUseAi = ref(false);

/** 局部导出：仅导出勾选案件的纯 Excel 表格 */
const selExportOpen = ref(false);
const selExportLoading = ref(false);
const selExportFields = ref<Record<string, boolean>>({});

const selExportCount = computed(
  () => exportFieldDefs.value.filter((field) => selExportFields.value[field.key]).length,
);

function openSelectionExport() {
  if (!selectedIds.value.length) return;
  for (const field of exportFieldDefs.value) selExportFields.value[field.key] = true;
  selExportOpen.value = true;
}

function toggleSelExportFields(value: boolean) {
  for (const field of exportFieldDefs.value) selExportFields.value[field.key] = value;
}

async function confirmSelectionExport() {
  if (!selExportCount.value) {
    ElMessage.warning("请至少选择一个导出字段");
    return;
  }
  selExportLoading.value = true;
  try {
    await api.exportSelection(
      [...selectedIds.value],
      exportFieldDefs.value.filter((field) => selExportFields.value[field.key]).map((f) => f.key),
    );
    selExportOpen.value = false;
    ElMessage.success(`已导出 ${selectedIds.value.length} 件案件的 Excel 表格`);
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "局部导出失败");
  } finally {
    selExportLoading.value = false;
  }
}

function openExport() {
  for (const field of exportFieldDefs.value) exportFields.value[field.key] = true;
  exportOpen.value = true;
}

const exportSelectedCount = computed(
  () => exportFieldDefs.value.filter((field) => exportFields.value[field.key]).length,
);

function toggleExportFields(value: boolean) {
  for (const field of exportFieldDefs.value) exportFields.value[field.key] = value;
}

async function confirmExport() {
  if (!exportSelectedCount.value) {
    ElMessage.warning("请至少选择一个导出字段");
    return;
  }
  exportLoading.value = true;
  try {
    const { aiReport, aiModel } = await api.exportAssets({
      fields: exportFieldDefs.value.filter((field) => exportFields.value[field.key]).map((f) => f.key),
      search: filters.search,
      stage: filters.stage,
      ip_type: filters.ip_type,
      company: filters.company,
      center: filters.center,
      owner: filters.owner,
      agency: filters.agency,
      legal_status: filters.legal_status,
      ...dateFilterParams(),
      use_ai: exportUseAi.value,
      ai_prompt: exportAiPrompt.value.trim(),
    });
    exportOpen.value = false;
    if (exportUseAi.value && aiModel === "本地规则") {
      ElMessage.warning("导出成功（AI 服务暂不可用，已用本地规则生成分析报告）");
    } else if (exportUseAi.value && aiReport) {
      ElMessage.success(`导出成功（AI 分析由 ${aiModel || "大模型"} 生成），压缩包已开始下载`);
    } else if (exportUseAi.value) {
      ElMessage.warning("导出成功，但 AI 分析未生成（已导出数据与图表）");
    } else {
      ElMessage.success("导出成功，压缩包已开始下载");
    }
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "导出失败");
  } finally {
    exportLoading.value = false;
  }
}

/** 公司列显示：有二级公司的附带申请中心，如「达利（AT）」 */
function displayCompany(item: { company: string; center: string }): string {
  if (!item.company) return "–";
  if (item.center && (settingsStore.companyChildren[item.company] ?? []).includes(item.center)) {
    return `${item.company}（${item.center}）`;
  }
  return item.company;
}

let searchTimer: ReturnType<typeof setTimeout> | undefined;
let syncingFromRoute = false;

// 选择分类后立即查询（法律状态与日期范围/类型同样即时生效）
watch(
  () => [
    filters.stage,
    filters.ip_type,
    filters.company,
    filters.agency,
    filters.owner,
    filters.legal_status,
    filters.date_field,
    filters.date_range[0],
    filters.date_range[1],
  ],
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

// 工具条「搜索」：输入词或调整字段范围后立即全量重查
watch([searchText, searchSelected], () => {
  if (syncingFromRoute) return;
  page.value = 1;
  load();
});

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

.batch-form .field-static.empty-dash {
  justify-content: center;
  color: var(--empty-dash);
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
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.page-head {
  align-items: flex-end;
}

.filter-block {
  --filter-placeholder: #8b928a;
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
  color: var(--filter-placeholder);
  font-weight: 400;
}

.filter-row :deep(.el-input__inner:not(:placeholder-shown)),
.filter-row :deep(.el-select__placeholder:not(.is-transparent)),
.filter-row :deep(.el-select__selected-item) {
  color: #383e39;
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

/* 法律状态徽标：6px 圆角方形（区别于状态胶囊），浅底深字 + 同色系细描边 */
.legal-badge {
  display: inline-flex;
  align-items: center;
  padding: 2px 8px;
  border: 1px solid transparent;
  border-radius: 6px;
  font-size: var(--fs-2xs);
  font-weight: 600;
  white-space: nowrap;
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
  /* 第一行固定单行：基础筛选 + 更多筛选按钮 + 重置/批量处理 */
  flex-wrap: nowrap;
  align-items: center;
  gap: 9px;
}

.filter-search {
  flex: 2 1 178px;
  min-width: 178px;
}

/* 行内下拉默认弹性宽度（排在固定宽度规则之前，便于后者覆盖） */
.filter-row :deep(.el-select) {
  flex: 1 1 96px;
  width: auto;
  min-width: 92px;
  max-width: 150px;
}

/* 第一行下拉弹性伸缩：最小宽度保证占位符完整显示，剩余空间均匀拉伸填满整行 */
.filter-row :deep(.el-select.filter-sel-sm) {
  flex: 1 1 96px;
  min-width: 96px;
  max-width: none;
}

.filter-row :deep(.el-select.filter-sel-md) {
  flex: 1 1 124px;
  min-width: 124px;
  max-width: none;
}

.filter-row :deep(.filter-company) {
  flex: 1 1 96px;
  min-width: 96px;
  max-width: none;
}

/* 第二行高级筛选保持自适应：法律状态与日期范围按剩余空间伸缩，不设固定宽度 */
.filter-row-advanced :deep(.el-select) {
  flex: 1 1 140px;
  min-width: 140px;
  max-width: none;
}

.filter-row-advanced :deep(.filter-date-range) {
  flex: 3 1 260px;
  max-width: none;
}

.filter-row-advanced :deep(.filter-date-range.is-disabled.el-range-editor.el-input__wrapper) {
  background: var(--surface);
  box-shadow: 0 0 0 1px #dfe2d9 inset !important;
  cursor: default;
}

/* 禁用态不出现灰色方块底色，两个输入框与外框同为干净白底；
   提示文字与「选择日期类型」占位符保持同字号（13px）、同色（--filter-placeholder）与同字重 */
.filter-row-advanced :deep(.filter-date-range.is-disabled .el-range-input) {
  background: transparent;
  font-size: var(--fs-sm);
  font-weight: 400;
  color: var(--filter-placeholder);
  cursor: default;
}

.filter-row-advanced :deep(.filter-date-range.is-disabled .el-range-input::placeholder) {
  font-size: var(--fs-sm);
  font-weight: 400;
  color: var(--filter-placeholder);
  opacity: 1;
}

.filter-row-advanced :deep(.filter-date-range.is-disabled .el-range-separator) {
  color: var(--muted-strong);
}

/* 「更多筛选」按钮：无边框纯图标，小尺寸不占位；有生效中的高级筛选时主色高亮 */
.filter-more {
  flex: 0 0 auto;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: var(--control-h);
  padding: 0;
  border: none;
  border-radius: var(--radius-sm, 8px);
  background: transparent;
  color: var(--ink-2);
  cursor: pointer;
  transition: background 0.16s ease, color 0.16s ease;
}

.filter-more:hover {
  background: var(--surface-soft, #f1f2ed);
}

.filter-more .more-icon {
  transition: transform 0.16s ease;
}

.filter-more.is-open .more-icon {
  transform: rotate(90deg);
}

.filter-more.is-active {
  color: var(--primary);
}

/* 刷新并恢复默认排序：与「更多筛选」同尺寸的小循环圈按钮 */
.filter-refresh {
  flex: 0 0 auto;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: var(--control-h);
  padding: 0;
  border: none;
  border-radius: var(--radius-sm, 8px);
  background: transparent;
  color: var(--ink-2);
  cursor: pointer;
  transition: background 0.16s ease, color 0.16s ease;
}

.filter-refresh:hover {
  background: var(--surface-soft, #f1f2ed);
  color: var(--primary);
}

.filter-refresh:disabled {
  cursor: default;
}

.filter-refresh.spinning svg {
  animation: refresh-spin 0.6s ease;
}

@keyframes refresh-spin {
  to {
    transform: rotate(360deg);
  }
}

/* 第二行高级筛选：默认折叠，点击「更多筛选」展开；重置按钮固定在行尾 */
.filter-row-advanced {
  margin-top: 9px;
}

.filter-row-advanced .filter-reset-advanced {
  margin-left: auto;
  flex: 0 0 auto;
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
  overscroll-behavior-x: contain;
  scrollbar-width: thin;
}

.data-table {
  width: 100%;
  /* 内容自适应布局：列宽随内容撑开，除「知识产权名称」外任何字段都不允许出现省略号 */
  table-layout: auto;
  border-collapse: collapse;
  font-size: 13.5px;
}

.col-check {
  width: 40px;
}

.col-index {
  width: 52px;
}

.col-name {
  width: 200px;
}

/* 以下列宽均为「最小宽度」：内容更长时列会自动加宽，保证完整显示 */
.col-no {
  width: 150px;
}

.col-type {
  width: 96px;
}

.col-first-inventor {
  width: 84px;
}

.col-inventor {
  width: 84px;
}

.col-company {
  width: 92px;
}

.col-agency {
  width: 100px;
}

.col-stage {
  width: 96px;
}

.col-owner {
  width: 84px;
}

.col-date {
  width: 96px;
}

/* 法律状态列：官方口径胶囊标签，与「案件阶段」同级展示 */
.col-legal {
  width: 104px;
}

.col-fee {
  width: 88px;
}

.col-fee-item {
  width: 92px;
}

.col-review {
  width: 84px;
}

.col-note {
  width: 116px;
}

/* 自定义列表字段：宽度随内容自适应，长文本换行并保留完整值 */
.col-custom {
  width: 130px;
}

.data-table td.custom-col {
  white-space: normal;
  text-align: left;
}

.data-table td.custom-col .cell-wrap {
  min-width: 100px;
  max-width: 220px;
  font-size: var(--fs-xs);
}

.data-table td.custom-col.is-num-col {
  text-align: right;
  font-variant-numeric: tabular-nums;
}

.col-op {
  width: 52px;
}

.data-table th {
  padding: 10px 13px;
  border-bottom: 1px solid var(--line);
  background: var(--surface-soft);
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  font-weight: 600;
  letter-spacing: 0.2px;
  text-align: center;
  vertical-align: middle;
  white-space: nowrap;
}

.data-table td {
  padding: 14px 13px;
  border-bottom: 1px solid var(--line);
  color: var(--ink-2);
  vertical-align: middle;
  text-align: left;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

/* 序号列：表头与内容均水平居中；其余表头居中、内容靠左；空值「—」占位符居中 */
.data-table th.index-col,
.data-table td.index-col {
  text-align: center;
}

/* 空值「—」占位符水平居中 */
.data-table td.empty-val {
  color: var(--empty-dash);
  text-align: center;
}

.data-table td.inventor-col .cell-wrap.empty-val,
.data-table td.note-col .cell-wrap.empty-val {
  color: var(--empty-dash);
  text-align: center;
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

/* 「发明人 / 备注」是长文本列：允许换行完整展示，避免列宽过大导致整表横向滚动。
   宽度由 .cell-wrap 的 min/max 约束：列不会塌缩成一字宽，也不会被长内容无限撑宽 */
.data-table td.inventor-col,
.data-table td.note-col {
  white-space: normal;
}

/* 发明人以空格分隔，换行只发生在人名之间，人名本身不断开 */
.data-table td.inventor-col .cell-wrap {
  word-break: keep-all;
  overflow-wrap: normal;
}

.cell-wrap {
  display: block;
  min-width: 150px;
  max-width: 230px;
  overflow-wrap: break-word;
}

/* 备注列：整体收窄（约 2 个字符），字号小一号（12px） */
.data-table td.note-col .cell-wrap {
  min-width: 120px;
  max-width: 170px;
  font-size: var(--fs-xs);
}

/* 授权号列：明确禁用省略号，列宽由 auto 布局随内容撑开完整显示 */
.data-table th.grant-col,
.data-table td.grant-col {
  text-overflow: clip;
  white-space: nowrap;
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
  /* 与其他列同字号（13.5px），以加粗与深灰区分，避免视觉上「大一号」；
     深灰取 #383e39：比 ink-2 深一档，但仍与近黑 ink 区分 */
  display: block;
  max-width: 174px;
  overflow: hidden;
  font-size: inherit;
  font-weight: 600;
  color: #383e39;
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
  font-size: var(--fs-sm);
  line-height: 1.7;
  color: var(--ink-2);
}

.export-tip strong {
  color: var(--ink);
}

.export-mode {
  margin-bottom: 14px;
}

.export-mode > label {
  display: block;
  font-size: var(--fs-xs);
  color: var(--muted-strong);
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
  border: 1px solid var(--line);
  border-radius: var(--radius-md);
  padding: 10px 12px;
  cursor: pointer;
  transition:
    border-color 0.15s ease,
    background-color 0.15s ease,
    box-shadow 0.15s ease;
}

.mode-item:hover {
  border-color: var(--primary);
}

.mode-item:focus-within {
  box-shadow: var(--focus-ring);
}

.mode-item.active {
  border-color: var(--primary);
  background: var(--primary-soft);
  box-shadow: 0 0 0 1px var(--primary) inset;
}

.mode-item input {
  margin-top: 3px;
  accent-color: var(--primary);
}

.mode-text {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.mode-title {
  font-size: var(--fs-sm);
  font-weight: 600;
  color: var(--ink);
}

.mode-desc {
  font-size: var(--fs-xs);
  color: var(--muted-strong);
  line-height: 1.4;
}

.export-ai {
  margin-bottom: 14px;
}

.export-ai label {
  display: block;
  font-size: var(--fs-xs);
  color: var(--muted-strong);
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
  font-size: var(--fs-xs);
  color: var(--muted-strong);
}

.export-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 6px 14px;
  max-height: 260px;
  overflow-y: auto;
  border: 1px solid var(--line);
  border-radius: var(--radius-md);
  padding: 12px 14px;
}

.export-item {
  display: flex;
  align-items: center;
  gap: 7px;
  font-size: var(--fs-sm);
  cursor: pointer;
  white-space: nowrap;
}

.export-item input {
  accent-color: var(--primary);
}

.dialog-footer {
  display: inline-flex;
  gap: 10px;
}

/* 多维表格视图工具条：独立留白，与前置快捷筛选区分 */
.filter-row-advanced .view-toolbar {
  margin-left: auto;
}

.group-row td {
  padding: 6px 10px !important;
  background: var(--surface-soft);
}

.group-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: var(--ink-2);
  font-size: var(--fs-xs);
  font-weight: 600;
}

.group-chip :deep(.app-icon),
.group-chip svg {
  color: var(--muted-strong);
}

.group-count {
  padding: 1px 8px;
  border-radius: var(--radius-sm);
  background: var(--primary-soft);
  color: var(--primary);
  font-size: var(--fs-2xs);
  font-weight: 600;
}

/* 空态 / 加载态：脱离表格行，按可视宽度水平居中，灰色弱化 */
.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8px;
  min-height: 200px;
  padding: 40px 16px;
  color: var(--muted-strong);
  font-size: var(--fs-sm);
  text-align: center;
}

.empty-state svg {
  flex: 0 0 auto;
}

.index-col {
  color: var(--muted-strong);
  font-variant-numeric: tabular-nums;
}

.data-table td.placeholder-col {
  color: var(--empty-dash);
  text-align: center;
}

.note-col {
  color: var(--ink-2);
}

.op-col {
  white-space: nowrap;
  text-align: center;
}

/* 操作列固定在右侧，横向滚动时不动；背景跟随行状态，避免透底 */
.data-table th.op-col,
.data-table td.op-col {
  position: sticky;
  right: 0;
  padding-left: 4px;
  padding-right: 4px;
  overflow: visible;
  text-overflow: clip;
  background: var(--surface);
  box-shadow: -1px 0 0 var(--line);
}
.data-table thead th.op-col {
  z-index: 3;
  background: var(--surface-soft);
}
.data-table tbody td.op-col {
  z-index: 2;
}
.data-table tbody tr.row:hover td.op-col {
  background: var(--surface-soft);
}
.data-table tbody tr.row.selected td.op-col {
  background: var(--primary-soft);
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
  background: var(--red);
  border-color: var(--red);
  color: var(--red-ink);
}

.row-btn.dots {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border-radius: 8px;
  color: var(--muted-strong);
}

/* 用矢量 more 图标画三个等距圆点，避免 3.5px 像素点渲染成不圆/不齐 */
.row-btn.dots svg {
  display: block;
  flex: none;
}

.row-btn.dots:hover:not(:disabled) {
  border-color: var(--line);
  background: var(--surface-soft);
  color: var(--ink);
}

.row-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

@media (max-width: 1100px) {
  .head-actions {
    flex-wrap: wrap;
  }

  .filter-row {
    flex-wrap: wrap;
    row-gap: 8px;
  }

  .filter-search {
    flex: 1 1 100%;
    min-width: 0;
  }

  .filter-tail {
    margin-left: 0;
    padding-left: 0;
  }
}

@media (max-width: 640px) {
  .filter-row :deep(.el-select),
  .filter-row :deep(.el-select.filter-sel-sm),
  .filter-row :deep(.el-select.filter-sel-md),
  .filter-row :deep(.filter-company),
  .filter-row-advanced :deep(.el-select),
  .filter-row-advanced :deep(.filter-date-range) {
    flex: 1 1 100%;
    min-width: 0;
    max-width: none;
  }

  .mode-options {
    grid-template-columns: minmax(0, 1fr);
  }

  .export-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .table-foot {
    flex-wrap: wrap;
    gap: 8px;
  }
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

/* 行操作下拉去掉小箭头（小啾啾） */
.row-menu-popper.el-popper .el-popper__arrow,
.row-menu-popper.el-popper .el-popper__arrow::before {
  display: none !important;
}

.row-menu-popper.el-popper {
  border-color: var(--line);
  border-radius: 10px;
  box-shadow: 0 8px 24px rgba(31, 45, 35, 0.12);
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
