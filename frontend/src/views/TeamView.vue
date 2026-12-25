<template>
  <div class="page">
    <section class="page-head">
      <div>
        <h1 class="page-title">人员与权限</h1>
        <p class="page-subtitle">
          三种账户类型配合页面、功能与案件字段三级策略，权限边界清晰可追溯。
        </p>
      </div>
      <button
        v-if="session.isAdmin"
        class="btn btn-primary"
        type="button"
        @click="openMemberDialog()"
      >
        <AppIcon name="plus" :size="14" />
        添加成员
      </button>
    </section>

    <div class="metric-strip">
      <div class="metric-tile">
        <span class="metric-label">系统成员</span>
        <strong>{{ data?.metrics[0]?.value ?? 0 }}</strong>
        <span class="metric-hint">可登录并操作系统</span>
      </div>
      <div class="metric-tile">
        <span class="metric-label">管理员</span>
        <strong>{{ data?.metrics[2]?.value ?? 0 }}</strong>
        <span class="metric-hint">全部权限与系统管理</span>
      </div>
      <div class="metric-tile">
        <span class="metric-label">操作员</span>
        <strong>{{ data?.metrics[1]?.value ?? 0 }}</strong>
        <span class="metric-hint">按策略开展业务</span>
      </div>
      <div class="metric-tile">
        <span class="metric-label">单独指定权限</span>
        <strong>{{ customMemberCount }}</strong>
        <span class="metric-hint">已细化到个人</span>
      </div>
    </div>

    <div class="tabs" role="tablist">
      <button
        class="tab"
        :class="{ active: tab === 'members' }"
        type="button"
        role="tab"
        :aria-selected="tab === 'members'"
        @click="tab = 'members'"
      >
        系统成员
        <span class="tab-count">{{ activeMembers.length }}</span>
      </button>
      <button
        class="tab"
        :class="{ active: tab === 'permissions' }"
        type="button"
        role="tab"
        :aria-selected="tab === 'permissions'"
        @click="tab = 'permissions'"
      >
        权限中心
        <span class="tab-count">{{ templates.length + 1 }}</span>
      </button>
      <button
        class="tab"
        :class="{ active: tab === 'audit' }"
        type="button"
        role="tab"
        :aria-selected="tab === 'audit'"
        @click="tab = 'audit'"
      >
        操作审计
      </button>
    </div>

    <!-- 系统成员 -->
    <section v-show="tab === 'members'" class="card member-card">
      <div class="card-head member-head">
        <div>
          <h2 class="card-title">系统成员</h2>
          <p class="card-subtitle">
            成员与登录账号一一对应；账户类型决定基础权限，管理员可为任意非管理员成员单独指定限制。
          </p>
        </div>
        <div class="identity-line">
          当前登录用户
          <strong>{{ session.displayName || "未登录" }}</strong>
          <span class="identity-type">{{ accountTypeLabel(session.user.role) }}</span>
        </div>
      </div>

      <div class="member-toolbar">
        <div class="type-filters">
          <button
            v-for="opt in typeFilters"
            :key="opt.value"
            class="type-filter"
            :class="{ active: memberTypeFilter === opt.value }"
            type="button"
            @click="memberTypeFilter = opt.value"
          >
            {{ opt.label }}
          </button>
        </div>
        <el-input
          v-model="memberSearch"
          size="small"
          clearable
          placeholder="搜索姓名 / 账号 / 邮箱"
          style="width: 230px"
        />
      </div>

      <div class="table-scroll">
        <table class="team-table">
          <thead>
            <tr>
              <th>成员</th>
              <th>登录账号</th>
              <th>账户类型</th>
              <th>权限模式</th>
              <th>负责案件</th>
              <th>状态</th>
              <th class="op-col">操作</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="member in filteredMembers"
              :key="member.id"
              :class="{ 'is-off': !member.active }"
            >
              <td>
                <div class="member">
                  <span class="avatar" :class="member.account_type">{{ initials(member.name) }}</span>
                  <div>
                    <div class="member-name">
                      {{ member.name }}
                      <span v-if="isCurrentOperator(member)" class="current-badge">当前操作</span>
                      <span v-if="member.must_change_password" class="pwd-badge">待改密</span>
                      <span
                        v-if="member.dingtalk_bound"
                        class="ding-badge"
                        :title="member.dingtalk_nick ? `已绑定钉钉：${member.dingtalk_nick}` : '已绑定钉钉'"
                      >
                        钉钉
                      </span>
                      <span v-if="member.active_sessions" class="online-badge">
                        在线 {{ member.active_sessions }}
                      </span>
                    </div>
                    <div class="member-mail">{{ member.email || "未填写邮箱" }}</div>
                    <div
                      class="member-login"
                      :title="member.last_login_ip ? `最近登录 IP：${member.last_login_ip}` : ''"
                    >
                      最近登录：{{ lastLoginText(member) }}
                    </div>
                  </div>
                </div>
              </td>
              <td><code class="username-cell">{{ member.username }}</code></td>
              <td>
                <span class="type-badge" :class="member.account_type">
                  {{ accountTypeLabel(member.account_type) }}
                </span>
              </td>
              <td>
                <span class="perm-mode-badge" :class="permModeClass(member)">
                  {{ permModeLabel(member) }}
                </span>
              </td>
              <td>
                <router-link class="workload" :to="{ path: '/assets', query: { owner: member.name } }">
                  {{ member.workload }} 件
                </router-link>
              </td>
              <td>
                <span class="state-badge" :class="member.active ? 'on' : 'off'">
                  {{ member.active ? "启用" : "停用" }}
                </span>
              </td>
              <td class="op-col">
                <div v-if="session.isAdmin" class="row-actions op-actions">
                  <button
                    v-if="member.account_type !== 'admin'"
                    class="link-btn"
                    type="button"
                    @click="openMemberPolicy(member)"
                  >
                    配置权限
                  </button>
                  <el-dropdown
                    trigger="click"
                    @command="(cmd: string) => handleMemberCommand(cmd, member)"
                  >
                    <button class="link-btn more-btn" type="button">
                      更多
                      <AppIcon name="chevron-down" :size="11" />
                    </button>
                    <template #dropdown>
                      <el-dropdown-menu>
                        <el-dropdown-item command="edit">编辑资料</el-dropdown-item>
                        <el-dropdown-item
                          v-if="member.id !== session.user.id"
                          command="reset"
                        >
                          重置密码
                        </el-dropdown-item>
                        <el-dropdown-item
                          command="force_logout"
                          :disabled="!canForceLogout(member)"
                        >
                          {{ forceLogoutLabel(member) }}
                        </el-dropdown-item>
                        <el-dropdown-item
                          v-if="member.id !== session.user.id"
                          command="handover"
                        >
                          离职交接
                        </el-dropdown-item>
                        <el-dropdown-item
                          v-if="member.id !== session.user.id"
                          command="toggle"
                        >
                          {{ member.active ? "停用账号" : "启用账号" }}
                        </el-dropdown-item>
                        <el-dropdown-item
                          v-if="member.id !== session.user.id"
                          command="delete"
                          class="danger-item"
                        >
                          删除成员
                        </el-dropdown-item>
                      </el-dropdown-menu>
                    </template>
                  </el-dropdown>
                </div>
                <span v-else class="muted-text">只读查看</span>
              </td>
            </tr>
            <tr v-if="!filteredMembers.length">
              <td colspan="7" class="perm-empty">没有符合条件的成员</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p class="table-note">
        账户类型只有管理员、操作员、只读用户三种；权限可按页面、功能与案件字段细化到个人。成员删除后其负责案件仍保留原负责人姓名。
      </p>
    </section>

    <!-- 权限中心：默认策略 / 模板 / 指定成员，主从式布局 -->
    <section v-show="tab === 'permissions'" class="perm-workspace">
      <aside class="perm-rail">
        <div class="card rail-card">
          <div class="rail-head">
            <strong>策略对象</strong>
            <span class="rail-sub">选择要配置的对象</span>
          </div>
          <button
            class="rail-item default-item"
            :class="{ active: policyTarget === 'default' }"
            type="button"
            @click="selectDefaultPolicy"
          >
            <span class="rail-icon">D</span>
            <span class="rail-meta">
              <span class="rail-name">操作员默认策略</span>
              <span class="rail-desc">未单独指定时全员继承</span>
            </span>
            <span class="rail-count">{{ defaultPolicy.features.length }} 功能</span>
          </button>

          <div class="rail-divider">
            <span>指定成员</span>
            <span>{{ nonAdminMembers.length }}</span>
          </div>
          <div class="rail-list">
            <button
              v-for="member in nonAdminMembers"
              :key="member.id"
              class="rail-item"
              :class="{ active: policyTarget === member.id, 'is-off': !member.active }"
              type="button"
              @click="selectMemberPolicy(member)"
            >
              <span class="avatar small" :class="member.account_type">{{ initials(member.name) }}</span>
              <span class="rail-meta">
                <span class="rail-name">{{ member.name }}</span>
                <span class="rail-desc">
                  {{ accountTypeLabel(member.account_type) }} · {{ permModeLabel(member) }}
                </span>
              </span>
              <span v-if="member.permission_mode === 'custom'" class="custom-dot" title="已单独指定权限" />
            </button>
            <div v-if="!nonAdminMembers.length" class="rail-empty">暂无可配置成员</div>
          </div>
        </div>

        <div class="card rail-card tpl-rail">
          <div class="rail-head">
            <strong>快捷策略模板</strong>
            <button
              v-if="session.isAdmin"
              class="link-btn"
              type="button"
              @click="openTemplateDialog()"
            >
              新增
            </button>
          </div>
          <div class="tpl-list">
            <div v-for="tpl in templates" :key="tpl.id" class="tpl-item">
              <div class="tpl-head">
                <span class="tpl-name">{{ tpl.name }}</span>
                <span class="tpl-count">{{ tpl.features.length }} 功能</span>
              </div>
              <p class="tpl-desc">{{ tpl.desc || "暂无说明" }}</p>
              <div class="tpl-foot">
                <button class="link-btn" type="button" @click="applyTemplateToDraft(tpl)">套用</button>
                <div v-if="session.isAdmin" class="row-actions">
                  <button class="link-btn" type="button" @click="openTemplateDialog(tpl)">编辑</button>
                  <button class="link-btn danger" type="button" @click="removeTemplate(tpl)">删除</button>
                </div>
              </div>
            </div>
            <div v-if="!templates.length" class="rail-empty">暂无模板，点击「新增」创建</div>
          </div>
        </div>
      </aside>

      <div class="card editor-card">
        <div class="editor-head">
          <div>
            <div class="editor-eyebrow">
              {{ policyTarget === "default" ? "全局默认" : "指定成员" }}
            </div>
            <h2 class="editor-title">
              {{ policyTarget === "default" ? "操作员默认策略" : selectedMember?.name || "选择成员" }}
              <span v-if="selectedMember" class="type-badge" :class="selectedMember.account_type">
                {{ accountTypeLabel(selectedMember.account_type) }}
              </span>
            </h2>
            <p class="editor-sub">
              {{
                policyTarget === "default"
                  ? "未单独指定权限的操作员继承此策略；管理员固定全量，只读用户另有基础只读限制。"
                  : selectedMember?.account_type === "viewer"
                    ? "只读用户不开放业务写功能，可单独限制其可见页面、案件字段、脱敏与列表条数。"
                    : "可为该成员沿用默认策略，或单独指定页面、功能与案件字段的具体范围。"
              }}
            </p>
          </div>
          <div v-if="policyTarget !== 'default' && session.isAdmin" class="mode-switch">
            <el-radio-group v-model="policyMode" size="small">
              <el-radio-button value="default">沿用默认</el-radio-button>
              <el-radio-button value="custom">单独指定</el-radio-button>
            </el-radio-group>
          </div>
          <span v-else-if="!session.isAdmin" class="muted-text">仅管理员可修改策略</span>
        </div>

        <div
          v-if="policyTarget !== 'default' && policyMode === 'default'"
          class="default-preview"
        >
          <div class="default-preview-head">
            <strong>{{ selectedMember?.account_type === "viewer" ? "只读用户默认策略" : "操作员默认策略" }}</strong>
            <span class="muted-text">
              页面 {{ effectiveDefaultPolicy.pages.length }} · 功能 {{ effectiveDefaultPolicy.features.length }} ·
              案件字段 {{ effectiveDefaultPolicy.case_fields.length }}
            </span>
          </div>
          <div class="chip-row">
            <span v-for="key in effectiveDefaultPolicy.pages" :key="key" class="soft-chip">
              {{ pageLabels[key] ?? key }}
            </span>
          </div>
          <p class="default-preview-tip">
            如需为该成员限定不同范围，请切换到「单独指定」。
          </p>
        </div>

        <template v-else>
          <PermissionMatrix
            v-model="policyDraft"
            :pages="pageCatalog"
            :features="featureCatalog"
            :case-fields="caseFieldCatalog"
            :limit-options="limitOptions"
            :disabled="!session.isAdmin"
            :viewer-locked="selectedMember?.account_type === 'viewer'"
          />
        </template>

        <div v-if="session.isAdmin" class="editor-foot">
          <span class="muted-text">
            <template v-if="policyTarget === 'default'">修改默认策略后，所有「沿用默认」的成员即时生效。</template>
            <template v-else-if="policyMode === 'default'">切换为「沿用默认」将清除该成员此前的单独指定。</template>
            <template v-else>保存后该成员重新登录或刷新页面即生效。</template>
          </span>
          <div class="foot-actions">
            <button
              class="btn btn-ghost"
              type="button"
              :disabled="!policyDirty || savingPolicy"
              @click="resetPolicyDraft"
            >
              撤销更改
            </button>
            <button
              class="btn btn-primary"
              type="button"
              :disabled="!policyDirty || savingPolicy"
              @click="savePolicy"
            >
              {{ savingPolicy ? "保存中…" : "保存策略" }}
            </button>
          </div>
        </div>
      </div>
    </section>

    <!-- 操作审计 -->
    <section v-show="tab === 'audit'" class="card audit-card">
      <div class="card-head tpl-card-head">
        <div>
          <h2 class="card-title">账号操作审计</h2>
          <p class="card-subtitle">
            记录成员账号、权限策略与模板的变更，以及操作人和来源 IP，便于追溯。
          </p>
        </div>
        <button
          class="btn btn-ghost btn-small"
          type="button"
          :disabled="auditLoading"
          @click="loadAudit"
        >
          {{ auditLoading ? "加载中…" : "刷新" }}
        </button>
      </div>
      <div class="audit-toolbar">
        <div class="audit-filter">
          <button
            v-for="item in auditFilters"
            :key="item.value"
            class="audit-filter-btn"
            :class="{ active: auditFilter === item.value }"
            type="button"
            @click="auditFilter = item.value"
          >
            {{ item.label }}
          </button>
        </div>
        <span class="muted-text">共 {{ filteredAuditLogs.length }} 条</span>
      </div>
      <div class="table-scroll">
        <table class="team-table audit-table">
          <thead>
            <tr>
              <th>时间</th>
              <th>操作人</th>
              <th>操作类型</th>
              <th>操作详情</th>
              <th>来源 IP</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="log in filteredAuditLogs" :key="log.id">
              <td class="audit-time">{{ formatDateTime(log.created_at) }}</td>
              <td>{{ log.actor_name || "系统" }}</td>
              <td>
                <span class="audit-badge" :class="auditTone(log.action)">
                  {{ auditActionLabel(log.action) }}
                </span>
              </td>
              <td class="audit-summary">{{ log.summary }}</td>
              <td class="audit-ip" :class="{ 'empty-dash': !log.client_ip }">
                {{ log.client_ip || "–" }}
              </td>
            </tr>
            <tr v-if="auditLoading && !auditLogs.length">
              <td colspan="5" class="perm-empty">加载中…</td>
            </tr>
            <tr v-else-if="!filteredAuditLogs.length">
              <td colspan="5" class="perm-empty">暂无账号操作记录</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p class="table-note">
        仅展示成员管理、权限策略、权限模板与修改密码相关的操作记录，最多展示最近 200 条。
      </p>
    </section>

    <!-- 权限模板编辑对话框 -->
    <el-dialog
      v-model="templateDialogVisible"
      :title="editingTemplate ? '编辑权限模板' : '新增权限模板'"
      width="760px"
      :close-on-click-modal="false"
      append-to-body
    >
      <div class="tpl-dialog">
        <div class="tpl-dialog-fields">
          <div class="invite-field">
            <label>模板名称 <span class="req">*</span></label>
            <el-input v-model="templateForm.name" placeholder="如：案件专员" maxlength="32" />
          </div>
          <div class="invite-field">
            <label>模板说明</label>
            <el-input
              v-model="templateForm.desc"
              placeholder="说明适用岗位或用途（可选）"
              maxlength="120"
            />
          </div>
        </div>
        <PermissionMatrix
          v-model="templateForm.policy"
          :pages="pageCatalog"
          :features="featureCatalog"
          :case-fields="caseFieldCatalog"
          :limit-options="limitOptions"
        />
      </div>
      <template #footer>
        <span class="dialog-footer">
          <button class="btn btn-ghost" type="button" @click="templateDialogVisible = false">
            取消
          </button>
          <button
            class="btn btn-primary"
            type="button"
            :disabled="templateSaving"
            @click="submitTemplate"
          >
            {{ templateSaving ? "保存中…" : "保存" }}
          </button>
        </span>
      </template>
    </el-dialog>

    <!-- 成员编辑对话框 -->
    <el-dialog
      v-model="memberDialogVisible"
      :title="editingMember ? '编辑成员' : '添加成员'"
      width="480px"
      :close-on-click-modal="false"
      append-to-body
    >
      <div class="invite-form">
        <div class="invite-field">
          <label>姓名 <span class="req">*</span></label>
          <el-input v-model="memberForm.name" placeholder="输入成员姓名" maxlength="64" />
        </div>
        <div class="invite-field">
          <label>登录账号 <span class="req">*</span></label>
          <el-input
            v-model="memberForm.username"
            :disabled="!!editingMember"
            placeholder="英文/拼音，如 zhangsan"
            maxlength="64"
          />
          <p class="invite-hint">用于登录系统，创建后不可修改</p>
        </div>
        <div class="invite-note">
          <AppIcon name="lock" :size="13" />
          <span v-if="!editingMember">
            保存后系统将生成一次性临时密码（24 小时内有效），仅展示一次，请转交成员用于首次登录；首次登录后须修改密码。
          </span>
          <span v-else>
            如需修改成员密码，请关闭后使用列表中的「重置密码」；密码不会由管理员自行拟定。
          </span>
        </div>
        <div class="invite-field">
          <label>邮箱</label>
          <el-input v-model="memberForm.email" placeholder="name@example.com" maxlength="128" />
          <p class="invite-hint">用于接收期限与复核提醒（可选）</p>
        </div>
        <div class="invite-field">
          <label>钉钉手机号</label>
          <el-input
            v-model="memberForm.dingtalk_mobile"
            placeholder="钉钉注册手机号，如 13800000000"
            maxlength="32"
          />
          <p class="invite-hint">到期提醒推送到钉钉群时按此手机号 @该成员（可选）</p>
        </div>
        <div class="invite-field">
          <label>账户类型</label>
          <el-select
            v-model="memberForm.account_type"
            style="width: 100%"
            :disabled="!!editingMember && editingMember.id === session.user.id"
          >
            <el-option label="管理员 · 全部权限与系统管理" value="admin" />
            <el-option label="操作员 · 按页面 / 功能 / 字段策略开展业务" value="operator" />
            <el-option label="只读用户 · 仅查看与导出，可进一步限制" value="viewer" />
          </el-select>
          <p v-if="editingMember && editingMember.id === session.user.id" class="invite-hint">
            当前登录账号不能降级为只读用户
          </p>
          <p v-else-if="memberForm.account_type !== 'admin'" class="invite-hint">
            创建后可在「权限中心」为该成员单独指定页面、功能与案件字段限制
          </p>
        </div>
      </div>
      <template #footer>
        <span class="dialog-footer">
          <button class="btn btn-ghost" type="button" @click="memberDialogVisible = false">取消</button>
          <button class="btn btn-primary" type="button" :disabled="saving" @click="submitMember">
            {{ saving ? "保存中…" : "保存" }}
          </button>
        </span>
      </template>
    </el-dialog>

    <!-- 重置成员密码对话框：二次确认管理员密码 -->
    <el-dialog
      v-model="resetDialogVisible"
      title="重置成员密码"
      width="460px"
      :close-on-click-modal="false"
      append-to-body
    >
      <div class="invite-form">
        <div class="reset-tip">
          将重置 <strong>{{ resetTarget?.name }}</strong> 的登录密码：该成员的全部登录设备立即失效，
          系统会生成一次性临时密码（24 小时内有效），成员首次登录后必须修改密码。
        </div>
        <div class="invite-field">
          <label>管理员当前密码 <span class="req">*</span></label>
          <el-input
            v-model="resetForm.adminPassword"
            type="password"
            show-password
            placeholder="请输入当前登录管理员密码以确认身份"
            maxlength="128"
          />
          <p class="invite-hint">二次确认身份，防止误操作或会话被冒用；不会记录该密码。</p>
        </div>
        <div class="invite-field">
          <label>重置原因（可选）</label>
          <el-input
            v-model="resetForm.reason"
            placeholder="如：成员遗忘密码 / 账号疑似泄露"
            maxlength="100"
          />
          <p class="invite-hint">原因将写入操作审计日志，便于追溯。</p>
        </div>
      </div>
      <template #footer>
        <span class="dialog-footer">
          <button class="btn btn-ghost" type="button" @click="resetDialogVisible = false">取消</button>
          <button
            class="btn btn-primary"
            type="button"
            :disabled="resetSaving"
            @click="submitResetPassword"
          >
            {{ resetSaving ? "重置中…" : "确认重置" }}
          </button>
        </span>
      </template>
    </el-dialog>

    <!-- 一次性临时密码展示对话框 -->
    <el-dialog
      v-model="credDialogVisible"
      title="一次性临时密码"
      width="460px"
      :close-on-click-modal="false"
      append-to-body
    >
      <div class="cred-box">
        <p class="cred-tip">
          请立即将临时密码转交 <strong>{{ credInfo.name }}</strong>。系统只展示这一次，关闭后无法再次查看。
        </p>
        <div class="cred-row">
          <span>登录账号</span>
          <code>{{ credInfo.username }}</code>
        </div>
        <div class="cred-row">
          <span>临时密码</span>
          <code class="cred-pwd">{{ credInfo.password }}</code>
          <button class="link-btn" type="button" @click="copyCredential">复制</button>
        </div>
        <div class="cred-row">
          <span>有效期至</span>
          <span>{{ formatDateTime(credInfo.expiresAt) }}</span>
        </div>
        <p class="cred-warn">
          成员首次登录后必须修改密码；超过有效期未登录的，需重新生成临时密码。
        </p>
      </div>
      <template #footer>
        <span class="dialog-footer">
          <button class="btn btn-primary" type="button" @click="credDialogVisible = false">
            我已转交并关闭
          </button>
        </span>
      </template>
    </el-dialog>

    <!-- 离职交接对话框 -->
    <el-dialog
      v-model="handoverVisible"
      title="离职交接"
      width="480px"
      :close-on-click-modal="false"
      append-to-body
    >
      <div v-if="handoverLoading" class="handover-loading">正在统计待交接数据…</div>
      <div v-else-if="handoverSummary" class="invite-form">
        <div class="reset-tip">
          将 <strong>{{ handoverSummary.name }}</strong> 名下负责的案件与未完成待办转交给接手成员：
        </div>
        <div class="handover-stats">
          <div>
            <span>负责案件</span>
            <strong>{{ handoverSummary.asset_count }}</strong>
          </div>
          <div>
            <span>未完成待办</span>
            <strong>{{ handoverSummary.task_count }}</strong>
          </div>
        </div>
        <div class="invite-field">
          <label>接手成员 <span class="req">*</span></label>
          <el-select
            v-model="handoverForm.to"
            filterable
            placeholder="选择接手成员"
            style="width: 100%"
          >
            <el-option
              v-for="member in handoverCandidates"
              :key="member.id"
              :label="`${member.name}（${accountTypeLabel(member.account_type)}）`"
              :value="member.id"
            />
          </el-select>
          <p class="invite-hint">接手人须为启用状态的成员，交接后其负责案件与未完成待办将同步变更。</p>
        </div>
        <label class="handover-check">
          <input v-model="handoverForm.disable" type="checkbox" />
          <span>交接完成后停用该账号，并使其全部登录设备立即失效</span>
        </label>
      </div>
      <template #footer>
        <span class="dialog-footer">
          <button class="btn btn-ghost" type="button" @click="handoverVisible = false">取消</button>
          <button
            class="btn btn-primary"
            type="button"
            :disabled="handoverSaving || !handoverSummary || !handoverForm.to"
            @click="submitHandover"
          >
            {{ handoverSaving ? "交接中…" : "确认交接" }}
          </button>
        </span>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from "vue";
import { ElMessage, ElMessageBox } from "element-plus";
import AppIcon from "@/components/AppIcon.vue";
import PermissionMatrix from "@/components/PermissionMatrix.vue";
import { api } from "@/api/client";
import { useSessionStore } from "@/stores/session";
import type {
  AccountType,
  AuditLogItem,
  CatalogItem,
  LimitOption,
  MemberHandoverSummary,
  PermissionPolicy,
  PermissionTemplate,
  TeamMember,
  TeamPayload,
} from "@/types/ip";
import { formatDateTime, initials } from "@/utils/format";

const session = useSessionStore();

const data = ref<TeamPayload | null>(null);
const tab = ref<"members" | "permissions" | "audit">("members");
const memberSearch = ref("");
const memberTypeFilter = ref<"all" | AccountType>("all");

const typeFilters: { value: "all" | AccountType; label: string }[] = [
  { value: "all", label: "全部" },
  { value: "admin", label: "管理员" },
  { value: "operator", label: "操作员" },
  { value: "viewer", label: "只读用户" },
];

const activeMembers = computed(() => (data.value?.members ?? []).filter((item) => item.active));
const filteredMembers = computed(() =>
  (data.value?.members ?? []).filter((member) => {
    if (memberTypeFilter.value !== "all" && member.account_type !== memberTypeFilter.value) return false;
    const q = memberSearch.value.trim().toLowerCase();
    if (!q) return true;
    return [member.name, member.username, member.email].some((v) => (v || "").toLowerCase().includes(q));
  }),
);
const nonAdminMembers = computed(() =>
  (data.value?.members ?? []).filter((item) => item.account_type !== "admin"),
);
const customMemberCount = computed(
  () => nonAdminMembers.value.filter((m) => m.permission_mode === "custom").length,
);

const defaultPolicy = computed<PermissionPolicy>(() => ({
  pages: [...(data.value?.permission_default_pages ?? [])],
  features: [...(data.value?.permission_defaults ?? [])],
  case_fields: [...(data.value?.permission_default_case_fields ?? [])],
  case_masked_fields: [...(data.value?.permission_default_masked_fields ?? [])],
  case_list_limit: data.value?.permission_default_list_limit ?? 0,
}));
const viewerDefaultPolicy = computed<PermissionPolicy>(() => normalizePolicy(data.value?.permission_viewer_default_policy));
const effectiveDefaultPolicy = computed<PermissionPolicy>(() =>
  selectedMember.value?.account_type === "viewer" ? viewerDefaultPolicy.value : defaultPolicy.value,
);
const pageCatalog = computed<CatalogItem[]>(() => data.value?.permission_page_catalog ?? []);
const featureCatalog = computed<CatalogItem[]>(() => data.value?.permission_feature_catalog ?? []);
const caseFieldCatalog = computed<CatalogItem[]>(() => data.value?.permission_case_field_catalog ?? []);
const limitOptions = computed<LimitOption[]>(() => data.value?.permission_limit_options ?? []);
const pageLabels = computed<Record<string, string>>(() =>
  Object.fromEntries(pageCatalog.value.map((item) => [item.key, item.label])),
);
const templates = computed<PermissionTemplate[]>(() => data.value?.permission_templates ?? []);

const accountTypeLabel = (type: AccountType): string =>
  ({ admin: "管理员", operator: "操作员", viewer: "只读用户" })[type] ?? "只读用户";

function permModeLabel(member: TeamMember): string {
  if (member.account_type === "admin") return "全部权限";
  if (member.permission_mode === "custom") return "单独指定";
  if (member.account_type === "viewer") return "只读默认";
  return "沿用默认";
}

function permModeClass(member: TeamMember): string {
  if (member.account_type === "admin") return "admin";
  if (member.permission_mode === "custom") return "custom";
  if (member.account_type === "viewer") return "readonly";
  return "default";
}

// ---- 权限中心：策略编辑 ----
const policyTarget = ref<number | "default">("default");
const policyMode = ref<"default" | "custom">("default");
const policyDraft = ref<PermissionPolicy>({
  pages: [], features: [], case_fields: [], case_masked_fields: [], case_list_limit: 0,
});
const policySnapshot = ref<PermissionPolicy>({
  pages: [], features: [], case_fields: [], case_masked_fields: [], case_list_limit: 0,
});
const policyModeSnapshot = ref<"default" | "custom">("default");
const savingPolicy = ref(false);
const selectedMember = computed<TeamMember | null>(() =>
  policyTarget.value === "default"
    ? null
    : (data.value?.members.find((m) => m.id === policyTarget.value) ?? null),
);
const policyDirty = computed(() => {
  if (policyMode.value !== policyModeSnapshot.value) return true;
  return JSON.stringify(policyDraft.value) !== JSON.stringify(policySnapshot.value);
});

function normalizePolicy(raw: PermissionPolicy | Partial<PermissionPolicy> | null | undefined): PermissionPolicy {
  return {
    pages: [...(raw?.pages ?? [])],
    features: [...(raw?.features ?? [])],
    case_fields: [...(raw?.case_fields ?? [])],
    case_masked_fields: [...(raw?.case_masked_fields ?? [])],
    case_list_limit: raw?.case_list_limit ?? 0,
  };
}

function selectDefaultPolicy() {
  policyTarget.value = "default";
  const next = normalizePolicy(defaultPolicy.value);
  policyDraft.value = next;
  policySnapshot.value = normalizePolicy(next);
}

function selectMemberPolicy(member: TeamMember) {
  policyTarget.value = member.id;
  policyMode.value = member.permission_mode === "custom" ? "custom" : "default";
  policyModeSnapshot.value = policyMode.value;
  const next = normalizePolicy(
    member.permission_mode === "custom"
      ? member.permission_policy
      : member.account_type === "viewer"
        ? viewerDefaultPolicy.value
        : defaultPolicy.value,
  );
  policyDraft.value = next;
  policySnapshot.value = normalizePolicy(next);
}

function openMemberPolicy(member: TeamMember) {
  if (!session.isAdmin) return;
  tab.value = "permissions";
  selectMemberPolicy(member);
}

function resetPolicyDraft() {
  policyDraft.value = normalizePolicy(policySnapshot.value);
  policyMode.value = policyModeSnapshot.value;
}

function applyTemplateToDraft(tpl: PermissionTemplate) {
  if (!session.isAdmin) return;
  policyDraft.value = normalizePolicy(tpl);
  if (policyTarget.value !== "default") policyMode.value = "custom";
  ElMessage.success(`已套用模板「${tpl.name}」，点击「保存策略」生效`);
}

async function savePolicy() {
  if (!session.isAdmin) return;
  savingPolicy.value = true;
  try {
    if (policyTarget.value === "default") {
      await api.updateDefaultPermissions(policyDraft.value);
      ElMessage.success("操作员默认策略已保存");
    } else if (selectedMember.value) {
      await api.updateMemberPermissions(selectedMember.value.id, {
        mode: policyMode.value,
        policy: policyMode.value === "custom" ? policyDraft.value : undefined,
      });
      ElMessage.success(`已更新 ${selectedMember.value.name} 的权限策略`);
    }
    await load(false);
    if (policyTarget.value === "default") selectDefaultPolicy();
    else if (selectedMember.value) selectMemberPolicy(selectedMember.value);
  } catch (exc) {
    ElMessage.error(exc instanceof Error ? exc.message : "保存失败");
  } finally {
    savingPolicy.value = false;
  }
}

// ---- 权限模板 ----
const templateDialogVisible = ref(false);
const editingTemplate = ref<PermissionTemplate | null>(null);
const templateSaving = ref(false);
const templateForm = reactive({
  name: "",
  desc: "",
  policy: normalizePolicy(null),
});

function openTemplateDialog(tpl?: PermissionTemplate) {
  editingTemplate.value = tpl ?? null;
  templateForm.name = tpl?.name ?? "";
  templateForm.desc = tpl?.desc ?? "";
  templateForm.policy = normalizePolicy(
    tpl ?? { ...defaultPolicy.value, features: defaultPolicy.value.features.slice(0, 4) },
  );
  templateDialogVisible.value = true;
}

async function submitTemplate() {
  if (!templateForm.name.trim()) {
    ElMessage.warning("请填写模板名称");
    return;
  }
  if (!templateForm.policy.features.length) {
    ElMessage.warning("请至少选择一项功能权限");
    return;
  }
  templateSaving.value = true;
  try {
    const payload = {
      name: templateForm.name.trim(),
      desc: templateForm.desc.trim(),
      ...templateForm.policy,
    };
    if (editingTemplate.value) {
      await api.updatePermissionTemplate(editingTemplate.value.id, payload);
      ElMessage.success("权限模板已更新");
    } else {
      await api.createPermissionTemplate(payload);
      ElMessage.success("权限模板已新增");
    }
    templateDialogVisible.value = false;
    await load(false);
  } catch (exc) {
    ElMessage.error(exc instanceof Error ? exc.message : "保存失败");
  } finally {
    templateSaving.value = false;
  }
}

async function removeTemplate(tpl: PermissionTemplate) {
  try {
    await ElMessageBox.confirm(
      `确认删除权限模板「${tpl.name}」？已套用该模板的成员权限不会自动变化。`,
      "删除权限模板",
      { type: "warning", confirmButtonText: "确认删除", cancelButtonText: "取消" },
    );
  } catch {
    return;
  }
  try {
    await api.deletePermissionTemplate(tpl.id);
    ElMessage.success(`已删除权限模板「${tpl.name}」`);
    await load(false);
  } catch (exc) {
    ElMessage.error(exc instanceof Error ? exc.message : "删除失败");
  }
}

// ---- 成员编辑 ----
const memberDialogVisible = ref(false);
const editingMember = ref<TeamMember | null>(null);
const saving = ref(false);
const memberForm = reactive({
  name: "",
  username: "",
  email: "",
  dingtalk_mobile: "",
  account_type: "operator" as AccountType,
});

function lastLoginText(member: TeamMember): string {
  return member.last_login_at ? formatDateTime(member.last_login_at) : "从未登录";
}

function openMemberDialog(member?: TeamMember) {
  if (!session.isAdmin) return;
  editingMember.value = member ?? null;
  memberForm.name = member?.name ?? "";
  memberForm.username = member?.username ?? "";
  memberForm.email = member?.email ?? "";
  memberForm.dingtalk_mobile = member?.dingtalk_mobile ?? "";
  memberForm.account_type = member?.account_type ?? "operator";
  memberDialogVisible.value = true;
}

// ---- 一次性临时密码展示 ----
const credDialogVisible = ref(false);
const credInfo = reactive({ name: "", username: "", password: "", expiresAt: "" });

function openCredentialDialog(info: { name: string; username: string; password: string; expiresAt: string }) {
  Object.assign(credInfo, info);
  credDialogVisible.value = true;
}

async function copyCredential() {
  try {
    await navigator.clipboard.writeText(credInfo.password);
    ElMessage.success("临时密码已复制");
  } catch {
    ElMessage.warning("复制失败，请手动选择复制");
  }
}

// ---- 管理员重置密码（二次确认） ----
const resetDialogVisible = ref(false);
const resetTarget = ref<TeamMember | null>(null);
const resetSaving = ref(false);
const resetForm = reactive({ adminPassword: "", reason: "" });

function openResetDialog(member: TeamMember) {
  if (!session.isAdmin) return;
  resetTarget.value = member;
  resetForm.adminPassword = "";
  resetForm.reason = "";
  resetDialogVisible.value = true;
}

async function submitResetPassword() {
  if (!resetTarget.value) return;
  if (!resetForm.adminPassword) {
    ElMessage.warning("请输入当前管理员密码以确认身份");
    return;
  }
  resetSaving.value = true;
  try {
    const target = resetTarget.value;
    const res = await api.resetMemberPassword(
      target.id,
      resetForm.adminPassword,
      resetForm.reason.trim(),
    );
    resetDialogVisible.value = false;
    resetForm.adminPassword = "";
    resetForm.reason = "";
    ElMessage.success(`已重置 ${res.member} 的登录密码`);
    openCredentialDialog({
      name: res.member,
      username: target.username,
      password: res.temp_password,
      expiresAt: res.temp_password_expires_at,
    });
    await load(false);
  } catch (exc) {
    ElMessage.error(exc instanceof Error ? exc.message : "重置失败");
  } finally {
    resetSaving.value = false;
  }
}

// ---- 离职交接 ----
const handoverVisible = ref(false);
const handoverLoading = ref(false);
const handoverSaving = ref(false);
const handoverTarget = ref<TeamMember | null>(null);
const handoverSummary = ref<MemberHandoverSummary | null>(null);
const handoverForm = reactive({ to: null as number | null, disable: true });
const handoverCandidates = computed(() =>
  (data.value?.members ?? []).filter(
    (item) => item.active && item.id !== handoverTarget.value?.id,
  ),
);

async function openHandoverDialog(member: TeamMember) {
  if (!session.isAdmin) return;
  handoverTarget.value = member;
  handoverSummary.value = null;
  handoverForm.to = null;
  handoverForm.disable = true;
  handoverVisible.value = true;
  handoverLoading.value = true;
  try {
    handoverSummary.value = await api.memberHandover(member.id);
    handoverForm.to = handoverCandidates.value[0]?.id ?? null;
  } catch (exc) {
    ElMessage.error(exc instanceof Error ? exc.message : "加载交接信息失败");
    handoverVisible.value = false;
  } finally {
    handoverLoading.value = false;
  }
}

async function submitHandover() {
  if (!handoverTarget.value || !handoverSummary.value) return;
  if (!handoverForm.to) {
    ElMessage.warning("请选择接手成员");
    return;
  }
  handoverSaving.value = true;
  try {
    const res = await api.handoverMember(
      handoverTarget.value.id,
      handoverForm.to,
      handoverForm.disable,
    );
    let message = `已交接：转交案件 ${res.asset_count} 件、未完成待办 ${res.task_count} 项给 ${res.to_name}`;
    if (res.disabled) message += "，原账号已停用";
    ElMessage.success(message);
    handoverVisible.value = false;
    await load(false);
  } catch (exc) {
    ElMessage.error(exc instanceof Error ? exc.message : "交接失败");
  } finally {
    handoverSaving.value = false;
  }
}

function canForceLogout(member: TeamMember): boolean {
  if (member.id === session.user.id) return member.active_sessions > 1;
  return member.active_sessions > 0;
}

function forceLogoutLabel(member: TeamMember): string {
  if (member.id === session.user.id) {
    const others = Math.max(0, member.active_sessions - 1);
    return others > 0 ? `强制下线其他设备（${others}）` : "强制下线（仅当前设备）";
  }
  return member.active_sessions ? `强制下线（${member.active_sessions}）` : "强制下线";
}

async function forceLogoutMember(member: TeamMember) {
  const isSelf = member.id === session.user.id;
  if (!canForceLogout(member)) return;
  try {
    await ElMessageBox.confirm(
      isSelf
        ? "确认将当前账号的其他登录设备全部下线？当前设备保持登录。"
        : `确认将「${member.name}」的全部登录设备强制下线？`,
      isSelf ? "下线其他设备" : "强制下线",
      { type: "warning", confirmButtonText: "确认下线", cancelButtonText: "取消" },
    );
  } catch {
    return;
  }
  try {
    const res = await api.forceLogoutMember(member.id);
    ElMessage.success(
      isSelf
        ? `已下线其余 ${res.revoked} 个登录设备，当前设备保持登录`
        : `已强制下线，清理 ${res.revoked} 个会话`,
    );
    await load(false);
  } catch (exc) {
    ElMessage.error(exc instanceof Error ? exc.message : "操作失败");
  }
}

async function handleMemberCommand(command: string, member: TeamMember) {
  if (!session.isAdmin) return;
  if (command === "edit") openMemberDialog(member);
  else if (command === "reset") openResetDialog(member);
  else if (command === "handover") await openHandoverDialog(member);
  else if (command === "force_logout") await forceLogoutMember(member);
  else if (command === "toggle") await toggleMember(member);
  else if (command === "delete") await removeMember(member);
}

function isCurrentOperator(member: TeamMember): boolean {
  return member.name === session.displayName;
}

async function submitMember() {
  if (!session.isAdmin) return;
  if (!memberForm.name.trim()) {
    ElMessage.warning("请填写成员姓名");
    return;
  }
  if (!editingMember.value && !/^[a-zA-Z][a-zA-Z0-9._-]{1,63}$/.test(memberForm.username.trim())) {
    ElMessage.warning("登录账号需为 2-64 位英文字母/数字，且以字母开头");
    return;
  }
  if (memberForm.email.trim() && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(memberForm.email.trim())) {
    ElMessage.warning("邮箱格式不正确");
    return;
  }
  saving.value = true;
  try {
    const payload = {
      name: memberForm.name.trim(),
      username: memberForm.username.trim(),
      email: memberForm.email.trim(),
      dingtalk_mobile: memberForm.dingtalk_mobile.trim(),
      system_role: memberForm.account_type,
    };
    if (editingMember.value) {
      await api.updateMember(editingMember.value.id, {
        ...payload,
        active: editingMember.value.active,
      });
      ElMessage.success("成员信息已更新");
      memberDialogVisible.value = false;
    } else {
      const created = await api.inviteMember(payload);
      memberDialogVisible.value = false;
      if (created.temp_password) {
        openCredentialDialog({
          name: created.name,
          username: created.username,
          password: created.temp_password,
          expiresAt: created.temp_password_expires_at ?? "",
        });
      } else {
        ElMessage.success(`已添加 ${created.name}`);
      }
    }
    await load(false);
  } catch (exc) {
    ElMessage.error(exc instanceof Error ? exc.message : "保存失败");
  } finally {
    saving.value = false;
  }
}

async function toggleMember(member: TeamMember) {
  const enabling = !member.active;
  if (!session.isAdmin) return;
  try {
    await ElMessageBox.confirm(
      enabling ? `确认重新启用「${member.name}」？` : `确认停用「${member.name}」？停用后将不再参与系统操作。`,
      enabling ? "启用成员" : "停用成员",
      { type: "warning", confirmButtonText: "确认", cancelButtonText: "取消" },
    );
    await api.updateMember(member.id, {
      name: member.name,
      email: member.email,
      dingtalk_mobile: member.dingtalk_mobile ?? "",
      system_role: member.account_type,
      active: enabling,
    });
    ElMessage.success(enabling ? "成员已启用" : "成员已停用");
    await load(false);
  } catch (exc) {
    if (exc !== "cancel" && exc !== "close") {
      ElMessage.error(exc instanceof Error ? exc.message : "操作失败");
    }
  }
}

async function removeMember(member: TeamMember) {
  if (!session.isAdmin) return;
  try {
    await ElMessageBox.confirm(
      `确认删除「${member.name}」？删除后不可恢复，其负责案件仍会保留原负责人姓名。`,
      "删除成员",
      { type: "warning", confirmButtonText: "删除", cancelButtonText: "取消" },
    );
    await api.deleteMember(member.id);
    ElMessage.success(`成员 ${member.name} 已删除`);
    await load(false);
  } catch (exc) {
    if (exc !== "cancel" && exc !== "close") {
      ElMessage.error(exc instanceof Error ? exc.message : "删除失败");
    }
  }
}

// ---- 操作审计 ----
type AuditFilterValue = "all" | "member" | "permission" | "template";
const auditLogs = ref<AuditLogItem[]>([]);
const auditLoading = ref(false);
const auditFilter = ref<AuditFilterValue>("all");
const auditFilters: { value: AuditFilterValue; label: string }[] = [
  { value: "all", label: "全部" },
  { value: "member", label: "成员管理" },
  { value: "permission", label: "权限配置" },
  { value: "template", label: "模板管理" },
];

const AUDIT_ACTION_LABELS: Record<string, string> = {
  "account.member.create": "新增成员",
  "account.member.update": "修改成员",
  "account.member.enable": "启用成员",
  "account.member.disable": "停用成员",
  "account.member.delete": "删除成员",
  "account.member.reset_password": "重置密码",
  "account.member.force_logout": "强制下线",
  "account.member.handover": "离职交接",
  "account.dingtalk.bind": "绑定钉钉",
  "account.dingtalk.unbind": "解绑钉钉",
  "auth.session.revoke": "下线设备",
  "account.permission.update": "成员权限",
  "account.permission.defaults": "默认权限",
  "account.template.create": "新增模板",
  "account.template.update": "修改模板",
  "account.template.delete": "删除模板",
  "auth.change_password": "修改密码",
};

function auditActionLabel(action: string): string {
  return AUDIT_ACTION_LABELS[action] ?? "账号操作";
}

function auditTone(action: string): string {
  if (action.startsWith("account.template.")) return "template";
  if (action.startsWith("account.permission.")) return "permission";
  if (action === "auth.change_password" || action === "account.member.reset_password") return "password";
  return "member";
}

const filteredAuditLogs = computed(() =>
  auditLogs.value.filter((log) => {
    if (auditFilter.value === "all") return true;
    if (auditFilter.value === "member") {
      return log.action.startsWith("account.member.") || log.action === "auth.change_password";
    }
    if (auditFilter.value === "permission") return log.action.startsWith("account.permission.");
    return log.action.startsWith("account.template.");
  }),
);

async function loadAudit() {
  auditLoading.value = true;
  try {
    const [accountRes, passwordRes] = await Promise.all([
      api.auditLogs({ limit: 200, action: "account." }),
      api.auditLogs({ limit: 50, action: "auth.change_password" }),
    ]);
    auditLogs.value = [...accountRes.items, ...passwordRes.items]
      .sort((a, b) => b.id - a.id)
      .slice(0, 200);
  } catch (exc) {
    ElMessage.error(exc instanceof Error ? exc.message : "加载账号操作审计失败");
  } finally {
    auditLoading.value = false;
  }
}

watch(tab, (value) => {
  if (value === "audit" && session.isAdmin) loadAudit();
});

async function load(syncPolicy = true) {
  const payload = await api.team();
  data.value = payload;
  if (syncPolicy) {
    selectDefaultPolicy();
  } else if (policyTarget.value !== "default") {
    const fresh = payload.members.find((m) => m.id === policyTarget.value);
    if (fresh) selectMemberPolicy(fresh);
  }
}

onMounted(load);
</script>

<style scoped>
.metric-strip {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  margin-top: 20px;
}

.metric-tile {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 14px 16px;
  border: 1px solid var(--line);
  border-radius: var(--radius-lg);
  background: var(--surface);
}

.metric-label { color: var(--muted-strong); font-size: var(--fs-xs); }
.metric-tile strong { color: var(--ink); font-size: var(--fs-2xl); font-weight: 600; line-height: 1.2; }
.metric-hint { color: var(--muted); font-size: var(--fs-2xs); }

.tabs {
  display: flex;
  gap: 6px;
  margin: 22px 0 14px;
  border-bottom: 1px solid var(--line);
}

.tab {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 9px 15px 11px;
  border: none;
  border-bottom: 2px solid transparent;
  background: transparent;
  color: var(--muted-strong);
  font-size: var(--fs-sm);
  cursor: pointer;
}
.tab:hover { color: var(--primary); }
.tab.active { border-bottom-color: var(--primary); color: var(--primary); font-weight: 600; }
.tab-count {
  padding: 1px 7px;
  border-radius: 10px;
  background: var(--surface-soft);
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}
.tab.active .tab-count { background: var(--primary-soft); color: var(--primary); }

.card {
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--surface);
  box-shadow: var(--shadow);
}

.card-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  padding: 20px 22px 16px;
}
.card-title { margin: 0; color: var(--ink); font-size: var(--fs-lg); font-weight: 600; }
.card-subtitle {
  margin: 5px 0 0;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  line-height: 1.55;
}
.identity-line { flex-shrink: 0; color: var(--muted-strong); font-size: var(--fs-xs); }
.identity-line strong { margin-left: 6px; color: var(--ink); font-weight: 600; }
.identity-type {
  margin-left: 6px;
  padding: 2px 8px;
  border-radius: var(--radius-pill);
  background: var(--primary-soft);
  color: var(--primary);
  font-size: var(--fs-2xs);
}

.member-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 0 22px 12px;
}
.type-filters { display: flex; gap: 4px; }
.type-filter {
  padding: 5px 12px;
  border: 1px solid transparent;
  border-radius: var(--radius-pill);
  background: transparent;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  cursor: pointer;
}
.type-filter:hover { color: var(--primary); }
.type-filter.active {
  border-color: #c5d9c9;
  background: var(--primary-soft);
  color: var(--primary);
  font-weight: 600;
}

.table-scroll { overflow-x: auto; }

.team-table { width: 100%; border-collapse: collapse; font-size: var(--fs-xs); }
.team-table th {
  padding: 10px 16px;
  border-top: 1px solid var(--line-soft);
  border-bottom: 1px solid var(--line);
  background: var(--surface-soft);
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  font-weight: 600;
  text-align: left;
  white-space: nowrap;
}
.team-table td {
  padding: 13px 16px;
  border-bottom: 1px solid var(--line);
  color: var(--ink-2);
}
.team-table tr.is-off { opacity: 0.55; }
.op-col { text-align: center; white-space: nowrap; }

.member { display: flex; align-items: center; gap: 10px; }
.avatar {
  display: grid;
  width: 34px;
  height: 34px;
  border-radius: 50%;
  background: var(--primary-soft);
  color: var(--primary);
  font-size: var(--fs-xs);
  font-weight: 600;
  place-items: center;
  flex-shrink: 0;
}
.avatar.small { width: 28px; height: 28px; font-size: var(--fs-2xs); }
.avatar.admin { background: var(--beige); color: var(--beige-ink-strong); }
.avatar.operator { background: var(--blue); color: var(--blue-ink); }
.avatar.viewer { background: var(--gray); color: var(--gray-ink); }

.member-name {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 5px;
  color: var(--ink);
  font-size: var(--fs-sm);
  font-weight: 600;
}
.member-mail, .member-login {
  margin-top: 2px;
  color: var(--muted);
  font-size: var(--fs-2xs);
}
.member-login { white-space: nowrap; }

.current-badge, .pwd-badge, .ding-badge, .online-badge {
  padding: 1px 6px;
  border-radius: 8px;
  font-size: var(--fs-2xs);
  font-weight: 500;
}
.current-badge { background: var(--primary-soft); color: var(--primary); }
.pwd-badge { background: var(--beige); color: var(--beige-ink-strong); }
.ding-badge { background: var(--blue); color: var(--blue-ink); }
.online-badge { background: var(--green); color: var(--green-ink); }

.username-cell {
  padding: 2px 7px;
  border-radius: 5px;
  background: var(--surface-soft);
  color: var(--ink-2);
  font-size: var(--fs-xs);
}

.type-badge, .perm-mode-badge, .state-badge {
  display: inline-flex;
  align-items: center;
  padding: 3px 9px;
  border-radius: 9px;
  font-size: var(--fs-xs);
  white-space: nowrap;
}
.type-badge.admin, .perm-mode-badge.admin { background: var(--beige); color: var(--beige-ink-strong); }
.type-badge.operator, .perm-mode-badge.default { background: var(--primary-soft); color: var(--primary); }
.type-badge.viewer, .perm-mode-badge.readonly { background: var(--gray); color: var(--gray-ink); }
.perm-mode-badge.custom { background: var(--violet); color: var(--violet-ink); }
.state-badge.on { background: var(--green); color: var(--green-ink); }
.state-badge.off { background: var(--gray); color: var(--gray-ink); }
.empty-dash { color: var(--empty-dash); }

.workload { color: var(--primary); text-decoration: none; }
.workload:hover { text-decoration: underline; }
.row-actions { display: flex; justify-content: center; align-items: center; gap: 12px; }
.op-actions { gap: 14px; }
.op-actions :deep(.el-dropdown) { line-height: 1; }
.link-btn {
  padding: 0;
  border: none;
  background: transparent;
  color: var(--primary);
  font-size: var(--fs-xs);
  cursor: pointer;
}
.link-btn:hover { text-decoration: underline; }
.link-btn.danger { color: var(--red-ink); }
.more-btn { display: inline-flex; align-items: center; gap: 2px; }
.muted-text { color: var(--muted-strong); font-size: var(--fs-xs); }
.table-note {
  margin: 0;
  padding: 12px 22px;
  border-top: 1px solid var(--line);
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}
.perm-empty { padding: 22px !important; color: var(--muted-strong); font-size: var(--fs-xs); text-align: center; }

/* 权限中心主从布局 */
.perm-workspace {
  display: grid;
  grid-template-columns: 296px minmax(0, 1fr);
  gap: 14px;
  align-items: start;
}
.perm-rail {
  display: flex;
  flex-direction: column;
  gap: 12px;
  position: sticky;
  top: 76px;
}
.rail-card { padding: 14px 12px; }
.rail-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 2px 6px 10px;
  color: var(--ink);
  font-size: var(--fs-sm);
}
.rail-sub { color: var(--muted); font-size: var(--fs-2xs); font-weight: 400; }
.rail-item {
  display: flex;
  align-items: center;
  gap: 9px;
  width: 100%;
  padding: 9px 10px;
  border: 1px solid transparent;
  border-radius: var(--radius-md);
  background: transparent;
  text-align: left;
  cursor: pointer;
}
.rail-item:hover { background: var(--surface-soft); }
.rail-item.active { border-color: #c5d9c9; background: var(--primary-soft); }
.rail-item.is-off { opacity: 0.55; }
.rail-icon {
  display: grid;
  width: 28px;
  height: 28px;
  border-radius: 8px;
  background: var(--beige);
  color: var(--beige-ink-strong);
  font-size: var(--fs-2xs);
  font-weight: 700;
  place-items: center;
  flex-shrink: 0;
}
.rail-meta { display: flex; flex-direction: column; gap: 2px; min-width: 0; flex: 1; }
.rail-name {
  color: var(--ink);
  font-size: var(--fs-xs);
  font-weight: 600;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.rail-desc { color: var(--muted); font-size: var(--fs-2xs); }
.rail-count { color: var(--muted); font-size: var(--fs-2xs); flex-shrink: 0; }
.custom-dot { width: 6px; height: 6px; border-radius: 50%; background: var(--violet-ink); flex-shrink: 0; }
.rail-divider {
  display: flex;
  justify-content: space-between;
  padding: 12px 8px 6px;
  color: var(--muted);
  font-size: var(--fs-2xs);
  border-top: 1px solid var(--line-soft);
  margin-top: 8px;
}
.rail-list { max-height: 330px; overflow-y: auto; }
.rail-empty { padding: 14px 8px; color: var(--muted); font-size: var(--fs-xs); text-align: center; }
.tpl-rail .tpl-list { display: flex; flex-direction: column; gap: 8px; }
.tpl-item {
  padding: 10px;
  border: 1px solid var(--line);
  border-radius: var(--radius-md);
  background: var(--surface-soft);
}
.tpl-head { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
.tpl-name { color: var(--ink); font-size: var(--fs-xs); font-weight: 600; }
.tpl-count { color: var(--muted); font-size: var(--fs-2xs); }
.tpl-desc { margin: 5px 0 8px; color: var(--muted); font-size: var(--fs-2xs); line-height: 1.45; }
.tpl-foot { display: flex; justify-content: space-between; align-items: center; gap: 8px; }

.editor-card {
  display: flex;
  flex-direction: column;
  min-height: 620px;
  padding: 20px 22px 0;
}
.editor-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  padding-bottom: 16px;
  border-bottom: 1px solid var(--line);
}
.editor-eyebrow { color: var(--primary); font-size: var(--fs-2xs); font-weight: 600; letter-spacing: 0.04em; }
.editor-title {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 4px 0 5px;
  color: var(--ink);
  font-size: var(--fs-xl);
  font-weight: 600;
}
.editor-sub { margin: 0; color: var(--muted-strong); font-size: var(--fs-xs); line-height: 1.55; }
.mode-switch { flex-shrink: 0; }
.default-preview {
  margin: 16px 0;
  padding: 14px 16px;
  border: 1px dashed #cbd8cd;
  border-radius: var(--radius-md);
  background: var(--surface-soft);
}
.default-preview-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  color: var(--ink);
  font-size: var(--fs-sm);
}
.chip-row { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 10px; }
.soft-chip {
  padding: 3px 9px;
  border-radius: var(--radius-pill);
  background: var(--surface);
  border: 1px solid var(--line);
  color: var(--ink-2);
  font-size: var(--fs-2xs);
}
.default-preview-tip { margin: 10px 0 0; color: var(--muted); font-size: var(--fs-xs); }
.editor-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin: 12px -22px 0;
  padding: 12px 22px;
  border-top: 1px solid var(--line);
  background: var(--surface-soft);
  border-radius: 0 0 var(--radius) var(--radius);
}
.foot-actions { display: flex; gap: 8px; }

.tpl-dialog { display: flex; flex-direction: column; gap: 14px; max-height: 68vh; overflow: hidden; }
.tpl-dialog-fields { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
.tpl-dialog :deep(.matrix) { min-height: 0; }

/* 表单 / 审计 */
.invite-form { display: flex; flex-direction: column; gap: 14px; }
.invite-field { display: flex; flex-direction: column; gap: 6px; }
.invite-field label { color: var(--ink-2); font-size: var(--fs-xs); font-weight: 600; }
.req { color: var(--red-ink); }
.invite-hint { margin: 0; color: var(--muted-strong); font-size: var(--fs-xs); }
.invite-note {
  display: flex;
  align-items: flex-start;
  gap: 7px;
  padding: 9px 11px;
  border: 1px solid var(--line);
  border-radius: var(--radius-input);
  background: var(--primary-soft);
  color: var(--primary);
  font-size: var(--fs-xs);
  line-height: 1.55;
}
.invite-note :deep(svg) { flex: none; margin-top: 2px; }
.reset-tip {
  padding: 10px 12px;
  border: 1px solid var(--line);
  border-radius: var(--radius-input);
  background: var(--beige);
  color: var(--beige-ink-strong);
  font-size: var(--fs-xs);
  line-height: 1.65;
}
.handover-stats { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
.handover-stats > div {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  padding: 10px 12px;
  border: 1px solid var(--line);
  border-radius: 9px;
  background: var(--surface-soft);
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}
.handover-stats strong { color: var(--primary); font-size: var(--fs-lg); font-weight: 700; }
.handover-check { display: flex; align-items: center; gap: 8px; color: var(--ink-2); font-size: var(--fs-xs); cursor: pointer; }
.handover-check input { width: 14px; height: 14px; accent-color: var(--primary); }
.handover-loading { padding: 24px 0; color: var(--muted-strong); font-size: var(--fs-xs); text-align: center; }

.cred-box { display: flex; flex-direction: column; gap: 10px; }
.cred-tip { color: var(--ink-2); font-size: var(--fs-xs); line-height: 1.6; }
.cred-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 9px 12px;
  border: 1px solid var(--line);
  border-radius: 9px;
  background: var(--surface-soft);
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}
.cred-row > span:first-child { flex: none; width: 64px; }
.cred-row code { color: var(--ink); font-family: ui-monospace, SFMono-Regular, Consolas, monospace; font-size: var(--fs-sm); }
.cred-row .cred-pwd {
  flex: 1;
  padding: 4px 8px;
  border: 1px dashed var(--green-ink);
  border-radius: var(--radius-sm);
  background: var(--primary-soft);
  color: var(--primary);
  font-weight: 700;
  letter-spacing: 0.5px;
  user-select: all;
}
.cred-warn { color: var(--muted-strong); font-size: var(--fs-2xs); line-height: 1.55; }

.tpl-card-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  border-bottom: 1px solid var(--line);
}
.audit-card { overflow: hidden; }
.audit-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 10px;
  padding: 12px 22px 0;
}
.audit-filter { display: inline-flex; flex-wrap: wrap; gap: 6px; }
.audit-filter-btn {
  padding: 4px 12px;
  border: 1px solid var(--line);
  border-radius: 999px;
  background: var(--surface);
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  cursor: pointer;
}
.audit-filter-btn:hover { border-color: var(--primary); color: var(--primary); }
.audit-filter-btn.active {
  border-color: var(--primary);
  background: var(--primary-soft);
  color: var(--primary);
  font-weight: 600;
}
.audit-table th, .audit-table td { vertical-align: top; }
.audit-time, .audit-ip { white-space: nowrap; color: var(--muted-strong); }
.audit-summary { min-width: 240px; color: var(--ink-2); line-height: 1.55; word-break: break-word; }
.audit-badge {
  display: inline-block;
  padding: 1px 8px;
  border-radius: 9px;
  background: var(--gray);
  color: var(--gray-ink);
  font-size: var(--fs-xs);
  white-space: nowrap;
}
.audit-badge.member { background: var(--blue); color: var(--blue-ink); }
.audit-badge.permission { background: var(--green); color: var(--primary); }
.audit-badge.template { background: var(--violet); color: var(--violet-ink); }
.audit-badge.password { background: var(--beige); color: var(--beige-ink-strong); }

.dialog-footer { display: flex; gap: 10px; }

@media (max-width: 1100px) {
  .metric-strip { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .perm-workspace { grid-template-columns: 1fr; }
  .perm-rail { position: static; }
}
@media (max-width: 980px) {
  .tabs { overflow-x: auto; white-space: nowrap; scrollbar-width: thin; }
  .team-table { min-width: 860px; }
}
</style>

<!-- 非 scoped：append-to-body 使下拉菜单脱离组件 DOM -->
<style>
.danger-item { color: var(--red-ink) !important; }
</style>
