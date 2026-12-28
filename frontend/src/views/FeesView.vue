<template>
  <div class="page fees-page">
    <section class="page-head fees-head">
      <div>
        <span class="page-eyebrow">财务与合规</span>
        <h1 class="page-title">费用管理</h1>
        <p class="page-subtitle">管理专利年费与各类知产费用，登记、提醒、缴费、归档全流程闭环。</p>
      </div>
      <div class="head-actions">
        <button class="btn btn-ghost" type="button" :disabled="!sortedRows.length" @click="exportRows">
          <AppIcon name="download" :size="15" />
          导出清单
        </button>
        <button v-if="canManage" class="btn btn-primary" type="button" @click="openCreate">
          <AppIcon name="plus" :size="16" />
          新增费用记录
        </button>
      </div>
    </section>

    <section class="summary-grid" aria-label="费用概览">
          <article class="summary-card summary-card-primary">
            <div class="summary-label">{{ selectedYear }} 年待缴费用</div>
            <div class="summary-value">¥{{ formatMoney(totalPayable) }}</div>
            <div class="summary-foot">
              <span class="status-dot" :class="{ 'is-overdue': overdueCount > 0 }"></span>
              <span>{{ unpaidCount }} 笔未缴 · {{ overdueCount }} 笔逾期</span>
            </div>
          </article>
          <article class="summary-card">
            <div class="summary-label">预计节约费用</div>
            <div class="summary-value green-value">¥{{ formatMoney(totalSaved) }}</div>
            <div class="summary-foot">
              <AppIcon name="chart" :size="14" />
              <span :title="`较原价节省 ${savingRate}%`">较原价省 {{ savingRate }}%</span>
            </div>
          </article>
          <article class="summary-card">
            <div class="summary-label">{{ selectedYear }} 年缴费进度</div>
            <div class="summary-value">{{ paidCount }}<span class="summary-unit">/ {{ filteredRows.length }} 笔</span></div>
            <div class="summary-progress">
              <div class="progress-track"><span class="progress-fill" :style="{ width: progressRate + '%' }"></span></div>
              <div class="summary-foot">
                <span class="status-dot" :class="{ 'is-ok': progressRate >= 100 }"></span>
                <span v-if="filteredRows.length - paidCount > 0" :title="`${progressRate}% 已完成，${filteredRows.length - paidCount} 笔未缴`">{{ progressRate }}% 已完成 · {{ filteredRows.length - paidCount }} 笔未缴</span>
                <span v-else :title="`全部 ${filteredRows.length} 笔已完成`">全部 {{ filteredRows.length }} 笔已完成</span>
              </div>
            </div>
          </article>
          <article class="summary-card">
            <div class="summary-label">持续管理的专利</div>
            <div class="summary-value">{{ patentCount }}<span class="summary-unit">件</span></div>
            <div class="summary-foot">
              <AppIcon name="refresh" :size="14" />
              <span :title="`关联 ${assetCount} 件案件，新增与缴费会同步至期限管理`">已同步期限管理提醒</span>
            </div>
          </article>
        </section>

    <section class="analytics-grid" aria-label="费用分析">
          <article class="chart-card">
            <div class="chart-card-head">
              <div><h2>费用类型分布</h2><p>{{ selectedYear }} 年实付构成</p></div>
              <div class="chart-head-actions">
                <span class="chart-chip">{{ filteredRows.length }} 笔</span>
                <button
                  class="chart-head-toggle"
                  :class="{ 'is-active': typeView === 'pie' }"
                  type="button"
                  :title="typeView === 'pie' ? '切换为环形图' : '切换为饼状图'"
                  :aria-label="typeView === 'pie' ? '切换为环形图' : '切换为饼状图'"
                  @click="typeView = typeView === 'pie' ? 'donut' : 'pie'"
                >
                  <AppIcon :name="typeView === 'pie' ? 'donut' : 'pie'" :size="16" />
                </button>
              </div>
            </div>
            <div class="chart-box">
              <div ref="typeChartRef" class="chart-canvas chart-donut"></div>
              <div v-if="!typeDistribution.length" class="chart-empty">暂无费用数据</div>
            </div>
            <div class="chart-legend">
              <span v-for="item in typeDistribution" :key="item.name">
                <span class="chart-legend-label"><i :style="{ background: item.color }"></i>{{ item.name }}</span>
                <b>¥{{ formatMoney(item.value) }}</b>
              </span>
            </div>
          </article>

          <article class="chart-card status-summary-card">
            <div class="chart-card-head">
              <div><h2>计划执行情况</h2><p>当前筛选结果的处理状态</p></div>
              <button
                class="chart-head-toggle"
                :class="{ 'is-active': statusView === 'bar' }"
                type="button"
                :title="statusView === 'bar' ? '切换为状态条' : '切换为柱状图'"
                :aria-label="statusView === 'bar' ? '切换为状态条' : '切换为柱状图'"
                @click="statusView = statusView === 'bar' ? 'bars' : 'bar'"
              >
                <AppIcon :name="statusView === 'bar' ? 'list' : 'chart'" :size="16" />
              </button>
            </div>
            <div class="status-summary-total"><strong>{{ paidCount }}</strong><span>/ {{ filteredRows.length }} 笔已完成</span></div>
            <div v-if="statusView === 'bars'" class="status-bars">
              <div v-for="item in statusDistribution" :key="item.name" class="status-bar-row">
                <div><span>{{ item.name }}</span><b>{{ item.count }}</b></div>
                <div class="status-bar-track"><i :class="item.className" :style="{ width: item.percent + '%' }"></i></div>
              </div>
            </div>
            <div v-else class="chart-box">
              <div ref="statusChartRef" class="status-bar-chart"></div>
              <div v-if="!filteredRows.length" class="chart-empty">暂无费用数据</div>
            </div>
            <p class="status-summary-note">标记「确认缴费」后会自动完成对应缴费期限并关闭提醒待办，状态实时同步。</p>
          </article>

          <article class="chart-card department-summary-card">
            <div class="chart-card-head">
              <div><h2>部门费用分布</h2><p>按预计实付金额从高到低排列</p></div>
              <span class="chart-chip">{{ filteredRows.length }} 笔</span>
            </div>
            <div v-if="departmentRanking.length" class="dept-rank-list">
              <div
                v-for="(item, index) in departmentRanking"
                :key="item.name"
                class="dept-rank-row"
                :title="`${item.name}：预计实付 ¥${formatMoney(item.value)}，占比 ${item.share}%`"
              >
                <div class="dept-rank-top">
                  <span class="dept-rank-name" :class="{ 'is-top': index === 0 }">{{ item.name }}</span>
                  <span class="dept-rank-amount" :class="{ 'is-top': index === 0 }">¥{{ formatMoney(item.value) }}</span>
                </div>
                <div class="dept-bar-track">
                  <div class="dept-bar-fill" :class="{ 'is-top': index === 0 }" :style="{ width: item.percent + '%' }"></div>
                </div>
              </div>
            </div>
            <p v-else class="dept-rank-empty">暂无符合条件的费用记录</p>
            <div class="dept-rank-foot">
              <span>共 {{ departmentRanking.length }} 个部门</span>
              <span>合计 ¥{{ formatMoney(departmentTotal) }}</span>
            </div>
          </article>
        </section>

    <article class="chart-card trend-card">
          <div class="chart-card-head">
            <div><h2>缴费金额趋势</h2><p>按缴费月份查看预计实付与节约费用</p></div>
            <span class="chart-chip chart-chip-soft">{{ selectedYear }} 年实付 ¥{{ formatMoney(trendTotalPayable) }}</span>
          </div>
          <div class="chart-box">
            <div ref="trendChartRef" class="chart-canvas chart-trend"></div>
            <div v-if="!filteredRows.length" class="chart-empty">暂无费用数据</div>
          </div>
          <div class="chart-footnote">
            <span class="chart-footnote-legend"><i class="legend-bar"></i>预计实付 <span class="legend-line legend-line-save"></span>节约费用</span>
            <span class="chart-footnote-meta">峰值 {{ trendPeak.month }} · ¥{{ formatMoney(trendPeak.payable) }}</span>
          </div>
        </article>

        <section ref="feeWorkspaceRef" class="fee-workspace card">
          <div class="workspace-toolbar">
            <div class="filter-tabs" role="tablist" aria-label="费用项目">
              <button
                v-for="tab in tabs"
                :key="tab"
                class="filter-tab"
                :class="{ active: activeTab === tab }"
                type="button"
                @click="activeTab = tab"
              >{{ tab }}</button>
            </div>
            <div class="toolbar-actions">
              <label class="select-wrap">
                <span>缴费年度</span>
                <select v-model.number="selectedYear" aria-label="缴费年度">
                  <option v-for="year in years" :key="year" :value="year">{{ year }} 年</option>
                </select>
                <AppIcon name="chevron-down" :size="14" />
              </label>
              <label class="search-wrap">
                <AppIcon name="search" :size="15" />
                <input v-model="keyword" type="search" placeholder="搜索专利号、案件或费用项目" />
              </label>
            </div>
          </div>

          <div class="iteration-callout">
            <div class="iteration-icon"><AppIcon name="refresh" :size="18" /></div>
            <div>
              <strong>年度计划管理</strong>
              <p>按现有专利年费记录生成 {{ nextPlanYear }} 年待缴计划，生成后自动同步为缴费期限提醒，可单独调整金额、日期和备注。</p>
            </div>
            <button v-if="canManage" class="iteration-action" type="button" @click="generateNextYear">
              <AppIcon name="plus" :size="15" />
              生成 {{ nextPlanYear }} 年计划
            </button>
          </div>

          <div v-if="actionNotice" class="action-notice" role="status">
            <div class="action-notice-icon"><AppIcon name="check" :size="15" /></div>
            <div class="action-notice-copy"><strong>{{ actionNotice.title }}</strong><span>{{ actionNotice.detail }}</span></div>
            <button class="action-notice-link" type="button" @click="focusAction">查看记录</button>
            <button class="action-notice-close" type="button" aria-label="关闭提示" @click="actionNotice = null"><AppIcon name="close" :size="13" /></button>
          </div>

          <div class="table-head">
            <div>
              <h2 class="card-title">{{ selectedYear }} 年缴费计划</h2>
              <p class="card-subtitle">共 {{ filteredRows.length }} 条记录 · {{ updatedLabel }}</p>
            </div>
            <div class="table-tools">
              <TableViewToolbar
                :tabs="['filter', 'sort']"
                :group-fields="[]"
                :filter-fields="feeFilterFields"
                :sort-fields="FEE_SORT_FIELDS"
                :value-options="feeValueOptions"
                :sort-label-formatter="feeSortLabel"
                v-model:filter-state="advancedFilter"
                v-model:sort-rules="sortRules"
                @clear-all="resetAllFilters"
              />
            </div>
          </div>

          <div class="fee-table-wrap">
            <table class="fee-table">
              <thead>
                <tr>
                  <th>缴费日期</th>
                  <th>费用项目</th>
                  <th>年费年度</th>
                  <th>原价</th>
                  <th>节约费用</th>
                  <th>实付</th>
                  <th>状态</th>
                  <th v-if="canManage">操作</th>
                </tr>
              </thead>
              <tbody>
                <tr
                  v-for="row in displayRows"
                  :key="row.id"
                  :class="{ 'is-new': newlyAddedIds.has(row.id), 'is-selected': selectedRow?.id === row.id }"
                  @click="clearHighlight"
                >
                  <td>
                    <div class="date-cell">
                      <span class="date-main">{{ row.due_on }}</span>
                      <span
                        class="date-countdown"
                        :class="{ overdue: row.status === '已逾期', done: row.status === '已缴费' }"
                      >{{ row.countdown_label }}</span>
                    </div>
                  </td>
                  <td>
                    <div class="fee-name">
                      <span class="fee-type-icon" :class="'type-' + feeTypeClass(row.fee_type)">
                        <AppIcon :name="feeTypeIcon(row.fee_type)" :size="15" />
                      </span>
                      <div>
                        <strong>{{ row.title }}</strong>
                        <span>{{ row.patent_no || row.case_no }} · {{ row.asset_name }}</span>
                      </div>
                    </div>
                  </td>
                  <td><span class="year-pill">{{ row.fee_type === "专利年费" ? `第 ${row.annuity_year} 年` : `${row.fee_year} 年度` }}</span></td>
                  <td class="money">¥{{ formatMoney(row.original_amount) }}</td>
                  <td class="money saved">¥{{ formatMoney(row.saved_amount) }}</td>
                  <td class="money payable">¥{{ formatMoney(row.payable) }}</td>
                  <td><span class="status-pill" :class="statusClass(row.status)"><i></i>{{ row.status }}</span></td>
                  <td v-if="canManage" @click.stop>
                    <div class="row-actions">
                      <button class="row-action" type="button" @click="openDetail(row)">详情</button>
                      <button class="row-action" type="button" @click="openEdit(row)">编辑</button>
                      <button
                        v-if="row.status !== '已终止'"
                        class="row-action"
                        :class="row.status === '已缴费' ? 'row-action-muted' : 'row-action-pay'"
                        type="button"
                        @click="togglePaid(row)"
                      >{{ row.status === "已缴费" ? "撤销缴费" : "确认缴费" }}</button>
                      <button class="row-action row-action-danger" type="button" @click="removeRow(row)">删除</button>
                    </div>
                  </td>
                </tr>
                <tr v-if="!displayRows.length">
                  <td :colspan="canManage ? 8 : 7" class="empty-row">
                    {{ loading ? "正在加载费用记录…" : "没有符合条件的费用记录，可调整筛选条件或新增费用记录。" }}
                  </td>
                </tr>
              </tbody>
            </table>
          </div>

          <div class="table-footer">
            <span class="table-footer-left">
              <span>显示 {{ displayRows.length }} / {{ filteredRows.length }} 条记录</span>
              <span class="footer-note"><AppIcon name="info" :size="14" />金额为人民币，缴费状态与「期限管理 → 缴费期限」实时同步</span>
            </span>
            <TablePager
              :page="page"
              :page-size="pageSize"
              :total="sortedRows.length"
              @page-change="onPageChange"
              @size-change="onPageSizeChange"
            />
          </div>
        </section>

    <section class="card timeline-card">
      <div class="card-head">
        <div>
          <h2 class="card-title">专利年费迭代视图</h2>
          <p class="card-subtitle">以专利为单位查看各年度缴费记录与状态，及时发现连续缴费和金额变化。</p>
        </div>
        <div class="tl-head-meta">
          <span class="tl-count">{{ patentTimelines.length }} 件专利 · {{ allRows.length }} 笔记录</span>
          <span class="tag tag-green">与缴费期限同步</span>
        </div>
      </div>
      <div class="timeline-list">
        <article
          v-for="patent in visibleTimelines"
          :key="patent.key"
          class="timeline-item"
          :class="{ 'has-overdue': patent.years.some((y) => y.status === '已逾期') }"
        >
          <div class="timeline-patent">
            <span class="patent-avatar"><AppIcon name="calendar" :size="17" /></span>
            <div class="timeline-patent-text">
              <strong :title="patent.title">{{ patent.title }}</strong>
              <span :title="`${patent.number || patent.caseNo} · ${patent.department}`">{{ patent.number || patent.caseNo }} · {{ patent.department }}</span>
            </div>
          </div>
          <div class="year-track" aria-label="年度缴费记录">
            <div
              v-for="item in patent.years"
              :key="item.id"
              class="year-node"
              :class="{
                current: item.year === selectedYear,
                done: item.status === '已缴费',
                overdue: item.status === '已逾期',
                pending: item.status === '待缴费',
              }"
              :title="`${item.year} 年度 · 第 ${item.annuity} 年 · ${item.status}`"
            >
              <span class="node-dot"></span>
              <span class="node-year">{{ item.year }}</span>
              <span class="node-status">{{ item.status === "已缴费" ? "已缴" : item.status }}</span>
            </div>
          </div>
          <button class="timeline-view-btn" type="button" title="查看该专利的费用记录" @click="focusPatentFees(patent)">
            查看费用
            <AppIcon name="arrow-right" :size="14" />
          </button>
        </article>
        <div v-if="!patentTimelines.length" class="empty">暂无费用记录，新增后将按专利汇总展示年度迭代。</div>
      </div>
      <button
        v-if="patentTimelines.length > 6"
        class="timeline-more"
        type="button"
        @click="showAllTimeline = !showAllTimeline"
      >
        {{ showAllTimeline ? "收起" : `展开全部（${patentTimelines.length} 件）` }}
      </button>
    </section>

    <!-- 新增 / 编辑费用记录 -->
    <el-dialog
      v-model="dialogVisible"
      :title="editingId ? '编辑费用记录' : '新增费用记录'"
      width="600px"
      :close-on-click-modal="false"
      append-to-body
    >
      <div class="form-grid">
        <div class="form-field span-2">
          <div class="form-hint" :class="{ fee: draft.fee_type === '专利年费' }">
            <AppIcon name="wallet" :size="14" />
            <span>保存后会同步生成／更新「期限管理 → 缴费期限」提醒，并自动纳入待办跟踪。</span>
          </div>
        </div>
        <div class="form-field span-2">
          <label>关联案件 <span class="req">*</span></label>
          <div v-if="editingId" class="asset-readonly">{{ editingAssetLabel }}</div>
          <el-select
            v-else
            v-model="draft.asset_id"
            filterable
            remote
            clearable
            placeholder="输入案件名称 / 案件编号 / 专利号搜索"
            :remote-method="searchAssets"
            :loading="assetSearching"
            style="width: 100%"
            @change="onAssetSelected"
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
          <label>费用项目名称 <span class="req">*</span></label>
          <el-input v-model="draft.title" maxlength="128" placeholder="例如：2026 年度年费缴纳" />
        </div>
        <div class="form-field">
          <label>费用类型</label>
          <el-select v-model="draft.fee_type" style="width: 100%" @change="onFeeTypeChanged">
            <el-option v-for="item in feeTypes" :key="item" :label="item" :value="item" />
          </el-select>
        </div>
        <div class="form-field">
          <label>缴费日期 <span class="req">*</span></label>
          <el-date-picker
            v-model="draft.due_on"
            type="date"
            value-format="YYYY-MM-DD"
            placeholder="YYYY-MM-DD"
            style="width: 100%"
            @change="onDueOnChanged"
          />
        </div>
        <div class="form-field">
          <label>年费年度（第几年）</label>
          <el-input-number v-model="draft.annuity_year" :min="1" :max="50" style="width: 100%" />
        </div>
        <div class="form-field">
          <label>状态</label>
          <el-select v-model="draft.status" style="width: 100%">
            <el-option label="待缴费" value="待缴费" />
            <el-option label="已缴费" value="已缴费" />
          </el-select>
        </div>
        <div class="form-field">
          <label>原价（元） <span class="req">*</span></label>
          <el-input-number v-model="draft.original_amount" :min="0" :step="100" :precision="2" style="width: 100%" />
        </div>
        <div class="form-field">
          <label>节约费用（元）</label>
          <el-input-number v-model="draft.saved_amount" :min="0" :step="100" :precision="2" style="width: 100%" />
        </div>
        <div class="form-field">
          <label>实付金额（自动计算）</label>
          <div class="readonly-value">¥{{ formatMoney(draftPayable) }}</div>
        </div>
        <div v-if="draft.status === '已缴费'" class="form-field">
          <label>实际缴费日期</label>
          <el-date-picker
            v-model="draft.paid_on"
            type="date"
            value-format="YYYY-MM-DD"
            placeholder="YYYY-MM-DD"
            style="width: 100%"
          />
        </div>
        <div class="form-field">
          <label>专利号 / 申请号</label>
          <el-input v-model="draft.patent_no" maxlength="128" placeholder="选择案件后自动带出，可修改" />
        </div>
        <div class="form-field">
          <label>部门</label>
          <el-select
            v-model="draft.department"
            filterable
            allow-create
            default-first-option
            placeholder="选择或输入部门"
            style="width: 100%"
          >
            <el-option v-for="item in departmentOptions" :key="item" :label="item" :value="item" />
          </el-select>
        </div>
        <div class="form-field span-2">
          <label>备注</label>
          <el-input
            v-model="draft.remark"
            type="textarea"
            :rows="2"
            maxlength="256"
            placeholder="缴费说明、代理机构核实情况等（可选）"
          />
        </div>
      </div>
      <template #footer>
        <span class="dialog-footer">
          <button class="btn btn-ghost" type="button" @click="dialogVisible = false">取消</button>
          <button class="btn btn-primary" type="button" :disabled="saving" @click="saveRecord">
            {{ saving ? "保存中…" : editingId ? "保存修改" : "保存费用记录" }}
          </button>
        </span>
      </template>
    </el-dialog>

    <!-- 费用详情 -->
    <el-dialog v-model="detailVisible" title="费用记录详情" width="580px" append-to-body>
      <template v-if="selectedRow">
        <div class="detail-head">
          <span class="fee-type-icon" :class="'type-' + feeTypeClass(selectedRow.fee_type)">
            <AppIcon :name="feeTypeIcon(selectedRow.fee_type)" :size="16" />
          </span>
          <div>
            <strong>{{ selectedRow.title }}</strong>
            <span>{{ selectedRow.fee_type }} · {{ selectedRow.fee_year }} 年度 · 第 {{ selectedRow.annuity_year }} 年</span>
          </div>
          <span class="status-pill" :class="statusClass(selectedRow.status)"><i></i>{{ selectedRow.status }}</span>
        </div>
        <div class="detail-grid">
          <div><span>关联案件</span><button class="detail-link" type="button" @click="goAsset(selectedRow)">{{ selectedRow.asset_name || "查看案件" }}</button></div>
          <div><span>案件编号</span><b>{{ selectedRow.case_no || "—" }}</b></div>
          <div><span>专利号 / 申请号</span><b>{{ selectedRow.patent_no || "—" }}</b></div>
          <div><span>部门</span><b>{{ selectedRow.department || "—" }}</b></div>
          <div><span>缴费日期</span><b>{{ selectedRow.due_on }}（{{ selectedRow.countdown_label }}）</b></div>
          <div><span>实际缴费日期</span><b>{{ selectedRow.paid_on || "—" }}</b></div>
          <div><span>原价</span><b>¥{{ formatMoney(selectedRow.original_amount) }}</b></div>
          <div><span>节约费用</span><b class="saved-text">¥{{ formatMoney(selectedRow.saved_amount) }}</b></div>
          <div><span>实付金额</span><b class="payable-text">¥{{ formatMoney(selectedRow.payable) }}</b></div>
          <div>
            <span>关联缴费期限</span>
            <button v-if="selectedRow.deadline_id" class="detail-link" type="button" @click="goFeeDeadlines">已同步至期限管理</button>
            <b v-else>—</b>
          </div>
        </div>
        <div class="detail-remark"><span>备注</span><p>{{ selectedRow.remark || "暂无备注" }}</p></div>
      </template>
      <template #footer>
        <span class="dialog-footer">
          <button class="btn btn-ghost" type="button" @click="detailVisible = false">关闭</button>
          <button v-if="canManage" class="btn btn-ghost" type="button" @click="editFromDetail">编辑</button>
          <button
            v-if="canManage && selectedRow?.status !== '已终止'"
            class="btn btn-primary"
            type="button"
            @click="togglePaid(selectedRow)"
          >
            {{ selectedRow?.status === "已缴费" ? "撤销缴费" : "确认缴费" }}
          </button>
        </span>
      </template>
    </el-dialog>

    <!-- 生成下一年度计划 -->
    <el-dialog v-model="planDialogVisible" :title="`生成 ${nextPlanYear} 年计划`" width="620px" :close-on-click-modal="false" append-to-body>
      <div class="plan-dialog-copy">
        <strong>选择需要生成 {{ nextPlanYear }} 年的专利年费</strong>
        <p>系统找到 {{ planCandidates.length }} 条可延展记录。生成后会同步创建缴费期限提醒，取消勾选则本次不生成。</p>
      </div>
      <div class="plan-growth-row">
        <span class="plan-growth-label">金额调整比例</span>
        <div class="growth-stepper">
          <button type="button" aria-label="下调 1%" @click="stepGrowth(-1)">−</button>
          <span class="growth-field">
            <input
              :value="growthInput"
              type="text"
              inputmode="decimal"
              aria-label="金额调整比例"
              @input="onGrowthInput"
              @blur="normalizeGrowth"
            />
            <span class="growth-suffix">%</span>
          </span>
          <button type="button" aria-label="上调 1%" @click="stepGrowth(1)">+</button>
        </div>
        <div class="growth-presets">
          <button
            v-for="preset in GROWTH_PRESETS"
            :key="preset"
            type="button"
            :class="{ active: growthPercent === preset }"
            @click="syncGrowth(preset)"
          >{{ preset > 0 ? `+${preset}` : preset }}%</button>
        </div>
        <small>基于上一年度原价与节约费用同比例调整，默认 0%（保持不变）</small>
      </div>
      <div class="plan-candidates">
        <label v-for="row in planCandidates" :key="row.id" class="plan-candidate">
          <input v-model="selectedPlanIds" type="checkbox" :value="row.id" />
          <span class="plan-check"></span>
          <span class="plan-candidate-main">
            <strong>{{ row.title }}</strong>
            <small>{{ row.patent_no || row.case_no }} · 第 {{ row.next_annuity_year }} 年 · {{ row.next_due_on }} 预计缴费</small>
          </span>
          <span class="plan-candidate-amount">¥{{ formatMoney(planPreviewPayable(row)) }}</span>
        </label>
        <div v-if="!planCandidates.length" class="plan-empty">当前年度没有可以生成下一年度的专利年费。</div>
      </div>
      <template #footer>
        <button class="btn btn-ghost" type="button" @click="planDialogVisible = false">取消</button>
        <button class="btn btn-primary" type="button" :disabled="!selectedPlanIds.length || planning" @click="confirmGenerateNextYear">
          {{ planning ? "生成中…" : `生成 ${selectedPlanIds.length} 条计划` }}
        </button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { ElMessage, ElMessageBox } from "element-plus";
import * as echarts from "echarts/core";
import { BarChart, LineChart, PieChart } from "echarts/charts";
import { GridComponent, TooltipComponent } from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";
import type { ECharts } from "echarts/core";
import AppIcon from "@/components/AppIcon.vue";
import TablePager from "@/components/TablePager.vue";
import TableViewToolbar from "@/components/TableViewToolbar.vue";
import { api } from "@/api/client";
import { useSessionStore } from "@/stores/session";
import type { AssetBrief } from "@/types/ip";
import type {
  FeePlanCandidate,
  FeeRecord,
  FeeStatus,
  FeeType,
} from "@/types/fee";
import { formatMoney } from "@/utils/format";
import { requestNoticeRefresh } from "@/utils/notifications";
import {
  emptyViewFilter,
  matchViewFilter,
  type FilterFieldDef,
  type SortFieldDef,
  type SortRule,
  type ViewFilterState,
} from "@/utils/viewFilter";

echarts.use([BarChart, LineChart, PieChart, GridComponent, TooltipComponent, CanvasRenderer]);

const router = useRouter();
const route = useRoute();
const session = useSessionStore();
const canManage = computed(() => session.can("deadline_manage"));

const FALLBACK_FEE_TYPES: FeeType[] = ["专利年费", "专利授权费", "软著登记费", "商标注册费", "其他费用"];
const FEE_TYPE_COLORS: Record<string, string> = {
  专利年费: "#2e5b45",
  专利授权费: "#6f96a8",
  软著登记费: "#8574a8",
  商标注册费: "#c28a53",
  其他费用: "#94a298",
};
const STATUS_COLORS: Record<FeeStatus, string> = {
  待缴费: "#c28a53",
  已缴费: "#2e5b45",
  已逾期: "#b4544a",
  已终止: "#8f8a80",
};

const loading = ref(true);
const allRows = ref<FeeRecord[]>([]);
const years = ref<number[]>([new Date().getFullYear()]);
const feeTypes = ref<FeeType[]>([...FALLBACK_FEE_TYPES]);
const departments = ref<string[]>([]);
const latestUpdatedAt = ref("");
const selectedYear = ref(new Date().getFullYear());

const activeTab = ref("全部");
const keyword = ref("");
const advancedFilter = ref<ViewFilterState>(emptyViewFilter());
const sortRules = ref<SortRule[]>([]);
const typeView = ref<"donut" | "pie">("donut");
const statusView = ref<"bars" | "bar">("bar");

const feeWorkspaceRef = ref<HTMLElement | null>(null);
const newlyAddedIds = ref<Set<number>>(new Set());
const actionNotice = ref<{ title: string; detail: string; year: number; ids: number[] } | null>(null);
const showAllTimeline = ref(false);

const tabs = computed(() => ["全部", ...feeTypes.value]);
const nextPlanYear = computed(() => selectedYear.value + 1);

function toDateString(date: Date): string {
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(
    date.getDate(),
  ).padStart(2, "0")}`;
}

function feeTypeClass(type: string): string {
  if (type === "专利年费") return "patent";
  if (type === "专利授权费") return "grant";
  if (type === "软著登记费") return "software";
  if (type === "商标注册费") return "trademark";
  return "other";
}

function feeTypeIcon(type: string): string {
  const kind = feeTypeClass(type);
  if (kind === "patent" || kind === "grant") return "cases";
  if (kind === "software") return "doc";
  return "tag";
}

function statusClass(status: FeeStatus): string {
  if (status === "已缴费") return "status-paid";
  if (status === "已逾期") return "status-overdue";
  if (status === "已终止") return "status-terminated";
  return "status-pending";
}

// ---------------------------------------------------------------------------
// 数据加载与筛选
// ---------------------------------------------------------------------------
async function loadAll(keepYear = true) {
  loading.value = true;
  try {
    const page = await api.fees();
    allRows.value = page.items;
    feeTypes.value = (page.fee_types?.length ? page.fee_types : FALLBACK_FEE_TYPES) as FeeType[];
    departments.value = page.departments ?? [];
    years.value = page.years?.length ? page.years : [new Date().getFullYear()];
    latestUpdatedAt.value = page.latest_updated_at;
    if (!keepYear || !years.value.includes(selectedYear.value)) {
      const nowYear = new Date().getFullYear();
      selectedYear.value = years.value.includes(nowYear) ? nowYear : years.value[0];
    }
    requestNoticeRefresh();
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "费用数据加载失败");
  } finally {
    loading.value = false;
  }
}

const updatedLabel = computed(() => {
  if (!latestUpdatedAt.value) return "暂无更新记录";
  return `数据更新于 ${latestUpdatedAt.value.slice(5, 16)}`;
});

const yearRows = computed(() => allRows.value.filter((row) => row.fee_year === selectedYear.value));

function filterRecord(row: FeeRecord): Record<string, unknown> {
  return {
    name: row.title,
    fee_type: row.fee_type,
    patent: row.patent_no,
    asset_name: row.asset_name,
    case_no: row.case_no,
    department: row.department,
    date: row.due_on,
    year: row.annuity_year,
    status: row.status,
    original: row.original_amount,
    saved: row.saved_amount,
    payable: row.payable,
    remark: row.remark,
  };
}

const filteredRows = computed(() => {
  const query = keyword.value.trim().toLowerCase();
  return yearRows.value.filter((row) => {
    if (activeTab.value !== "全部" && row.fee_type !== activeTab.value) return false;
    if (query) {
      const haystack = [
        row.title,
        row.patent_no,
        row.asset_name,
        row.case_no,
        row.department,
        row.fee_type,
        row.remark,
      ]
        .join(" ")
        .toLowerCase();
      if (!haystack.includes(query)) return false;
    }
    return matchViewFilter(filterRecord(row), advancedFilter.value);
  });
});

const feeValueOptions = computed<Record<string, string[]>>(() => ({
  fee_type: feeTypes.value,
  status: ["待缴费", "已缴费", "已逾期", "已终止"],
  department: departmentOptions.value,
}));

const feeFilterFields: FilterFieldDef[] = [
  { value: "name", label: "费用项目" },
  { value: "fee_type", label: "费用类型", options: [] },
  { value: "patent", label: "专利号 / 申请号" },
  { value: "asset_name", label: "关联案件" },
  { value: "department", label: "部门", options: [] },
  { value: "date", label: "缴费日期", kind: "date" },
  { value: "year", label: "年费年度" },
  { value: "status", label: "状态", options: [] },
  { value: "original", label: "原价" },
  { value: "saved", label: "节约费用" },
  { value: "payable", label: "实付金额" },
  { value: "remark", label: "备注" },
];

const FEE_SORT_FIELDS: SortFieldDef[] = [
  { value: "date", label: "缴费日期", kind: "date" },
  { value: "payable", label: "实付金额", kind: "number" },
  { value: "original", label: "原价", kind: "number" },
  { value: "saved", label: "节约费用", kind: "number" },
  { value: "year", label: "年费年度", kind: "number" },
  { value: "name", label: "费用项目", kind: "text" },
  { value: "fee_type", label: "费用类型", kind: "option" },
  { value: "department", label: "部门", kind: "text" },
  { value: "status", label: "状态", kind: "option" },
];

function feeSortLabel(rule: SortRule | undefined): string {
  if (!rule?.field) return "";
  const field = FEE_SORT_FIELDS.find((item) => item.value === rule.field);
  return `按${field?.label ?? "字段"}${rule.dir === "asc" ? "升序" : "降序"}`;
}

const pageSizeOptions = [10, 20, 50, 100];
const savedPageSize = Number(localStorage.getItem("ipc_fees_page_size"));
const pageSize = ref(pageSizeOptions.includes(savedPageSize) ? savedPageSize : 10);
const page = ref(1);

function sortValue(row: FeeRecord, field: string): string | number {
  switch (field) {
    case "date": return row.due_on;
    case "original": return row.original_amount;
    case "saved": return row.saved_amount;
    case "payable": return row.payable;
    case "year": return row.annuity_year;
    case "name": return row.title;
    case "fee_type": return row.fee_type;
    case "department": return row.department;
    case "status": return row.status;
    default: return "";
  }
}

const sortedRows = computed(() => {
  const rules = sortRules.value.filter((rule) => rule.field);
  if (!rules.length) return [...filteredRows.value];
  return [...filteredRows.value].sort((a, b) => {
    for (const rule of rules) {
      const av = sortValue(a, rule.field);
      const bv = sortValue(b, rule.field);
      if (av === "" && bv === "") continue;
      if (av === "") return 1;
      if (bv === "") return -1;
      const cmp = typeof av === "number" && typeof bv === "number"
        ? av - bv
        : String(av).localeCompare(String(bv), "zh-CN");
      if (cmp !== 0) return rule.dir === "desc" ? -cmp : cmp;
    }
    return 0;
  });
});

const totalPages = computed(() => Math.max(1, Math.ceil(sortedRows.value.length / pageSize.value)));
const displayRows = computed(() => {
  const start = (page.value - 1) * pageSize.value;
  return sortedRows.value.slice(start, start + pageSize.value);
});

function onPageChange(next: number) {
  page.value = Math.min(totalPages.value, Math.max(1, next));
}

function onPageSizeChange(size: number) {
  pageSize.value = size;
  localStorage.setItem("ipc_fees_page_size", String(size));
  page.value = 1;
}

watch(totalPages, (value) => {
  if (page.value > value) page.value = value;
});

watch(
  [selectedYear, activeTab, keyword, advancedFilter, sortRules, pageSize],
  () => {
    page.value = 1;
  },
  { deep: true },
);

watch(selectedYear, () => {
  if (activeTab.value !== "全部" && !tabs.value.includes(activeTab.value)) {
    activeTab.value = "全部";
  }
});

function resetAllFilters() {
  activeTab.value = "全部";
  keyword.value = "";
  advancedFilter.value = emptyViewFilter();
  sortRules.value = [];
}

// ---------------------------------------------------------------------------
// 汇总指标与图表数据
// ---------------------------------------------------------------------------
const totalPayable = computed(() =>
  filteredRows.value
    .filter((row) => row.status !== "已缴费" && row.status !== "已终止")
    .reduce((sum, row) => sum + row.payable, 0),
);
const totalSaved = computed(() => filteredRows.value.reduce((sum, row) => sum + row.saved_amount, 0));
const unpaidCount = computed(
  () => filteredRows.value.filter((row) => row.status !== "已缴费" && row.status !== "已终止").length,
);
const overdueCount = computed(() => filteredRows.value.filter((row) => row.status === "已逾期").length);
const paidCount = computed(() => filteredRows.value.filter((row) => row.status === "已缴费").length);
const savingRate = computed(() => {
  const original = filteredRows.value.reduce((sum, row) => sum + row.original_amount, 0);
  return original ? Math.round((totalSaved.value / original) * 100) : 0;
});
const progressRate = computed(() =>
  filteredRows.value.length ? Math.round((paidCount.value / filteredRows.value.length) * 100) : 0,
);
const patentCount = computed(
  () =>
    new Set(
      allRows.value
        .map((row) => row.patent_no || row.case_no || row.asset_name)
        .filter(Boolean),
    ).size,
);
const assetCount = computed(() => new Set(allRows.value.map((row) => row.asset_id)).size);

const typeDistribution = computed(() => {
  const totals = new Map<string, number>();
  filteredRows.value.forEach((row) => totals.set(row.fee_type, (totals.get(row.fee_type) ?? 0) + row.payable));
  return [...totals.entries()]
    .filter(([, value]) => value > 0)
    .map(([name, value]) => {
      const color = FEE_TYPE_COLORS[name] ?? "#94a298";
      return { name, value, color };
    })
    .sort((a, b) => b.value - a.value);
});

const statusDistribution = computed(() => {
  const statuses: FeeStatus[] = ["待缴费", "已缴费", "已逾期", "已终止"];
  const classes: Record<FeeStatus, string> = {
    待缴费: "status-bar-pending",
    已缴费: "status-bar-paid",
    已逾期: "status-bar-overdue",
    已终止: "status-bar-terminated",
  };
  const total = filteredRows.value.length;
  return statuses.map((name) => {
    const count = filteredRows.value.filter((row) => row.status === name).length;
    return {
      name,
      count,
      color: STATUS_COLORS[name],
      className: classes[name],
      percent: total ? Math.max(count ? 4 : 0, Math.round((count / total) * 100)) : 0,
    };
  });
});

const departmentRanking = computed(() => {
  const totals = new Map<string, number>();
  filteredRows.value.forEach((row) => {
    const name = row.department || "未分配部门";
    totals.set(name, (totals.get(name) ?? 0) + row.payable);
  });
  const items = [...totals.entries()]
    .map(([name, value]) => ({ name, value }))
    .sort((a, b) => b.value - a.value);
  const max = Math.max(1, ...items.map((item) => item.value));
  const total = items.reduce((sum, item) => sum + item.value, 0);
  return items.map((item) => ({
    ...item,
    percent: Math.round((item.value / max) * 100),
    share: total ? Math.round((item.value / total) * 100) : 0,
  }));
});
const departmentTotal = computed(() => departmentRanking.value.reduce((sum, item) => sum + item.value, 0));

const monthlyTrend = computed(() => {
  const totals = Array.from({ length: 12 }, (_, month) => ({
    month: `${month + 1}月`,
    payable: 0,
    saved: 0,
  }));
  filteredRows.value.forEach((row) => {
    const month = Number(row.due_on.slice(5, 7)) - 1;
    if (month >= 0 && month < 12) {
      totals[month].payable += row.payable;
      totals[month].saved += row.saved_amount;
    }
  });
  return totals;
});
const trendTotalPayable = computed(() => monthlyTrend.value.reduce((sum, item) => sum + item.payable, 0));
const trendPeak = computed(() =>
  monthlyTrend.value.reduce(
    (best, item) => (item.payable > best.payable ? item : best),
    monthlyTrend.value[0] ?? { month: "—", payable: 0, saved: 0 },
  ),
);

const patentTimelines = computed(() => {
  const groups = new Map<
    string,
    {
      key: string;
      title: string;
      number: string;
      caseNo: string;
      department: string;
      latestYear: number;
      years: { id: number; year: number; annuity: number; status: FeeStatus }[];
    }
  >();
  allRows.value.forEach((row) => {
    const key = String(row.asset_id || row.patent_no || row.case_no || row.id);
    const group =
      groups.get(key) ?? {
        key,
        title: row.asset_name || row.title,
        number: row.patent_no,
        caseNo: row.case_no,
        department: row.department,
        latestYear: row.fee_year,
        years: [],
      };
    group.years.push({
      id: row.id,
      year: row.fee_year,
      annuity: row.annuity_year,
      status: row.status,
    });
    group.latestYear = Math.max(group.latestYear, row.fee_year);
    groups.set(key, group);
  });
  return [...groups.values()]
    .map((group) => ({
      ...group,
      years: group.years.sort((a, b) => a.year - b.year || a.annuity - b.annuity),
    }))
    .sort((a, b) => b.latestYear - a.latestYear || a.title.localeCompare(b.title, "zh-CN"));
});
const visibleTimelines = computed(() =>
  showAllTimeline.value ? patentTimelines.value : patentTimelines.value.slice(0, 6),
);

// ---------------------------------------------------------------------------
// 图表渲染
// ---------------------------------------------------------------------------
const typeChartRef = ref<HTMLElement | null>(null);
const statusChartRef = ref<HTMLElement | null>(null);
const trendChartRef = ref<HTMLElement | null>(null);
let typeChart: ECharts | null = null;
let statusChart: ECharts | null = null;
let trendChart: ECharts | null = null;

function renderCharts() {
  if (typeChartRef.value) {
    typeChart ??= echarts.init(typeChartRef.value);
    typeChart.setOption(
      {
        animationDuration: 500,
        tooltip: {
          trigger: "item",
          confine: true,
          formatter: (params: { name: string; value: number; percent: number }) =>
            `${params.name}<br/>预计实付：¥${formatMoney(params.value)}（${params.percent}%）`,
        },
        series: [
          {
            type: "pie",
            radius: typeView.value === "pie" ? "70%" : ["44%", "70%"],
            center: ["50%", "50%"],
            padAngle: typeView.value === "pie" ? 0 : 2,
            avoidLabelOverlap: true,
            label: { show: false },
            itemStyle: {
              borderColor: "#fff",
              borderWidth: typeView.value === "pie" ? 1.5 : 1,
              borderRadius: typeView.value === "pie" ? 0 : 5,
            },
            emphasis: { scaleSize: 4 },
            data: typeDistribution.value.map((item) => ({
              name: item.name,
              value: item.value,
              itemStyle: { color: item.color },
            })),
          },
        ],
      },
      true,
    );
  }
  if (statusChart && statusChart.getDom() !== statusChartRef.value) {
    // 切换回柱状图时 DOM 被 v-if 重建，旧实例挂在已卸载节点上，需销毁后重新初始化
    statusChart.dispose();
    statusChart = null;
  }
  if (statusChartRef.value) {
    statusChart ??= echarts.init(statusChartRef.value);
    statusChart.setOption(
      {
        animationDuration: 400,
        grid: { left: 14, right: 14, top: 22, bottom: 8, containLabel: true },
        tooltip: {
          trigger: "axis",
          confine: true,
          axisPointer: { type: "shadow", shadowStyle: { color: "rgba(46,91,69,.06)" } },
          formatter: (params: { name: string; value: number }[]) =>
            params[0] ? `${params[0].name}：${params[0].value} 笔` : "",
        },
        xAxis: {
          type: "category",
          data: statusDistribution.value.map((item) => item.name),
          axisTick: { show: false },
          axisLine: { lineStyle: { color: "#e5e9e3" } },
          axisLabel: { color: "#7a817a", fontSize: 11, margin: 10 },
        },
        yAxis: {
          type: "value",
          minInterval: 1,
          splitNumber: 4,
          axisLine: { show: false },
          axisTick: { show: false },
          splitLine: { lineStyle: { color: "#eef1ed", type: "dashed" } },
          axisLabel: { show: false },
        },
        series: [
          {
            type: "bar",
            barMaxWidth: 26,
            data: statusDistribution.value.map((item) => ({
              value: item.count,
              itemStyle: { color: item.color, borderRadius: [5, 5, 0, 0] },
            })),
            label: { show: true, position: "top", color: "#4b524c", fontSize: 11, fontWeight: 600 },
          },
        ],
      },
      true,
    );
  }
  if (trendChartRef.value) {
    trendChart ??= echarts.init(trendChartRef.value);
    const trend = monthlyTrend.value;
    // 纵轴固定 6 档刻度：取整到 5 等分的上限
    const peakPayable = Math.max(0, ...trend.map((item) => item.payable));
    const rawStep = Math.max(1, peakPayable / 5);
    const magnitude = Math.pow(10, Math.floor(Math.log10(rawStep)));
    const ratio = rawStep / magnitude;
    const niceRatio = ratio <= 1 ? 1 : ratio <= 2 ? 2 : ratio <= 2.5 ? 2.5 : ratio <= 5 ? 5 : 10;
    const axisStep = niceRatio * magnitude;
    const axisMax = axisStep * 5;
    trendChart.setOption(
      {
        animationDuration: 500,
        grid: { left: 52, right: 18, top: 18, bottom: 26 },
        tooltip: {
          trigger: "axis",
          confine: true,
          axisPointer: { type: "shadow", shadowStyle: { color: "rgba(46,91,69,.06)" } },
          formatter: (params: { dataIndex?: number }[]) => {
            const item = trend[params?.[0]?.dataIndex ?? 0];
            if (!item) return "";
            return `<strong>${selectedYear.value} 年 ${item.month}</strong><br/>原价：¥${formatMoney(item.payable + item.saved)}<br/>预计实付：¥${formatMoney(item.payable)}<br/>节约费用：¥${formatMoney(item.saved)}`;
          },
        },
        xAxis: {
          type: "category",
          boundaryGap: true,
          data: trend.map((item) => item.month),
          axisTick: { show: false },
          axisLine: { lineStyle: { color: "#e5e9e3" } },
          axisLabel: { color: "#7a817a", fontSize: 11, margin: 10 },
        },
        yAxis: {
          type: "value",
          min: 0,
          max: axisMax,
          interval: axisStep,
          axisLine: { show: false },
          axisTick: { show: false },
          axisLabel: {
            color: "#7a817a",
            fontSize: 10,
            formatter: (value: number) => {
              if (value < 1000) return `¥${Math.round(value)}`;
              const k = Math.round(value / 100) / 10;
              return `¥${Number.isInteger(k) ? k : k.toFixed(1)}k`;
            },
          },
          splitLine: { lineStyle: { color: "#eef1ed", type: "dashed" } },
        },
        series: [
          {
            name: "预计实付",
            type: "bar",
            barMaxWidth: 26,
            itemStyle: {
              color: {
                type: "linear",
                x: 0,
                y: 0,
                x2: 0,
                y2: 1,
                colorStops: [
                  { offset: 0, color: "#457a5e" },
                  { offset: 1, color: "#a8c9b4" },
                ],
              },
              borderRadius: [5, 5, 0, 0],
            },
            emphasis: { itemStyle: { color: "#2e5b45" } },
            data: trend.map((item) => Math.round(item.payable)),
          },
          {
            name: "节约费用",
            type: "line",
            smooth: true,
            symbol: "circle",
            symbolSize: 6,
            lineStyle: { color: "#c28a53", width: 2.5 },
            itemStyle: { color: "#c28a53", borderColor: "#fff", borderWidth: 1.5 },
            data: trend.map((item) => Math.round(item.saved)),
          },
        ],
      },
      true,
    );
  }
}

function resizeCharts() {
  typeChart?.resize();
  statusChart?.resize();
  trendChart?.resize();
}

watch(
  [typeDistribution, statusDistribution, monthlyTrend, typeView, statusView],
  () => {
    void nextTick(() => renderCharts());
  },
  { deep: true, flush: "post" },
);

// ---------------------------------------------------------------------------
// 新增 / 编辑
// ---------------------------------------------------------------------------
const dialogVisible = ref(false);
const saving = ref(false);
const editingId = ref<number | null>(null);
const editingAssetLabel = ref("");
const assetSearching = ref(false);
const assetOptions = ref<AssetBrief[]>([]);
const draft = reactive({
  asset_id: null as number | null,
  title: "",
  fee_type: "专利年费" as FeeType,
  patent_no: "",
  department: "",
  annuity_year: 1,
  due_on: "",
  original_amount: 0,
  saved_amount: 0,
  status: "待缴费" as "待缴费" | "已缴费",
  paid_on: "",
  remark: "",
});

const draftPayable = computed(() => Math.max(0, Number(draft.original_amount || 0) - Number(draft.saved_amount || 0)));

const departmentOptions = computed(() => {
  const set = new Set<string>(departments.value);
  allRows.value.forEach((row) => {
    if (row.department) set.add(row.department);
  });
  if (draft.department) set.add(draft.department);
  set.delete("未分配部门");
  return [...set].sort((a, b) => a.localeCompare(b, "zh-CN"));
});

function defaultDueOn(): string {
  const date = new Date();
  date.setDate(date.getDate() + 30);
  return toDateString(date);
}

function resetDraft() {
  draft.asset_id = null;
  draft.title = "";
  draft.fee_type = "专利年费";
  draft.patent_no = "";
  draft.department = "";
  draft.annuity_year = 1;
  draft.due_on = defaultDueOn();
  draft.original_amount = 0;
  draft.saved_amount = 0;
  draft.status = "待缴费";
  draft.paid_on = "";
  draft.remark = "";
}

async function searchAssets(keyword: string) {
  assetSearching.value = true;
  try {
    const result = await api.assets({ search: keyword.trim(), page: 1, page_size: 20 });
    assetOptions.value = result.items;
  } catch {
    assetOptions.value = [];
  } finally {
    assetSearching.value = false;
  }
}

function onAssetSelected(assetId: number | null) {
  if (!assetId) return;
  const asset = assetOptions.value.find((item) => item.id === assetId);
  if (!asset) return;
  draft.patent_no = asset.grant_no || asset.application_no || asset.case_no || "";
  draft.department = asset.center || asset.owner || "";
  if (!draft.title.trim()) {
    draft.title = `${asset.name} ${draft.fee_type === "专利年费" ? "年费" : draft.fee_type}`;
  }
  syncAnnuityYear(asset);
}

function onFeeTypeChanged() {
  if (!editingId.value && draft.asset_id) {
    const asset = assetOptions.value.find((item) => item.id === draft.asset_id);
    if (asset) draft.title = `${asset.name} ${draft.fee_type === "专利年费" ? "年费" : draft.fee_type}`;
  }
}

function syncAnnuityYear(asset?: AssetBrief) {
  if (!asset?.filed_on || !draft.due_on) return;
  const dueYear = Number(draft.due_on.slice(0, 4));
  const filedYear = Number(asset.filed_on.slice(0, 4));
  if (Number.isFinite(dueYear) && Number.isFinite(filedYear)) {
    draft.annuity_year = Math.min(50, Math.max(1, dueYear - filedYear + 1));
  }
}

function onDueOnChanged() {
  if (editingId.value || !draft.asset_id) return;
  const asset = assetOptions.value.find((item) => item.id === draft.asset_id);
  if (asset) syncAnnuityYear(asset);
}

function openCreate() {
  if (!canManage.value) {
    ElMessage.warning("当前账号没有期限办理权限，无法新增费用记录");
    return;
  }
  editingId.value = null;
  editingAssetLabel.value = "";
  resetDraft();
  if (!assetOptions.value.length) void searchAssets("");
  dialogVisible.value = true;
}

function openEdit(row: FeeRecord) {
  if (!canManage.value) return;
  editingId.value = row.id;
  editingAssetLabel.value = `${row.asset_name || "未命名案件"}${row.case_no ? `（${row.case_no}）` : ""}`;
  draft.asset_id = row.asset_id;
  draft.title = row.title;
  draft.fee_type = row.fee_type;
  draft.patent_no = row.patent_no;
  draft.department = row.department;
  draft.annuity_year = row.annuity_year;
  draft.due_on = row.due_on;
  draft.original_amount = row.original_amount;
  draft.saved_amount = row.saved_amount;
  draft.status = row.status === "已缴费" ? "已缴费" : "待缴费";
  draft.paid_on = row.paid_on ?? "";
  draft.remark = row.remark;
  dialogVisible.value = true;
}

function editFromDetail() {
  if (!selectedRow.value) return;
  detailVisible.value = false;
  openEdit(selectedRow.value);
}

async function saveRecord() {
  if (!editingId.value && !draft.asset_id) {
    ElMessage.warning("请选择关联案件");
    return;
  }
  if (!draft.title.trim()) {
    ElMessage.warning("请填写费用项目名称");
    return;
  }
  if (!draft.due_on) {
    ElMessage.warning("请选择缴费日期");
    return;
  }
  if (Number(draft.saved_amount) > Number(draft.original_amount)) {
    ElMessage.warning("节约费用不能大于原价");
    return;
  }
  saving.value = true;
  try {
    const common = {
      title: draft.title.trim(),
      fee_type: draft.fee_type,
      patent_no: draft.patent_no.trim(),
      department: draft.department.trim(),
      annuity_year: draft.annuity_year,
      due_on: draft.due_on,
      original_amount: Number(draft.original_amount || 0),
      saved_amount: Number(draft.saved_amount || 0),
      status: draft.status,
      paid_on: draft.status === "已缴费" ? draft.paid_on || toDateString(new Date()) : null,
      remark: draft.remark.trim(),
    };
    const record = editingId.value
      ? await api.updateFee(editingId.value, common)
      : await api.createFee({ ...common, asset_id: draft.asset_id as number });
    const wasEditing = Boolean(editingId.value);
    dialogVisible.value = false;
    await loadAll(true);
    selectedYear.value = record.fee_year;
    actionNotice.value = {
      title: wasEditing ? "费用记录已更新" : "费用记录已新增",
      detail: `已同步至「期限管理 → 缴费期限」，并加入 ${record.fee_year} 年度计划列表。`,
      year: record.fee_year,
      ids: [record.id],
    };
    await revealRows([record.id], record.fee_year);
    ElMessage.success(wasEditing ? "费用记录已更新" : "费用记录已新增，缴费期限已同步生成");
    resetDraft();
    editingId.value = null;
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "保存失败");
  } finally {
    saving.value = false;
  }
}

// ---------------------------------------------------------------------------
// 缴费 / 撤销 / 删除 / 详情
// ---------------------------------------------------------------------------
const detailVisible = ref(false);
const selectedRow = ref<FeeRecord | null>(null);

function openDetail(row: FeeRecord) {
  selectedRow.value = row;
  detailVisible.value = true;
}

async function togglePaid(row: FeeRecord | null) {
  if (!row || !canManage.value) return;
  const paid = row.status !== "已缴费";
  try {
    await ElMessageBox.confirm(
      paid
        ? `确认「${row.title}」已缴费 ¥${formatMoney(row.payable)}？确认后对应的缴费期限将标记为已完成并关闭提醒待办。`
        : `撤销「${row.title}」的缴费状态？撤销后对应缴费期限会恢复为待处理并重新纳入提醒。`,
      paid ? "确认缴费" : "撤销缴费",
      {
        type: "warning",
        confirmButtonText: paid ? "确认已缴" : "确认撤销",
        cancelButtonText: "取消",
      },
    );
  } catch {
    return;
  }
  try {
    const updated = await api.payFee(row.id, { paid, paid_on: paid ? toDateString(new Date()) : null });
    await loadAll(true);
    if (selectedRow.value?.id === updated.id) selectedRow.value = updated;
    actionNotice.value = {
      title: paid ? "已确认缴费" : "已撤销缴费",
      detail: paid
        ? `「${updated.title}」已完成缴费，同步关闭对应缴费期限提醒。`
        : `「${updated.title}」已恢复为待缴费，对应缴费期限重新进入提醒。`,
      year: updated.fee_year,
      ids: [updated.id],
    };
    ElMessage.success(paid ? "已确认缴费，缴费期限已同步完成" : "已撤销缴费，提醒已恢复");
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "操作失败");
  }
}

async function removeRow(row: FeeRecord) {
  if (!canManage.value) return;
  try {
    await ElMessageBox.confirm(
      `删除「${row.title}」后会同时移除「期限管理」中关联的缴费期限及提醒待办，且无法恢复，确定继续吗？`,
      "删除费用记录",
      {
        type: "warning",
        confirmButtonText: "确认删除",
        cancelButtonText: "取消",
        confirmButtonClass: "el-button--danger",
      },
    );
  } catch {
    return;
  }
  try {
    await api.deleteFee(row.id);
    if (selectedRow.value?.id === row.id) {
      selectedRow.value = null;
      detailVisible.value = false;
    }
    await loadAll(true);
    actionNotice.value = {
      title: "费用记录已删除",
      detail: `「${row.title}」已从费用台账及缴费期限中移除。`,
      year: selectedYear.value,
      ids: [],
    };
    ElMessage.success("费用记录已删除");
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "删除失败");
  }
}

function goAsset(row: FeeRecord | null) {
  if (!row) return;
  detailVisible.value = false;
  void router.push(`/assets/${row.asset_id}`);
}

function goFeeDeadlines() {
  detailVisible.value = false;
  void router.push({ path: "/deadlines", query: { view: "list", category: "fee", scope: "all" } });
}

// ---------------------------------------------------------------------------
// 年度计划生成
// ---------------------------------------------------------------------------
const planDialogVisible = ref(false);
const planning = ref(false);
const planCandidates = ref<FeePlanCandidate[]>([]);
const selectedPlanIds = ref<number[]>([]);
const growthPercent = ref(0);
const growthInput = ref("0");
const GROWTH_PRESETS = [-5, 0, 5, 10];

function syncGrowth(value: number) {
  const rounded = Math.round(value * 10) / 10;
  const clamped = Math.min(100, Math.max(-50, Number.isFinite(rounded) ? rounded : 0));
  growthPercent.value = clamped;
  growthInput.value = String(clamped);
}
function stepGrowth(delta: number) {
  syncGrowth(growthPercent.value + delta);
}
function onGrowthInput(event: Event) {
  const raw = (event.target as HTMLInputElement).value.replace(/[^\d.-]/g, "");
  growthInput.value = raw;
  const parsed = Number(raw);
  if (raw.trim() !== "" && raw !== "-" && Number.isFinite(parsed)) {
    growthPercent.value = Math.min(100, Math.max(-50, parsed));
  }
}
function normalizeGrowth() {
  syncGrowth(Number(growthInput.value) || 0);
}

function planPreviewPayable(row: FeePlanCandidate): number {
  const factor = 1 + growthPercent.value / 100;
  const original = Math.round(row.original_amount * factor * 100) / 100;
  const saved = Math.round(row.saved_amount * factor * 100) / 100;
  return Math.max(0, Math.round((original - saved) * 100) / 100);
}

async function generateNextYear() {
  if (!canManage.value) return;
  const sourceYear = selectedYear.value;
  const targetYear = nextPlanYear.value;
  try {
    const preview = await api.feePlanCandidates(sourceYear, targetYear);
    if (!preview.candidates.length) {
      if (preview.existing_count > 0) {
        actionNotice.value = {
          title: `${targetYear} 年计划已存在`,
          detail: `已找到 ${preview.existing_count} 条 ${targetYear} 年计划，已切换到该年度。`,
          year: targetYear,
          ids: [],
        };
        await revealRows([], targetYear);
        ElMessage.info(`${targetYear} 年计划已存在，无需重复生成`);
      } else {
        ElMessage.info(`${sourceYear} 年没有可延展的专利年费记录，请先新增专利年费`);
      }
      return;
    }
    planCandidates.value = preview.candidates;
    selectedPlanIds.value = preview.candidates.map((item) => item.id);
    growthPercent.value = 0;
    growthInput.value = "0";
    planDialogVisible.value = true;
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "无法获取可生成计划");
  }
}

async function confirmGenerateNextYear() {
  const targetYear = nextPlanYear.value;
  if (!selectedPlanIds.value.length) return;
  planning.value = true;
  try {
    const result = await api.generateFeePlan({
      source_year: selectedYear.value,
      target_year: targetYear,
      ids: selectedPlanIds.value,
      growth_percent: growthPercent.value,
    });
    planDialogVisible.value = false;
    await loadAll(true);
    const createdIds = result.created.map((item) => item.id);
    if (createdIds.length) {
      actionNotice.value = {
        title: `已生成 ${createdIds.length} 条 ${targetYear} 年计划`,
        detail: `新计划已同步为缴费期限提醒${result.skipped.length ? `，另有 ${result.skipped.length} 条已跳过` : ""}。`,
        year: targetYear,
        ids: createdIds,
      };
      await revealRows(createdIds, targetYear);
      ElMessage.success(`已生成 ${createdIds.length} 条 ${targetYear} 年计划`);
    } else {
      ElMessage.info("没有新增计划记录");
    }
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "生成计划失败");
  } finally {
    planning.value = false;
  }
}

// ---------------------------------------------------------------------------
// 定位、导出
// ---------------------------------------------------------------------------
function clearHighlight() {
  if (newlyAddedIds.value.size) newlyAddedIds.value = new Set();
}

async function revealRows(ids: number[], year: number) {
  selectedYear.value = year;
  activeTab.value = "全部";
  advancedFilter.value = emptyViewFilter();
  sortRules.value = [];
  keyword.value = "";
  await nextTick();
  newlyAddedIds.value = new Set(ids);
  if (ids.length) {
    const index = sortedRows.value.findIndex((row) => row.id === ids[0]);
    if (index >= 0) page.value = Math.floor(index / pageSize.value) + 1;
  }
  await nextTick();
  feeWorkspaceRef.value?.scrollIntoView({ behavior: "smooth", block: "start" });
}

async function focusAction() {
  if (!actionNotice.value) return;
  await revealRows(actionNotice.value.ids, actionNotice.value.year);
}

async function focusPatentFees(patent: { number: string; caseNo: string; title: string; latestYear: number }) {
  selectedYear.value = years.value.includes(patent.latestYear) ? patent.latestYear : selectedYear.value;
  activeTab.value = "全部";
  advancedFilter.value = emptyViewFilter();
  sortRules.value = [];
  keyword.value = patent.number || patent.caseNo || patent.title;
  page.value = 1;
  await nextTick();
  feeWorkspaceRef.value?.scrollIntoView({ behavior: "smooth", block: "start" });
}

function exportRows() {
  const rows = sortedRows.value;
  if (!rows.length) {
    ElMessage.warning("当前筛选结果为空，暂无可导出的费用记录");
    return;
  }
  const header = [
    "缴费日期",
    "费用项目",
    "关联案件",
    "专利号/申请号",
    "费用类型",
    "部门",
    "年费年度",
    "费用年度",
    "原价",
    "节约费用",
    "实付金额",
    "状态",
    "实际缴费日期",
    "备注",
  ];
  const escapeCell = (value: unknown) => {
    const text = String(value ?? "");
    return /[",\n\r]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text;
  };
  const lines = [header.map(escapeCell).join(",")];
  rows.forEach((row) => {
    lines.push(
      [
        row.due_on,
        row.title,
        row.asset_name,
        row.patent_no,
        row.fee_type,
        row.department,
        row.fee_type === "专利年费" ? `第${row.annuity_year}年` : "",
        `${row.fee_year}年度`,
        row.original_amount.toFixed(2),
        row.saved_amount.toFixed(2),
        row.payable.toFixed(2),
        row.status,
        row.paid_on ?? "",
        row.remark,
      ]
        .map(escapeCell)
        .join(","),
    );
  });
  const blob = new Blob([`\uFEFF${lines.join("\r\n")}`], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `费用管理_${selectedYear.value}年度_${toDateString(new Date())}.csv`;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
  ElMessage.success(`已导出 ${rows.length} 条费用记录`);
}

onMounted(async () => {
  // 支持从期限管理「查看费用」带入项目关键词与年份
  if (typeof route.query.keyword === "string" && route.query.keyword.trim()) {
    keyword.value = route.query.keyword.trim();
  }
  const yearParam = Number(typeof route.query.year === "string" ? route.query.year : "");
  const hasYearQuery = Number.isInteger(yearParam) && yearParam >= 2000 && yearParam <= 2100;
  if (hasYearQuery) selectedYear.value = yearParam;
  // 带年份进入时保留目标年份；否则沿用默认年份逻辑
  await loadAll(hasYearQuery);
  await nextTick();
  renderCharts();
  window.addEventListener("resize", resizeCharts);
});

onBeforeUnmount(() => {
  window.removeEventListener("resize", resizeCharts);
  typeChart?.dispose();
  statusChart?.dispose();
  trendChart?.dispose();
});
</script>

<style scoped>
.fees-page { gap: 18px; }
.fees-head { align-items: center; }
.head-actions { display: flex; gap: 10px; }
.summary-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px; }
.summary-card { display: flex; flex-direction: column; min-width: 0; min-height: 136px; padding: 16px 18px; border: 1px solid var(--line); border-radius: var(--radius); background: var(--surface); box-shadow: var(--shadow); transition: border-color .15s ease, box-shadow .15s ease; }
.summary-card:hover { border-color: #d5dfd6; box-shadow: 0 4px 14px rgba(29, 33, 30, .05); }
.summary-card-primary { border-color: #cfe2d5; background: linear-gradient(135deg, #f3faf5 0%, #fff 80%); }
.summary-card-primary:hover { border-color: #bcd6c4; }
.summary-label { overflow: hidden; color: var(--muted-strong); font-size: var(--fs-xs); line-height: 1.4; text-overflow: ellipsis; white-space: nowrap; }
.summary-value { display: flex; align-items: baseline; gap: 6px; margin-top: 10px; color: var(--ink); font-size: var(--fs-3xl); font-weight: 700; letter-spacing: -.5px; line-height: 1.05; font-variant-numeric: tabular-nums; white-space: nowrap; }
.green-value { color: var(--primary); }
.summary-unit { margin-left: 0; color: var(--muted-strong); font-size: var(--fs-sm); font-weight: 600; letter-spacing: 0; }
.summary-foot { display: flex; align-items: center; gap: 6px; margin-top: auto; padding-top: 14px; color: var(--muted-strong); font-size: var(--fs-2xs); line-height: 1.4; }
.summary-foot > svg { flex: none; opacity: .85; }
.summary-foot > span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.status-dot { flex: none; width: 7px; height: 7px; border-radius: 50%; background: #d99a45; }
.status-dot.is-overdue { background: var(--red-ink); }
.status-dot.is-ok { background: var(--primary); }
.summary-progress { margin-top: auto; padding-top: 14px; }
.summary-progress .summary-foot { margin-top: 0; padding-top: 9px; }
.progress-track { height: 6px; overflow: hidden; border-radius: 99px; background: #e8ece5; }
.progress-fill { display: block; height: 100%; border-radius: inherit; background: linear-gradient(90deg, #2e5b45, #5b9073); transition: width .3s ease; }
.analytics-grid { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.15fr) minmax(0, .9fr); gap: 14px; }
.chart-card { min-width: 0; padding: 18px 18px 14px; border: 1px solid var(--line); border-radius: var(--radius); background: var(--surface); box-shadow: var(--shadow); }
.chart-card-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 10px; }
.chart-card-head h2 { color: var(--ink); font-size: var(--fs-md); font-weight: 700; line-height: 1.35; }
.chart-card-head p { margin-top: 4px; color: var(--muted-strong); font-size: var(--fs-2xs); }
.chart-head-actions { display: flex; flex: none; align-items: center; gap: 6px; }
.chart-chip { flex: none; padding: 3px 9px; border-radius: 99px; background: var(--primary-soft); color: var(--primary); font-size: var(--fs-2xs); font-weight: 650; }
.chart-chip-soft { background: #f3f0e7; color: #906f36; }
.chart-head-toggle { display: grid; flex: none; width: 28px; height: 28px; padding: 0; border: 1px solid transparent; border-radius: 7px; background: transparent; color: var(--muted-strong); cursor: pointer; place-items: center; transition: background .16s ease, border-color .16s ease, color .16s ease; }
.chart-head-toggle:hover { border-color: #d8e6db; background: var(--primary-soft); color: var(--primary); }
.chart-head-toggle.is-active { border-color: #cfe2d5; background: var(--primary-soft); color: var(--primary); }
.chart-head-toggle:focus-visible { outline: 2px solid var(--primary); outline-offset: 2px; }
.chart-box { position: relative; }
.chart-empty { position: absolute; inset: 0; display: grid; place-items: center; color: var(--muted-strong); font-size: var(--fs-xs); pointer-events: none; }
.chart-canvas { width: 100%; }
.chart-donut { height: 176px; }
.chart-trend { height: 200px; margin-top: 4px; }
.chart-legend { display: flex; flex-wrap: wrap; gap: 7px 12px; min-height: 34px; color: var(--muted-strong); font-size: var(--fs-2xs); }
.chart-legend > span { display: inline-flex; align-items: center; justify-content: space-between; gap: 8px; }
.chart-legend-label { display: inline-flex; align-items: center; gap: 6px; min-width: 0; }
.chart-legend i { flex: none; width: 7px; height: 7px; border-radius: 50%; }
.chart-legend b { color: var(--ink-2); font-weight: 650; font-variant-numeric: tabular-nums; white-space: nowrap; }
.chart-footnote { display: flex; align-items: center; justify-content: space-between; gap: 10px; color: var(--muted-strong); font-size: var(--fs-2xs); }
.chart-footnote-legend { display: inline-flex; align-items: center; gap: 6px; }
.legend-bar { width: 9px; height: 9px; border-radius: 2px; background: linear-gradient(180deg, #457a5e, #a8c9b4); }
.legend-line { width: 16px; height: 2px; margin-left: 5px; border-radius: 2px; }
.legend-line-save { background: #c28a53; }
.chart-footnote-meta { color: var(--muted); font-variant-numeric: tabular-nums; white-space: nowrap; }
.status-summary-total { display: flex; align-items: baseline; gap: 5px; margin-top: 22px; color: var(--muted-strong); }
.status-summary-total strong { color: var(--primary); font-size: var(--fs-3xl); line-height: 1; }
.status-summary-total span { font-size: var(--fs-xs); }
.status-bars { display: flex; flex-direction: column; gap: 15px; margin-top: 21px; }
.status-bar-row > div:first-child { display: flex; justify-content: space-between; color: var(--ink-2); font-size: var(--fs-xs); }
.status-bar-row b { color: var(--muted-strong); font-weight: 500; }
.status-bar-track { height: 6px; margin-top: 6px; overflow: hidden; border-radius: 99px; background: #edf0ec; }
.status-bar-track i { display: block; height: 100%; min-width: 3px; border-radius: inherit; }
.status-bar-pending { background: #c28a53; }
.status-bar-paid { background: var(--primary); }
.status-bar-overdue { background: var(--red-ink); }
.status-bar-terminated { background: #9a968f; }
.status-bar-chart { height: 150px; margin-top: 12px; }
.status-summary-note { margin-top: 20px; padding-top: 12px; border-top: 1px solid var(--line-soft); color: var(--muted-strong); font-size: var(--fs-2xs); line-height: 1.5; }
.dept-rank-list { display: flex; flex-direction: column; gap: 11px; margin-top: 14px; max-height: 172px; overflow: auto; padding-right: 4px; scrollbar-width: thin; }
.dept-rank-list::-webkit-scrollbar { width: 4px; }
.dept-rank-list::-webkit-scrollbar-thumb { border-radius: 99px; background: #d7dfd8; }
.dept-rank-list::-webkit-scrollbar-track { background: transparent; }
.dept-rank-row { display: flex; flex-direction: column; gap: 5px; }
.dept-rank-top { display: flex; align-items: baseline; justify-content: space-between; gap: 8px; }
.dept-rank-name { color: var(--ink-2); font-size: var(--fs-xs); font-weight: 500; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.dept-rank-name.is-top { color: var(--ink); font-weight: 650; }
.dept-rank-amount { color: var(--ink); font-size: var(--fs-xs); font-weight: 600; font-variant-numeric: tabular-nums; white-space: nowrap; }
.dept-rank-amount.is-top { color: var(--primary); font-weight: 700; }
.dept-bar-track { height: 6px; border-radius: 999px; background: var(--primary-soft); overflow: hidden; }
.dept-bar-fill { height: 100%; border-radius: 999px; background: var(--primary); opacity: .78; transition: width .3s ease, opacity .15s ease; }
.dept-bar-fill.is-top { background: var(--primary-dark); opacity: 1; }
.dept-rank-row:hover .dept-bar-fill { opacity: 1; }
.dept-rank-empty { margin: 28px 0 18px; color: var(--muted-strong); font-size: var(--fs-xs); text-align: center; }
.dept-rank-foot { display: flex; justify-content: space-between; gap: 8px; margin-top: 14px; padding-top: 12px; border-top: 1px solid var(--line-soft); color: var(--muted-strong); font-size: var(--fs-2xs); }

.fee-workspace { padding: 18px 18px 14px; scroll-margin-top: 84px; }
.workspace-toolbar { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px; }
.filter-tabs { display: flex; flex-wrap: wrap; gap: 6px; }
.filter-tab { height: 30px; padding: 0 12px; border: 1px solid var(--line); border-radius: 999px; background: var(--surface); color: var(--muted-strong); font-size: var(--fs-xs); cursor: pointer; transition: all .15s ease; }
.filter-tab:hover { border-color: var(--primary); color: var(--primary); }
.filter-tab.active { border-color: var(--primary); background: var(--primary-soft); color: var(--primary); font-weight: 650; }
.toolbar-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
.select-wrap { position: relative; display: inline-flex; height: 34px; align-items: center; gap: 6px; padding: 0 28px 0 10px; border: 1px solid var(--line); border-radius: var(--radius-sm); background: var(--surface); color: var(--muted-strong); font-size: var(--fs-xs); }
.select-wrap select { appearance: none; border: 0; outline: 0; background: transparent; color: var(--ink); font-size: var(--fs-xs); font-weight: 600; cursor: pointer; }
.select-wrap > svg { position: absolute; right: 9px; pointer-events: none; color: var(--muted-strong); }
.search-wrap { display: inline-flex; height: 34px; align-items: center; gap: 7px; padding: 0 10px; border: 1px solid var(--line); border-radius: var(--radius-sm); background: var(--surface); color: var(--muted-strong); }
.search-wrap:focus-within { border-color: var(--primary); box-shadow: var(--focus-ring); }
.search-wrap input { width: 190px; border: 0; outline: 0; background: transparent; color: var(--ink); font-size: var(--fs-xs); }
.search-wrap input::placeholder { color: var(--muted-strong); }

.iteration-callout { display: flex; align-items: center; gap: 12px; margin-top: 14px; padding: 12px 14px; border: 1px solid #d9e7dc; border-radius: 12px; background: linear-gradient(135deg, #f3faf5 0%, #fff 85%); }
.iteration-icon { display: grid; flex: none; width: 34px; height: 34px; border-radius: 10px; background: var(--primary-soft); color: var(--primary); place-items: center; }
.iteration-callout > div:nth-child(2) { flex: 1; min-width: 0; }
.iteration-callout strong { display: block; color: var(--ink); font-size: var(--fs-sm); font-weight: 650; }
.iteration-callout p { margin-top: 3px; color: var(--muted-strong); font-size: var(--fs-xs); line-height: 1.5; }
.iteration-action { display: inline-flex; flex: none; height: 34px; align-items: center; gap: 6px; padding: 0 13px; border: 1px solid #cfe2d5; border-radius: var(--radius-sm); background: var(--surface); color: var(--primary); font-size: var(--fs-xs); font-weight: 650; cursor: pointer; transition: all .15s ease; }
.iteration-action:hover { background: var(--primary); border-color: var(--primary); color: #fff; }

.action-notice { display: flex; align-items: center; gap: 10px; margin-top: 12px; padding: 10px 12px; border: 1px solid #cfe2d5; border-radius: 10px; background: #f4faf5; }
.action-notice-icon { display: grid; flex: none; width: 26px; height: 26px; border-radius: 50%; background: var(--primary); color: #fff; place-items: center; }
.action-notice-copy { display: flex; flex: 1; min-width: 0; flex-direction: column; gap: 1px; }
.action-notice-copy strong { color: var(--ink); font-size: var(--fs-xs); font-weight: 650; }
.action-notice-copy span { color: var(--muted-strong); font-size: var(--fs-2xs); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.action-notice-link { flex: none; padding: 4px 8px; border: 0; border-radius: 6px; background: transparent; color: var(--primary); font-size: var(--fs-xs); font-weight: 600; cursor: pointer; }
.action-notice-link:hover { background: var(--primary-soft); }
.action-notice-close { display: grid; flex: none; width: 24px; height: 24px; border: 0; border-radius: 6px; background: transparent; color: var(--muted-strong); cursor: pointer; place-items: center; }
.action-notice-close:hover { background: rgba(46, 91, 69, .08); }

.table-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; margin-top: 16px; }
.table-head .card-title { font-size: var(--fs-md); font-weight: 700; color: var(--ink); }
.table-head .card-subtitle { margin-top: 3px; color: var(--muted-strong); font-size: var(--fs-2xs); }
.table-tools { flex: none; }

.fee-table-wrap { margin-top: 10px; overflow-x: auto; border: 1px solid var(--line); border-radius: 12px; }
.fee-table { width: 100%; min-width: 960px; border-collapse: collapse; }
.fee-table th:last-child, .fee-table td:last-child { white-space: nowrap; }
.fee-table th { padding: 10px 12px; background: var(--surface-soft); color: var(--muted-strong); font-size: var(--fs-2xs); font-weight: 600; text-align: left; white-space: nowrap; }
.fee-table td { padding: 10px 12px; border-top: 1px solid var(--line-soft); color: var(--ink-2); font-size: var(--fs-xs); vertical-align: middle; }
.fee-table tbody tr { transition: background .15s ease; }
.fee-table tbody tr:hover { background: #fbfcfa; }
.fee-table tbody tr.is-new { background: #f1f9f3; }
.fee-table tbody tr.is-selected { background: #f4faf5; }
.date-cell { display: flex; flex-direction: column; gap: 2px; white-space: nowrap; }
.date-main { color: var(--ink); font-weight: 600; font-variant-numeric: tabular-nums; }
.date-countdown { color: var(--muted-strong); font-size: var(--fs-2xs); }
.date-countdown.overdue { color: var(--red-ink); font-weight: 600; }
.date-countdown.done { color: var(--primary); }
.fee-name { display: flex; align-items: center; gap: 9px; min-width: 200px; }
.fee-type-icon { display: grid; flex: none; width: 30px; height: 30px; border-radius: 8px; place-items: center; }
.fee-type-icon.type-patent { background: var(--primary-soft); color: var(--primary); }
.fee-type-icon.type-grant { background: var(--blue); color: var(--blue-ink); }
.fee-type-icon.type-software { background: var(--violet); color: var(--violet-ink); }
.fee-type-icon.type-trademark { background: var(--beige); color: var(--beige-ink); }
.fee-type-icon.type-other { background: var(--gray); color: var(--gray-ink); }
.fee-name strong { display: block; overflow: hidden; max-width: 280px; color: var(--ink); font-size: var(--fs-xs); font-weight: 650; text-overflow: ellipsis; white-space: nowrap; }
.fee-name > div > span { display: block; overflow: hidden; max-width: 280px; margin-top: 1px; color: var(--muted-strong); font-size: var(--fs-2xs); text-overflow: ellipsis; white-space: nowrap; }
.year-pill { display: inline-flex; align-items: center; padding: 2px 8px; border-radius: 999px; background: var(--surface-soft); color: var(--ink-2); font-size: var(--fs-2xs); font-weight: 600; white-space: nowrap; }
.money { font-variant-numeric: tabular-nums; white-space: nowrap; }
.money.saved { color: var(--primary); font-weight: 600; }
.money.payable { color: var(--ink); font-weight: 700; }
.status-pill { display: inline-flex; align-items: center; gap: 5px; padding: 2px 8px; border-radius: 999px; font-size: var(--fs-2xs); font-weight: 600; white-space: nowrap; }
.status-pill i { width: 5px; height: 5px; border-radius: 50%; background: currentColor; }
.status-pill.status-pending { background: var(--amber); color: var(--amber-ink); }
.status-pill.status-paid { background: var(--primary-soft); color: var(--primary); }
.status-pill.status-overdue { background: var(--red); color: var(--red-ink); }
.status-pill.status-terminated { background: var(--gray); color: var(--muted-strong); }
.row-actions { display: flex; flex-wrap: nowrap; gap: 4px; }
.row-action { padding: 3px 7px; border: 1px solid transparent; border-radius: 6px; background: transparent; color: var(--primary); font-size: var(--fs-2xs); font-weight: 600; cursor: pointer; white-space: nowrap; transition: background .15s ease; }
.row-action:hover { background: var(--primary-soft); }
.row-action-pay { background: var(--primary-soft); }
.row-action-pay:hover { background: #d8e9dc; }
.row-action-muted { color: var(--muted-strong); }
.row-action-muted:hover { background: var(--gray); }
.row-action-danger { color: var(--red-ink); }
.row-action-danger:hover { background: var(--red); }
.empty-row { padding: 34px 12px !important; color: var(--muted-strong); font-size: var(--fs-xs); text-align: center; }

.table-footer { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px; margin-top: 12px; }
.table-footer-left { display: flex; flex-wrap: wrap; align-items: center; gap: 12px; color: var(--muted-strong); font-size: var(--fs-2xs); }
.footer-note { display: inline-flex; align-items: center; gap: 5px; }
.footer-note > svg { flex: none; }

.timeline-card { padding: 18px 18px 14px; }
.timeline-card .card-head { margin-bottom: 14px; }
.tl-head-meta { display: flex; flex: none; flex-wrap: wrap; align-items: center; justify-content: flex-end; gap: 8px; }
.tl-count { color: var(--muted-strong); font-size: var(--fs-2xs); font-variant-numeric: tabular-nums; }
.timeline-list { display: flex; flex-direction: column; gap: 8px; }
.timeline-item {
  display: grid;
  grid-template-areas: "patent action" "track track";
  grid-template-columns: minmax(0, 1fr) auto;
  align-items: center;
  gap: 10px 14px;
  padding: 12px 14px;
  border: 1px solid var(--line-soft);
  border-radius: 12px;
  background: var(--surface);
  transition: border-color .15s ease, background .15s ease, box-shadow .15s ease;
}
.timeline-item:hover { border-color: #cfe2d5; background: #fbfdfb; box-shadow: 0 4px 14px rgba(46, 91, 69, .06); }
.timeline-item.has-overdue { border-color: #f0d5d1; }
.timeline-item.has-overdue:hover { border-color: #e6bdb7; }
.timeline-patent { grid-area: patent; display: flex; align-items: center; gap: 10px; min-width: 0; }
.patent-avatar { display: grid; flex: none; width: 34px; height: 34px; border-radius: 10px; background: var(--primary-soft); color: var(--primary); place-items: center; }
.timeline-patent-text { flex: 1; min-width: 0; }
.timeline-patent strong { display: block; overflow: hidden; max-width: 100%; color: var(--ink); font-size: var(--fs-sm); font-weight: 650; text-overflow: ellipsis; white-space: nowrap; }
.timeline-patent-text span { display: block; overflow: hidden; margin-top: 2px; color: var(--muted-strong); font-size: var(--fs-2xs); text-overflow: ellipsis; white-space: nowrap; }
.year-track { grid-area: track; display: flex; flex-wrap: wrap; align-items: center; gap: 6px; min-width: 0; padding-left: 44px; }
.year-node { display: inline-flex; align-items: center; gap: 5px; padding: 4px 10px; border: 1px solid var(--line); border-radius: 999px; background: var(--surface-soft); color: var(--muted-strong); font-size: var(--fs-2xs); line-height: 1.3; cursor: default; transition: border-color .15s ease, box-shadow .15s ease; }
.node-dot { width: 6px; height: 6px; border-radius: 50%; background: #c28a53; }
.node-year { color: var(--ink-2); font-weight: 700; font-variant-numeric: tabular-nums; }
.node-status { font-weight: 600; }
.year-node.done { border-color: #cfe2d5; background: var(--primary-soft); color: var(--primary); }
.year-node.done .node-dot { background: var(--primary); }
.year-node.done .node-year { color: var(--primary); }
.year-node.pending { border-color: #ecdcbf; background: var(--amber); color: var(--amber-ink); }
.year-node.pending .node-dot { background: var(--amber-ink); }
.year-node.overdue { border-color: #ecc9c4; background: var(--red); color: var(--red-ink); }
.year-node.overdue .node-dot { background: var(--red-ink); }
.year-node.overdue .node-year { color: var(--red-ink); }
.year-node.current { box-shadow: 0 0 0 2px rgba(46, 91, 69, .14); }
.timeline-view-btn { grid-area: action; display: inline-flex; align-items: center; gap: 4px; padding: 6px 11px; border: 1px solid var(--line); border-radius: 9px; background: var(--surface); color: var(--primary); font-size: var(--fs-2xs); font-weight: 600; cursor: pointer; white-space: nowrap; transition: all .15s ease; }
.timeline-view-btn svg { transition: transform .15s ease; }
.timeline-view-btn:hover { border-color: var(--primary); background: var(--primary); color: #fff; }
.timeline-view-btn:hover svg { transform: translateX(2px); }
.timeline-more { display: block; margin: 12px auto 0; padding: 6px 16px; border: 1px solid var(--line); border-radius: 999px; background: var(--surface); color: var(--primary); font-size: var(--fs-xs); font-weight: 600; cursor: pointer; transition: all .15s ease; }
.timeline-more:hover { border-color: #cfe2d5; background: var(--primary-soft); }
.empty { padding: 24px 12px; color: var(--muted-strong); font-size: var(--fs-xs); text-align: center; }

/* 弹窗表单 */
.form-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px 14px; }
.form-field { display: flex; flex-direction: column; gap: 5px; min-width: 0; }
.form-field.span-2 { grid-column: span 2; }
.form-field label { color: var(--ink-2); font-size: var(--fs-xs); font-weight: 600; }
.req { color: var(--red-ink); }
.form-hint { display: flex; align-items: center; gap: 8px; padding: 8px 10px; border-radius: 9px; background: var(--primary-soft); color: var(--primary); font-size: var(--fs-xs); }
.form-hint.fee { background: var(--amber); color: var(--amber-ink); }
.asset-readonly, .readonly-value { display: flex; min-height: 32px; align-items: center; padding: 0 11px; border: 1px solid var(--line); border-radius: var(--radius-sm); background: var(--surface-soft); color: var(--ink); font-size: var(--fs-sm); font-weight: 600; }
.readonly-value { color: var(--primary); font-variant-numeric: tabular-nums; }
.dialog-footer { display: inline-flex; gap: 8px; }

.detail-head { display: flex; align-items: center; gap: 10px; padding-bottom: 12px; border-bottom: 1px solid var(--line-soft); }
.detail-head > div { flex: 1; min-width: 0; }
.detail-head strong { display: block; color: var(--ink); font-size: var(--fs-base); font-weight: 700; }
.detail-head > div > span { display: block; margin-top: 2px; color: var(--muted-strong); font-size: var(--fs-2xs); }
.detail-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px 16px; margin-top: 14px; }
.detail-grid > div { display: flex; flex-direction: column; gap: 3px; min-width: 0; }
.detail-grid span, .detail-remark span { color: var(--muted-strong); font-size: var(--fs-2xs); }
.detail-grid b { color: var(--ink); font-size: var(--fs-sm); font-weight: 600; word-break: break-all; }
.detail-grid b.saved-text { color: var(--primary); }
.detail-grid b.payable-text { color: var(--primary-dark); font-weight: 700; }
.detail-link { padding: 0; border: 0; background: transparent; color: var(--primary); font-size: var(--fs-sm); font-weight: 600; text-align: left; text-decoration: underline; cursor: pointer; }
.detail-remark { margin-top: 14px; padding-top: 12px; border-top: 1px solid var(--line-soft); }
.detail-remark p { margin-top: 4px; color: var(--ink-2); font-size: var(--fs-xs); line-height: 1.6; white-space: pre-wrap; word-break: break-word; }

.plan-dialog-copy strong { display: block; color: var(--ink); font-size: var(--fs-base); font-weight: 650; }
.plan-dialog-copy p { margin-top: 4px; color: var(--muted-strong); font-size: var(--fs-xs); line-height: 1.5; }
.plan-growth-row { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 10px; margin-top: 12px; padding: 10px 12px; border: 1px solid var(--line-soft); border-radius: 12px; background: var(--surface-soft); color: var(--ink-2); font-size: var(--fs-xs); }
.plan-growth-label { font-weight: 600; }
.growth-stepper { display: inline-flex; align-items: center; height: 30px; overflow: hidden; border: 1px solid #d7ddd6; border-radius: 9px; background: var(--surface); transition: border-color .15s ease, box-shadow .15s ease; }
.growth-stepper:focus-within { border-color: var(--primary); box-shadow: 0 0 0 2px rgba(46, 91, 69, .12); }
.growth-stepper > button { display: grid; width: 28px; height: 100%; border: 0; background: transparent; color: var(--primary); font-size: 15px; font-weight: 600; line-height: 1; cursor: pointer; place-items: center; transition: background .15s ease; }
.growth-stepper > button:hover { background: var(--primary-soft); }
.growth-field { display: inline-flex; align-items: center; height: 100%; padding: 0 8px 0 4px; border-right: 1px solid var(--line-soft); border-left: 1px solid var(--line-soft); }
.growth-field input { width: 40px; height: 100%; padding: 0; border: 0; background: transparent; color: var(--ink); font-size: var(--fs-xs); font-weight: 650; font-variant-numeric: tabular-nums; text-align: right; outline: none; }
.growth-suffix { margin-left: 2px; color: var(--muted-strong); font-size: var(--fs-2xs); }
.growth-presets { display: inline-flex; align-items: center; gap: 2px; }
.growth-presets button { padding: 3px 8px; border: 1px solid transparent; border-radius: 7px; background: transparent; color: var(--muted-strong); font-size: var(--fs-2xs); font-weight: 600; font-variant-numeric: tabular-nums; cursor: pointer; transition: all .15s ease; }
.growth-presets button:hover, .growth-presets button.active { border-color: #cfe2d5; background: var(--primary-soft); color: var(--primary); }
.plan-growth-row small { flex: 1 1 100%; color: var(--muted-strong); font-size: var(--fs-2xs); line-height: 1.5; }
.plan-candidates { display: flex; flex-direction: column; gap: 7px; max-height: 300px; margin-top: 12px; overflow: auto; }
.plan-candidate { position: relative; display: flex; align-items: center; gap: 10px; padding: 9px 11px; border: 1px solid var(--line); border-radius: 10px; background: var(--surface); cursor: pointer; transition: border-color .15s ease, background .15s ease; }
.plan-candidate:hover { border-color: #cfe2d5; background: #fbfdfb; }
.plan-candidate input { position: absolute; opacity: 0; pointer-events: none; }
.plan-check { display: grid; flex: none; width: 16px; height: 16px; border: 1.5px solid #c9d2ca; border-radius: 5px; place-items: center; }
.plan-candidate input:checked + .plan-check { border-color: var(--primary); background: var(--primary); }
.plan-candidate input:checked + .plan-check::after { content: ""; width: 7px; height: 4px; border-bottom: 2px solid #fff; border-left: 2px solid #fff; transform: translateY(-1px) rotate(-45deg); }
.plan-candidate-main { flex: 1; min-width: 0; }
.plan-candidate-main strong { display: block; overflow: hidden; color: var(--ink); font-size: var(--fs-xs); font-weight: 650; text-overflow: ellipsis; white-space: nowrap; }
.plan-candidate-main small { display: block; margin-top: 2px; color: var(--muted-strong); font-size: var(--fs-2xs); }
.plan-candidate-amount { flex: none; color: var(--primary); font-size: var(--fs-xs); font-weight: 700; font-variant-numeric: tabular-nums; }
.plan-empty { padding: 22px; color: var(--muted-strong); font-size: var(--fs-xs); text-align: center; }

@media (max-width: 1240px) {
  .summary-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .analytics-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .department-summary-card { grid-column: span 2; }
}
@media (max-width: 860px) {
  .summary-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .analytics-grid { grid-template-columns: 1fr; }
  .department-summary-card { grid-column: auto; }
  .timeline-item { grid-template-columns: minmax(0, 1fr) auto; padding: 11px 12px; }
  .year-track { padding-left: 44px; }
  .table-head { flex-direction: column; }
  .form-grid { grid-template-columns: 1fr; }
  .form-field.span-2 { grid-column: auto; }
  .detail-grid { grid-template-columns: 1fr; }
}
</style>
