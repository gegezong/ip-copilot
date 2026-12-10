<template>
  <div v-if="asset" class="page">
    <div>
      <router-link class="back-link" to="/assets">
        <AppIcon name="chevron-left" :size="14" />
        返回案件列表
      </router-link>
    </div>

    <section class="page-head detail-head">
      <div>
        <h1 class="page-title">{{ asset.name }}</h1>
        <p class="page-subtitle">
          <span class="mono">{{ asset.case_no }}</span>
          <span class="dot-sep">/</span>
          {{ asset.ip_type }}
        </p>
      </div>
      <StatusTag :status="asset.stage" />
    </section>

    <section class="card flow-card">
      <div class="card-head">
        <div>
          <h2 class="card-title">案件状态流程</h2>
          <p v-if="workflow" class="flow-summary">
            <span class="flow-summary-item">
              当前阶段 <StatusTag :status="workflow.current_stage" />
            </span>
            <span class="flow-summary-sep">·</span>
            <span class="flow-summary-item">
              法律状态 <StatusTag :status="workflow.current_status || '待定'" />
            </span>
            <span class="flow-summary-sep">·</span>
            <span v-if="workflow.current_index !== null" class="flow-summary-item">
              <span class="seg-bar" aria-hidden="true">
                <i
                  v-for="(stage, i) in workflow.stages"
                  :key="stage"
                  :class="{ done: i < workflow.current_index, cur: i === workflow.current_index }"
                />
              </span>
              <span>第 {{ workflow.current_index + 1 }} / {{ workflow.stages.length }} 阶段</span>
            </span>
            <span v-else class="flow-summary-item">未匹配流程模板</span>
          </p>
        </div>
        <div class="view-toggle">
          <button
            class="toggle-btn"
            :class="{ active: viewMode === 'card' }"
            type="button"
            @click="viewMode = 'card'"
          >
            <AppIcon name="grid" :size="13" />
            卡片
          </button>
          <button
            class="toggle-btn"
            :class="{ active: viewMode === 'timeline' }"
            type="button"
            @click="viewMode = 'timeline'"
          >
            <AppIcon name="list" :size="13" />
            流程
          </button>
        </div>
      </div>

      <!-- 卡片视图：抽象阶段层（一行 4-5 个，含子步骤标签） -->
      <div v-if="viewMode === 'card'" class="stage-row">
        <div
          v-for="group in asset.stage_groups"
          :key="group.index"
          class="stage-card"
          :class="{
            done: group.state === '已完成',
            current: group.state === '当前环节',
            pending: group.state === '未开始',
          }"
          :title="group.hint"
          :aria-label="`${group.name}，${group.state}，${group.done}/${group.total} 个步骤已完成`"
        >
          <span class="stage-top">
            <span class="stage-num">{{ group.index }}</span>
            <span class="stage-name">{{ group.name }}</span>
            <!-- 状态统一放在标题行右侧，三种状态同一位置，卡片之间互相对齐 -->
            <span class="stage-state" :class="chipTone(group.state)">
              <AppIcon v-if="group.state === '已完成'" name="check" :size="9" />
              {{ group.state === '当前环节' ? '当前' : group.state }}
            </span>
          </span>
          <span v-if="group.summary" class="stage-main">{{ group.summary }}</span>
          <span v-if="group.chips.length" class="stage-chips">
            <span
              v-for="chip in group.chips"
              :key="chip.label"
              class="substep"
              :class="chipTone(chip.state)"
            >
              <i class="substep-dot" aria-hidden="true"></i>{{ chip.label }}
            </span>
          </span>
          <!-- 有结论行的卡片不再重复显示进度与说明，避免与子步骤标签口径冲突 -->
          <span v-if="!group.summary" class="stage-aux">
            <template v-if="group.date">
              {{ group.state === '已完成' ? '完成' : '更新' }} {{ group.date }}
            </template>
            <template v-else>{{ group.hint }}</template>
          </span>
        </div>
      </div>

      <!-- 流程视图：细节节点 + 折返曲线（几何与参考稿一致，固定 1100×206 画布） -->
      <div v-else class="flow-scroll">
        <div class="flow-canvas">
          <svg class="flow-lines" viewBox="0 0 1040 206" aria-hidden="true">
            <defs>
              <marker
                id="sfArrowDone"
                viewBox="0 0 10 10"
                refX="8"
                refY="5"
                markerWidth="7"
                markerHeight="7"
                orient="auto-start-reverse"
              >
                <path d="M0 0 L10 5 L0 10 z" fill="#2e5b45" />
              </marker>
              <marker
                id="sfArrowTodo"
                viewBox="0 0 10 10"
                refX="8"
                refY="5"
                markerWidth="7"
                markerHeight="7"
                orient="auto-start-reverse"
              >
                <path d="M0 0 L10 5 L0 10 z" fill="#c3cec0" />
              </marker>
              <marker
                id="sfArrowCond"
                viewBox="0 0 10 10"
                refX="8"
                refY="5"
                markerWidth="6"
                markerHeight="6"
                orient="auto-start-reverse"
              >
                <path d="M0 0 L10 5 L0 10 z" fill="#b9863a" />
              </marker>
            </defs>
            <!-- 两条泳道之间的传递通道：折返线走在通道里，读起来是“跨行流转”而不是分隔线 -->
            <rect class="lane-channel" x="0" y="90" width="1040" height="18" rx="9" />
            <line
              v-for="seg in flowSegments"
              :key="seg.key"
              class="flow-line"
              :class="seg.tone"
              :x1="seg.x1"
              :y1="seg.y1"
              :x2="seg.x2"
              :y2="seg.y2"
              :marker-end="seg.tone === 'done' ? 'url(#sfArrowDone)' : 'url(#sfArrowTodo)'"
            />
            <path
              v-if="flowGeom.cross"
              class="flow-line cross"
              :class="flowGeom.crossTone"
              :d="flowGeom.cross"
              :marker-end="flowGeom.crossTone === 'done' ? 'url(#sfArrowDone)' : 'url(#sfArrowTodo)'"
            />
            <path
              v-if="flowGeom.rejectIn"
              class="flow-line reject"
              :class="{ dim: flowGeom.rejectDim }"
              :d="flowGeom.rejectIn"
              marker-end="url(#sfArrowCond)"
            />
            <path
              v-if="flowGeom.rejectBack"
              class="flow-line reject"
              :class="{ dim: flowGeom.rejectDim }"
              :d="flowGeom.rejectBack"
              marker-end="url(#sfArrowCond)"
            />
          </svg>

          <span
            v-if="flowGeom.rejectIn"
            class="reject-label"
            :class="{ dim: flowGeom.rejectDim }"
            :style="{ left: `${flowGeom.rejectLabelX}px`, top: `${flowGeom.rejectLabelY}px` }"
          >
            驳回
          </span>

          <div
            v-for="lane in flowGeom.lanes"
            :key="lane.name"
            class="lane-label"
            :style="{ top: `${lane.top}px` }"
          >
            {{ lane.name }}
          </div>
          <span
            v-if="flowGeom.cross"
            class="cross-label"
            :style="{ left: `${flowGeom.chipX}px`, top: `${flowGeom.chipY}px` }"
          >
            递交→受理
          </span>

          <button
            v-for="node in flowGeom.nodes"
            :key="node.key"
            type="button"
            class="fnode"
            :class="[node.tone, node.kind]"
            :style="{ left: `${node.x}px`, top: `${node.top}px` }"
            :aria-label="`${node.name}，${node.state}，点击查看节点详情`"
            @click="openNode(node, $event)"
            @mouseenter="showTip(node, $event)"
            @mouseleave="hideTip"
            @focus="showTip(node, $event)"
            @blur="hideTip"
          >
            <template v-if="node.kind === 'condition'">
              <span class="cond-box" :class="{ triggered: node.state === '待触发' }">
                <span class="cond-label">{{ node.name }}</span>
                <span class="cond-tag">{{ node.state === "待触发" ? "已触发" : "条件" }}</span>
              </span>
            </template>
            <template v-else-if="node.kind === 'gateway'">
              <span class="gw-label">{{ node.name }}</span>
              <span class="gw-diamond">
                <span class="gw-mark">
                  <AppIcon v-if="node.state === '已完成'" name="check" :size="9" />
                  <i v-else class="gw-dot" />
                </span>
              </span>
              <span class="gw-result">判定：{{ node.result }}</span>
            </template>
            <template v-else>
              <span class="fnode-dot">
                <AppIcon v-if="node.state === '已完成'" name="check" :size="9" />
                <span v-else-if="node.state === '当前环节'" class="fnode-dot-in" />
              </span>
              <span class="fnode-label">
                {{ node.name }}<i v-if="node.state === '当前环节'" class="cur-chip">当前</i>
              </span>
              <span v-if="node.state !== '当前环节' || node.date || node.dwell" class="fnode-status">
                <template v-if="node.state === '当前环节'">
                  <span v-if="node.dwell" class="dwell" :class="node.dwell.tone" :title="node.dwell.tip">
                    {{ node.dwell.text }}
                  </span>
                  <template v-else>{{ node.date }}</template>
                </template>
                <template v-else>{{ node.state }}<template v-if="node.date"> · {{ node.date }}</template></template>
              </span>
              <span v-if="node.chips && node.chips.length" class="fnode-l2">
                <span v-for="chip in node.chips" :key="chip" class="l2-chip">{{ chip }} ✓</span>
              </span>
            </template>
          </button>
        </div>
      </div>

      <!-- 底部：左图例（随视图切换），右入口 -->
      <div class="flow-foot">
        <div class="flow-legend">
          <span class="lg-title">图例</span>
          <template v-if="viewMode === 'card'">
            <span class="lg-item"><i class="lg-card lg-card-done" /><span>已完成阶段</span></span>
            <span class="lg-item"><i class="lg-card lg-card-cur" /><span>当前环节</span></span>
            <span class="lg-item"><i class="lg-card lg-card-todo" /><span>未开始</span></span>
          </template>
          <template v-else>
            <span class="lg-item"><i class="lg-dot lg-done" /><span>已完成</span></span>
            <span class="lg-item"><i class="lg-dot lg-current" /><span>当前</span></span>
            <span class="lg-item"><i class="lg-dot lg-pending" /><span>未开始</span></span>
            <span class="lg-item"><i class="lg-dot lg-cond" /><span>条件事件</span></span>
            <span class="lg-item"><i class="lg-dot lg-gw" /><span>判定网关</span></span>
            <span class="lg-item"><i class="lg-loop" /><span>驳回回环</span></span>
          </template>
        </div>
        <router-link v-if="session.isAdmin" class="flow-link" :to="`/assets/${asset.id}/flow`">
          状态与流程操作
          <AppIcon name="arrow-right" :size="13" />
        </router-link>
      </div>
    </section>

    <!-- 节点详情浮层 -->
    <Teleport to="body">
      <div v-if="nodeDetail.visible" class="node-pop-backdrop" @click="closeNode" />
      <div
        v-if="nodeDetail.visible"
        ref="nodePopRef"
        class="node-pop"
        role="dialog"
        :style="{ left: `${nodeDetail.x}px`, top: `${nodeDetail.y}px` }"
        @click.stop
      >
        <div class="np-head">
          <div>
            <div class="np-name">{{ nodeDetail.title }}</div>
            <div class="np-badge" :class="nodeDetail.tone">{{ nodeDetail.badge }}</div>
          </div>
          <button class="np-close" type="button" aria-label="关闭详情" @click="closeNode">
            <AppIcon name="close" :size="14" />
          </button>
        </div>
        <div class="np-grid">
          <template v-for="row in nodeDetail.rows" :key="row.label">
            <div class="np-key">{{ row.label }}</div>
            <div class="np-val">{{ row.value }}</div>
          </template>
        </div>
        <div v-if="nodeDetail.note" class="np-note">{{ nodeDetail.note }}</div>
        <div v-if="nodeDetail.canAdvance && session.isAdmin" class="np-actions">
          <span class="np-hint">{{ nodeDetail.advanceHint || "变更将写入流转记录" }}</span>
          <button
            class="btn btn-primary np-btn"
            type="button"
            :disabled="advancing || Boolean(nodeDetail.advanceHint)"
            @click="advanceFromNode"
          >
            {{ advancing ? "推进中…" : `推进到${workflow?.next_stage || "下一阶段"}` }}
            <AppIcon name="arrow-right" :size="13" />
          </button>
        </div>
      </div>
    </Teleport>

    <el-dialog
      v-model="advanceDialog.visible"
      title="推进到下一阶段"
      width="460px"
      append-to-body
      :close-on-click-modal="false"
    >
      <div class="advance-form">
        <p class="advance-intro">
          <span>{{ workflow?.current_stage }}</span>
          <AppIcon name="arrow-right" :size="13" />
          <strong>{{ workflow?.next_stage || "下一阶段" }}</strong>
        </p>
        <div class="advance-field">
          <label>截止日期</label>
          <el-date-picker
            v-model="advanceDialog.due_on"
            type="date"
            value-format="YYYY-MM-DD"
            placeholder="选填"
            style="width: 100%"
          />
        </div>
        <div class="advance-field">
          <label>变更说明</label>
          <el-input
            v-model="advanceDialog.note"
            type="textarea"
            :rows="3"
            maxlength="200"
            show-word-limit
            placeholder="例如：审查意见已答复，材料齐全，进入下一阶段"
          />
        </div>
        <div class="advance-row">
          <div class="advance-field">
            <label>跟进人</label>
            <el-input v-model="advanceDialog.follow_up" maxlength="64" placeholder="选填" />
          </div>
          <div class="advance-field">
            <label>对接人</label>
            <el-input v-model="advanceDialog.contact" maxlength="64" placeholder="选填" />
          </div>
        </div>
        <p class="advance-operator">操作人：{{ settingsStore.currentOperator || "—" }}</p>
      </div>
      <template #footer>
        <button class="btn btn-ghost" type="button" @click="advanceDialog.visible = false">
          取消
        </button>
        <button class="btn btn-primary" type="button" :disabled="advancing" @click="confirmAdvance">
          {{ advancing ? "推进中…" : "确认推进" }}
        </button>
      </template>
    </el-dialog>

    <!-- 悬浮提示 -->
    <Teleport to="body">
      <div
        v-if="flowTip.visible"
        class="flow-tip"
        :class="{ below: flowTip.below }"
        :style="{ left: `${flowTip.x}px`, top: `${flowTip.y}px` }"
      >
        <span class="tip-line">{{ flowTip.title }}</span>
        <span class="tip-sub">{{ flowTip.text }}</span>
      </div>
    </Teleport>

    <section class="grid-2">
      <div class="stack">
        <div class="card">
          <div class="card-head">
            <h2 class="card-title">案件信息与归属</h2>
            <div class="card-actions">
              <template v-if="session.isAdmin">
                <template v-if="editing">
                  <button class="btn btn-ghost btn-small" type="button" @click="toggleEdit">
                    取消
                  </button>
                  <button
                    class="btn btn-primary btn-small"
                    type="button"
                    :disabled="saving"
                    @click="saveAll"
                  >
                    {{ saving ? "保存中…" : "保存" }}
                  </button>
                </template>
                <template v-else>
                  <button class="btn btn-ghost btn-small" type="button" @click="toggleEdit">
                    <AppIcon name="pencil" :size="13" />
                    编辑信息
                  </button>
                  <button
                    class="btn btn-danger-ghost btn-small"
                    type="button"
                    @click="deleteAssetHere"
                  >
                    <AppIcon name="trash" :size="13" />
                    删除案件
                  </button>
                </template>
              </template>
            </div>
          </div>

          <!-- 查看模式 -->
          <template v-if="!editing">
            <div class="info-grid">
              <div class="info-item">
                <span class="info-label">案件编号</span>
                <span class="info-value mono">{{ asset.case_no }}</span>
              </div>
              <div class="info-item">
                <span class="info-label">专利类型</span>
                <span class="info-value">{{ asset.ip_type }}</span>
              </div>
              <div class="info-item">
                <span class="info-label">案件负责人</span>
                <span class="info-value">{{ asset.owner || "待分配" }}</span>
              </div>
              <div class="info-item">
                <span class="info-label">所属公司</span>
                <span class="info-value">{{ asset.company || "—" }}</span>
              </div>
              <div class="info-item">
                <span class="info-label">申请人 / 申请单位</span>
                <span class="info-value">{{ asset.applicant || "—" }}</span>
              </div>
              <div class="info-item">
                <span class="info-label">
                  {{ asset.company === "达利" ? "申请中心" : "所属中心 / 部门" }}
                </span>
                <span class="info-value">{{ asset.center || "—" }}</span>
              </div>
              <div class="info-item">
                <span class="info-label">代理公司</span>
                <span class="info-value">{{ asset.agency || "—" }}</span>
              </div>
              <div class="info-item">
                <span class="info-label">发明人</span>
                <span class="info-value">{{ asset.inventors || asset.first_inventor || "—" }}</span>
              </div>
              <div class="info-item">
                <span class="info-label">申请号 / 登记号</span>
                <span class="info-value mono">{{ asset.application_no || asset.grant_no || "待补充" }}</span>
              </div>
              <div class="info-item">
                <span class="info-label">法律状态</span>
                <span class="info-value">
                  {{ asset.legal_status }}
                  <span v-if="asset.pledge_status === '是'" class="tag tag-beige pledge">质押</span>
                </span>
              </div>
              <div class="info-item">
                <span class="info-label">受理日期</span>
                <span class="info-value">{{ formatDate(asset.filed_on) }}</span>
              </div>
              <div class="info-item">
                <span class="info-label">授权日期</span>
                <span class="info-value">{{ formatDate(asset.granted_on) }}</span>
              </div>
              <div class="info-item">
                <span class="info-label">RD 编号</span>
                <span class="info-value mono">{{ asset.rd_code || "—" }}</span>
              </div>
              <div class="info-item">
                <span class="info-label">下一截止日期</span>
                <span class="info-value" :class="{ urgent: isUrgent(asset.due_on) }">
                  {{ formatDate(asset.due_on) }}
                </span>
              </div>
              <div class="info-item">
                <span class="info-label">年费金额</span>
                <span class="info-value">¥{{ formatMoney(asset.fee_amount) }}</span>
              </div>
              <div class="info-item">
                <span class="info-label">年费状态</span>
                <span class="info-value">
                  {{
                    asset.fee_status
                      ? asset.fee_status === "已完成"
                        ? "已缴纳"
                        : "待缴纳"
                      : "未设置"
                  }}
                </span>
              </div>
              <div class="info-item">
                <span class="info-label">年费到期日</span>
                <span class="info-value">{{ formatDate(asset.fee_due) }}</span>
              </div>
              <div class="info-item">
                <span class="info-label">案件阶段</span>
                <span class="info-value">{{ asset.stage }}</span>
              </div>
              <div class="info-item">
                <span class="info-label">是否质押</span>
                <span class="info-value">{{ asset.pledge_status }}</span>
              </div>
            </div>
            <p v-if="asset.note" class="note">备注：{{ asset.note }}</p>
          </template>

          <!-- 编辑模式 -->
          <template v-else>
            <div class="edit-grid">
              <div class="edit-field">
                <label>案件名称 *</label>
                <el-input v-model="editForm.name" maxlength="200" />
              </div>
              <div class="edit-field">
                <label>专利类型</label>
                <el-select v-model="editForm.ip_type" placeholder="类型">
                  <el-option v-for="t in ipTypes" :key="t" :label="t" :value="t" />
                </el-select>
              </div>
              <div class="edit-field">
                <label>所属公司</label>
                <el-select v-model="editForm.company" placeholder="公司">
                  <el-option v-for="c in companies" :key="c" :label="c" :value="c" />
                </el-select>
              </div>
              <div class="edit-field">
                <label>案件负责人</label>
                <el-select v-model="editForm.owner" placeholder="负责人" clearable>
                  <el-option v-for="o in owners" :key="o" :label="o" :value="o" />
                </el-select>
              </div>
              <div class="edit-field">
                <label>代理公司</label>
                <el-select v-model="editForm.agency" placeholder="代理" clearable>
                  <el-option v-for="a in agencies" :key="a" :label="a" :value="a" />
                </el-select>
              </div>
              <div class="edit-field">
                <label>申请人 / 申请单位</label>
                <el-input v-model="editForm.applicant" placeholder="官方登记全称" />
              </div>
              <div class="edit-field">
                <label>
                  {{ editForm.company === "达利" ? "申请中心 *" : "所属中心 / 部门" }}
                </label>
                <el-select
                  v-if="editForm.company === '达利'"
                  v-model="editForm.center"
                  placeholder="选择申请中心"
                >
                  <el-option v-for="item in DARLI_CENTERS" :key="item" :label="item" :value="item" />
                </el-select>
                <el-input v-else v-model="editForm.center" placeholder="部门或中心" />
              </div>
              <div class="edit-field">
                <label>第一发明人</label>
                <el-input v-model="editForm.first_inventor" placeholder="输入姓名" />
              </div>
              <div class="edit-field">
                <label>全部发明人</label>
                <el-input v-model="editForm.inventors" placeholder="多人用顿号分隔" />
              </div>
              <div class="edit-field">
                <label>申请号</label>
                <el-input v-model="editForm.application_no" placeholder="例如：CN2026..." />
              </div>
              <div class="edit-field">
                <label>授权号</label>
                <el-input v-model="editForm.grant_no" placeholder="例如：CN1123..." />
              </div>
              <div class="edit-field">
                <label>RD 编号</label>
                <el-input v-model="editForm.rd_code" placeholder="内部编号" />
              </div>
              <div class="edit-field full edit-locked">
                <label>阶段与法律状态</label>
                <p>
                  当前阶段「{{ asset.stage }}」、法律状态「{{ asset.legal_status }}」。
                  为保证审计留痕，请到「案件状态流程 → 状态与流程操作」由专利管理员变更，编辑信息不再修改状态。
                </p>
              </div>
              <div class="edit-field">
                <label>是否质押</label>
                <el-select v-model="editForm.pledge_status">
                  <el-option label="否" value="否" />
                  <el-option label="是" value="是" />
                </el-select>
              </div>
              <div class="edit-field">
                <label>受理日期</label>
                <el-date-picker
                  v-model="editForm.filed_on"
                  type="date"
                  value-format="YYYY-MM-DD"
                  style="width: 100%"
                  placeholder="YYYY-MM-DD"
                />
              </div>
              <div class="edit-field">
                <label>授权日期</label>
                <el-date-picker
                  v-model="editForm.granted_on"
                  type="date"
                  value-format="YYYY-MM-DD"
                  style="width: 100%"
                  placeholder="YYYY-MM-DD"
                />
              </div>
              <div class="edit-field">
                <label>下一截止日期</label>
                <el-date-picker
                  v-model="editForm.due_on"
                  type="date"
                  value-format="YYYY-MM-DD"
                  style="width: 100%"
                  placeholder="YYYY-MM-DD"
                />
              </div>
              <div class="edit-field">
                <label>年费金额（元）</label>
                <el-input-number
                  v-model="editForm.fee_amount"
                  :min="0"
                  :precision="2"
                  :step="100"
                  :controls="false"
                  style="width: 100%"
                  placeholder="0.00"
                />
              </div>
              <div class="edit-field">
                <label>年费状态</label>
                <el-select v-model="editForm.fee_status" clearable placeholder="未设置">
                  <el-option label="待缴纳" value="待处理" />
                  <el-option label="已缴纳" value="已完成" />
                </el-select>
              </div>
              <div class="edit-field">
                <label>年费到期日</label>
                <el-date-picker
                  v-model="editForm.fee_due"
                  type="date"
                  value-format="YYYY-MM-DD"
                  style="width: 100%"
                  placeholder="YYYY-MM-DD"
                />
              </div>
              <div class="edit-field full">
                <label>备注</label>
                <el-input
                  v-model="editForm.note"
                  type="textarea"
                  :rows="3"
                  maxlength="500"
                  placeholder="保密要求、特殊期限或代理交接说明"
                />
              </div>
            </div>
          </template>
        </div>

        <div class="card">
          <div class="card-head">
            <div>
              <h2 class="card-title">关联材料</h2>
              <p class="card-subtitle">
                台账登记 {{ asset.documents.length }} 份{{ session.isAdmin ? "，支持上传、下载和删除" : "，可下载查看" }}
              </p>
            </div>
          </div>

          <!-- 上传区（仅管理员） -->
          <div v-if="session.isAdmin" class="upload-bar">
            <div class="upload-box" :class="{ dragging: dragActive }" role="button" tabindex="0"
              @click="fileInput?.click()" @keydown.enter.prevent="fileInput?.click()"
              @dragover.prevent="dragActive = true" @dragleave.prevent="dragActive = false"
              @drop.prevent="onDrop"
            >
              <span class="upload-icon">
                <AppIcon name="upload" :size="20" />
              </span>
              <div class="upload-text">
                <div class="upload-title">上传材料到「{{ uploadCategory }}」</div>
                <div class="upload-hint">点击选择，或拖拽文件到这里；单个不超过 50 MB</div>
              </div>
              <input ref="fileInput" type="file" multiple hidden :accept="acceptTypes" @change="onPick" />
            </div>
            <div class="upload-side">
              <label class="side-label">材料分类</label>
              <el-select v-model="uploadCategory" placeholder="选择分类">
                <el-option v-for="c in docCategories" :key="c" :label="c" :value="c" />
              </el-select>
            </div>
          </div>

          <ul v-if="pendingFiles.length" class="file-list">
            <li
              v-for="(item, index) in pendingFiles"
              :key="`${item.name}-${item.size}-${index}`"
              class="file-row"
            >
              <AppIcon name="doc" :size="15" class="file-icon" />
              <span class="file-name">{{ item.name }}</span>
              <span class="file-size">{{ formatSize(item.size) }}</span>
              <button
                class="btn btn-primary btn-small"
                type="button"
                :disabled="uploading"
                @click="uploadFiles([item])"
              >
                {{ uploading ? "上传中…" : "上传" }}
              </button>
              <button
                class="file-remove"
                type="button"
                title="移除"
                @click="removePending(index)"
              >
                <AppIcon name="close" :size="12" />
              </button>
            </li>
            <li class="file-row batch-row">
              <span class="muted small">共 {{ pendingFiles.length }} 个文件待上传</span>
              <div>
                <button class="btn btn-ghost btn-small" type="button" @click="pendingFiles = []">
                  清空
                </button>
                <button
                  class="btn btn-primary btn-small"
                  type="button"
                  :disabled="uploading"
                  @click="uploadFiles(pendingFiles)"
                >
                  {{ uploading ? "上传中…" : "全部上传" }}
                </button>
              </div>
            </li>
          </ul>

          <div class="doc-list" :class="{ 'has-upload': pendingFiles.length }">
            <div v-for="doc in asset.documents" :key="doc.id" class="doc-row">
              <span class="doc-name">
                <AppIcon name="doc" :size="15" />
                {{ doc.name }}
              </span>
              <span class="doc-meta">
                <span class="tag tag-gray">{{ doc.category }}</span>
                {{ doc.version }} · {{ formatSize(doc.size_bytes) }} ·
                {{ formatLocalDate(doc.created_at) }}
              </span>
              <span class="doc-actions">
                <button
                  class="act-btn"
                  type="button"
                  title="下载"
                  :disabled="downloadingId === doc.id"
                  @click="downloadHere(doc)"
                >
                  <AppIcon name="download" :size="14" />
                </button>
                <button
                  v-if="session.isAdmin"
                  class="act-btn danger"
                  type="button"
                  title="删除"
                  @click="deleteHere(doc)"
                >
                  <AppIcon name="trash" :size="14" />
                </button>
              </span>
            </div>
            <div v-if="!asset.documents.length" class="empty">暂未归档材料，请从上方上传</div>
          </div>
        </div>

        <div class="card">
          <div class="card-head">
            <div>
              <h2 class="card-title">沟通留痕</h2>
              <p class="card-subtitle">
                保存与代理机构、发明人等对接时的聊天记录与截图，共 {{ asset.communications.length }} 条，可长期追溯
              </p>
            </div>
            <button
              v-if="session.isAdmin"
              class="btn btn-ghost btn-small"
              type="button"
              @click="openCommDialog"
            >
              <AppIcon name="plus" :size="13" />
              新增留痕
            </button>
          </div>

          <div v-if="asset.communications.length" class="comm-list">
            <article v-for="log in asset.communications" :key="log.id" class="comm-item">
              <div class="comm-top">
                <span class="tag" :class="commTone(log.kind)">{{ log.kind }}</span>
                <span class="comm-date">{{ formatDate(log.happened_on) }}</span>
                <span v-if="log.contact" class="comm-contact">对接人：{{ log.contact }}</span>
                <span class="comm-spacer" />
                <button
                  v-if="session.isAdmin"
                  class="act-btn danger"
                  type="button"
                  title="删除留痕"
                  @click="deleteComm(log)"
                >
                  <AppIcon name="trash" :size="13" />
                </button>
              </div>
              <p v-if="log.summary" class="comm-summary">{{ log.summary }}</p>
              <p v-if="log.content" class="comm-content">{{ log.content }}</p>
              <div v-if="log.file_name" class="comm-file">
                <button
                  v-if="log.mime_type.startsWith('image/')"
                  class="comm-thumb"
                  type="button"
                  title="查看原图"
                  @click="openCommFile(log)"
                >
                  <img
                    :src="api.communicationFileUrl(asset.id, log.id)"
                    :alt="log.summary || '聊天截图'"
                  />
                </button>
                <a
                  v-else
                  class="comm-file-link"
                  :href="api.communicationFileUrl(asset.id, log.id)"
                  target="_blank"
                  rel="noopener"
                >
                  <AppIcon name="doc" :size="14" />
                  {{ log.file_name }} · {{ formatSize(log.size_bytes) }}
                </a>
              </div>
              <div class="comm-meta">
                {{ log.created_by || "—" }} 记录于 {{ formatDateTime(log.created_at) }}
              </div>
            </article>
          </div>
          <div v-else class="empty">
            暂无沟通留痕。保存聊天截图或聊天记录，后续对接和审计都能查到。
          </div>
        </div>

        <div class="card">
          <div class="card-head">
            <h2 class="card-title">最近进展</h2>
          </div>
          <div class="timeline">
            <div v-for="item in asset.activities" :key="item.id" class="timeline-item">
              <span class="timeline-dot" />
              <div class="timeline-body">
                <div class="timeline-head">
                  <div class="timeline-title">{{ item.title }}</div>
                  <div class="timeline-time">{{ formatDateTime(item.created_at) }}</div>
                </div>
                <div class="timeline-detail">{{ item.detail }}</div>
              </div>
            </div>
            <div v-if="!asset.activities.length" class="empty">暂无进展记录</div>
          </div>
        </div>
      </div>

      <div class="card next-card">
        <div class="card-head">
          <h2 class="card-title">下一办理事项</h2>
        </div>
        <h3 class="next-title">{{ asset.next_action.title }}</h3>
        <p class="next-label">下一截止日期</p>
        <p class="next-date" :class="{ urgent: isUrgent(asset.next_action.due_on) }">
          {{ formatDate(asset.next_action.due_on) }}
        </p>
        <div class="divider" />
        <div class="next-row">
          <span class="info-label">内部负责人</span>
          <span class="info-value">{{ asset.next_action.assignee || asset.owner || "待分配" }}</span>
        </div>
        <div class="next-row">
          <span class="info-label">对接代理</span>
          <span class="info-value">{{ asset.agency || "未委托" }}</span>
        </div>
        <router-link class="btn btn-soft next-btn" to="/reviews">
          前往待办复核
          <AppIcon name="arrow-right" :size="15" />
        </router-link>
      </div>
    </section>
  </div>

  <div v-else class="page">
    <div class="card empty-state">正在加载案件详情…</div>
  </div>

  <el-dialog
    v-model="commDialogVisible"
    title="新增沟通留痕"
    width="560px"
    :close-on-click-modal="false"
    append-to-body
  >
    <div class="comm-form">
      <div class="comm-form-row two">
        <label>
          <span>沟通渠道</span>
          <el-select v-model="commForm.kind" style="width: 100%">
            <el-option v-for="k in COMM_KINDS" :key="k" :label="k" :value="k" />
          </el-select>
        </label>
        <label>
          <span>沟通日期</span>
          <el-date-picker
            v-model="commForm.happened_on"
            type="date"
            value-format="YYYY-MM-DD"
            style="width: 100%"
            placeholder="选择日期"
          />
        </label>
      </div>
      <div class="comm-form-row">
        <label>
          <span>对接人</span>
          <el-input
            v-model="commForm.contact"
            placeholder="例如：中科专利商标 王工"
            maxlength="64"
          />
        </label>
      </div>
      <div class="comm-form-row">
        <label>
          <span>摘要</span>
          <el-input v-model="commForm.summary" placeholder="一句话说明沟通结论" maxlength="200" />
        </label>
      </div>
      <div class="comm-form-row">
        <label>
          <span>聊天记录 / 备注</span>
          <el-input
            v-model="commForm.content"
            type="textarea"
            :rows="4"
            placeholder="可直接粘贴聊天记录文字"
          />
        </label>
      </div>
      <div class="comm-form-row">
        <label>
          <span>截图或文件</span>
          <input
            class="comm-file-input"
            type="file"
            accept="image/*,.pdf,.txt,.doc,.docx"
            @change="onCommFile"
          />
          <span class="comm-form-hint">支持截图（PNG/JPG）、PDF、Word、文本，单个不超过 50 MB</span>
        </label>
      </div>
    </div>
    <template #footer>
      <span class="dialog-footer">
        <button class="btn btn-ghost" type="button" @click="commDialogVisible = false">取消</button>
        <button
          class="btn btn-primary"
          type="button"
          :disabled="commSaving"
          @click="saveComm"
        >
          {{ commSaving ? "保存中…" : "保存留痕" }}
        </button>
      </span>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, reactive, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { ElMessage, ElMessageBox } from "element-plus";
import AppIcon from "@/components/AppIcon.vue";
import StatusTag from "@/components/StatusTag.vue";
import { api } from "@/api/client";
import { useSettingsStore } from "@/stores/settings";
import { useSessionStore } from "@/stores/session";
import type { AssetDetail, CommunicationLog, StageFlowItem, TransitionAction } from "@/types/ip";
import {
  formatDate,
  formatDateTime,
  formatLocalDate,
  formatMoney,
  formatSize,
  isUrgent,
  localDateString,
  parseServerDateTime,
} from "@/utils/format";
import { setBreadcrumb } from "@/utils/breadcrumb";

const route = useRoute();
const router = useRouter();
const settingsStore = useSettingsStore();
const session = useSessionStore();
const asset = ref<AssetDetail | null>(null);
const editing = ref(false);
const saving = ref(false);
const companies = ["达利", "达峪", "誉依"];
const owners = ref(["Alex Morgan", "陈思远", "林悦", "周宁", "许知行", "沈嘉"]);
const agencies = ["知见", "九洲", "杭诚", "华进知识产权", "中科专利商标"];
const ipTypes = ["发明专利", "实用新型", "外观设计", "软件著作权"];
const docCategories = ["技术交底书", "申请文件", "附图", "对比文件", "官方通知", "代理委托书", "其他"];

const viewMode = ref<"card" | "timeline">("card");

// ---------------------------------------------------------------------------
// 流程节点：悬浮提示 + 点击详情
// ---------------------------------------------------------------------------
type FlowStep = StageFlowItem;

// ---------------------------------------------------------------------------
// 流程线路：抽象阶段(卡片) + 细节节点(流程)，几何与参考稿一致
// ---------------------------------------------------------------------------
type FlowNode = FlowStep & {
  key: string;
  x: number;
  top: number;
  tone: string;
  lane: number;
  note?: string;
  /** 当前环节的停留时长（含超期判断） */
  dwell?: { text: string; tone: string; tip: string };
};

// 参考稿固定几何：节点 x 坐标、泳道顶部、连线 y 坐标
const FLOW_X: number[][] = [
  [130, 360, 590, 820],
  [130, 310, 690, 900],
];
const LANE_TOP = [10, 145];
const LANE_LINE_Y = [17, 152];
// 两行之间的回折横段：压在「申请撰写」小标签(底 88.6)与条件节点(顶 113)之间的空档里
const CROSS_Y = 98;
// 条件事件（待答复）压在驳回回环上，与网关同一水平带
const COND_TOP = 113;
const COND_X = 560;

function chipTone(state: string): string {
  if (state === "已完成") return "ok";
  if (state === "当前环节") return "cur";
  return "none";
}

function nodeOffset(node: FlowStep): number {
  // 箭头端点与节点中心保持留白：普通圆点半径 7，当前节点含 4px 光圈和呼吸环（约 18），
  // 菱形视觉半径约 14.1；统一再留 5–6px 间隙，避免箭头抵住圆圈。
  if (node.kind === "gateway") return 20;
  return node.state === "当前环节" ? 24 : 12;
}

// 各节点的建议停留天数：超过即提示，超过两倍标红
const SLA_DAYS: Record<string, number> = {
  交底登记: 5,
  申请撰写: 14,
  材料审核: 5,
  申请提交: 3,
  已受理: 7,
  审查中: 30,
  审查结论: 10,
  授权: 7,
};

function elapsedDays(stamp: string): number | null {
  if (!stamp) return null;
  const date = parseServerDateTime(stamp);
  if (!date) return null;
  return Math.max(0, Math.floor((Date.now() - date.getTime()) / 86400000));
}

function latestActivityAt(): string {
  const list = asset.value?.activities ?? [];
  return list.reduce<string>((latest, item) => (item.created_at > latest ? item.created_at : latest), "");
}

function dwellOf(node: FlowStep): { text: string; tone: string; tip: string } | null {
  const sla = SLA_DAYS[node.name] ?? 7;
  const transition = stageTransitionOf(node.name);
  if (transition) {
    const days = elapsedDays(transition.created_at);
    if (days !== null) {
      const tone = days > sla * 2 ? "late" : days > sla ? "over" : "normal";
      const tip = `进入 ${formatLocalDate(transition.created_at)} · 建议停留 ${sla} 天${
        days > sla ? `，已超 ${days - sla} 天` : "，当前在正常区间"
      }`;
      return { text: `停留 ${days} 天`, tone, tip };
    }
  }
  // 没有进入该节点的流转记录时，用最近一次动作时间兜底（只做中性展示，不判超期）
  const latest = latestActivityAt();
  const days = latest ? elapsedDays(latest) : null;
  if (days === null) return null;
  return {
    text: `停留 ${days} 天`,
    tone: "normal",
    tip: `尚无进入该节点的流转记录，按最近一次动作 ${formatLocalDate(latest)} 估算`,
  };
}

const flowGeom = computed(() => {
  const all = asset.value?.stage_flow ?? [];
  const lanesIn = asset.value?.flow_lanes ?? [];
  const nodes: FlowNode[] = [];
  const lanes: { name: string; top: number }[] = [];

  lanesIn.forEach((lane, laneIndex) => {
    const baseTop = LANE_TOP[laneIndex] ?? 10 + laneIndex * 110;
    lanes.push({ name: lane.name, top: baseTop });
    const members = lane.nodes
      .map((name) => all.find((item) => item.name === name))
      .filter((item): item is FlowStep => Boolean(item));
    // 节点数与参考稿不同（如自定义模板）时退化为等距分布，避免节点重叠
    const reference = FLOW_X[laneIndex] ?? [];
    const xs =
      members.length <= reference.length
        ? reference.slice(0, members.length)
        : members.map((_, i) => 130 + ((900 - 130) * i) / Math.max(1, members.length - 1));
    members.forEach((node, i) => {
      const x = xs[i];
      const lineY = LANE_LINE_Y[laneIndex] ?? 17 + laneIndex * 110;
      const isGateway = node.kind === "gateway";
      // 当前环节的圆点更大（20px），上提 3px 让连线正好穿过圆心
      const tall = !isGateway && node.state === "当前环节";
      nodes.push({
        ...node,
        key: `${laneIndex}-${i}`,
        x,
        // 网关以连线为锚点，菱形中心与连线重合，箭头才会指向菱形
        top: isGateway ? lineY : baseTop - (tall ? 3 : 0),
        tone: flowTone(node.state),
        lane: laneIndex,
        dwell: node.state === "当前环节" ? dwellOf(node) ?? undefined : undefined,
      });
    });
  });

  const condition = asset.value?.flow_condition;
  const condX = COND_X;
  if (condition) {
    nodes.push({
      ...condition,
      key: "condition",
      x: condX,
      top: COND_TOP,
      tone: "",
      lane: 1,
      note: condition.hint ? (condition as FlowStep & { note?: string }).note : "",
    });
  }

  const main = nodes.filter((node) => node.key !== "condition");
  const laneOf = (index: number) => main.filter((node) => node.lane === index);
  const firstLane = laneOf(0);
  const secondLane = laneOf(1);

  let cross = "";
  let crossTone = "todo";
  let chipX = 700;
  let chipY = CROSS_Y - 10;
  if (firstLane.length && secondLane.length) {
    const from = firstLane[firstLane.length - 1];
    const to = secondLane[0];
    const x1 = from.x + 11;
    const x2 = to.x;
    // 回折弯 = 一个正半圆：半径固定为上下落差的一半，起止切线都是水平，接缝不会出现歪斜
    const TOP = LANE_LINE_Y[0];
    const BOT = CROSS_Y;
    const R = (BOT - TOP) / 2;
    const BULGE = 57; // 弯的最右端相对上一行节点中心的外扩量
    const cx = x1 + BULGE - R; // 半圆圆心横坐标（最右端 = cx + R）
    const y2 = LANE_LINE_Y[1];
    cross =
      `M${x1},${TOP} ` +
      `L${cx},${TOP} ` +
      `A${R},${R} 0 0 1 ${cx},${BOT} ` +
      `L${x2 + 12},${BOT} ` +
      `C${x2 - 28},${BOT} ${x2 - 28},${y2 - 7} ${x2 - 9},${y2}`;
    crossTone = to.state === "未开始" ? "todo" : "done";
    // 标签压住折返横段，靠弧线左侧，避开「审查结论」网关名称
    chipX = Math.round(cx - 56);
  }

  // 驳回回环：审查结论 —驳回→ 待答复 —复审→ 审查中。走两行之间的通道，不占额外高度
  let rejectIn = "";
  let rejectBack = "";
  let rejectLabelX = 0;
  let rejectLabelY = 0;
  const rejectDim = condition ? condition.state !== "待触发" : true;
  const gateway = secondLane.find((node) => node.kind === "gateway");
  const reviewNode = secondLane.find((node) => node.name === "审查中") ?? secondLane[1];
  const LOOP_Y = COND_TOP + 13;
  if (condition && gateway && reviewNode) {
    const L2 = LANE_LINE_Y[1];
    rejectIn =
      `M${gateway.x - 15},${L2 - 3} ` +
      `C${gateway.x - 30},${LOOP_Y + 6} ${condX + 52},${LOOP_Y} ${condX + 34},${LOOP_Y}`;
    rejectBack =
      `M${condX - 34},${LOOP_Y} ` +
      `L${reviewNode.x + 24},${LOOP_Y} ` +
      `C${reviewNode.x + 6},${LOOP_Y} ${reviewNode.x},${LOOP_Y + 6} ${reviewNode.x},${L2 - 9}`;
    rejectLabelX = Math.round((condX + gateway.x) / 2) + 4;
    rejectLabelY = LOOP_Y - 15;
  }

  return {
    nodes,
    lanes,
    cross,
    crossTone,
    chipX,
    chipY,
    condX,
    condY: COND_TOP + 26,
    rejectIn,
    rejectBack,
    rejectLabelX,
    rejectLabelY,
    rejectDim,
  };
});

const flowSegments = computed(() => {
  const nodes = flowGeom.value.nodes.filter((node) => node.key !== "condition");
  const segments: {
    key: string;
    x1: number;
    y1: number;
    x2: number;
    y2: number;
    tone: string;
  }[] = [];
  LANE_LINE_Y.forEach((y, laneIndex) => {
    const members = nodes.filter((node) => node.lane === laneIndex);
    members.forEach((node, i) => {
      const next = members[i + 1];
      if (!next) return;
      segments.push({
        key: `seg-${laneIndex}-${i}`,
        x1: node.x + nodeOffset(node),
        y1: y,
        x2: next.x - nodeOffset(next),
        y2: y,
        tone: node.state === "已完成" ? "done" : "todo",
      });
    });
  });
  return segments;
});

const nodePopRef = ref<HTMLElement | null>(null);
const nodeDetail = reactive({
  visible: false,
  x: 0,
  y: 0,
  title: "",
  badge: "",
  tone: "",
  note: "",
  rows: [] as { label: string; value: string }[],
  canAdvance: false,
  advanceHint: "",
});
const flowTip = reactive({
  visible: false,
  x: 0,
  y: 0,
  below: false,
  title: "",
  text: "",
});

function flowTone(state: string): string {
  if (state === "已完成") return "done";
  if (state === "当前环节") return "current";
  return "pending";
}

function stageTransitionOf(name: string) {
  const list = asset.value?.transitions ?? [];
  return list.find((item) => item.to_stage === name) ?? null;
}

function buildNodeDetail(step: FlowNode) {
  const flow = asset.value?.stage_flow ?? [];
  const idx = flow.findIndex((item) => item.index === step.index);
  const prev = idx > 0 ? flow[idx - 1].name : "—";
  const next = idx >= 0 && idx < flow.length - 1 ? flow[idx + 1].name : "—";
  const transition = stageTransitionOf(step.name);
  const wf = workflow.value;
  const rows: { label: string; value: string }[] = [
    { label: "阶段状态", value: step.state },
    { label: "阶段说明", value: step.hint || "—" },
    { label: "前置节点", value: prev },
    { label: "后置节点", value: next },
    { label: "流程模板", value: wf?.template_name || "系统默认流程" },
    { label: "负责人", value: asset.value?.owner || "待分配" },
  ];
  if (step.kind === "condition" && step.note) {
    rows.splice(1, 0, { label: "触发说明", value: `${step.state} · ${step.note}` });
  }
  if (transition) {
    rows.push({
      label: "最近变更",
      value: `${transition.action_label} · ${transition.operator || "未记录"} · ${formatDateTime(transition.created_at)}`,
    });
    if (transition.note) rows.push({ label: "变更说明", value: transition.note });
  }
  nodeDetail.title = step.name;
  nodeDetail.badge = step.state;
  nodeDetail.tone = flowTone(step.state);
  nodeDetail.rows = rows;
  nodeDetail.note =
    step.state === "当前环节" && wf?.next_stage
      ? `下一环节：${wf.next_stage}${wf.can_advance ? "" : "（当前不可推进）"}`
      : "";
  nodeDetail.canAdvance = step.state === "当前环节" && Boolean(wf?.can_advance);
  nodeDetail.advanceHint = !session.isAdmin ? "需管理员权限" : "";
}

function placePopover(trigger: HTMLElement) {
  const rect = trigger.getBoundingClientRect();
  const width = 320;
  const height = nodePopRef.value?.offsetHeight || 260;
  let left = rect.left + rect.width / 2 - width / 2;
  left = Math.max(12, Math.min(left, window.innerWidth - width - 12));
  let top = rect.bottom + 10;
  if (top + height > window.innerHeight - 12) {
    top = Math.max(12, rect.top - height - 10);
  }
  nodeDetail.x = left;
  nodeDetail.y = top;
}

async function openNode(step: FlowNode, event: Event) {
  const trigger = event.currentTarget as HTMLElement | null;
  if (!trigger) return;
  hideTip();
  if (nodeDetail.visible && nodeDetail.title === step.name) {
    closeNode();
    return;
  }
  buildNodeDetail(step);
  nodeDetail.visible = true;
  await nextTick();
  placePopover(trigger);
}

function closeNode() {
  nodeDetail.visible = false;
}

const advancing = ref(false);
const advanceDialog = reactive({
  visible: false,
  due_on: "",
  note: "",
  follow_up: "",
  contact: "",
});

function advanceFromNode() {
  const wf = workflow.value;
  const current = asset.value;
  if (!current || !wf?.can_advance || advancing.value || !session.isAdmin) return;
  advanceDialog.due_on = "";
  advanceDialog.note = "";
  advanceDialog.follow_up = "";
  advanceDialog.contact = "";
  advanceDialog.visible = true;
}

async function confirmAdvance() {
  const wf = workflow.value;
  const current = asset.value;
  if (!current || !wf?.can_advance || advancing.value) return;
  const target = wf.next_stage;
  advancing.value = true;
  try {
    const detail = await api.applyTransition(current.id, {
      action: "advance",
      target: "",
      operator: settingsStore.currentOperator || "工作台管理员",
      note: advanceDialog.note.trim(),
      due_on: advanceDialog.due_on || undefined,
      follow_up: advanceDialog.follow_up.trim(),
      contact: advanceDialog.contact.trim(),
    });
    asset.value = detail;
    advanceDialog.visible = false;
    closeNode();
    ElMessage.success(`已推进到「${target}」`);
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "推进失败");
  } finally {
    advancing.value = false;
  }
}

function showTip(step: FlowNode, event: Event) {
  const trigger = event.currentTarget as HTMLElement | null;
  if (!trigger || nodeDetail.visible) return;
  const rect = trigger.getBoundingClientRect();
  flowTip.title = step.name;
  flowTip.text =
    step.kind === "condition" && step.note ? `${step.state} · ${step.note}` : step.hint || step.state;
  flowTip.visible = true;
  flowTip.x = rect.left + rect.width / 2;
  flowTip.y = rect.top;
  flowTip.below = rect.top < 110;
}

function hideTip() {
  flowTip.visible = false;
}

function onKeydown(event: KeyboardEvent) {
  if (event.key === "Escape") {
    if (nodeDetail.visible) closeNode();
    hideTip();
  }
}

const editForm = reactive({
  name: "",
  ip_type: "",
  company: "",
  center: "",
  agency: "",
  owner: "",
  first_inventor: "",
  inventors: "",
  applicant: "",
  application_no: "",
  grant_no: "",
  rd_code: "",
  pledge_status: "否",
  filed_on: "" as string | null,
  granted_on: "" as string | null,
  due_on: "" as string | null,
  note: "",
  fee_due: null as string | null,
  fee_status: "",
  fee_amount: 0 as number | null,
});

/** 达利公司申请中心：编辑时必选，默认 AT */
const DARLI_CENTERS = ["AT", "GB", "KN"];
watch(
  () => editForm.company,
  (company) => {
    if (!editing.value) return;
    if (company === "达利") {
      if (!DARLI_CENTERS.includes(editForm.center)) editForm.center = "AT";
    } else if (DARLI_CENTERS.includes(editForm.center)) {
      editForm.center = "";
    }
  },
);

const uploadCategory = ref("技术交底书");

const MAX_FILE_BYTES = 50 * 1024 * 1024;
const acceptTypes = ".pdf,.doc,.docx,.png,.jpg,.jpeg,.zip";
const pendingFiles = ref<File[]>([]);
const fileInput = ref<HTMLInputElement | null>(null);
const dragActive = ref(false);
const uploading = ref(false);
const downloadingId = ref<number | null>(null);

const assetId = computed(() => Number(route.params.id));
const workflow = computed(() => asset.value?.workflow ?? null);
const teamNames = ref<string[]>([]);

async function load() {
  asset.value = null;
  try {
    const data = await api.asset(assetId.value);
    asset.value = data;
    // 面包屑用案件名代替「案件详情」，路径更可读
    setBreadcrumb([{ label: "专利案件", to: "/assets" }, { label: data.name }]);
    // 同步到编辑表单（阶段与法律状态不在此维护）
    Object.assign(editForm, {
      name: data.name,
      ip_type: data.ip_type,
      company: data.company,
      center: data.center,
      agency: data.agency,
      owner: data.owner,
      first_inventor: data.first_inventor,
      inventors: data.inventors,
      applicant: data.applicant,
      application_no: data.application_no,
      grant_no: data.grant_no,
      rd_code: data.rd_code,
      pledge_status: data.pledge_status,
      filed_on: data.filed_on,
      granted_on: data.granted_on,
      due_on: data.due_on,
      note: data.note,
      fee_due: data.fee_due ?? null,
      fee_status: data.fee_status || "",
      fee_amount: data.fee_amount ?? 0,
    });
    // 列表页点"编辑"按钮带过来的 ?edit=1，自动进入编辑态（只生效一次，随即清掉参数）
    if (route.query.edit === "1") {
      editing.value = true;
      router.replace({ path: route.path, query: {} });
    }
  } catch {
    asset.value = null;
  }
}

function toggleEdit() {
  if (!editing.value && asset.value) {
    Object.assign(editForm, {
      name: asset.value.name,
      ip_type: asset.value.ip_type,
      company: asset.value.company,
      center: asset.value.center,
      agency: asset.value.agency,
      owner: asset.value.owner,
      first_inventor: asset.value.first_inventor,
      inventors: asset.value.inventors,
      applicant: asset.value.applicant,
      application_no: asset.value.application_no,
      grant_no: asset.value.grant_no,
      rd_code: asset.value.rd_code,
      pledge_status: asset.value.pledge_status,
      filed_on: asset.value.filed_on,
      granted_on: asset.value.granted_on,
      due_on: asset.value.due_on,
      note: asset.value.note,
    });
  }
  editing.value = !editing.value;
}

async function saveAll() {
  if (!asset.value) return;
  if (!editForm.name.trim()) {
    ElMessage.warning("案件名称不能为空");
    return;
  }
  if (editForm.company === "达利" && !DARLI_CENTERS.includes(editForm.center)) {
    ElMessage.warning("达利公司必须选择申请中心（AT / GB / KN）");
    return;
  }
  saving.value = true;
  try {
    await api.updateAsset(asset.value.id, { ...editForm });
    ElMessage.success("案件信息已更新");
    editing.value = false;
    await load();
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "更新失败");
  } finally {
    saving.value = false;
  }
}

async function deleteAssetHere() {
  if (!asset.value) return;
  try {
    await ElMessageBox.confirm(
      `确认删除案件「${asset.value.name}」？该操作会同时删除全部关联材料和历史记录，且无法恢复。`,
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
  try {
    await api.deleteAsset(asset.value.id);
    ElMessage.success("案件已删除");
    router.push("/assets");
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "删除失败");
  }
}

function addPending(list: FileList | File[]) {
  for (const file of Array.from(list)) {
    if (file.size > MAX_FILE_BYTES) {
      ElMessage.warning(`「${file.name}」超过 50 MB，已跳过`);
      continue;
    }
    if (
      pendingFiles.value.some((item) => item.name === file.name && item.size === file.size)
    ) {
      continue;
    }
    pendingFiles.value.push(file);
  }
}

function onPick(event: Event) {
  const input = event.target as HTMLInputElement;
  if (input.files?.length) {
    addPending(input.files);
  }
  input.value = "";
}

function onDrop(event: DragEvent) {
  dragActive.value = false;
  if (event.dataTransfer?.files.length) {
    addPending(event.dataTransfer.files);
  }
}

function removePending(index: number) {
  pendingFiles.value.splice(index, 1);
}

async function uploadFiles(list: File[]) {
  if (!asset.value || !list.length) return;
  uploading.value = true;
  const cat = uploadCategory.value || "技术交底书";
  let uploaded = 0;
  try {
    for (const file of list) {
      try {
        await api.uploadDocument(asset.value.id, file, cat);
        uploaded += 1;
        const idx = pendingFiles.value.findIndex((f) => f === file);
        if (idx >= 0) pendingFiles.value.splice(idx, 1);
      } catch (error) {
        ElMessage.warning(
          `「${file.name}」上传失败：${error instanceof Error ? error.message : ""}`,
        );
      }
    }
    if (uploaded) {
      ElMessage.success(`${uploaded} 个文件已归档到「${cat}」`);
      await load();
    }
  } finally {
    uploading.value = false;
  }
}

async function downloadHere(doc: AssetDetail["documents"][number]) {
  if (!asset.value) return;
  downloadingId.value = doc.id;
  try {
    await api.downloadDocument(asset.value.id, doc.id);
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "下载失败");
  } finally {
    downloadingId.value = null;
  }
}

async function deleteHere(doc: AssetDetail["documents"][number]) {
  if (!asset.value) return;
  try {
    await ElMessageBox.confirm(`确认删除文件「${doc.name}」？`, "删除材料", {
      confirmButtonText: "删除",
      cancelButtonText: "取消",
      type: "warning",
    });
  } catch {
    return;
  }
  try {
    await api.deleteDocument(asset.value.id, doc.id);
    ElMessage.success("文件已删除");
    await load();
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "删除失败");
  }
}

// ---------- 沟通留痕 ----------
const COMM_KINDS = ["微信", "钉钉", "邮件", "电话", "其他"];
const commDialogVisible = ref(false);
const commSaving = ref(false);
const commFile = ref<File | null>(null);
const commForm = reactive({
  kind: "微信",
  contact: "",
  happened_on: localDateString(),
  summary: "",
  content: "",
});

function commTone(kind: string): string {
  if (kind === "微信") return "tag-green";
  if (kind === "钉钉") return "tag-blue";
  if (kind === "邮件") return "tag-violet";
  if (kind === "电话") return "tag-amber";
  return "tag-gray";
}

function openCommDialog() {
  Object.assign(commForm, {
    kind: "微信",
    contact: "",
    happened_on: localDateString(),
    summary: "",
    content: "",
  });
  commFile.value = null;
  commDialogVisible.value = true;
}

function onCommFile(event: Event) {
  const input = event.target as HTMLInputElement;
  commFile.value = input.files?.[0] ?? null;
}

async function saveComm() {
  if (!asset.value) return;
  if (!commForm.summary.trim() && !commForm.content.trim() && !commFile.value) {
    ElMessage.warning("请填写摘要、聊天记录，或上传截图");
    return;
  }
  commSaving.value = true;
  try {
    await api.createCommunication(
      asset.value.id,
      { ...commForm, created_by: session.displayName || "工作台管理员" },
      commFile.value,
    );
    ElMessage.success("沟通留痕已保存");
    commDialogVisible.value = false;
    await load();
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "保存失败");
  } finally {
    commSaving.value = false;
  }
}

async function deleteComm(log: CommunicationLog) {
  if (!asset.value) return;
  try {
    await ElMessageBox.confirm(
      `确认删除 ${formatDate(log.happened_on)} 的「${log.kind}」沟通留痕？`,
      "删除留痕",
      { confirmButtonText: "删除", cancelButtonText: "取消", type: "warning" },
    );
  } catch {
    return;
  }
  try {
    await api.deleteCommunication(asset.value.id, log.id);
    ElMessage.success("已删除");
    await load();
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "删除失败");
  }
}

function openCommFile(log: CommunicationLog) {
  if (!asset.value) return;
  window.open(api.communicationFileUrl(asset.value.id, log.id), "_blank", "noopener");
}

watch(assetId, load);
onMounted(async () => {
  window.addEventListener("keydown", onKeydown);
  void settingsStore.load();
  try {
    const team = await api.team();
    teamNames.value = team.members.map((member) => member.name).filter(Boolean);
    const names = [...new Set([...owners.value, ...teamNames.value])];
    if (names.length) owners.value = names;
  } catch {
    /* 团队接口失败时保留默认负责人列表 */
  }
  await load();
});

onUnmounted(() => {
  window.removeEventListener("keydown", onKeydown);
});
</script>

<style scoped>

.edit-locked {
  padding: 12px 14px;
  border: 1px dashed var(--line);
  border-radius: 10px;
  background: var(--surface-soft);
}

.edit-locked p {
  margin: 0;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  line-height: 1.7;
}

.back-link {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.back-link:hover {
  color: var(--primary);
}

.detail-head {
  align-items: center;
}

.dot-sep {
  margin: 0 8px;
  color: #c6c9c1;
}

.small {
  font-size: var(--fs-xs);
}


.stack {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.edit-row {
  display: flex;
  gap: 10px;
  margin-bottom: 16px;
}

.edit-row :deep(.el-select) {
  width: 180px;
}

.info-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 18px 20px;
}

.info-item {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.info-label {
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.info-value {
  color: var(--ink);
  font-size: var(--fs-sm);
  font-weight: 500;
}

.pledge {
  margin-left: 8px;
  padding: 2px 7px;
  font-size: var(--fs-xs);
}

.urgent {
  color: var(--red-ink);
}

.note {
  margin-top: 18px;
  padding: 12px 14px;
  border-radius: 10px;
  background: var(--surface-soft);
  color: var(--ink-2);
  font-size: var(--fs-xs);
  line-height: 1.6;
}

.doc-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.doc-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 14px;
  border-radius: 10px;
  background: var(--surface-soft);
  font-size: var(--fs-xs);
}

.doc-name {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  color: var(--ink);
  font-weight: 500;
}

.doc-meta {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.timeline {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.timeline-item {
  display: flex;
  gap: 12px;
}

.timeline-dot {
  flex: 0 0 7px;
  width: 7px;
  height: 7px;
  margin-top: 6px;
  border-radius: 50%;
  background: #b9c9b8;
}

.timeline-body {
  flex: 1 1 auto;
  min-width: 0;
}

.timeline-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
}

.timeline-title {
  font-size: var(--fs-xs);
  font-weight: 600;
}

.timeline-detail {
  margin-top: 4px;
  color: var(--ink-2);
  font-size: var(--fs-xs);
  line-height: 1.6;
}

.timeline-time {
  flex: 0 0 auto;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  white-space: nowrap;
}

.advance-form {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.advance-intro {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 0;
  padding: 10px 14px;
  border-radius: 10px;
  background: var(--surface-soft);
  color: var(--ink-2);
  font-size: var(--fs-sm);
}

.advance-field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.advance-field label {
  font-size: var(--fs-xs);
  font-weight: 600;
  color: var(--ink-2);
}

.advance-row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 14px;
}

.advance-operator {
  margin: 0;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.next-card {
  align-self: start;
}

.next-title {
  font-size: var(--fs-md);
  font-weight: 600;
}

.next-label {
  margin-top: 16px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.next-date {
  margin-top: 5px;
  font-size: var(--fs-base);
  font-weight: 600;
}

.next-row {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin-top: 14px;
}

.next-btn {
  width: 100%;
  margin-top: 20px;
}

.empty,
.empty-state {
  padding: 30px 0;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  text-align: center;
}

/* 视图切换 */
.view-toggle {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  padding: 3px;
  border-radius: 10px;
  background: var(--surface-soft);
  border: 1px solid var(--line);
}

/* 流程卡头部的状态摘要与入口 */
.flow-card .card-head {
  align-items: center;
}

.flow-summary {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 7px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.flow-summary-item {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

/* 8 段阶段进度条：整段宽度固定，当前段实心 */
.seg-bar {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  margin-right: 3px;
}

.seg-bar i {
  display: block;
  width: 11px;
  height: 6px;
  border-radius: 3px;
  background: #dde1d7;
}

.seg-bar i.done {
  background: #a3bc9f;
}

.seg-bar i.cur {
  background: var(--primary);
}

.flow-summary-sep {
  color: #c6c9c1;
}

/* 底部条：左图例 + 右入口 */
.flow-card {
  padding-bottom: 13px;
}

.flow-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px 18px;
  flex-wrap: wrap;
  margin-top: 10px;
  padding-top: 9px;
  border-top: 1px solid var(--line);
}

/* 与右侧「卡片 / 流程」切换器同宽同高 */
.flow-link {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  flex: 0 0 auto;
  min-width: 134px;
  height: 33px;
  padding: 0 12px;
  border: 1px solid #d3d6cc;
  border-radius: 10px;
  background: var(--surface);
  color: var(--ink-2);
  font-size: var(--fs-xs);
  font-weight: 600;
  white-space: nowrap;
  transition: border-color 0.16s, color 0.16s, background 0.16s;
}

.flow-link svg {
  transition: transform 0.16s ease;
}

.flow-link:hover {
  border-color: var(--primary);
  background: var(--primary-soft);
  color: var(--primary);
}

.flow-link:hover svg {
  transform: translateX(2px);
}

.toggle-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 5px 11px;
  border: 0;
  border-radius: 7px;
  background: transparent;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  font-weight: 500;
  cursor: pointer;
  transition: background 0.16s, color 0.16s;
}

.toggle-btn.active {
  background: var(--surface);
  color: var(--ink);
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.05);
}

/* 上传区（复用 createView 风格） */
.upload-box {
  display: flex;
  align-items: center;
  gap: 14px;
  height: 104px;
  padding: 18px 20px;
  border: 1px dashed #ccd3c5;
  border-radius: 12px;
  background: var(--surface-soft);
  color: var(--primary);
  cursor: pointer;
  transition: border-color 0.16s ease, background 0.16s ease;
  margin-bottom: 0;
  box-sizing: border-box;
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
  background: #fff;
}

.upload-title {
  color: var(--ink);
  font-size: var(--fs-sm);
  font-weight: 600;
}

.upload-hint {
  margin-top: 4px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  line-height: 1.5;
}

.file-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin: 0 0 14px;
  padding: 0;
  list-style: none;
}

.file-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 14px;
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

.batch-row {
  justify-content: space-between;
  padding: 8px 14px;
  border-style: dashed;
}

.batch-row > div {
  display: flex;
  gap: 8px;
}

.doc-list.has-upload {
  border-top: 1px dashed var(--line);
  padding-top: 14px;
}

/* doc-row 三列布局 */
.doc-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto auto;
  gap: 14px;
  align-items: center;
}

.doc-name {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  color: var(--ink);
  font-weight: 500;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.doc-meta {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  white-space: nowrap;
}

.doc-actions {
  display: inline-flex;
  gap: 4px;
  flex-shrink: 0;
}

.act-btn {
  display: grid;
  width: 30px;
  height: 30px;
  padding: 0;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: var(--surface);
  color: var(--ink-2);
  cursor: pointer;
  place-items: center;
  transition: all 0.16s;
}

.act-btn:hover:not(:disabled) {
  border-color: var(--primary);
  color: var(--primary);
  background: var(--primary-soft);
}

.act-btn.danger:hover:not(:disabled) {
  border-color: var(--red);
  color: var(--red-ink);
  background: var(--red);
}

.act-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.btn-small {
  padding: 5px 12px;
  border-width: 1.5px;
  border-radius: 8px;
  font-size: var(--fs-xs);
  font-weight: 600;
}

.muted.small {
  font-size: var(--fs-xs);
}

/* ===== 卡片头操作按钮组 ===== */
.card-actions {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.btn-danger-ghost {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 5px 12px;
  border: 1.5px solid rgba(180, 84, 74, 0.35);
  border-radius: 8px;
  background: var(--surface);
  color: #b4544a;
  font-size: var(--fs-xs);
  font-weight: 600;
  cursor: pointer;
  transition: background 0.16s, border-color 0.16s, color 0.16s;
}

.btn-danger-ghost:hover {
  background: rgba(180, 84, 74, 0.07);
  border-color: rgba(180, 84, 74, 0.6);
}

/* ===== 编辑表单 ===== */
.edit-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 14px 16px;
}

.edit-field {
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.edit-field.full {
  grid-column: 1 / -1;
}

.edit-field label {
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  font-weight: 500;
}

.edit-field :deep(.el-input),
.edit-field :deep(.el-select),
.edit-field :deep(.el-date-editor) {
  width: 100%;
}

/* ===== 上传区横向布局 ===== */
.upload-bar {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 180px;
  gap: 12px;
  margin-bottom: 14px;
  align-items: stretch;
}

.upload-side {
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 8px;
  height: 104px;
  padding: 18px 14px;
  border: 1px solid var(--line);
  border-radius: 12px;
  background: var(--surface);
  box-sizing: border-box;
}

.side-label {
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  font-weight: 500;
}

/* ===== 卡片视图：抽象阶段层（一行 4-5 个，含子步骤标签） ===== */
.stage-row {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 12px;
}

.stage-card {
  position: relative;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 4px;
  min-width: 0;
  min-height: 104px;
  padding: 10px 12px;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: #fff;
  text-align: left;
  transition: border-color 0.18s ease, box-shadow 0.18s ease, background 0.18s ease;
}

.stage-card:hover {
  border-color: #c9d6c6;
  box-shadow: 0 4px 14px -6px rgba(46, 91, 69, 0.16);
}

.stage-card.done {
  border-color: #dbe7d8;
  background: #f4f8f2;
}

.stage-card.current {
  border: 2px solid var(--primary);
  background: #f7faf5;
  box-shadow: 0 0 0 3px rgba(46, 91, 69, 0.07);
}

/* 未开始：整卡降饱和，与已完成/当前拉开层级 */
.stage-card.pending {
  background: #fbfcfa;
}

.stage-top {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
}

.stage-num {
  flex-shrink: 0;
  color: var(--primary);
  font-size: var(--fs-xs);
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}

.stage-card.pending .stage-num {
  color: var(--muted-strong);
}

.stage-name {
  min-width: 0;
  overflow: hidden;
  color: var(--ink);
  font-size: var(--fs-sm);
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.stage-card.pending .stage-name {
  color: var(--ink-2);
}

/* 状态标识：三种状态共用同一位置，卡片之间横向对齐 */
.stage-state {
  display: inline-flex;
  flex-shrink: 0;
  align-items: center;
  gap: 3px;
  margin-left: auto;
  font-size: var(--fs-xs);
  font-weight: 500;
  white-space: nowrap;
}

.stage-state.ok {
  color: var(--primary);
}

.stage-state.cur {
  padding: 0 7px;
  border-radius: 999px;
  background: var(--primary);
  color: #fff;
  font-weight: 600;
  line-height: 17px;
}

.stage-state.none {
  color: var(--muted-strong);
}

/* 结论行：辅助信息层级，不与卡片标题争抢视觉重量 */
.stage-main {
  overflow: hidden;
  color: var(--ink-2);
  font-size: var(--fs-xs);
  font-weight: 500;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.stage-chips {
  display: flex;
  flex-wrap: nowrap;
  gap: 10px;
  overflow: hidden;
}

.stage-chips .substep {
  flex-shrink: 0;
}

/* 子步骤：圆点承载状态，文字承载名称。
   注意类名用 .substep 而非 .chip —— theme.css 的全局 .chip 是胶囊按钮样式
   （height 28px / padding 0 11px / border），同名会静默继承导致标签变形。 */
.substep {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: var(--fs-xs);
  font-weight: 500;
  line-height: 1.5;
  white-space: nowrap;
}

.substep-dot {
  width: 6px;
  height: 6px;
  flex: none;
  border-radius: 50%;
}

.substep.ok {
  color: var(--primary);
}

.substep.ok .substep-dot {
  background: var(--primary);
  opacity: 0.5;
}

.substep.cur {
  color: var(--ink);
  font-weight: 600;
}

.substep.cur .substep-dot {
  background: var(--primary);
  box-shadow: 0 0 0 2px rgba(46, 91, 69, 0.2);
}

.substep.none {
  color: var(--muted-strong);
}

.substep.none .substep-dot {
  border: 1px solid #c5cbc2;
  background: transparent;
}

.stage-aux {
  overflow: hidden;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  font-variant-numeric: tabular-nums;
  text-overflow: ellipsis;
  white-space: nowrap;
}

/* ===== 流程视图：细节节点 + 折返曲线（固定 1100×200 画布） ===== */
.flow-scroll {
  overflow-x: auto;
  overflow-y: visible;
  padding-bottom: 2px;
  scrollbar-width: thin;
  scrollbar-color: #d8ddd2 transparent;
}

.flow-scroll::-webkit-scrollbar {
  height: 5px;
}

.flow-scroll::-webkit-scrollbar-track {
  background: transparent;
}

.flow-scroll::-webkit-scrollbar-thumb {
  border-radius: 3px;
  background: #d8ddd2;
}

.flow-scroll::-webkit-scrollbar-thumb:hover {
  background: #c4cbbc;
}

.flow-canvas {
  position: relative;
  width: 1040px;
  height: 206px;
  margin: 0 auto;
}

.flow-lines {
  position: absolute;
  top: 0;
  left: 0;
  width: 1040px;
  height: 206px;
  overflow: visible;
  pointer-events: none;
}

/* 泳道之间的传递通道：折返线走在里面 */
.lane-channel {
  fill: var(--surface-soft);
}

.flow-line {
  fill: none;
  stroke-width: 1.5;
}

.flow-line.done {
  stroke: var(--primary);
}

.flow-line.todo {
  stroke: #cfd9cb;
  stroke-dasharray: 5 4;
}

.flow-line.cross {
  stroke: #8aa791;
  stroke-dasharray: 5 4;
}

.flow-line.cross.todo {
  stroke: #c6d0c3;
}

/* 驳回回环：琥珀色虚线，未触发时整体淡出 */
.flow-line.reject {
  stroke: #c2996a;
  stroke-width: 1.25;
  stroke-dasharray: 4 3;
  transition: opacity 0.2s ease;
}

.flow-line.reject.dim {
  opacity: 0.4;
}

.reject-label {
  position: absolute;
  color: #96702f;
  font-size: var(--fs-2xs);
  font-weight: 600;
  line-height: 1.6;
  white-space: nowrap;
  transform: translateX(-50%);
  transition: opacity 0.2s ease;
}

.reject-label.dim {
  opacity: 0.45;
}

.lane-label {
  display: flex;
  align-items: center;
  gap: 7px;
  position: absolute;
  left: 0;
  width: 76px;
  height: 14px;
  color: var(--ink-2);
  font-size: var(--fs-xs);
  font-weight: 600;
  line-height: 14px;
  white-space: nowrap;
}

.lane-label::before {
  content: "";
  flex: 0 0 auto;
  width: 2px;
  height: 14px;
  border-radius: 2px;
  background: #cfdccb;
}

/* 节点：绝对值定位，横向按圆心居中 */
.fnode {
  position: absolute;
  display: flex;
  flex-direction: column;
  align-items: center;
  min-width: 88px;
  margin: 0;
  padding: 0;
  border: 0;
  background: transparent;
  transform: translateX(-50%);
  text-align: center;
  cursor: pointer;
}

.fnode-dot {
  position: relative;
  display: grid;
  place-items: center;
  width: 14px;
  height: 14px;
  border-radius: 50%;
  background: var(--primary);
  color: #fff;
  transition: transform 0.16s ease;
}

.fnode:hover .fnode-dot {
  transform: scale(1.08);
}

.fnode.pending .fnode-dot {
  border: 1.5px dashed #b9beb8;
  background: #fff;
}

.fnode-dot-in {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: #fff;
}

.fnode.current .fnode-dot {
  width: 20px;
  height: 20px;
  background: var(--primary);
  box-shadow: 0 0 0 4px var(--primary-soft);
}

.fnode.current .fnode-dot::after {
  content: "";
  position: absolute;
  inset: -8px;
  border: 1.5px solid rgba(46, 91, 69, 0.45);
  border-radius: 50%;
  opacity: 0.55;
  animation: fnode-halo 2.4s ease-in-out infinite;
}

@keyframes fnode-halo {
  0%,
  100% {
    transform: scale(0.92);
    opacity: 0.5;
  }
  50% {
    transform: scale(1.12);
    opacity: 0.15;
  }
}

.fnode-label {
  margin-top: 7px;
  color: var(--ink);
  font-size: var(--fs-xs);
  font-weight: 600;
  line-height: 1.3;
  white-space: nowrap;
}

.fnode.pending .fnode-label {
  color: var(--muted-strong);
}

.fnode.current .fnode-label {
  color: var(--primary);
}

.fnode-status {
  margin-top: 1px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  font-variant-numeric: tabular-nums;
  line-height: 1.4;
  white-space: nowrap;
}

.fnode.current .fnode-status {
  color: var(--primary);
  font-weight: 600;
}

/* 当前节点停留时长：正常为灰，超出建议停留转琥珀，超两倍转红 */
.dwell {
  display: inline-block;
  padding: 0 5px;
  border-radius: 6px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  font-weight: 600;
  line-height: 14px;
  white-space: nowrap;
}

.dwell.over {
  color: var(--beige-ink-strong);
  background: var(--beige);
}

.dwell.late {
  color: var(--red-ink);
  background: var(--red);
}

.cur-chip {
  display: inline-block;
  margin-left: 4px;
  padding: 0 5px;
  border-radius: 8px;
  background: var(--primary);
  color: #fff;
  font-size: var(--fs-2xs);
  font-weight: 600;
  font-style: normal;
  line-height: 15px;
  vertical-align: 1px;
}

.fnode-l2 {
  display: flex;
  gap: 4px;
  margin-top: 5px;
}

.l2-chip {
  padding: 0 6px;
  border-radius: 8px;
  background: var(--primary-soft);
  color: var(--primary);
  font-size: var(--fs-xs);
  font-weight: 500;
  line-height: 16px;
  white-space: nowrap;
}

/* 条件事件：琥珀虚线框 + 右上角标签 */
.fnode.condition {
  width: 64px;
  min-width: 0;
}

.cond-box {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: center;
  min-width: 64px;
  height: 26px;
  padding: 0 8px;
  border: 1.5px dashed #c9a679;
  border-radius: 6px;
  background: #fdfaf4;
}

.cond-label {
  color: #96702f;
  font-size: var(--fs-xs);
  font-weight: 600;
  white-space: nowrap;
}

.cond-tag {
  position: absolute;
  top: -8px;
  right: -10px;
  padding: 0 5px;
  border-radius: 6px;
  background: #c9a679;
  color: #fff;
  font-size: var(--fs-2xs);
  font-weight: 600;
  line-height: 14px;
  white-space: nowrap;
}

.cond-box.triggered {
  border-style: solid;
  border-color: #c2996a;
  background: #fbf0dd;
}

/* 判定网关：菱形整体压住连线，名称在上、判定在下 */
.fnode.gateway {
  width: 0;
  min-width: 0;
}

.fnode.gateway .gw-label {
  position: absolute;
  bottom: 21px;
  left: 50%;
  margin: 0;
  color: var(--ink);
  font-size: var(--fs-xs);
  font-weight: 600;
  line-height: 1.3;
  white-space: nowrap;
  transform: translateX(-50%);
}

.fnode.gateway .gw-diamond {
  position: absolute;
  top: -10px;
  left: 50%;
  display: grid;
  place-items: center;
  width: 20px;
  height: 20px;
  border: 1.5px solid var(--primary);
  background: #fff;
  color: var(--primary);
  transform: translateX(-50%) rotate(45deg);
}

.fnode.gateway .gw-mark {
  display: grid;
  place-items: center;
  transform: rotate(-45deg);
}

.gw-dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: currentColor;
}

.fnode.gateway .gw-result {
  position: absolute;
  top: 30px;
  left: 50%;
  margin: 0;
  color: var(--primary);
  font-size: var(--fs-xs);
  font-weight: 600;
  line-height: 1.4;
  white-space: nowrap;
  transform: translateX(-50%);
}

.fnode.pending.gateway .gw-diamond {
  border-color: #cfd9cb;
  border-style: dashed;
  background: #fff;
  color: #b8c2b5;
}

.fnode.pending .gw-label {
  color: var(--muted-strong);
}

.fnode.pending .gw-result {
  color: var(--muted-strong);
}

/* 折返线上的小标签 */
.cross-label {
  position: absolute;
  padding: 1px 8px;
  border: 1px solid #d8e4d6;
  border-radius: 9px;
  background: #fff;
  color: var(--primary);
  font-size: var(--fs-xs);
  font-weight: 500;
  line-height: 15px;
  white-space: nowrap;
  transform: translateX(-50%);
}

/* ===== 图例 ===== */
.flow-legend {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 14px;
  min-width: 0;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.lg-title {
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  font-weight: 600;
}

.lg-item {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  white-space: nowrap;
}

.lg-dot {
  display: inline-block;
  width: 10px;
  height: 10px;
  border-radius: 50%;
}

.lg-done {
  background: var(--primary);
}

.lg-current {
  background: #fff;
  border: 2px solid var(--primary);
  box-shadow: 0 0 0 2px var(--primary-soft);
}

.lg-pending {
  background: #fff;
  border: 1.5px dashed #b9beb8;
}

.lg-cond {
  border: 1.5px dashed #b9863a;
  border-radius: 3px;
  background: #fdf9f2;
}

.lg-gw {
  width: 9px;
  height: 9px;
  border: 1.5px solid var(--primary);
  border-radius: 0;
  background: var(--primary-soft);
  transform: rotate(45deg);
}

/* 驳回回环图例：一段带箭头的琥珀虚线 */
.lg-loop {
  position: relative;
  width: 16px;
  height: 2px;
  border-top: 1.5px dashed #c2996a;
}

.lg-loop::after {
  content: "";
  position: absolute;
  top: -3.5px;
  right: -1px;
  width: 0;
  height: 0;
  border: 3px solid transparent;
  border-left-color: #c2996a;
}

/* 卡片视图图例：用小卡片 + 小药丸，和阶段的真实外观一致 */
.lg-card {
  display: inline-block;
  width: 16px;
  height: 12px;
  border-radius: 3.5px;
}

.lg-card-done {
  background: #e6f0e1;
  border: 1px solid #bcd3b6;
}

.lg-card-cur {
  background: #f6faf3;
  border: 1.5px solid var(--primary);
}

.lg-card-todo {
  background: #fff;
  border: 1px solid #c9cfc4;
}

/* ===== 节点详情浮层 ===== */
.node-pop-backdrop {
  position: fixed;
  inset: 0;
  z-index: 2000;
  background: rgba(29, 33, 30, 0.14);
}

.node-pop {
  position: fixed;
  z-index: 2001;
  width: 320px;
  max-width: calc(100vw - 24px);
  max-height: calc(100vh - 24px);
  padding: 16px 18px;
  border: 1px solid var(--line);
  border-radius: 12px;
  background: var(--surface);
  box-shadow: 0 12px 40px rgba(29, 33, 30, 0.18);
  overflow: auto;
}

.np-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 12px;
}

.np-name {
  font-size: var(--fs-md);
  font-weight: 700;
}

.np-badge {
  display: inline-block;
  margin-top: 4px;
  padding: 1px 8px;
  border-radius: 8px;
  font-size: var(--fs-xs);
  font-weight: 600;
}

.np-badge.done {
  background: var(--primary-soft);
  color: var(--primary);
}

.np-badge.current {
  background: var(--primary);
  color: #fff;
}

.np-badge.pending {
  background: var(--gray);
  color: var(--gray-ink);
}

.np-close {
  display: grid;
  width: 24px;
  height: 24px;
  border: 0;
  border-radius: 6px;
  background: transparent;
  color: var(--muted-strong);
  cursor: pointer;
  place-items: center;
}

.np-close:hover {
  background: var(--surface-soft);
  color: var(--ink);
}

.np-grid {
  display: grid;
  grid-template-columns: 68px 1fr;
  gap: 8px 12px;
  font-size: var(--fs-xs);
  line-height: 1.5;
}

.np-key {
  color: var(--muted-strong);
}

.np-val {
  color: var(--ink-2);
  overflow-wrap: anywhere;
}

.np-note {
  margin-top: 12px;
  padding: 8px 10px;
  border: 1px solid #cde2ca;
  border-radius: 8px;
  background: var(--primary-soft);
  color: var(--primary);
  font-size: var(--fs-xs);
}

/* 弹层内直接推进 */
.np-actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-top: 12px;
  padding-top: 11px;
  border-top: 1px solid var(--line);
}

.np-hint {
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.np-btn {
  height: 30px;
  padding: 0 12px;
  border-radius: 8px;
  font-size: var(--fs-xs);
  font-weight: 600;
}

/* ===== 悬浮提示 ===== */
.flow-tip {
  position: fixed;
  z-index: 2002;
  max-width: 260px;
  padding: 7px 10px;
  border-radius: 8px;
  background: var(--ink);
  color: #fff;
  font-size: var(--fs-xs);
  line-height: 1.45;
  box-shadow: 0 6px 20px rgba(29, 33, 30, 0.22);
  pointer-events: none;
  transform: translate(-50%, calc(-100% - 10px));
}

.flow-tip.below {
  transform: translate(-50%, 10px);
}

.tip-line {
  display: block;
  font-weight: 600;
}

.tip-sub {
  display: block;
  margin-top: 2px;
  color: rgba(255, 255, 255, 0.78);
}

@media (max-width: 1240px) {
  .stage-row {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}

@media (max-width: 820px) {
  .stage-row {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 1100px) {

  .info-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .admin-summary {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .edit-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

/* ---------- 沟通留痕 ---------- */
.comm-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.comm-item {
  padding: 14px 16px;
  border: 1px solid var(--line);
  border-radius: 12px;
  background: var(--surface);
}

.comm-top {
  display: flex;
  align-items: center;
  gap: 10px;
}

.comm-date {
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
}

.comm-contact {
  color: var(--ink-2);
  font-size: var(--fs-xs);
}

.comm-spacer {
  flex: 1 1 auto;
}

.comm-summary {
  margin: 10px 0 0;
  color: var(--ink);
  font-size: var(--fs-sm);
  font-weight: 600;
}

.comm-content {
  margin: 8px 0 0;
  color: var(--ink-2);
  font-size: var(--fs-xs);
  line-height: 1.7;
  white-space: pre-wrap;
  word-break: break-word;
}

.comm-file {
  margin-top: 10px;
}

.comm-thumb {
  display: block;
  padding: 0;
  overflow: hidden;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: var(--surface-soft);
  cursor: zoom-in;
}

.comm-thumb img {
  display: block;
  max-width: 280px;
  max-height: 180px;
  object-fit: cover;
}

.comm-file-link {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: var(--primary);
  font-size: var(--fs-xs);
  text-decoration: none;
}

.comm-file-link:hover {
  text-decoration: underline;
}

.comm-meta {
  margin-top: 10px;
  color: var(--muted);
  font-size: var(--fs-2xs);
}

.comm-form {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.comm-form-row label {
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-size: var(--fs-xs);
  font-weight: 600;
}

.comm-form-row.two {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}

.comm-form-hint {
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
  font-weight: 400;
}

.comm-file-input {
  font-size: var(--fs-xs);
  font-weight: 400;
}

.dialog-footer {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}
</style>
