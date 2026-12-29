<template>
  <Transition name="page-swap" mode="out-in">
    <ProgressMapPanel
      v-if="asset && pageView === 'map'"
      key="progress-map"
      :asset="asset"
      :stage-options="mapStageOptions"
      :owners="owners"
      @back="closeProgressMap"
      @changed="load(true)"
    />
    <div v-else-if="asset" key="asset-detail" class="page">
      <div>
        <router-link class="back-link" :to="backLink.to">
          <AppIcon name="chevron-left" :size="14" />
          {{ backLink.label }}
        </router-link>
      </div>

      <section class="page-head detail-head">
        <div>
          <h1 class="page-title">{{ asset.name }}</h1>
          <p class="page-subtitle">
            <template v-if="session.canCaseField('case_no')">
              <span class="mono">{{ asset.case_no }}</span>
              <span class="dot-sep">/</span>
            </template>
            {{ asset.ip_type }}
          </p>
        </div>
        <button
          class="progress-map-entry"
          type="button"
          @click="openProgressMap"
        >
          <AppIcon name="route" :size="15" />
          进展地图
          <AppIcon name="arrow-right" :size="13" class="entry-arrow" />
        </button>
      </section>

      <section class="case-command-center" aria-label="案件工作台">
        <div class="case-command-main">
          <span class="command-eyebrow">案件工作台</span>
          <div class="command-status-line">
            <StatusTag :status="asset.stage" />
            <span class="command-status-arrow">·</span>
            <span class="command-legal-status">{{ asset.legal_status || "法律状态待补充" }}</span>
          </div>
          <p class="command-next">
            <span>下一步</span>
            <strong>{{ nextActionSummary }}</strong>
          </p>
        </div>
        <div class="case-command-facts">
          <div class="command-fact">
            <span>负责人</span>
            <strong>{{ asset.owner || "待分配" }}</strong>
          </div>
          <div class="command-fact">
            <span>最近期限</span>
            <strong :class="{ urgent: pendingDeadline?.overdue || (pendingDeadline?.days_left ?? 99) <= 3 }">
              {{ pendingDeadline ? formatDate(pendingDeadline.due_on) : "暂无未完成期限" }}
            </strong>
          </div>
          <div class="command-fact">
            <span>留痕</span>
            <strong>{{ asset.activities.length + asset.lifecycle_events.length }} 条记录</strong>
          </div>
        </div>
        <div class="case-command-actions">
          <button
            v-if="pendingDeadline && session.can('deadline_manage')"
            class="btn btn-primary btn-small"
            type="button"
            @click="openDeadlineHandle"
          >
            <AppIcon name="calendar" :size="13" />
            办理下一期限
          </button>
          <router-link class="btn btn-soft btn-small" :to="`/assets/${asset.id}/flow`">
            <AppIcon name="route" :size="13" />
            推进流程
          </router-link>
          <button
            v-if="session.can('asset_edit')"
            class="btn btn-ghost btn-small"
            type="button"
            @click="toggleEdit"
          >
            <AppIcon name="pencil" :size="13" />
            编辑资料
          </button>
        </div>
      </section>

      <nav class="case-detail-nav" aria-label="案件详情分区">
        <button type="button" class="case-detail-tab active" @click="scrollToSection('flow-card')">流程与状态</button>
        <button type="button" class="case-detail-tab" @click="scrollToSection('lifecycle-card')">生命周期账本</button>
        <button type="button" class="case-detail-tab" @click="scrollToSection('case-info-card')">案件资料</button>
        <button type="button" class="case-detail-tab" @click="scrollToSection('materials-card')">材料与沟通</button>
      </nav>

      <section v-if="asset.overdue" class="overdue-banner">
        <div class="overdue-text">
          <strong>该案件已逾期 {{ asset.overdue_days }} 天</strong>
          <span>
            原截止日期 {{ formatDate(asset.due_on) }}
            <template v-if="asset.overdue_action">
              · 上次处理：{{ asset.overdue_action
              }}<template v-if="asset.overdue_handled_by">
                （{{ asset.overdue_handled_by }}）</template
              ><template v-if="asset.overdue_note">
                · {{ asset.overdue_note }}</template
              >
            </template>
          </span>
        </div>
        <button
          v-if="session.can('workflow_ops')"
          class="btn btn-primary btn-small"
          type="button"
          @click="overdueOpen = true"
        >
          <AppIcon name="clock" :size="13" />
          逾期处理
        </button>
      </section>

      <section
        v-if="pendingDeadline"
        class="deadline-banner"
        :class="{ late: pendingDeadline.overdue }"
      >
        <div class="banner-text">
          <strong
            >{{ pendingDeadline.due_label }} ·
            {{ pendingDeadline.title }}</strong
          >
          <span>
            {{ pendingDeadline.kind }} · 截止
            {{ formatDate(pendingDeadline.due_on) }} · 负责人
            {{ asset.owner || "待分配" }}
            <template v-if="pendingDeadline.note">
              · {{ pendingDeadline.note }}</template
            >
          </span>
          <span class="banner-hint">下一步：办结、延期或指派跟进这条期限</span>
        </div>
        <div class="banner-actions">
          <button
            v-if="session.can('deadline_manage')"
            class="btn btn-primary btn-small"
            type="button"
            @click="openDeadlineHandle"
          >
            办理期限
          </button>
          <router-link
            class="btn btn-ghost btn-small"
            to="/deadlines?view=list"
          >
            期限清单
          </router-link>
        </div>
      </section>

      <section id="flow-card" class="card flow-card">
        <div class="card-head">
          <div>
            <h2 class="card-title">案件状态流程</h2>
            <p v-if="workflow" class="flow-summary">
              <span class="flow-summary-item">
                当前阶段 <StatusTag :status="workflow.current_stage" />
              </span>
              <span class="flow-summary-sep">·</span>
              <span class="flow-summary-item">
                法律状态
                <StatusTag :status="workflow.current_status || '待定'" />
              </span>
              <span class="flow-summary-sep">·</span>
              <span
                v-if="workflow.current_index !== null"
                class="flow-summary-item"
              >
                <span class="seg-bar" aria-hidden="true">
                  <i
                    v-for="(stage, i) in workflow.stages"
                    :key="stage"
                    :class="{
                      done: i < workflow.current_index,
                      cur: i === workflow.current_index,
                    }"
                  />
                </span>
                <span
                  >第 {{ workflow.current_index + 1 }} /
                  {{ workflow.stages.length }} 阶段</span
                >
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
                <AppIcon
                  v-if="group.state === '已完成'"
                  name="check"
                  :size="9"
                />
                {{ group.state === "当前环节" ? "当前" : group.state }}
              </span>
            </span>
            <span v-if="group.summary" class="stage-main">{{
              group.summary
            }}</span>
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
                {{ group.state === "已完成" ? "完成" : "更新" }}
                {{ group.date }}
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
              <rect
                class="lane-channel"
                x="0"
                y="90"
                width="1040"
                height="18"
                rx="9"
              />
              <line
                v-for="seg in flowSegments"
                :key="seg.key"
                class="flow-line"
                :class="seg.tone"
                :x1="seg.x1"
                :y1="seg.y1"
                :x2="seg.x2"
                :y2="seg.y2"
                :marker-end="
                  seg.tone === 'done'
                    ? 'url(#sfArrowDone)'
                    : 'url(#sfArrowTodo)'
                "
              />
              <path
                v-if="flowGeom.cross"
                class="flow-line cross"
                :class="flowGeom.crossTone"
                :d="flowGeom.cross"
                :marker-end="
                  flowGeom.crossTone === 'done'
                    ? 'url(#sfArrowDone)'
                    : 'url(#sfArrowTodo)'
                "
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
              :style="{
                left: `${flowGeom.rejectLabelX}px`,
                top: `${flowGeom.rejectLabelY}px`,
              }"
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
              :style="{
                left: `${flowGeom.chipX}px`,
                top: `${flowGeom.chipY}px`,
              }"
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
                <span
                  class="cond-box"
                  :class="{ triggered: isConditionTriggered(node.state) }"
                >
                  <span class="cond-label">{{ node.name }}</span>
                  <span class="cond-tag">{{
                    isConditionTriggered(node.state) ? "已触发" : "条件"
                  }}</span>
                </span>
              </template>
              <template v-else-if="node.kind === 'gateway'">
                <span class="gw-label">{{ node.name }}</span>
                <span class="gw-diamond">
                  <span class="gw-mark">
                    <AppIcon
                      v-if="node.state === '已完成'"
                      name="check"
                      :size="9"
                    />
                    <i v-else class="gw-dot" />
                  </span>
                </span>
                <span class="gw-result">判定：{{ node.result }}</span>
              </template>
              <template v-else>
                <span class="fnode-dot">
                  <AppIcon
                    v-if="node.state === '已完成'"
                    name="check"
                    :size="9"
                  />
                  <span
                    v-else-if="node.state === '当前环节'"
                    class="fnode-dot-in"
                  />
                </span>
                <span class="fnode-label">
                  {{ node.name
                  }}<i v-if="node.state === '当前环节'" class="cur-chip"
                    >当前</i
                  >
                </span>
                <span
                  v-if="node.state !== '当前环节' || node.date || node.dwell"
                  class="fnode-status"
                >
                  <template v-if="node.state === '当前环节'">
                    <span
                      v-if="node.dwell"
                      class="dwell"
                      :class="node.dwell.tone"
                      :title="node.dwell.tip"
                    >
                      {{ node.dwell.text }}
                    </span>
                    <template v-else>{{ node.date }}</template>
                  </template>
                  <template v-else
                    >{{ node.state
                    }}<template v-if="node.date">
                      · {{ node.date }}</template
                    ></template
                  >
                </span>
                <span v-if="node.chips && node.chips.length" class="fnode-l2">
                  <span v-for="chip in node.chips" :key="chip" class="l2-chip"
                    >{{ chip }} ✓</span
                  >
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
              <span class="lg-item"
                ><i class="lg-card lg-card-done" /><span>已完成阶段</span></span
              >
              <span class="lg-item"
                ><i class="lg-card lg-card-cur" /><span>当前环节</span></span
              >
              <span class="lg-item"
                ><i class="lg-card lg-card-todo" /><span>未开始</span></span
              >
            </template>
            <template v-else>
              <span class="lg-item"
                ><i class="lg-dot lg-done" /><span>已完成</span></span
              >
              <span class="lg-item"
                ><i class="lg-dot lg-current" /><span>当前</span></span
              >
              <span class="lg-item"
                ><i class="lg-dot lg-pending" /><span>未开始</span></span
              >
              <span class="lg-item"
                ><i class="lg-dot lg-cond" /><span>条件事件</span></span
              >
              <span class="lg-item"
                ><i class="lg-dot lg-gw" /><span>判定网关</span></span
              >
              <span class="lg-item"
                ><i class="lg-loop" /><span>驳回回环</span></span
              >
            </template>
          </div>
          <router-link
            v-if="session.can('workflow_ops')"
            class="flow-link"
            :to="`/assets/${asset.id}/flow`"
          >
            状态与流程操作
            <AppIcon name="arrow-right" :size="13" />
          </router-link>
        </div>
      </section>

      <!-- 生命周期事件账本：驳回 / 复审 / 恢复 / 终止的完整闭环 -->
      <section v-if="asset" id="lifecycle-card" class="card lifecycle-card">
        <div class="card-head">
          <div>
            <h2 class="card-title">生命周期事件</h2>
            <p class="card-subtitle">
              每个时间节点只追加、不覆盖；下方时间线是案件从申请到结案的完整账本。
            </p>
          </div>
          <span class="tag tag-beige">{{ asset.lifecycle_events.length }} 个节点</span>
        </div>

        <div
          class="lc-status"
          :class="{
            'is-rejected': asset.lifecycle_summary.is_rejected,
            'is-terminal': asset.lifecycle_summary.is_terminal,
          }"
        >
          <AppIcon name="info" :size="15" />
          <div>
            <strong>{{ asset.lifecycle_summary.headline }}</strong>
            <p>{{ asset.lifecycle_summary.hint }}</p>
          </div>
        </div>

        <div v-if="asset.lifecycle_actions.length" class="lc-actions">
          <div class="lc-actions-head">
            <span class="lc-actions-title">下一步可以做什么</span>
            <span v-if="!session.can('asset_edit')" class="lc-actions-tip">
              当前账号无「编辑案件」权限，仅可查看
            </span>
          </div>
          <div v-if="session.can('asset_edit')" class="lc-action-list">
            <button
              v-for="action in asset.lifecycle_actions"
              :key="action.key"
              type="button"
              class="lc-action-btn"
              :class="[action.tone, { recommended: action.recommended }]"
              :title="action.hint"
              @click="openLifecycleAction(action)"
            >
              <span class="lc-action-label">{{ action.label }}</span>
              <span
                v-if="action.to_status && action.to_status !== asset.legal_status"
                class="lc-action-to"
              >
                → {{ action.to_status }}
              </span>
              <AppIcon name="arrow-right" :size="12" />
            </button>
          </div>
        </div>

        <div class="lc-timeline">
          <div
            v-for="(event, index) in asset.lifecycle_events"
            :key="event.id"
            class="lc-event"
            :class="[
              event.event_type === 'correction'
                ? 'tone-info'
                : event.event_type === 'rejection' || event.event_type === 'review_upheld'
                  ? 'tone-danger'
                  : 'tone-default',
            ]"
          >
            <span class="lc-event-dot" :class="{ latest: index === 0 }" />
            <div class="lc-event-body">
              <div class="lc-event-top">
                <span class="lc-event-date">{{ lifecycleEventDate(event) }}</span>
                <span class="lc-event-label">{{ event.event_label }}</span>
                <span v-if="index === 0" class="lc-latest">最近</span>
                <span class="lc-event-source">{{ event.source_label }}</span>
              </div>
              <div
                v-if="event.to_status && event.to_status !== event.from_status"
                class="lc-event-meta"
              >
                法律状态 {{ event.from_status || "–" }} → {{ event.to_status }}
                <template v-if="event.to_stage">
                  · 阶段 {{ event.from_stage || "–" }} → {{ event.to_stage }}
                </template>
              </div>
              <div v-if="event.note" class="lc-event-note">{{ event.note }}</div>
              <div class="lc-event-foot">
                <span>操作人 {{ event.operator || "未记录" }}</span>
                <span>登记于 {{ formatDateTime(event.created_at) }}</span>
                <span class="lc-immutable">历史节点不可覆盖</span>
              </div>
            </div>
          </div>
          <div v-if="!asset.lifecycle_events.length" class="lc-empty">
            尚无生命周期事件。在编辑信息中登记驳回 / 终止日期，或使用上方处置动作后，时间线会自动生成。
          </div>
        </div>
      </section>

      <!-- 节点详情浮层 -->
      <Teleport to="body">
        <div
          v-if="nodeDetail.visible"
          class="node-pop-backdrop"
          @click="closeNode"
        />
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
              <div class="np-badge" :class="nodeDetail.tone">
                {{ nodeDetail.badge }}
              </div>
            </div>
            <button
              class="np-close"
              type="button"
              aria-label="关闭详情"
              @click="closeNode"
            >
              <AppIcon name="close" :size="14" />
            </button>
          </div>
          <div class="np-grid">
            <template v-for="row in nodeDetail.rows" :key="row.label">
              <div class="np-key">{{ row.label }}</div>
              <div class="np-val">{{ row.value }}</div>
            </template>
          </div>
          <div v-if="nodeDetail.note" class="np-note">
            {{ nodeDetail.note }}
          </div>
          <div
            v-if="nodeDetail.canAdvance && session.can('workflow_ops')"
            class="np-actions"
          >
            <span class="np-hint">{{
              nodeDetail.advanceHint || "变更将写入流转记录"
            }}</span>
            <button
              class="btn btn-primary np-btn"
              type="button"
              :disabled="advancing || Boolean(nodeDetail.advanceHint)"
              @click="advanceFromNode"
            >
              {{
                advancing
                  ? "推进中…"
                  : `推进到${workflow?.next_stage || "下一阶段"}`
              }}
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
            <label>法律状态（可修改）</label>
            <el-select
              v-model="advanceDialog.legal_status"
              filterable
              placeholder="默认带出建议值"
              style="width: 100%"
            >
              <el-option
                v-for="item in legalStatusOptions"
                :key="item"
                :label="item"
                :value="item"
              />
            </el-select>
            <p class="advance-field-hint">
              已与案件阶段解耦：默认为阶段建议值，可按官方公示口径修改
            </p>
          </div>
          <div class="advance-field">
            <label>下一截止日期</label>
            <el-date-picker
              v-model="advanceDialog.due_on"
              type="date"
              value-format="YYYY-MM-DD"
              placeholder="选填，推进后同步到案件"
              style="width: 100%"
            />
            <p class="advance-field-hint">
              留空则保持当前截止日期不变，也可稍后在「编辑信息 → 时间与流程进度」中调整
            </p>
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
              <el-input
                v-model="advanceDialog.follow_up"
                maxlength="64"
                placeholder="选填"
              />
            </div>
            <div class="advance-field">
              <label>对接人</label>
              <el-input
                v-model="advanceDialog.contact"
                maxlength="64"
                placeholder="选填"
              />
            </div>
          </div>
          <p class="advance-operator">
            操作人：<span :class="{ 'empty-dash': !settingsStore.currentOperator }">{{
              settingsStore.currentOperator || "–"
            }}</span>
          </p>
        </div>
        <template #footer>
          <button
            class="btn btn-ghost"
            type="button"
            @click="advanceDialog.visible = false"
          >
            取消
          </button>
          <button
            class="btn btn-primary"
            type="button"
            :disabled="advancing"
            @click="confirmAdvance"
          >
            {{ advancing ? "推进中…" : "确认推进" }}
          </button>
        </template>
      </el-dialog>

      <!-- 登记生命周期事件：把「填完日期之后做什么」做成可执行动作 -->
      <el-dialog
        v-model="lifecycleDialog.visible"
        :title="`登记 · ${lifecycleDialog.action?.label || '生命周期事件'}`"
        width="480px"
        append-to-body
        :close-on-click-modal="false"
      >
        <div class="lc-form">
          <p class="lc-form-hint">{{ lifecycleDialog.action?.hint }}</p>
          <div class="lc-form-field">
            <label>
              {{ lifecycleDialog.action?.date_label || "事件日期" }}
              <span class="required">*</span>
            </label>
            <el-date-picker
              v-model="lifecycleDialog.occurred_on"
              type="date"
              value-format="YYYY-MM-DD"
              placeholder="选择日期"
              style="width: 100%"
            />
          </div>
          <div v-if="lifecycleDialog.action?.allow_due" class="lc-form-field">
            <label>{{ lifecycleDialog.action.follow_up_title || "跟进截止日" }}</label>
            <el-date-picker
              v-model="lifecycleDialog.due_on"
              type="date"
              value-format="YYYY-MM-DD"
              placeholder="选填，登记后生成一条跟进期限"
              style="width: 100%"
            />
            <p class="lc-form-field-hint">填写后会在期限管理中生成提醒，形成可跟踪的待办。</p>
          </div>
          <div class="lc-form-field">
            <label>
              事件说明
              <span v-if="lifecycleDialog.action?.requires_note" class="required">*</span>
            </label>
            <el-input
              v-model="lifecycleDialog.note"
              type="textarea"
              :rows="3"
              maxlength="200"
              show-word-limit
              placeholder="例如：收到驳回通知书，拟在法定期限内提出复审请求"
            />
          </div>
          <p class="lc-form-operator">
            操作人：<span>{{ settingsStore.currentOperator || "–" }}</span>
          </p>
          <p class="lc-form-note">
            登记后将以新事件追加到时间线；此前的驳回通知日期等历史节点不会被覆盖或删除。
          </p>
        </div>
        <template #footer>
          <button class="btn btn-ghost" type="button" @click="lifecycleDialog.visible = false">
            取消
          </button>
          <button
            class="btn btn-primary"
            type="button"
            :disabled="lifecycleDialog.saving"
            @click="confirmLifecycleEvent"
          >
            {{ lifecycleDialog.saving ? "登记中…" : "确认登记" }}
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
          <div id="case-info-card" class="card info-card">
            <div class="card-head">
              <h2 class="card-title">案件信息与归属</h2>
              <div class="card-actions">
                <template v-if="editing">
                  <button
                    class="btn btn-ghost btn-small"
                    type="button"
                    @click="toggleEdit"
                  >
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
                  <button
                    v-if="session.can('asset_edit')"
                    class="btn btn-ghost btn-small"
                    type="button"
                    @click="toggleEdit"
                  >
                    <AppIcon name="pencil" :size="13" />
                    编辑信息
                  </button>
                  <button
                    v-if="session.can('asset_delete')"
                    class="btn btn-danger-ghost btn-small"
                    type="button"
                    @click="deleteAssetHere"
                  >
                    <AppIcon name="trash" :size="13" />
                    删除案件
                  </button>
                </template>
              </div>
            </div>

            <!-- 查看模式 -->
            <template v-if="!editing">
              <!-- 顶部要点条：编号 / 阶段 / 法律状态 -->
              <div class="case-banner">
                <div v-if="session.canCaseField('case_no')" class="banner-cell">
                  <span class="banner-label">案件编号</span>
                  <span class="banner-no">{{ asset.case_no }}</span>
                </div>
                <div class="banner-cell">
                  <span class="banner-label">案件阶段</span>
                  <span class="banner-value">
                    <StatusTag :status="asset.stage" />
                  </span>
                </div>
                <div class="banner-cell">
                  <span class="banner-label">法律状态</span>
                  <span class="banner-value">
                    {{ asset.legal_status }}
                    <span
                      v-if="asset.pledge_status === '是'"
                      class="tag tag-beige pledge"
                      >质押</span
                    >
                  </span>
                </div>
              </div>

              <h3 v-if="session.canCaseField('ip_type')" class="section-title">基本信息</h3>
              <div v-if="session.canCaseField('ip_type')" class="info-grid">
                <div v-if="session.canCaseField('ip_type')" class="info-item">
                  <span class="info-label">专利类型</span>
                  <span class="info-value">{{ asset.ip_type }}</span>
                </div>
                <div v-if="session.canCaseField('application_no')" class="info-item">
                  <span class="info-label">申请号 / 登记号</span>
                  <span class="info-value mono">{{
                    asset.application_no || asset.grant_no || "待补充"
                  }}</span>
                </div>
                <div v-if="session.canCaseField('rd_code')" class="info-item">
                  <span class="info-label">RD 编号</span>
                  <span
                    class="info-value mono"
                    :class="{ 'empty-dash': !asset.rd_code }"
                    >{{ asset.rd_code || "–" }}</span
                  >
                </div>
                <div v-if="session.canCaseField('filed_on')" class="info-item">
                  <span class="info-label">受理日期</span>
                  <span
                    class="info-value"
                    :class="{ 'empty-dash': !asset.filed_on }"
                    >{{ formatDate(asset.filed_on) }}</span
                  >
                </div>
                <div v-if="session.canCaseField('granted_on')" class="info-item">
                  <span class="info-label">授权日期</span>
                  <span
                    class="info-value"
                    :class="{ 'empty-dash': !asset.granted_on }"
                    >{{ formatDate(asset.granted_on) }}</span
                  >
                </div>
                <div
                  v-if="eventDateField === 'rejected_on' && session.canCaseField('rejected_on')"
                  class="info-item event-date-item"
                >
                  <span class="info-label">驳回通知日期</span>
                  <span
                    class="info-value"
                    :class="{ 'empty-dash': !asset.rejected_on, 'need-fill': !asset.rejected_on }"
                    >{{ formatDate(asset.rejected_on) }}</span
                  >
                </div>
                <div
                  v-if="eventDateField === 'terminated_on' && session.canCaseField('terminated_on')"
                  class="info-item event-date-item"
                >
                  <span class="info-label">终止 / 失效日期</span>
                  <span
                    class="info-value"
                    :class="{ 'empty-dash': !asset.terminated_on, 'need-fill': !asset.terminated_on }"
                    >{{ formatDate(asset.terminated_on) }}</span
                  >
                </div>
                <div v-if="session.canCaseField('pledge_status')" class="info-item">
                  <span class="info-label">是否质押</span>
                  <span class="info-value">{{ asset.pledge_status }}</span>
                </div>
              </div>

              <h3 v-if="session.canCaseField('company')" class="section-title">人员与组织归属</h3>
              <div v-if="session.canCaseField('company')" class="info-grid">
                <div v-if="session.canCaseField('company')" class="info-item">
                  <span class="info-label">所属公司</span>
                  <span
                    class="info-value"
                    :class="{ 'empty-dash': !asset.company }"
                    >{{ asset.company || "–" }}</span
                  >
                </div>
                <div v-if="session.canCaseField('center')" class="info-item">
                  <span class="info-label">申请中心</span>
                  <span
                    class="info-value"
                    :class="{ 'empty-dash': !asset.center }"
                    >{{ asset.center || "–" }}</span
                  >
                </div>
                <div v-if="session.canCaseField('owner')" class="info-item">
                  <span class="info-label">案件负责人</span>
                  <span class="info-value">{{ asset.owner || "待分配" }}</span>
                </div>
                <div v-if="session.canCaseField('applicant')" class="info-item">
                  <span class="info-label">申请人 / 申请单位</span>
                  <span
                    class="info-value"
                    :class="{ 'empty-dash': !asset.applicant }"
                    >{{ asset.applicant || "–" }}</span
                  >
                </div>
                <div v-if="session.canCaseField('agency')" class="info-item">
                  <span class="info-label">代理公司</span>
                  <span
                    class="info-value"
                    :class="{ 'empty-dash': !asset.agency }"
                    >{{ asset.agency || "–" }}</span
                  >
                </div>
                <div v-if="session.canCaseField('first_inventor')" class="info-item">
                  <span class="info-label">第一发明人</span>
                  <span
                    class="info-value"
                    :class="{
                      'empty-dash': !(inventorChips[0] || asset.first_inventor),
                    }"
                    >{{
                      asset.first_inventor || inventorChips[0] || "–"
                    }}</span
                  >
                </div>
              </div>
              <div v-if="session.canCaseField('inventors')" class="inventor-row">
                <span class="info-label"
                  >发明人 · {{ inventorChips.length }} 人</span
                >
                <div class="inventor-chips">
                  <span
                    v-for="(name, index) in inventorChips"
                    :key="`${name}-${index}`"
                    class="inventor-chip"
                    >{{ name }}</span
                  >
                </div>
              </div>

              <h3 v-if="session.canCaseField('stage')" class="section-title">时间与流程进度</h3>
              <div v-if="session.canCaseField('stage')" class="info-grid four-col">
                <div v-if="session.canCaseField('stage')" class="info-item">
                  <span class="info-label">案件阶段</span>
                  <span class="info-value">{{ asset.stage }}</span>
                </div>
                <div v-if="session.canCaseField('legal_status')" class="info-item">
                  <span class="info-label">法律状态</span>
                  <span class="info-value">{{ asset.legal_status }}</span>
                </div>
                <div v-if="session.canCaseField('due_on')" class="info-item">
                  <span class="info-label">下一截止日期</span>
                  <span
                    class="info-value"
                    :class="{
                      urgent:
                        isUrgent(asset.due_on) &&
                        asset.overdue_action !== '已处理',
                      'empty-dash': !asset.due_on,
                    }"
                  >
                    {{ formatDate(asset.due_on) }}
                  </span>
                </div>
                <div v-if="asset.overdue_action" class="info-item">
                  <span class="info-label">逾期处理</span>
                  <span class="info-value">
                    {{ asset.overdue_action
                    }}<template v-if="asset.overdue_handled_at">
                      · {{ formatDateTime(asset.overdue_handled_at) }}</template
                    ><template v-if="asset.overdue_handled_by">
                      · {{ asset.overdue_handled_by }}</template
                    ><template v-if="asset.overdue_note">
                      · {{ asset.overdue_note }}</template
                    >
                  </span>
                </div>
              </div>

              <h3 v-if="session.canCaseField('fee_amount')" class="section-title accent">年费信息</h3>
              <div v-if="session.canCaseField('fee_amount')" class="info-grid">
                <div v-if="session.canCaseField('fee_amount')" class="info-item">
                  <span class="info-label">年费金额</span>
                  <span class="info-value"
                    >¥{{ formatMoney(asset.fee_amount) }}</span
                  >
                </div>
                <div v-if="session.canCaseField('fee_status')" class="info-item">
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
                <div v-if="session.canCaseField('fee_due')" class="info-item">
                  <span class="info-label">年费到期日</span>
                  <span
                    class="info-value"
                    :class="{ 'empty-dash': !asset.fee_due }"
                    >{{ formatDate(asset.fee_due) }}</span
                  >
                </div>
              </div>

              <p v-if="asset.note && session.canCaseField('note')" class="note">备注：{{ asset.note }}</p>
            </template>

            <!-- 编辑模式：与新建案件复用同一套字段分组、顺序与生命周期交互 -->
            <template v-else>
              <AssetFormSections
                :form="editForm"
                mode="edit"
                :owners="owners"
                :can-field="canEditField"
                :is-masked="(key: string) => session.isCaseFieldMasked(key)"
                :show-materials="false"
                embedded
                @go-flow="goFlowSection"
              />
            </template>
          </div>

          <div id="materials-card" class="card">
            <div class="form-group-head">
              <span class="form-group-index">05</span>
              <div>
                <h2 class="form-group-title">关联材料</h2>
                <p class="form-group-hint">
                  有效文件 {{ asset.documents.length }} 份，均可下载查看{{
                    session.can("asset_edit") ? "；支持上传与删除" : ""
                  }}
                </p>
              </div>
            </div>

            <!-- 上传区（需编辑案件权限） -->
            <div v-if="session.can('asset_edit')" class="upload-bar">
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
                  <div class="upload-title">
                    上传材料到「{{ uploadCategory }}」
                  </div>
                  <div class="upload-hint">
                    点击选择，或拖拽文件到这里；单个不超过 50 MB
                  </div>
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
              <div class="upload-side">
                <label class="side-label">材料分类</label>
                <el-select v-model="uploadCategory" placeholder="选择分类">
                  <el-option
                    v-for="c in docCategories"
                    :key="c"
                    :label="c"
                    :value="c"
                  />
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
                <span class="muted small"
                  >共 {{ pendingFiles.length }} 个文件待上传</span
                >
                <div>
                  <button
                    class="btn btn-ghost btn-small"
                    type="button"
                    @click="pendingFiles = []"
                  >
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

            <div
              class="doc-list"
              :class="{ 'has-upload': pendingFiles.length }"
            >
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
                    v-if="session.can('asset_edit')"
                    class="act-btn danger"
                    type="button"
                    title="删除"
                    @click="deleteHere(doc)"
                  >
                    <AppIcon name="trash" :size="14" />
                  </button>
                </span>
              </div>
              <div v-if="!asset.documents.length" class="empty">
                暂未归档材料，请从上方上传
              </div>
            </div>
          </div>

          <div class="card">
            <div class="card-head">
              <h2 class="card-title">最近进展</h2>
            </div>
            <div class="progress-tabs" role="tablist" aria-label="进展分类">
              <button
                v-for="tab in ACTIVITY_TABS"
                :key="tab.value"
                type="button"
                role="tab"
                class="progress-tab"
                :class="{ active: activityTab === tab.value }"
                :aria-selected="activityTab === tab.value"
                @click="activityTab = tab.value"
              >
                {{ tab.label }}
              </button>
            </div>
            <div class="progress-timeline">
              <div
                v-for="item in filteredActivities"
                :key="item.id"
                class="progress-item"
              >
                <span class="progress-dot" aria-hidden="true" />
                <div class="progress-head">
                  <span class="progress-time">
                    {{ formatActivityStamp(item.created_at) }}
                  </span>
                  <span class="progress-title">
                    {{ item.title }}
                    <span v-if="item.operator" class="progress-operator">
                      {{ item.operator }}
                    </span>
                  </span>
                </div>
                <div v-if="item.detail" class="progress-desc">
                  {{ displayDetail(item.detail, item.operator) }}
                </div>
              </div>
              <div v-if="!filteredActivities.length" class="empty">
                {{ activityTab ? "该分类下暂无记录" : "暂无进展记录" }}
              </div>
            </div>
          </div>
        </div>

        <div class="stack side-stack">
          <div class="card next-card">
            <div class="card-head">
              <h2 class="card-title">当前待办/期限</h2>
              <button
                v-if="session.can('deadline_manage')"
                class="btn btn-ghost btn-small"
                type="button"
                @click="openDeadlineCreate"
              >
                <AppIcon name="plus" :size="13" />
                新增期限
              </button>
            </div>
            <h3 class="next-title">{{ asset.next_action.title }}</h3>
            <p class="next-label">截止日期</p>
            <p
              class="next-date"
              :class="{
                urgent: isUrgent(asset.next_action.due_on),
                'empty-dash': !asset.next_action.due_on,
              }"
            >
              {{ formatDate(asset.next_action.due_on) }}
            </p>
            <div class="divider" />
            <div class="next-row">
              <span class="info-label">内部负责人</span>
              <span class="info-value">{{
                asset.next_action.assignee || asset.owner || "待分配"
              }}</span>
            </div>
            <div class="next-row">
              <span class="info-label">对接代理</span>
              <span class="info-value">{{ asset.agency || "未委托" }}</span>
            </div>
            <button
              v-if="pendingDeadline && session.can('deadline_manage')"
              class="btn btn-soft next-btn"
              type="button"
              @click="openDeadlineHandle"
            >
              立即办理
              <AppIcon name="arrow-right" :size="15" />
            </button>
          </div>

          <div class="card comm-card">
            <div class="card-head">
              <div>
                <h2 class="card-title">沟通留痕</h2>
                <p class="card-subtitle">
                  保存与代理机构、发明人等对接时的聊天记录与截图，共
                  {{ asset.communications.length }} 条。
                </p>
              </div>
              <button
                v-if="session.can('asset_edit')"
                class="btn btn-ghost btn-small"
                type="button"
                @click="openCommDialog"
              >
                <AppIcon name="plus" :size="13" />
                新增留痕
              </button>
            </div>

            <div v-if="asset.communications.length" class="comm-list">
              <article
                v-for="log in asset.communications"
                :key="log.id"
                class="comm-item"
              >
                <div class="comm-top">
                  <span class="tag" :class="commTone(log.kind)">{{
                    log.kind
                  }}</span>
                  <span class="comm-date">{{
                    formatDate(log.happened_on)
                  }}</span>
                  <span v-if="log.contact" class="comm-contact"
                    >对接人：{{ log.contact }}</span
                  >
                  <span class="comm-spacer" />
                  <button
                    v-if="session.can('asset_edit')"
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
                  <span :class="{ 'empty-dash': !log.created_by }">{{
                    log.created_by || "–"
                  }}</span>
                  记录于 {{ formatDateTime(log.created_at) }}
                </div>
              </article>
            </div>
            <div v-else class="empty">
              暂无沟通留痕。保存聊天截图或聊天记录。
            </div>
          </div>
        </div>
      </section>
    </div>

    <div v-else key="asset-loading" class="page">
      <div class="card empty-state">正在加载案件详情…</div>
    </div>
  </Transition>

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
          <el-input
            v-model="commForm.summary"
            placeholder="一句话说明沟通结论"
            maxlength="200"
          />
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
          <span class="comm-form-hint"
            >支持截图（PNG/JPG）、PDF、Word、文本，单个不超过 50 MB</span
          >
        </label>
      </div>
    </div>
    <template #footer>
      <span class="dialog-footer">
        <button
          class="btn btn-ghost"
          type="button"
          @click="commDialogVisible = false"
        >
          取消
        </button>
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

  <AssetOverdueDialog
    :model-value="overdueOpen"
    :asset="asset"
    :owners="owners"
    @close="overdueOpen = false"
    @submitted="onOverdueSubmitted"
  />

  <DeadlineHandleDialog
    :model-value="handleOpen"
    :item="handleItem"
    :owners="owners"
    @close="handleOpen = false"
    @submitted="onDeadlineHandled"
  />

  <!-- 页内新增期限：锁定当前案件，保存后详情与期限管理同步可见 -->
  <DeadlineFormDialog
    v-model="deadlineCreateOpen"
    :preset-asset="deadlinePreset"
    @saved="onDeadlineCreated"
  />
</template>

<script setup lang="ts">
import {
  computed,
  nextTick,
  onMounted,
  onUnmounted,
  reactive,
  ref,
  watch,
} from "vue";
import { useRoute, useRouter } from "vue-router";
import { ElMessage, ElMessageBox } from "element-plus";
import AppIcon from "@/components/AppIcon.vue";
import AssetFormSections from "@/components/AssetFormSections.vue";
import AssetOverdueDialog from "@/components/AssetOverdueDialog.vue";
import DeadlineHandleDialog from "@/components/DeadlineHandleDialog.vue";
import DeadlineFormDialog from "@/components/DeadlineFormDialog.vue";
import ProgressMapPanel from "@/components/ProgressMapPanel.vue";
import StatusTag from "@/components/StatusTag.vue";
import { api } from "@/api/client";
import { useSettingsStore } from "@/stores/settings";
import { useSessionStore } from "@/stores/session";
import type {
  ActivityCategory,
  AssetDetail,
  CommunicationLog,
  DeadlineHandleItem,
  LifecycleAction,
  LifecycleEvent,
  StageFlowItem,
  TransitionAction,
} from "@/types/ip";
import {
  formatDate,
  formatDateTime,
  formatLocalDate,
  formatMoney,
  formatSize,
  isUrgent,
  localDateString,
  parseServerDateTime,
  splitInventors,
} from "@/utils/format";
import { validateAssetForm } from "@/utils/assetForm";
import { setCurrentLabel, useBackLink } from "@/utils/breadcrumb";
import { lifecycleDateField } from "@/utils/lifecycle";

const route = useRoute();
const router = useRouter();
// 「返回」沿访问路径原路返回；直接打开详情（无来路）时兜底回案件列表
const backLink = useBackLink({ label: "返回案件列表", to: "/assets" });
const settingsStore = useSettingsStore();
const session = useSessionStore();
const asset = ref<AssetDetail | null>(null);
const editing = ref(false);
const saving = ref(false);
const overdueOpen = ref(false);
const handleOpen = ref(false);
const handleItem = ref<DeadlineHandleItem | null>(null);
// 详情页的「下一步」：找出最紧急的未完成期限（已逾期 / 今天到期 / 7 天内）
const pendingDeadline = computed(() => {
  const list = asset.value?.deadlines ?? [];
  return (
    list.find(
      (item) =>
        item.status !== "已完成" &&
        item.days_left !== null &&
        item.days_left <= 7,
    ) ?? null
  );
});

const nextActionSummary = computed(() => {
  if (pendingDeadline.value) {
    return `${pendingDeadline.value.title} · ${pendingDeadline.value.due_label}`;
  }
  return asset.value?.next_action?.title || "补充案件资料并确认下一阶段";
});

function scrollToSection(id: string) {
  const el = document.getElementById(id);
  if (!el) return;
  el.scrollIntoView({ behavior: "smooth", block: "start" });
}

function openDeadlineHandle() {
  const item = pendingDeadline.value;
  if (!item || !asset.value) return;
  handleItem.value = {
    ...item,
    asset_name: asset.value.name,
    case_no: asset.value.case_no,
    owner: asset.value.owner,
    overdue_days: item.overdue ? Math.abs(item.days_left ?? 0) : 0,
  };
  handleOpen.value = true;
}

async function onDeadlineHandled() {
  handleOpen.value = false;
  handleItem.value = null;
  await load(true);
}
// 公司 / 二级公司 / 代理机构均由系统设置中的字段字典驱动
function centersOf(company: string): string[] {
  return settingsStore.companyChildren[company] ?? [];
}
const owners = ref(["Alex Morgan", "陈思远", "林悦", "周宁", "许知行", "沈嘉"]);
const docCategories = [
  "技术交底书",
  "申请文件",
  "附图",
  "对比文件",
  "官方通知",
  "证书",
  "代理委托书",
  "其他",
];

const viewMode = ref<"card" | "timeline">("card");

// ---------------------------------------------------------------------------
// 最近进展：分类 Tab（复用系统动态分类）+ 垂直时间线
// ---------------------------------------------------------------------------
type ActivityTabValue = "" | ActivityCategory;

const ACTIVITY_TABS: { label: string; value: ActivityTabValue }[] = [
  { label: "全部记录", value: "" },
  { label: "阶段流转", value: "流程" },
  { label: "期限办理", value: "期限" },
  { label: "任务待办", value: "待办" },
  { label: "案件信息", value: "案件" },
];

const activityTab = ref<ActivityTabValue>("");

const filteredActivities = computed<AssetDetail["activities"]>(() => {
  const list = asset.value?.activities ?? [];
  if (!activityTab.value) return list;
  return list.filter((item) => item.category === activityTab.value);
});

/** 操作人已单独展示，旧记录写在 detail 里的「操作人：X」段不再重复显示。 */
function displayDetail(detail: string, operator: string): string {
  if (!operator) return detail;
  return detail.replace(/[；;]?\s*操作人：[^；;]*/, "").trim();
}

/** 时间线时间戳：「MM-DD HH:mm」（当年之外补年份由悬浮 title 承担）。 */
function formatActivityStamp(value?: string | null): string {
  const date = parseServerDateTime(value);
  if (!date) return "–";
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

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

// 条件节点（待答复）：当前环节 / 已触发 都视为已触发
function isConditionTriggered(state: string | undefined): boolean {
  return state === "当前环节" || state === "已触发";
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
  审查与答复: 30,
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
  return list.reduce<string>(
    (latest, item) => (item.created_at > latest ? item.created_at : latest),
    "",
  );
}

function dwellOf(
  node: FlowStep,
): { text: string; tone: string; tip: string } | null {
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
        : members.map(
            (_, i) => 130 + ((900 - 130) * i) / Math.max(1, members.length - 1),
          );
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
        dwell:
          node.state === "当前环节" ? (dwellOf(node) ?? undefined) : undefined,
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
      note: condition.hint
        ? (condition as FlowStep & { note?: string }).note
        : "",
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

  // 驳回回环：审查结论 —驳回→ 待答复 —复审→ 审查与答复。走两行之间的通道，不占额外高度
  let rejectIn = "";
  let rejectBack = "";
  let rejectLabelX = 0;
  let rejectLabelY = 0;
  const rejectDim = condition ? !isConditionTriggered(condition.state) : true;
  const gateway = secondLane.find((node) => node.kind === "gateway");
  const reviewNode =
    secondLane.find((node) => node.name === "审查与答复") ?? secondLane[1];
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
  const prev = idx > 0 ? flow[idx - 1].name : "–";
  const next = idx >= 0 && idx < flow.length - 1 ? flow[idx + 1].name : "–";
  const transition = stageTransitionOf(step.name);
  const wf = workflow.value;
  const rows: { label: string; value: string }[] = [
    { label: "阶段状态", value: step.state },
    { label: "阶段说明", value: step.hint || "–" },
    { label: "前置节点", value: prev },
    { label: "后置节点", value: next },
    { label: "流程模板", value: wf?.template_name || "系统默认流程" },
    { label: "负责人", value: asset.value?.owner || "待分配" },
  ];
  if (step.kind === "condition" && step.note) {
    rows.splice(1, 0, {
      label: "触发说明",
      value: `${step.state} · ${step.note}`,
    });
  }
  if (transition) {
    rows.push({
      label: "最近变更",
      value: `${transition.action_label} · ${transition.operator || "未记录"} · ${formatDateTime(transition.created_at)}`,
    });
    if (transition.note)
      rows.push({ label: "变更说明", value: transition.note });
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
  nodeDetail.advanceHint = !session.can("workflow_ops") ? "无流程推进权限" : "";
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
  legal_status: "",
  due_on: "",
  note: "",
  follow_up: "",
  contact: "",
});

function advanceFromNode() {
  const wf = workflow.value;
  const current = asset.value;
  if (!current || !wf?.can_advance || advancing.value || !session.can("workflow_ops"))
    return;
  // 法律状态默认带出目标阶段的建议值，可单独修改（与阶段解耦）
  advanceDialog.legal_status = wf.next_legal_suggestion || "";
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
      legal_status: advanceDialog.legal_status || undefined,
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

// 生命周期事件处置：填完驳回日期后，从这里继续走复审 / 恢复 / 结案
const lifecycleDialog = reactive({
  visible: false,
  action: null as LifecycleAction | null,
  occurred_on: "",
  due_on: "",
  note: "",
  saving: false,
});

function openLifecycleAction(action: LifecycleAction) {
  if (!session.can("asset_edit")) return;
  Object.assign(lifecycleDialog, {
    visible: true,
    action,
    occurred_on: "",
    due_on: "",
    note: "",
  });
}

async function confirmLifecycleEvent() {
  const action = lifecycleDialog.action;
  const current = asset.value;
  if (!action || !current || lifecycleDialog.saving) return;
  if (!lifecycleDialog.occurred_on) {
    ElMessage.warning(`请选择${action.date_label}`);
    return;
  }
  if (action.requires_note && !lifecycleDialog.note.trim()) {
    ElMessage.warning("请填写事件说明");
    return;
  }
  lifecycleDialog.saving = true;
  try {
    await api.createLifecycleEvent(current.id, {
      event_type: action.key,
      occurred_on: lifecycleDialog.occurred_on,
      note: lifecycleDialog.note.trim() || undefined,
      due_on: lifecycleDialog.due_on || undefined,
    });
    lifecycleDialog.visible = false;
    ElMessage.success(`已登记「${action.label}」，历史节点保留`);
    // silent 重载保留滚动位置，时间线与下一步动作同步刷新
    await load(true);
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "登记失败");
  } finally {
    lifecycleDialog.saving = false;
  }
}

/** 事件日期沿用案件字段权限：隐藏 / 脱敏时只显示年份，不泄露完整日期 */
function lifecycleEventDate(event: LifecycleEvent): string {
  if (!event.occurred_on) return "–";
  const key = event.date_field;
  if (key && (!session.canCaseField(key) || session.isCaseFieldMasked(key))) {
    return `${event.occurred_on.slice(0, 4)}-**-**`;
  }
  return event.occurred_on;
}

function showTip(step: FlowNode, event: Event) {
  const trigger = event.currentTarget as HTMLElement | null;
  if (!trigger || nodeDetail.visible) return;
  const rect = trigger.getBoundingClientRect();
  flowTip.title = step.name;
  flowTip.text =
    step.kind === "condition" && step.note
      ? `${step.state} · ${step.note}`
      : step.hint || step.state;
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
  case_no: "",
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
  rejected_on: "" as string | null,
  terminated_on: "" as string | null,
  fee_due: null as string | null,
  fee_status: "",
  fee_amount: 0 as number | null,
  stage: "",
  legal_status: "",
  template_id: null as number | null,
  due_on: "" as string | null,
  note: "",
});

// 状态驱动的事件日期：编辑态随法律状态即时切换，展示态按已保存状态显示
const activeLegalStatus = computed(() =>
  editing.value ? editForm.legal_status : (asset.value?.legal_status ?? ""),
);
const eventDateField = computed(() =>
  lifecycleDateField(activeLegalStatus.value, settingsStore.settings?.lifecycle_date_rules),
);
const eventDateValue = computed(() =>
  eventDateField.value === "rejected_on" ? editForm.rejected_on : editForm.terminated_on,
);
/** 编辑态字段可见性：隐藏或脱敏字段不渲染、不写回 */
function canEditField(key: string): boolean {
  return session.canCaseField(key) && !session.isCaseFieldMasked(key);
}

/** 有二级公司的公司在编辑时必选申请中心，默认取第一项 */
watch(
  [() => editForm.company, () => settingsStore.settings, editing],
  ([company, , isEditing]) => {
    if (!isEditing) return;
    const children = centersOf(company);
    if (children.length) {
      if (!children.includes(editForm.center)) editForm.center = children[0];
    } else {
      const belongsToOther = Object.values(settingsStore.companyChildren).some(
        (list) => list.includes(editForm.center),
      );
      if (belongsToOther) editForm.center = "";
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

/** 页内视图切换：案件详情 / 进展地图；?view=map 支持刷新与分享 */
const pageView = ref<"detail" | "map">(
  route.query.view === "map" ? "map" : "detail",
);
const mapStageOptions = computed(() => workflow.value?.all_stages ?? []);

function openProgressMap() {
  pageView.value = "map";
  router.replace({ query: { ...route.query, view: "map" } });
  window.scrollTo({ top: 0 });
}

function closeProgressMap() {
  pageView.value = "detail";
  const query = { ...route.query };
  delete query.view;
  router.replace({ query });
}

// 浏览器前进/后退或外部改动 query 时同步页内视图
watch(
  () => route.query.view,
  (value) => {
    pageView.value = value === "map" ? "map" : "detail";
  },
);

/** 官方口径法律状态全集（字典驱动，阶段与法律状态已解耦） */
const legalStatusOptions = computed(() =>
  (settingsStore.settings?.dicts.legal_status ?? [])
    .filter((d) => d.enabled)
    .map((d) => d.name),
);

const teamNames = ref<string[]>([]);

/** 发明人标签（展示与计数共用同一口径）。 */
const inventorChips = computed(() =>
  splitInventors(asset.value?.inventors || asset.value?.first_inventor),
);

async function load(silent = false) {
  // silent 模式不先清空 asset：清空会让整页内容瞬间卸载、文档高度归零，
  // 浏览器会把滚动位置钳到顶部（上传/删除材料后「页面自己跳到顶部」就是这个原因）。
  if (!silent) asset.value = null;
  try {
    const data = await api.asset(assetId.value);
    asset.value = data;
    // 面包屑当前项用案件名代替「案件详情」，上级仍保留用户实际的来路
    setCurrentLabel(data.name, `/assets/${assetId.value}`);
    // 同步到编辑表单（阶段不在此维护；法律状态已解耦，可在此直接修改）
    Object.assign(editForm, {
      name: data.name,
      case_no: data.case_no,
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
      rejected_on: data.rejected_on,
      terminated_on: data.terminated_on,
      due_on: data.due_on,
      legal_status: data.legal_status,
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
    if (!silent) asset.value = null;
  }
}

/** 编辑态阶段条：平滑定位到上方「案件状态流程」卡片，并短暂高亮 */
function goFlowSection() {
  const el = document.getElementById("flow-card");
  if (!el) return;
  el.scrollIntoView({ behavior: "smooth", block: "start" });
  el.classList.remove("flow-card-flash");
  void el.offsetWidth; // 重置动画，允许连续点击再次触发
  el.classList.add("flow-card-flash");
  window.setTimeout(() => el.classList.remove("flow-card-flash"), 1800);
}

function toggleEdit() {
  if (!editing.value && asset.value) {
    Object.assign(editForm, {
      name: asset.value.name,
      case_no: asset.value.case_no,
      ip_type: asset.value.ip_type,
      company: asset.value.company,
      center: asset.value.center,
      agency: asset.value.agency,
      owner: asset.value.owner,
      first_inventor: asset.value.first_inventor || splitInventors(asset.value.inventors)[0] || "",
      inventors: asset.value.inventors || asset.value.first_inventor,
      applicant: asset.value.applicant,
      application_no: asset.value.application_no,
      grant_no: asset.value.grant_no,
      rd_code: asset.value.rd_code,
      pledge_status: asset.value.pledge_status,
      filed_on: asset.value.filed_on,
      granted_on: asset.value.granted_on,
      rejected_on: asset.value.rejected_on,
      terminated_on: asset.value.terminated_on,
      fee_due: asset.value.fee_due ?? null,
      fee_status: asset.value.fee_status || "",
      fee_amount: asset.value.fee_amount ?? 0,
      stage: asset.value.stage,
      legal_status: asset.value.legal_status,
      template_id: asset.value.template_id ?? null,
      due_on: asset.value.due_on,
      note: asset.value.note,
    });
  }
  editing.value = !editing.value;
}

async function onOverdueSubmitted() {
  overdueOpen.value = false;
  await load();
}

async function saveAll() {
  if (!asset.value) return;
  const caseNoEditable = canEditField("case_no");
  const message =
    validateAssetForm(
      {
        ...editForm,
        eventDateField: eventDateField.value,
        eventDateValue: eventDateValue.value,
      },
      {
        requireAll: false,
        centersOf,
        visible: canEditField,
        eventDateRequired: true,
      },
    ) || (caseNoEditable && !editForm.case_no.trim() ? "案件编号不能为空" : "");
  if (message) {
    ElMessage.warning(message);
    return;
  }
  const children = centersOf(editForm.company);
  if (canEditField("center") && children.length && !children.includes(editForm.center)) {
    ElMessage.warning(`${editForm.company} 必须选择二级公司（申请中心）`);
    return;
  }
  saving.value = true;
  try {
    // 只提交当前可见且未脱敏的字段，避免把掩码值写回数据库
    const payload: Record<string, unknown> = {};
    const editableKeys = [
      "name", "case_no", "ip_type", "company", "center", "agency", "owner",
      "first_inventor", "inventors", "applicant", "application_no", "grant_no",
      "rd_code", "pledge_status", "filed_on", "granted_on", "rejected_on",
      "terminated_on", "fee_due", "fee_status", "fee_amount", "legal_status",
      "template_id", "due_on", "note",
    ] as const;
    for (const key of editableKeys) {
      if (canEditField(key)) payload[key] = editForm[key];
    }
    // 第一发明人单独录入；只填了「发明人（全部的人）」时取首位兜底
    if (canEditField("first_inventor") && !String(payload.first_inventor ?? "").trim()) {
      payload.first_inventor = splitInventors(editForm.inventors)[0] ?? "";
    }
    if (canEditField("inventors") && !String(payload.inventors ?? "").trim()) {
      payload.inventors = String(payload.first_inventor ?? "").trim();
    }
    if (canEditField("terminated_on")) {
      payload.terminated_on =
        eventDateField.value === "terminated_on" ? editForm.terminated_on || null : null;
    }
    await api.updateAsset(asset.value.id, payload);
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
    // 删除后沿原路退回上一页（无来路时回案件列表）
    router.push(backLink.value.to);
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
      pendingFiles.value.some(
        (item) => item.name === file.name && item.size === file.size,
      )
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
      await load(true);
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
    // 先就地移除这一行，再静默刷新（不清空整页，避免滚动条跳回顶部）
    if (asset.value) {
      asset.value.documents = asset.value.documents.filter(
        (item) => item.id !== doc.id,
      );
    }
    await load(true);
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

// 页内新增期限：锁定当前案件，保存后详情与「期限管理」页同步可见
const deadlineCreateOpen = ref(false);
const deadlinePreset = ref<{ id: number; label: string } | null>(null);

function openDeadlineCreate() {
  const current = asset.value;
  if (!current) return;
  deadlinePreset.value = {
    id: current.id,
    label: `${current.name}${current.case_no ? `（${current.case_no}）` : ""}`,
  };
  deadlineCreateOpen.value = true;
}

async function onDeadlineCreated() {
  // silent 重载保留滚动位置，「当前待办/期限」卡片立即出现新期限
  await load(true);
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
  window.open(
    api.communicationFileUrl(asset.value.id, log.id),
    "_blank",
    "noopener",
  );
}

watch(assetId, () => load());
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
/* 编辑态「推进进度」：受控阶段状态条——徽章突出当前阶段，单行紧凑排布 */
.stage-lock-bar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px 10px;
  min-height: 38px;
  padding: 5px 8px 5px 12px;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: var(--surface-soft);
}

.stage-lock-tag {
  padding: 4px 11px;
  font-size: var(--fs-xs);
  font-weight: 600;
  letter-spacing: 0.02em;
}

.stage-lock-tag::before {
  content: "";
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: currentColor;
}

.stage-lock-sep {
  width: 1px;
  align-self: stretch;
  margin: 4px 0;
  background: var(--line);
}

.stage-lock-icon {
  flex: none;
  color: var(--muted);
}

.stage-lock-text {
  flex: 1 1 220px;
  min-width: 0;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  line-height: 1.5;
}

.stage-lock-link {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  flex: none;
  /* 宽屏留在末列；空间不足换行时落到独立行并右对齐，避免孤悬左侧 */
  margin-left: auto;
  padding: 4px 10px;
  border: none;
  border-radius: 999px;
  background: transparent;
  color: var(--primary);
  font-family: inherit;
  font-size: var(--fs-xs);
  font-weight: 600;
  cursor: pointer;
  transition:
    background 0.18s ease,
    gap 0.18s ease;
}

.stage-lock-link:hover {
  background: var(--primary-soft);
  gap: 5px;
}

/* 法律状态下拉：前缀语义色点 + 选中值加重，让状态一眼可辨 */
.legal-select :deep(.el-select__selected-item) {
  font-weight: 600;
  color: var(--ink);
}

.status-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
}

.dot-cyan {
  background: var(--cyan-ink);
}

.dot-blue {
  background: var(--blue-ink);
}

.dot-green {
  background: var(--green-ink);
}

.dot-red {
  background: var(--red-ink);
}

.dot-violet {
  background: var(--violet-ink);
}

.dot-beige {
  background: var(--beige-ink-strong);
}

.dot-gray {
  background: var(--gray-ink);
}

/* label 内信息图标：替代占两行高度的块级说明文字 */
.field-label-tip {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.label-tip-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 18px;
  height: 18px;
  padding: 0;
  border: none;
  border-radius: 50%;
  background: transparent;
  color: var(--muted);
  cursor: help;
  transition:
    color 0.18s ease,
    background 0.18s ease;
}

.label-tip-btn:hover {
  color: var(--primary);
  background: var(--primary-soft);
}

/* 「前往变更」定位到案件状态流程卡片时的短暂高亮 */
#flow-card {
  scroll-margin-top: 84px;
}

.flow-card-flash {
  animation: flow-card-flash 1.8s ease-out 1;
}

@keyframes flow-card-flash {
  0% {
    border-color: var(--line);
    box-shadow: 0 0 0 0 rgba(46, 91, 69, 0);
  }
  22% {
    border-color: rgba(46, 91, 69, 0.45);
    box-shadow: 0 0 0 3px rgba(46, 91, 69, 0.14);
  }
  100% {
    border-color: var(--line);
    box-shadow: 0 0 0 0 rgba(46, 91, 69, 0);
  }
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

/* 头部「进展地图」入口：替代原阶段标签，进入自主进展维护子页面 */
.progress-map-entry {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  flex: none;
  height: 36px;
  padding: 0 16px;
  border: 1px solid rgba(46, 91, 69, 0.22);
  border-radius: 999px;
  background: linear-gradient(135deg, var(--primary-soft), var(--surface));
  color: var(--primary);
  font-family: inherit;
  font-size: var(--fs-xs);
  font-weight: 700;
  letter-spacing: 0.02em;
  cursor: pointer;
  transition:
    transform 0.22s cubic-bezier(0.22, 0.8, 0.32, 1),
    box-shadow 0.22s ease,
    border-color 0.22s ease,
    background 0.22s ease;
}

.progress-map-entry:hover {
  transform: translateY(-1px);
  border-color: var(--primary);
  box-shadow: 0 10px 22px -12px rgba(46, 91, 69, 0.55);
}

.progress-map-entry:active {
  transform: translateY(0);
  box-shadow: none;
}

.progress-map-entry .entry-arrow {
  transition: transform 0.22s cubic-bezier(0.22, 0.8, 0.32, 1);
}

.progress-map-entry:hover .entry-arrow {
  transform: translateX(3px);
}

/* 详情 ⇄ 进展地图：淡入淡出 + 纵向位移，out-in 保证两视图不重叠 */
.page-swap-enter-active {
  transition:
    opacity 0.3s ease,
    transform 0.3s cubic-bezier(0.22, 0.8, 0.32, 1);
}

.page-swap-leave-active {
  transition:
    opacity 0.18s ease,
    transform 0.18s ease-in;
}

.page-swap-enter-from {
  opacity: 0;
  transform: translateY(18px);
}

.page-swap-leave-to {
  opacity: 0;
  transform: translateY(-10px);
}

@media (prefers-reduced-motion: reduce) {
  .progress-map-entry,
  .progress-map-entry .entry-arrow,
  .page-swap-enter-active,
  .page-swap-leave-active {
    transition: none;
  }

  .flow-card-flash {
    animation: none;
  }

  .page-swap-enter-from,
  .page-swap-leave-to {
    transform: none;
  }
}

.overdue-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 16px;
  padding: 12px 16px;
  border: 1px solid var(--red);
  border-radius: var(--radius-lg);
  background: var(--red);
}
.overdue-text {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}
.overdue-text strong {
  color: var(--red-ink);
  font-size: var(--fs-sm);
}
.overdue-text span {
  color: var(--ink-2);
  font-size: var(--fs-xs);
  line-height: 1.5;
  word-break: break-word;
}
.overdue-banner .btn {
  flex: none;
}

/* 待办期限横幅：进详情页后明确给出下一步动作 */
.deadline-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 16px;
  padding: 12px 16px;
  border: 1px solid var(--line);
  border-radius: var(--radius-lg);
  background: var(--beige);
}
.deadline-banner.late {
  border-color: var(--red);
  background: var(--red);
}
.banner-text {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
}
.banner-text strong {
  color: var(--beige-ink-strong);
  font-size: var(--fs-sm);
}
.deadline-banner.late .banner-text strong {
  color: var(--red-ink);
}
.banner-text span {
  color: var(--ink-2);
  font-size: var(--fs-xs);
  line-height: 1.5;
  word-break: break-word;
}
.banner-text .banner-hint {
  color: var(--muted-strong);
}
.banner-actions {
  display: flex;
  flex: none;
  align-items: center;
  gap: 8px;
}

.dot-sep {
  margin: 0 8px;
  color: var(--muted);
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
  gap: 12px 18px;
}

/* 推进进度小节：四列一行 */
.info-grid.four-col {
  grid-template-columns: repeat(4, minmax(0, 1fr));
}

.info-item {
  display: flex;
  flex-direction: column;
  gap: 5px;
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

.info-value.empty-dash {
  display: block;
  color: var(--empty-dash);
  font-weight: 400;
  text-align: center;
}

.next-date.empty-dash {
  color: var(--empty-dash);
  text-align: center;
}

/* 顶部要点条：案件编号 / 阶段 / 法律状态 */
.case-banner {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px 20px;
  padding: 12px 16px;
  background: var(--primary-soft);
  border-radius: 10px;
}

.banner-cell {
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 6px;
  min-width: 0;
}

.banner-label {
  color: rgba(36, 74, 56, 0.72);
  font-size: var(--fs-xs);
}

.banner-no {
  color: var(--primary-dark);
  font-size: var(--fs-md);
  font-weight: 700;
  letter-spacing: 0.3px;
  font-variant-numeric: tabular-nums;
}

/* 要点条内容统一加粗；法律状态文字与案件编号同为深绿 */
.banner-value {
  display: flex;
  align-items: center;
  gap: 6px;
  color: var(--primary-dark);
  font-size: var(--fs-sm);
  font-weight: 700;
}

.banner-value .tag {
  font-weight: 700;
}

/* 卡片头：按钮高度占满标题文字高度，内容随头上移收紧 */
.info-card .card-head {
  align-items: center;
  margin-bottom: 12px;
}

/* 案件信息卡头部按钮：胶囊描边 + 图标，轻量不抢视觉 */
.info-card .card-actions {
  gap: 8px;
}

.info-card .card-actions .btn-small {
  height: 28px;
  padding: 0 13px;
  border-radius: 999px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  font-size: 12.5px;
  font-weight: 600;
  font-family: "Microsoft YaHei", "微软雅黑", sans-serif;
  transition:
    background 0.16s ease,
    border-color 0.16s ease,
    color 0.16s ease;
}

.info-card .card-actions .btn-small svg {
  flex: none;
}

.info-card .card-actions .btn-ghost {
  border-color: #dfe2d7;
  background: transparent;
  color: var(--ink-2);
}

.info-card .card-actions .btn-ghost:hover {
  border-color: rgba(101, 133, 92, 0.38);
  background: var(--primary-soft);
  color: var(--primary);
}

.info-card .card-actions .btn-danger-ghost {
  border-color: rgba(180, 84, 74, 0.26);
  background: transparent;
}

.info-card .card-actions .btn-danger-ghost:hover {
  border-color: rgba(180, 84, 74, 0.55);
  background: rgba(180, 84, 74, 0.08);
  color: var(--red-ink);
}

/* 卡片内小节标题：统一深绿竖条 + 细分隔线，紧凑控制整卡高度 */
.section-title {
  display: flex;
  align-items: center;
  gap: 9px;
  margin: 14px 0 11px;
  padding-top: 12px;
  border-top: 1px solid var(--line-soft);
  color: var(--ink);
  font-size: var(--fs-sm);
  font-weight: 600;
}

.case-banner + .section-title {
  margin-top: 14px;
  padding-top: 0;
  border-top: none;
}

.section-title::before {
  content: "";
  width: 3px;
  height: 14px;
  border-radius: 2px;
  background: var(--primary);
}

/* 发明人：计数与标签同一行，标签用系统浅绿色 */
.inventor-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 12px;
}

.inventor-row > .info-label {
  flex: none;
}

.inventor-chips {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  flex: 1;
  min-width: 0;
}

.inventor-chip {
  padding: 3px 12px;
  background: var(--primary-soft);
  border-radius: 6px;
  color: var(--primary-dark);
  font-size: var(--fs-xs);
  white-space: nowrap;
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

/* 最近进展：分类 Tab + 垂直时间线（绿点竖线，时间戳列 + 加粗标题 + 灰描述） */
.progress-tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 20px;
  padding-bottom: 10px;
  border-bottom: 1px solid var(--line);
}

.progress-tab {
  padding: 0;
  border: none;
  background: none;
  color: var(--muted-strong);
  font-size: var(--fs-sm);
  font-family: inherit;
  cursor: pointer;
  transition: color 0.14s ease;
}

.progress-tab:hover {
  color: var(--ink-2);
}

.progress-tab.active {
  color: var(--ink);
  font-weight: 700;
}

.progress-timeline {
  display: flex;
  flex-direction: column;
  margin-top: 16px;
}

.progress-item {
  position: relative;
  padding: 0 0 18px 26px;
}

.progress-item::before {
  content: "";
  position: absolute;
  left: 5px;
  top: 16px;
  bottom: 2px;
  width: 2px;
  background: #dfe7df;
}

.progress-item:last-child {
  padding-bottom: 4px;
}

.progress-item:last-child::before {
  display: none;
}

.progress-dot {
  position: absolute;
  left: 0;
  top: 5px;
  width: 12px;
  height: 12px;
  border-radius: 50%;
  background: var(--green-ink);
  box-shadow: 0 0 0 3px var(--green);
}

.progress-head {
  display: flex;
  align-items: baseline;
  gap: 14px;
  min-width: 0;
}

.progress-time {
  flex: 0 0 88px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}

.progress-title {
  color: var(--ink);
  font-size: var(--fs-sm);
  font-weight: 700;
}

.progress-operator {
  margin-left: 6px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  font-weight: 400;
}

.progress-desc {
  margin-top: 4px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  line-height: 1.6;
  overflow-wrap: anywhere;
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

.advance-field-hint {
  margin: 4px 0 0;
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
  line-height: 1.5;
}

.advance-operator {
  margin: 0;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.next-card {
  align-self: stretch;
}

/* 右栏：下一办理事项 + 沟通留痕，上下排列且不随左栏拉伸 */
.side-stack {
  align-self: start;
  min-width: 0;
}

.side-stack > .card {
  width: 100%;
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
  transition:
    border-color 0.16s,
    color 0.16s,
    background 0.16s;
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
  transition:
    background 0.16s,
    color 0.16s;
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
  transition:
    border-color 0.16s ease,
    background 0.16s ease;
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
  border-radius: var(--radius-sm);
  background: var(--surface);
  color: var(--ink-2);
  cursor: pointer;
  place-items: center;
  transition:
    border-color 0.16s ease,
    background-color 0.16s ease,
    color 0.16s ease;
}

.label-tip-btn:focus-visible,
.act-btn:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: 1px;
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
  padding: 3px 10px;
  border-width: 1.5px;
  border-radius: var(--radius-sm);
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
  padding: 3px 10px;
  border: 1.5px solid var(--red);
  border-radius: var(--radius-sm);
  background: var(--surface);
  color: var(--red-ink);
  font-size: var(--fs-xs);
  font-weight: 600;
  cursor: pointer;
  transition:
    background 0.16s,
    border-color 0.16s,
    color 0.16s;
}

.btn-danger-ghost:hover {
  background: rgba(180, 84, 74, 0.07);
  border-color: rgba(180, 84, 74, 0.6);
}

.event-date-item .need-fill {
  color: #a9762c;
  font-weight: 600;
}

/* 05 关联材料卡片：编号标题与编辑表单 01-04 同步，标题下方留出与上传区的间距 */
.card > .form-group-head {
  margin-bottom: 18px;
}

/* ===== 生命周期事件账本 ===== */
.lc-status {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 10px 12px;
  border: 1px solid var(--line);
  border-radius: 9px;
  background: var(--surface-soft);
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  line-height: 1.55;
}

.lc-status :deep(svg) {
  flex-shrink: 0;
  margin-top: 2px;
  color: var(--primary);
}

.lc-status strong {
  color: var(--ink);
  font-size: var(--fs-sm);
}

.lc-status p {
  margin: 3px 0 0;
}

.lc-status.is-rejected {
  border-color: #d8c39b;
  background: #fdf8ef;
}

.lc-status.is-rejected :deep(svg) {
  color: #a9762c;
}

.lc-status.is-terminal {
  border-color: var(--line-strong);
}

.lc-actions {
  margin-top: 16px;
  padding: 12px 14px;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: var(--surface-soft);
}

.lc-actions-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 10px;
}

.lc-actions-title {
  color: var(--ink);
  font-size: var(--fs-sm);
  font-weight: 700;
}

.lc-actions-tip {
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.lc-action-list {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.lc-action-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 11px;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: var(--surface);
  color: var(--ink-2);
  font-size: var(--fs-xs);
  cursor: pointer;
}

.lc-action-btn:hover {
  border-color: var(--primary);
  color: var(--primary);
}

.lc-action-btn.recommended {
  border-color: var(--primary);
  background: var(--primary-soft);
  color: var(--primary);
  font-weight: 600;
}

.lc-action-btn.danger:not(.recommended) {
  color: var(--red-ink);
}

.lc-action-to {
  color: var(--muted);
  font-size: var(--fs-xs);
}

.lc-timeline {
  margin-top: 18px;
  padding-left: 6px;
}

.lc-event {
  position: relative;
  display: flex;
  gap: 12px;
  padding: 0 0 16px 16px;
  border-left: 1px solid var(--line);
}

.lc-event:last-child {
  padding-bottom: 0;
  border-left-color: transparent;
}

.lc-event-dot {
  position: absolute;
  top: 4px;
  left: -5px;
  width: 9px;
  height: 9px;
  border: 2px solid var(--surface);
  border-radius: 50%;
  background: var(--line-strong);
}

.lc-event-dot.latest {
  background: var(--primary);
}

.lc-event.tone-danger .lc-event-dot {
  background: var(--red-ink);
}

.lc-event.tone-info .lc-event-dot {
  background: #a9762c;
}

.lc-event-body {
  flex: 1;
  min-width: 0;
}

.lc-event-top {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.lc-event-date {
  color: var(--ink);
  font-size: var(--fs-sm);
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}

.lc-event-label {
  font-size: var(--fs-sm);
  font-weight: 600;
}

.lc-latest {
  padding: 1px 6px;
  border-radius: 5px;
  background: var(--primary-soft);
  color: var(--primary);
  font-size: var(--fs-xs);
}

.lc-event-source {
  margin-left: auto;
  color: var(--muted);
  font-size: var(--fs-xs);
}

.lc-event-meta,
.lc-event-note {
  margin-top: 5px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  line-height: 1.6;
}

.lc-event-note {
  color: var(--ink-2);
}

.lc-event-foot {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  margin-top: 6px;
  color: var(--muted);
  font-size: var(--fs-xs);
}

.lc-immutable {
  color: var(--primary);
}

.lc-empty {
  padding: 16px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  text-align: center;
}

/* 事件登记弹窗 */
.lc-form-hint {
  margin: 0 0 14px;
  padding: 9px 11px;
  border-radius: 8px;
  background: var(--surface-soft);
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  line-height: 1.6;
}

.lc-form-field {
  margin-bottom: 14px;
}

.lc-form-field label {
  display: block;
  margin-bottom: 7px;
  color: var(--ink-2);
  font-size: var(--fs-xs);
  font-weight: 500;
}

.lc-form-field .required {
  color: var(--red-ink);
}

.lc-form-field-hint,
.lc-form-operator,
.lc-form-note {
  margin: 6px 0 0;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  line-height: 1.6;
}

.lc-form-note {
  padding: 8px 10px;
  border: 1px solid #d8c39b;
  border-radius: 8px;
  background: #fdf8ef;
  color: #8a6a35;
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
  transition:
    border-color 0.18s ease,
    box-shadow 0.18s ease,
    background 0.18s ease;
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

  .info-card .card-head {
    flex-wrap: wrap;
    gap: 8px;
  }

  .overdue-banner,
  .deadline-banner {
    flex-wrap: wrap;
  }
}

@media (max-width: 1100px) {
  .info-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .admin-summary {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

/* ---------- 沟通留痕 ---------- */
.comm-card .card-head {
  flex-wrap: wrap;
}

.comm-card .card-head > div {
  flex: 1 1 180px;
  min-width: 0;
}

.comm-card .card-head > .btn {
  flex: 0 0 auto;
}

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
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 10px;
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
  width: 100%;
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
  color: var(--muted-strong);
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

<style scoped>
.case-command-center {
  display: grid;
  grid-template-columns: minmax(260px, 1.2fr) minmax(300px, 1fr) auto;
  gap: 18px;
  align-items: center;
  margin: 16px 0 10px;
  padding: 18px 20px;
  border: 1px solid #d5e3d2;
  border-radius: 16px;
  background: linear-gradient(115deg, #f8fcf6 0%, #eef5eb 100%);
  box-shadow: 0 8px 24px rgba(47, 84, 55, 0.06);
}

.command-eyebrow {
  display: block;
  margin-bottom: 8px;
  color: var(--muted-strong);
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.12em;
  text-transform: uppercase;
}

.command-status-line { display: flex; align-items: center; gap: 8px; }
.command-status-arrow { color: var(--muted); }
.command-legal-status { color: var(--ink-2); font-size: var(--fs-sm); font-weight: 600; }
.command-next { display: flex; align-items: baseline; gap: 8px; margin: 10px 0 0; color: var(--muted-strong); font-size: var(--fs-xs); }
.command-next strong { overflow: hidden; color: var(--ink); font-size: var(--fs-sm); text-overflow: ellipsis; white-space: nowrap; }

.case-command-facts { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }
.command-fact { min-width: 0; padding-left: 12px; border-left: 1px solid #d7e3d4; }
.command-fact span { display: block; color: var(--muted); font-size: 11px; }
.command-fact strong { display: block; margin-top: 5px; overflow: hidden; color: var(--ink-2); font-size: var(--fs-sm); text-overflow: ellipsis; white-space: nowrap; }
.command-fact strong.urgent { color: #b34d3f; }

.case-command-actions { display: flex; flex-direction: column; gap: 7px; min-width: 120px; }
.case-command-actions .btn { justify-content: center; }

.case-detail-nav { position: sticky; top: 64px; z-index: 12; display: flex; gap: 4px; margin: 0 0 16px; padding: 5px; border: 1px solid var(--line); border-radius: 11px; background: rgba(248, 249, 245, 0.94); backdrop-filter: blur(8px); }
.case-detail-tab { padding: 7px 12px; border: 0; border-radius: 8px; background: transparent; color: var(--muted-strong); cursor: pointer; font-size: var(--fs-xs); }
.case-detail-tab:hover, .case-detail-tab.active { background: var(--surface); color: var(--primary); font-weight: 600; box-shadow: 0 2px 8px rgba(32, 53, 37, 0.07); }

@media (max-width: 1040px) {
  .case-command-center { grid-template-columns: 1fr 1fr; }
  .case-command-actions { grid-column: 1 / -1; flex-direction: row; justify-content: flex-start; }
}

@media (max-width: 640px) {
  .case-command-center { grid-template-columns: 1fr; padding: 15px; }
  .case-command-actions { flex-wrap: wrap; }
  .case-detail-nav { overflow-x: auto; }
  .case-detail-tab { flex: 0 0 auto; }
}
</style>
