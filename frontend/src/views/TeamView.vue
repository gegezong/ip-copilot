<template>
  <div class="page">
    <section class="page-head">
      <div>
        <h1 class="page-title">人员管理</h1>
        <p class="page-subtitle">区分管理员、操作员与只读用户，让权限与分工一目了然。</p>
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
        :class="{ active: tab === 'roles' }"
        type="button"
        role="tab"
        :aria-selected="tab === 'roles'"
        @click="tab = 'roles'"
      >
        业务角色
        <span class="tab-count">{{ data?.roles.length ?? 0 }}</span>
      </button>
      <button
        class="tab"
        :class="{ active: tab === 'permissions' }"
        type="button"
        role="tab"
        :aria-selected="tab === 'permissions'"
        @click="tab = 'permissions'"
      >
        功能权限
        <span class="tab-count">{{ defaultPerms.length }}</span>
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
      <div class="card-head">
        <div>
          <h2 class="card-title">系统成员</h2>
          <p class="card-subtitle">
            成员与登录账号一一对应；管理员负责系统配置，操作员按功能权限开展业务，只读用户仅查看与导出。
          </p>
        </div>
        <div class="identity-line">
          当前登录用户
          <strong>{{ session.displayName || "未登录" }}</strong>
        </div>
      </div>

      <table class="team-table">
        <thead>
          <tr>
            <th>成员</th>
            <th>登录账号</th>
            <th>系统角色</th>
            <th>业务角色</th>
            <th>负责案件</th>
            <th>状态</th>
            <th class="op-col">操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="member in data?.members ?? []" :key="member.id" :class="{ 'is-off': !member.active }">
            <td>
              <div class="member">
                <span class="avatar" :class="member.system_role">{{ initials(member.name) }}</span>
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
            <td><span class="sys-badge" :class="member.system_role">{{ systemRoleLabel(member.system_role) }}</span></td>
            <td>
              <div class="role-tags">
                <span v-for="role in member.roles" :key="role" class="role-tag">{{ role }}</span>
                <span v-if="!member.roles.length" class="muted empty-dash">–</span>
              </div>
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
                <button class="link-btn" type="button" @click="openMemberDialog(member)">编辑</button>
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
                      <el-dropdown-item
                        v-if="member.system_role === 'operator'"
                        command="permissions"
                      >
                        配置功能权限
                      </el-dropdown-item>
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
        </tbody>
      </table>
      <p class="table-note">
        成员与登录账号一一对应，停用后该账号将无法登录；管理员负责系统配置与成员管理，操作员按功能权限开展业务，只读用户仅可查看与导出。
      </p>
    </section>

    <!-- 业务角色 -->
    <section v-show="tab === 'roles'" class="card role-card">
      <div class="card-head">
        <div>
          <h2 class="card-title">业务角色字典</h2>
          <p class="card-subtitle">
            内部岗位供系统成员选用；外部对接（如发明人、代理工作人员）仅作为案件中的联系角色。
          </p>
        </div>
        <button
          v-if="session.isAdmin"
          class="btn btn-ghost"
          type="button"
          @click="openRoleDialog()"
        >
          <AppIcon name="plus" :size="14" />
          新增角色
        </button>
      </div>

      <div class="role-grid">
        <div v-for="role in data?.roles ?? []" :key="role.id" class="role-item" :class="{ 'is-off': !role.active }">
          <div class="role-item-head">
            <span class="role-dot" :class="role.kind"></span>
            <strong>{{ role.name }}</strong>
            <span class="kind-badge" :class="role.kind">
              {{ role.kind === "internal" ? "内部岗位" : "外部对接" }}
            </span>
            <span v-if="!role.active" class="state-badge off">已停用</span>
          </div>
          <p class="role-item-desc">{{ role.desc || "暂无说明" }}</p>
          <div class="role-item-foot">
            <span class="muted">{{ role.member_count }} 位成员</span>
            <div v-if="session.isAdmin" class="row-actions">
              <button class="link-btn" type="button" @click="openRoleMembersDialog(role)">查看成员</button>
              <button class="link-btn" type="button" @click="openRoleDialog(role)">编辑</button>
              <button class="link-btn danger" type="button" @click="removeRole(role)">删除</button>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- 功能权限 -->
    <section v-show="tab === 'permissions'" class="perm-layout">
      <div class="card perm-card">
        <div class="card-head tpl-card-head">
          <div>
            <h2 class="card-title">权限模板</h2>
            <p class="card-subtitle">
              把常用的功能组合保存为模板，配置默认权限或成员个性化权限时可一键套用。
            </p>
          </div>
          <button
            v-if="session.isAdmin"
            class="btn btn-ghost btn-small"
            type="button"
            @click="openTemplateDialog()"
          >
            <AppIcon name="plus" :size="13" />
            新增模板
          </button>
        </div>
        <div v-if="templates.length" class="tpl-grid">
          <div v-for="tpl in templates" :key="tpl.id" class="tpl-item">
            <div class="tpl-head">
              <span class="tpl-name">{{ tpl.name }}</span>
              <span class="tpl-count">{{ tpl.features.length }} 项</span>
            </div>
            <p class="tpl-desc">{{ tpl.desc || "暂无说明" }}</p>
            <div class="fp-chips">
              <span v-for="key in tpl.features" :key="key" class="fp-chip">
                {{ featureLabels[key] ?? key }}
              </span>
            </div>
            <div v-if="session.isAdmin" class="tpl-foot">
              <button class="link-btn" type="button" @click="applyTemplateToDefaults(tpl)">
                套用到默认配置
              </button>
              <div class="row-actions">
                <button class="link-btn" type="button" @click="openTemplateDialog(tpl)">编辑</button>
                <button class="link-btn danger" type="button" @click="removeTemplate(tpl)">删除</button>
              </div>
            </div>
          </div>
        </div>
        <div v-else class="perm-empty">
          暂无权限模板，可点击「新增模板」创建常用功能组合。
        </div>
      </div>

      <div class="card perm-card">
        <div class="card-head">
          <div>
            <h2 class="card-title">操作员默认开放功能</h2>
            <p class="card-subtitle">
              未单独配置权限的操作员统一继承以下功能；管理员固定拥有全部功能，只读用户固定仅查看与导出，均不受此配置影响。
            </p>
          </div>
        </div>
        <div class="fp-groups">
          <div v-for="group in featureGroups" :key="group.name" class="fp-group">
            <div class="fp-group-title">{{ group.name }}</div>
            <div class="fp-grid">
              <label
                v-for="feature in group.features"
                :key="feature.key"
                class="fp-item"
                :class="{ checked: defaultPerms.includes(feature.key) }"
              >
                <input
                  type="checkbox"
                  :checked="defaultPerms.includes(feature.key)"
                  :disabled="!session.isAdmin"
                  @change="toggleDefaultFeature(feature.key)"
                />
                <div>
                  <div class="fp-item-title">{{ feature.label }}</div>
                  <div class="fp-item-desc">{{ feature.desc }}</div>
                </div>
              </label>
            </div>
          </div>
        </div>
        <div class="fp-foot">
          <span class="muted-text">已选 {{ defaultPerms.length }} / {{ featureCatalog.length }} 项功能</span>
          <button
            v-if="session.isAdmin"
            class="btn btn-primary"
            type="button"
            :disabled="!defaultsDirty || savingDefaults"
            @click="saveDefaultPermissions"
          >
            {{ savingDefaults ? "保存中…" : "保存默认配置" }}
          </button>
          <span v-else class="muted-text">仅管理员可修改默认权限</span>
        </div>
      </div>

      <div class="card perm-card">
        <div class="card-head">
          <div>
            <h2 class="card-title">成员功能权限</h2>
            <p class="card-subtitle">
              仅操作员可配置功能权限：未单独配置的沿用上方默认配置，也可针对指定操作员单独开放；只读用户固定仅查看与导出，不可配置。权限调整后成员刷新页面生效。
            </p>
          </div>
        </div>
        <table class="team-table">
          <thead>
            <tr>
              <th>成员</th>
              <th>登录账号</th>
              <th>权限模式</th>
              <th>生效功能</th>
              <th class="op-col">操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="member in nonAdminMembers" :key="member.id" :class="{ 'is-off': !member.active }">
              <td>
                <div class="member">
                  <span class="avatar" :class="member.system_role">{{ initials(member.name) }}</span>
                  <div>
                    <div class="member-name">
                      {{ member.name }}
                      <span class="role-inline">{{ systemRoleLabel(member.system_role) }}</span>
                    </div>
                    <div class="member-mail">{{ member.email || "未填写邮箱" }}</div>
                  </div>
                </div>
              </td>
              <td><code class="username-cell">{{ member.username }}</code></td>
              <td>
                <span
                  class="perm-mode-badge"
                  :class="{
                    custom: member.permission_mode === 'custom',
                    readonly: member.permission_mode === 'viewer',
                  }"
                >
                  {{
                    member.permission_mode === "viewer"
                      ? "只读固定"
                      : member.permission_mode === "custom"
                        ? "自定义"
                        : "沿用默认"
                  }}
                </span>
              </td>
              <td>
                <div v-if="member.permissions_effective.length" class="fp-chips">
                  <span v-for="key in member.permissions_effective" :key="key" class="fp-chip">
                    {{ featureLabels[key] ?? key }}
                  </span>
                </div>
                <span v-else class="muted-text">未开放任何功能</span>
              </td>
              <td class="op-col">
                <div class="row-actions">
                  <template v-if="session.isAdmin">
                    <button
                      v-if="member.system_role === 'operator'"
                      class="link-btn"
                      type="button"
                      @click="openPermDialog(member)"
                    >
                      配置权限
                    </button>
                    <span v-else class="muted-text">
                      {{ member.system_role === "auditor" ? "只读审计员不可配置" : "只读用户不可配置" }}
                    </span>
                  </template>
                  <span v-else class="muted-text">只读查看</span>
                </div>
              </td>
            </tr>
            <tr v-if="!nonAdminMembers.length">
              <td colspan="5" class="perm-empty">暂无操作员或只读用户成员；添加成员并选择「操作员」后即可配置功能权限。</td>
            </tr>
          </tbody>
        </table>
        <p class="table-note">
          操作员可被开放新建、编辑、删除案件、批量导入导出、流程推进、期限办理、待办复核、进展地图等功能；
          只读用户固定仅查看与数据导出；人员管理、系统设置等管理类操作仅管理员可执行。
        </p>
      </div>
    </section>

    <!-- 操作审计 -->
    <section v-show="tab === 'audit'" class="card audit-card">
      <div class="card-head tpl-card-head">
        <div>
          <h2 class="card-title">账号操作审计</h2>
          <p class="card-subtitle">
            记录成员账号、功能权限与权限模板的变更，以及操作人和来源 IP，便于追溯。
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
      <p class="table-note">
        仅展示成员管理、功能权限、权限模板与修改密码相关的操作记录，最多展示最近 200 条。
      </p>
    </section>

    <!-- 成员权限配置对话框 -->
    <el-dialog
      v-model="permDialogVisible"
      :title="permTarget ? `配置功能权限 · ${permTarget.name}` : '配置功能权限'"
      width="600px"
      :close-on-click-modal="false"
      append-to-body
    >
      <div class="fp-dialog">
        <el-radio-group v-model="permForm.mode">
          <el-radio value="default">沿用操作员默认配置</el-radio>
          <el-radio value="custom">自定义开放功能</el-radio>
        </el-radio-group>
        <div v-if="permForm.mode === 'default'" class="fp-default-preview">
          <span class="muted-text">当前默认开放：</span>
          <div v-if="defaultPerms.length" class="fp-chips">
            <span v-for="key in defaultPerms" :key="key" class="fp-chip">{{ featureLabels[key] ?? key }}</span>
          </div>
          <span v-else class="muted-text">未开放任何功能</span>
        </div>
        <template v-else>
          <div v-if="templates.length" class="fp-template-row">
            <span class="muted-text">套用模板：</span>
            <div class="fp-template-btns">
              <button
                v-for="tpl in templates"
                :key="tpl.id"
                class="fp-template-btn"
                type="button"
                :title="tpl.desc || tpl.name"
                @click="applyTemplateToMember(tpl)"
              >
                {{ tpl.name }}
              </button>
            </div>
          </div>
          <div class="fp-dialog-tools">
            <span class="muted-text">已选 {{ permForm.features.length }} / {{ featureCatalog.length }} 项</span>
            <div class="fp-tool-actions">
              <button class="link-btn" type="button" @click="selectAllPermFeatures">全选</button>
              <button class="link-btn" type="button" @click="clearPermFeatures">清空</button>
            </div>
          </div>
          <div class="fp-groups fp-dialog-groups">
            <div v-for="group in featureGroups" :key="group.name" class="fp-group">
              <div class="fp-group-title">{{ group.name }}</div>
              <div class="fp-grid">
                <label
                  v-for="feature in group.features"
                  :key="feature.key"
                  class="fp-item"
                  :class="{ checked: permForm.features.includes(feature.key) }"
                >
                  <input
                    type="checkbox"
                    :checked="permForm.features.includes(feature.key)"
                    @change="togglePermFeature(feature.key)"
                  />
                  <div>
                    <div class="fp-item-title">{{ feature.label }}</div>
                    <div class="fp-item-desc">{{ feature.desc }}</div>
                  </div>
                </label>
              </div>
            </div>
          </div>
        </template>
      </div>
      <template #footer>
        <span class="dialog-footer">
          <button class="btn btn-ghost" type="button" @click="permDialogVisible = false">取消</button>
          <button class="btn btn-primary" type="button" :disabled="permSaving" @click="submitMemberPermissions">
            {{ permSaving ? "保存中…" : "保存" }}
          </button>
        </span>
      </template>
    </el-dialog>

    <!-- 权限模板编辑对话框 -->
    <el-dialog
      v-model="templateDialogVisible"
      :title="editingTemplate ? '编辑权限模板' : '新增权限模板'"
      width="600px"
      :close-on-click-modal="false"
      append-to-body
    >
      <div class="fp-dialog">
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
        <div class="fp-dialog-tools">
          <span class="muted-text">
            已选 {{ templateForm.features.length }} / {{ featureCatalog.length }} 项功能
          </span>
          <div class="fp-tool-actions">
            <button class="link-btn" type="button" @click="selectAllTemplateFeatures">全选</button>
            <button class="link-btn" type="button" @click="clearTemplateFeatures">清空</button>
          </div>
        </div>
        <div class="fp-groups fp-dialog-groups">
          <div v-for="group in featureGroups" :key="group.name" class="fp-group">
            <div class="fp-group-title">{{ group.name }}</div>
            <div class="fp-grid">
              <label
                v-for="feature in group.features"
                :key="feature.key"
                class="fp-item"
                :class="{ checked: templateForm.features.includes(feature.key) }"
              >
                <input
                  type="checkbox"
                  :checked="templateForm.features.includes(feature.key)"
                  @change="toggleTemplateFeature(feature.key)"
                />
                <div>
                  <div class="fp-item-title">{{ feature.label }}</div>
                  <div class="fp-item-desc">{{ feature.desc }}</div>
                </div>
              </label>
            </div>
          </div>
        </div>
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
          <label>系统角色</label>
          <el-select
            v-model="memberForm.system_role"
            style="width: 100%"
            :disabled="!!editingMember && editingMember.id === session.user.id"
          >
            <el-option label="管理员 · 全部功能与系统管理" value="admin" />
            <el-option label="只读审计员 · 仅查看成员与审计日志" value="auditor" />
            <el-option label="操作员 · 按功能权限开展业务" value="operator" />
            <el-option label="只读用户 · 仅查看与导出" value="viewer" />
          </el-select>
          <p v-if="editingMember && editingMember.id === session.user.id" class="invite-hint">
            当前登录账号不能降级为只读用户
          </p>
        </div>
        <div class="invite-field">
          <label>业务角色（可多选）</label>
          <el-select
            v-model="memberForm.roles"
            multiple
            filterable
            collapse-tags
            placeholder="选择业务角色"
            style="width: 100%"
          >
            <el-option
              v-for="role in activeRoles"
              :key="role.id"
              :label="role.name"
              :value="role.name"
            />
          </el-select>
          <p class="invite-hint">一个人可以同时承担多个岗位</p>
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
              :label="`${member.name}（${systemRoleLabel(member.system_role)}）`"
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

    <!-- 角色编辑对话框 -->
    <el-dialog
      v-model="roleDialogVisible"
      :title="editingRole ? '编辑角色' : '新增角色'"
      width="440px"
      :close-on-click-modal="false"
      append-to-body
    >
      <div class="invite-form">
        <div class="invite-field">
          <label>角色名称 <span class="req">*</span></label>
          <el-input v-model="roleForm.name" placeholder="输入角色名称" maxlength="32" />
        </div>
        <div class="invite-field">
          <label>角色类型</label>
          <el-select v-model="roleForm.kind" style="width: 100%">
            <el-option label="内部岗位 · 系统成员可担任" value="internal" />
            <el-option label="外部对接 · 发明人 / 代理机构人员" value="external" />
          </el-select>
        </div>
        <div class="invite-field">
          <label>角色说明</label>
          <el-input v-model="roleForm.desc" placeholder="简要说明该角色职责" maxlength="128" />
        </div>
      </div>
      <template #footer>
        <span class="dialog-footer">
          <button class="btn btn-ghost" type="button" @click="roleDialogVisible = false">取消</button>
          <button class="btn btn-primary" type="button" :disabled="saving" @click="submitRole">
            {{ saving ? "保存中…" : "保存" }}
          </button>
        </span>
      </template>
    </el-dialog>
    <!-- 角色成员管理对话框：独立业务人员，内嵌表单 -->
    <el-dialog
      v-model="roleMembersVisible"
      :title="editingRoleMembers?.name ? `「${editingRoleMembers.name}」· 成员管理` : '成员管理'"
      width="600px"
      :close-on-click-modal="false"
      append-to-body
      class="role-members-dialog"
    >
      <div class="role-member-list">
        <!-- 内嵌表单 -->
        <div class="rm-form">
          <div class="rm-head">
            <strong>{{ editingRoleMember ? "编辑成员" : "添加成员" }}</strong>
            <span class="muted">{{ editingRoleMember ? "修改后保存" : "填完直接入库" }}</span>
          </div>
          <div class="rm-form-grid">
            <el-input v-model="roleMemberForm.name" placeholder="姓名 *" :disabled="roleMembersSaving" />
            <el-input v-model="roleMemberForm.company" placeholder="公司" :disabled="roleMembersSaving" />
            <el-input v-model="roleMemberForm.department" placeholder="部门" :disabled="roleMembersSaving" />
            <el-input v-model="roleMemberForm.function" placeholder="职能（如：案件统筹/对接代理/年费跟进）" :disabled="roleMembersSaving" />
          </div>
          <div class="rm-form-actions">
            <button
              v-if="editingRoleMember"
              class="btn btn-ghost"
              type="button"
              :disabled="roleMembersSaving"
              @click="cancelEditRoleMember"
            >
              取消
            </button>
            <button
              class="btn btn-primary"
              type="button"
              :disabled="!roleMemberForm.name.trim() || roleMembersSaving"
              @click="submitRoleMember"
            >
              {{ roleMembersSaving ? "保存中…" : editingRoleMember ? "保存" : "添加" }}
            </button>
          </div>
        </div>

        <!-- 当前成员列表 -->
        <div class="rm-section rm-list-section">
          <div class="rm-head">
            <strong>当前成员</strong>
            <span class="muted">{{ roleMembers.length }} 位</span>
          </div>
          <div v-if="!roleMembers.length" class="rm-empty">暂无成员，使用上方表单添加</div>
          <template v-else>
            <div class="rm-batch-bar">
              <label class="check-line">
                <input type="checkbox" class="row-check" :checked="allMembersSelected" :indeterminate.prop="someMembersSelected" @change="toggleSelectAllMembers" />
                全选
              </label>
              <button
                class="btn btn-ghost btn-small"
                type="button"
                :disabled="!selectedMemberIds.length || roleMembersSaving"
                @click="batchRemoveMembers"
              >
                批量移除（{{ selectedMemberIds.length }}）
              </button>
              <button
                v-if="editingRoleMembers?.name === '案件负责人'"
                class="btn btn-ghost btn-small"
                type="button"
                :disabled="roleMembersSaving"
                @click="syncFromHistoricalOwners"
              >
                从历史案件同步
              </button>
            </div>
            <ul class="rm-list">
              <li v-for="m in roleMembers" :key="m.member_id" class="rm-item" :class="{ selected: selectedMemberIds.includes(m.member_id) }">
                <input type="checkbox" class="row-check member-check" :checked="selectedMemberIds.includes(m.member_id)" @change="toggleSelectMember(m.member_id)" />
                <div class="rm-info">
                  <span class="avatar">{{ initials(m.name) }}</span>
                  <div class="rm-meta">
                    <div class="rm-name">{{ m.name }}</div>
                    <div v-if="m.company || m.department || m.function" class="rm-chips">
                      <span v-if="m.function" class="rm-chip rm-chip-fn">{{ m.function }}</span>
                      <span v-if="m.company" class="rm-chip">{{ m.company }}</span>
                      <span v-if="m.department" class="rm-chip rm-chip-dept">{{ m.department }}</span>
                    </div>
                  </div>
                </div>
                <div class="rm-item-actions">
                  <button class="link-btn" type="button" @click="editRoleMember(m)">编辑</button>
                  <button class="link-btn danger" type="button" @click="removeRoleMember(m)">移除</button>
                </div>
              </li>
            </ul>
          </template>
        </div>
      </div>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from "vue";
import { ElMessage, ElMessageBox } from "element-plus";
import AppIcon from "@/components/AppIcon.vue";
import { api } from "@/api/client";
import { useSessionStore } from "@/stores/session";
import type {
  AuditLogItem,
  BusinessRole,
  BusinessRoleMember,
  FeaturePermission,
  MemberHandoverSummary,
  PermissionTemplate,
  SystemRole,
  TeamMember,
  TeamPayload,
} from "@/types/ip";
import { formatDateTime, initials } from "@/utils/format";

const session = useSessionStore();

const data = ref<TeamPayload | null>(null);
const tab = ref<"members" | "roles" | "permissions" | "audit">("members");

const activeMembers = computed(() => (data.value?.members ?? []).filter((item) => item.active));
const activeRoles = computed(() => (data.value?.roles ?? []).filter((item) => item.active));

// ---- 功能权限 ----
const featureCatalog = computed<FeaturePermission[]>(
  () => data.value?.permission_feature_catalog ?? [],
);
const featureGroups = computed(() => {
  const groups: { name: string; features: FeaturePermission[] }[] = [];
  for (const feature of featureCatalog.value) {
    let group = groups.find((item) => item.name === feature.group);
    if (!group) {
      group = { name: feature.group, features: [] };
      groups.push(group);
    }
    group.features.push(feature);
  }
  return groups;
});
const featureLabels = computed<Record<string, string>>(() =>
  Object.fromEntries(featureCatalog.value.map((item) => [item.key, item.label])),
);
const nonAdminMembers = computed(() =>
  (data.value?.members ?? []).filter((item) => item.system_role !== "admin"),
);
const templates = computed<PermissionTemplate[]>(
  () => data.value?.permission_templates ?? [],
);

// 权限模板：新增 / 编辑 / 删除 / 套用
const templateDialogVisible = ref(false);
const editingTemplate = ref<PermissionTemplate | null>(null);
const templateSaving = ref(false);
const templateForm = reactive({
  name: "",
  desc: "",
  features: [] as string[],
});

function openTemplateDialog(tpl?: PermissionTemplate) {
  editingTemplate.value = tpl ?? null;
  templateForm.name = tpl?.name ?? "";
  templateForm.desc = tpl?.desc ?? "";
  templateForm.features = tpl ? [...tpl.features] : [];
  templateDialogVisible.value = true;
}

function toggleTemplateFeature(key: string) {
  const index = templateForm.features.indexOf(key);
  if (index >= 0) templateForm.features.splice(index, 1);
  else templateForm.features.push(key);
}

function selectAllTemplateFeatures() {
  templateForm.features = featureCatalog.value.map((item) => item.key);
}

function clearTemplateFeatures() {
  templateForm.features = [];
}

async function submitTemplate() {
  if (!templateForm.name.trim()) {
    ElMessage.warning("请填写模板名称");
    return;
  }
  if (!templateForm.features.length) {
    ElMessage.warning("请至少选择一项功能");
    return;
  }
  templateSaving.value = true;
  try {
    const payload = {
      name: templateForm.name.trim(),
      desc: templateForm.desc.trim(),
      features: [...templateForm.features],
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

function applyTemplateToDefaults(tpl: PermissionTemplate) {
  defaultPerms.value = tpl.features.filter((key) =>
    featureCatalog.value.some((feature) => feature.key === key),
  );
  ElMessage.success(`已套用模板「${tpl.name}」，请点击「保存默认配置」生效`);
}

function applyTemplateToMember(tpl: PermissionTemplate) {
  permForm.features = tpl.features.filter((key) =>
    featureCatalog.value.some((feature) => feature.key === key),
  );
  ElMessage.success(`已套用模板「${tpl.name}」`);
}

// 操作员默认开放功能
const defaultPerms = ref<string[]>([]);
const savedDefaults = ref<string[]>([]);
const savingDefaults = ref(false);
const defaultsDirty = computed(() => {
  const current = [...defaultPerms.value].sort();
  const saved = [...savedDefaults.value].sort();
  return current.length !== saved.length || current.some((key, index) => key !== saved[index]);
});

function toggleDefaultFeature(key: string) {
  if (!session.isAdmin) return;
  const index = defaultPerms.value.indexOf(key);
  if (index >= 0) defaultPerms.value.splice(index, 1);
  else defaultPerms.value.push(key);
}

async function saveDefaultPermissions() {
  savingDefaults.value = true;
  try {
    const res = await api.updateDefaultPermissions([...defaultPerms.value]);
    defaultPerms.value = [...res.features];
    savedDefaults.value = [...res.features];
    ElMessage.success("操作员默认开放功能已保存");
    await load();
  } catch (exc) {
    ElMessage.error(exc instanceof Error ? exc.message : "保存失败");
  } finally {
    savingDefaults.value = false;
  }
}

// 指定成员个性化权限
const permDialogVisible = ref(false);
const permTarget = ref<TeamMember | null>(null);
const permSaving = ref(false);
const permForm = reactive({
  mode: "default" as "default" | "custom",
  features: [] as string[],
});

function openPermDialog(member: TeamMember) {
  if (!session.isAdmin) return;
  if (member.system_role !== "operator") {
    ElMessage.warning("仅操作员可配置功能权限，请先将成员角色调整为操作员");
    return;
  }
  permTarget.value = member;
  const isCustom = member.permission_mode === "custom";
  permForm.mode = isCustom ? "custom" : "default";
  permForm.features = isCustom
    ? [...(member.permissions_custom ?? [])]
    : [...defaultPerms.value];
  permDialogVisible.value = true;
}

function togglePermFeature(key: string) {
  const index = permForm.features.indexOf(key);
  if (index >= 0) permForm.features.splice(index, 1);
  else permForm.features.push(key);
}

function selectAllPermFeatures() {
  permForm.features = featureCatalog.value.map((item) => item.key);
}

function clearPermFeatures() {
  permForm.features = [];
}

async function submitMemberPermissions() {
  if (!permTarget.value) return;
  permSaving.value = true;
  try {
    await api.updateMemberPermissions(permTarget.value.id, {
      mode: permForm.mode,
      features: permForm.mode === "custom" ? [...permForm.features] : [],
    });
    ElMessage.success(`已更新 ${permTarget.value.name} 的功能权限`);
    permDialogVisible.value = false;
    await load(false);
  } catch (exc) {
    ElMessage.error(exc instanceof Error ? exc.message : "保存失败");
  } finally {
    permSaving.value = false;
  }
}

const systemRoleLabel = (role: SystemRole): string =>
  ({ admin: "管理员", auditor: "只读审计员", operator: "操作员", viewer: "只读用户" })[role] ??
  "只读用户";
const isCurrentOperator = (member: TeamMember): boolean =>
  member.name === session.displayName;

// ---- 成员编辑 ----
const memberDialogVisible = ref(false);
const editingMember = ref<TeamMember | null>(null);
const saving = ref(false);
const memberForm = reactive({
  name: "",
  username: "",
  email: "",
  dingtalk_mobile: "",
  system_role: "operator" as SystemRole,
  roles: [] as string[],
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
  memberForm.system_role = member?.system_role ?? "operator";
  memberForm.roles = member ? [...member.roles] : [];
  memberDialogVisible.value = true;
}

// ---- 一次性临时密码展示 ----
const credDialogVisible = ref(false);
const credInfo = reactive({
  name: "",
  username: "",
  password: "",
  expiresAt: "",
});

function openCredentialDialog(info: {
  name: string;
  username: string;
  password: string;
  expiresAt: string;
}) {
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
  if (member.id === session.user.id) {
    // 当前登录账号：只在存在其他登录设备时可操作，且不会退出当前设备
    return member.active_sessions > 1;
  }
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
  if (command === "permissions") openPermDialog(member);
  else if (command === "reset") openResetDialog(member);
  else if (command === "handover") await openHandoverDialog(member);
  else if (command === "force_logout") await forceLogoutMember(member);
  else if (command === "toggle") await toggleMember(member);
  else if (command === "delete") await removeMember(member);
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
      system_role: memberForm.system_role,
      roles: memberForm.roles,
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
    await load();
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
      system_role: member.system_role,
      roles: member.roles,
      active: enabling,
    });
    ElMessage.success(enabling ? "成员已启用" : "成员已停用");
    await load();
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
    await load();
  } catch (exc) {
    if (exc !== "cancel" && exc !== "close") {
      ElMessage.error(exc instanceof Error ? exc.message : "删除失败");
    }
  }
}

// ---- 业务角色 ----
const roleDialogVisible = ref(false);
const editingRole = ref<BusinessRole | null>(null);
const roleForm = reactive({ name: "", desc: "", kind: "internal" });

function openRoleDialog(role?: BusinessRole) {
  editingRole.value = role ?? null;
  roleForm.name = role?.name ?? "";
  roleForm.desc = role?.desc ?? "";
  roleForm.kind = role?.kind ?? "internal";
  roleDialogVisible.value = true;
}

async function submitRole() {
  if (!roleForm.name.trim()) {
    ElMessage.warning("请填写角色名称");
    return;
  }
  saving.value = true;
  try {
    const payload = { name: roleForm.name.trim(), desc: roleForm.desc.trim(), kind: roleForm.kind };
    if (editingRole.value) {
      await api.updateBusinessRole(editingRole.value.id, { ...payload, active: editingRole.value.active });
      ElMessage.success("角色已更新");
    } else {
      await api.createBusinessRole(payload);
      ElMessage.success("角色已新增");
    }
    roleDialogVisible.value = false;
    await load();
  } catch (exc) {
    ElMessage.error(exc instanceof Error ? exc.message : "保存失败");
  } finally {
    saving.value = false;
  }
}

async function removeRole(role: BusinessRole) {
  try {
    await ElMessageBox.confirm(
      `确认删除角色「${role.name}」？删除后该角色不会再出现在成员的业务角色列表中。`,
      "删除角色",
      { type: "warning", confirmButtonText: "确认删除", cancelButtonText: "取消" },
    );
  } catch {
    return;
  }
  try {
    await api.deleteBusinessRole(role.id);
    ElMessage.success(`已删除角色「${role.name}」`);
    await load();
  } catch (exc) {
    if (exc !== "cancel" && exc !== "close") {
      ElMessage.error(exc instanceof Error ? exc.message : "删除失败");
    }
  }
}

// ---- 角色成员管理：独立业务人员 ----
const roleMembersVisible = ref(false);
const editingRoleMembers = ref<BusinessRole | null>(null);
const roleMembersSaving = ref(false);

const roleMemberForm = reactive({
  name: "",
  company: "",
  department: "",
  function: "",
});
const editingRoleMember = ref<BusinessRoleMember | null>(null);
const selectedMemberIds = ref<number[]>([]);

const roleMembers = computed<BusinessRoleMember[]>(() => editingRoleMembers.value?.members ?? []);
const allMembersSelected = computed(() => roleMembers.value.length > 0 && selectedMemberIds.value.length === roleMembers.value.length);
const someMembersSelected = computed(() => selectedMemberIds.value.length > 0 && !allMembersSelected.value);

function toggleSelectMember(id: number) {
  const idx = selectedMemberIds.value.indexOf(id);
  if (idx >= 0) selectedMemberIds.value.splice(idx, 1);
  else selectedMemberIds.value.push(id);
}
function toggleSelectAllMembers() {
  selectedMemberIds.value = allMembersSelected.value ? [] : roleMembers.value.map((m) => m.member_id);
}
function _resetRoleMemberForm() {
  roleMemberForm.name = "";
  roleMemberForm.company = "";
  roleMemberForm.department = "";
  roleMemberForm.function = "";
  editingRoleMember.value = null;
  selectedMemberIds.value = [];
}

function openRoleMembersDialog(role: BusinessRole) {
  editingRoleMembers.value = role;
  _resetRoleMemberForm();
  roleMembersVisible.value = true;
}

function editRoleMember(m: BusinessRoleMember) {
  editingRoleMember.value = m;
  roleMemberForm.name = m.name;
  roleMemberForm.company = m.company;
  roleMemberForm.department = m.department;
  roleMemberForm.function = m.function;
}

function cancelEditRoleMember() {
  _resetRoleMemberForm();
}

async function submitRoleMember() {
  if (!editingRoleMembers.value) return;
  const roleId = editingRoleMembers.value.id;
  const payload = {
    name: roleMemberForm.name.trim(),
    company: roleMemberForm.company.trim(),
    department: roleMemberForm.department.trim(),
    function: roleMemberForm.function.trim(),
  };
  roleMembersSaving.value = true;
  try {
    if (editingRoleMember.value) {
      await api.updateBusinessRoleMember(roleId, editingRoleMember.value.member_id, payload);
      ElMessage.success("已更新成员");
    } else {
      await api.addBusinessRoleMember(roleId, payload);
      ElMessage.success("已添加成员");
    }
    _resetRoleMemberForm();
    await load();
    const fresh = data.value?.roles.find((r) => r.id === roleId);
    editingRoleMembers.value = fresh ?? editingRoleMembers.value;
  } catch (exc) {
    ElMessage.error(exc instanceof Error ? exc.message : "保存失败");
  } finally {
    roleMembersSaving.value = false;
  }
}

async function removeRoleMember(m: BusinessRoleMember) {
  if (!editingRoleMembers.value) return;
  const roleId = editingRoleMembers.value.id;
  const confirmed = await ElMessageBox.confirm(
    `确认从「${editingRoleMembers.value.name}」移除 ${m.name}？`,
    "移除成员",
    { confirmButtonText: "移除", cancelButtonText: "取消", type: "warning" }
  ).catch(() => null);
  if (!confirmed) return;
  roleMembersSaving.value = true;
  try {
    await api.removeBusinessRoleMember(roleId, m.member_id);
    ElMessage.success(`已移除 ${m.name}`);
    if (editingRoleMember.value?.member_id === m.member_id) _resetRoleMemberForm();
    selectedMemberIds.value = selectedMemberIds.value.filter((id) => id !== m.member_id);
    await load();
    const fresh = data.value?.roles.find((r) => r.id === roleId);
    editingRoleMembers.value = fresh ?? editingRoleMembers.value;
  } catch (exc) {
    ElMessage.error(exc instanceof Error ? exc.message : "移除失败");
  } finally {
    roleMembersSaving.value = false;
  }
}

async function batchRemoveMembers() {
  if (!editingRoleMembers.value || !selectedMemberIds.value.length) return;
  const roleId = editingRoleMembers.value.id;
  const count = selectedMemberIds.value.length;
  const confirmed = await ElMessageBox.confirm(
    `确认从「${editingRoleMembers.value.name}」批量移除 ${count} 位成员？`,
    "批量移除",
    { confirmButtonText: "全部移除", cancelButtonText: "取消", type: "warning" }
  ).catch(() => null);
  if (!confirmed) return;
  roleMembersSaving.value = true;
  try {
    for (const mid of [...selectedMemberIds.value]) {
      await api.removeBusinessRoleMember(roleId, mid);
    }
    ElMessage.success(`已移除 ${count} 位成员`);
    _resetRoleMemberForm();
    await load();
    const fresh = data.value?.roles.find((r) => r.id === roleId);
    editingRoleMembers.value = fresh ?? editingRoleMembers.value;
  } catch (exc) {
    ElMessage.error(exc instanceof Error ? exc.message : "批量移除失败");
  } finally {
    roleMembersSaving.value = false;
  }
}

async function syncFromHistoricalOwners() {
  if (!editingRoleMembers.value) return;
  const roleId = editingRoleMembers.value.id;
  roleMembersSaving.value = true;
  try {
    const res = await api.syncRoleMembersFromOwners(roleId);
    ElMessage.success(res.message);
    await load();
    const fresh = data.value?.roles.find((r) => r.id === roleId);
    editingRoleMembers.value = fresh ?? editingRoleMembers.value;
  } catch (exc) {
    ElMessage.error(exc instanceof Error ? exc.message : "同步失败");
  } finally {
    roleMembersSaving.value = false;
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
  if (
    action === "auth.change_password" ||
    action === "account.member.reset_password"
  ) {
    return "password";
  }
  return "member";
}

const filteredAuditLogs = computed(() => {
  return auditLogs.value.filter((log) => {
    if (auditFilter.value === "all") return true;
    if (auditFilter.value === "member") {
      return (
        log.action.startsWith("account.member.") ||
        log.action === "auth.change_password"
      );
    }
    if (auditFilter.value === "permission") {
      return log.action.startsWith("account.permission.");
    }
    return log.action.startsWith("account.template.");
  });
});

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
    ElMessage.error(
      exc instanceof Error ? exc.message : "加载账号操作审计失败",
    );
  } finally {
    auditLoading.value = false;
  }
}

watch(tab, (value) => {
  if (value === "audit") loadAudit();
});

async function load(syncDefaults = true) {
  const payload = await api.team();
  data.value = payload;
  if (syncDefaults || !defaultsDirty.value) {
    defaultPerms.value = [...payload.permission_defaults];
    savedDefaults.value = [...payload.permission_defaults];
  }
}

onMounted(load);
</script>

<style scoped>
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

.tab:hover {
  color: var(--primary);
}

.tab.active {
  border-bottom-color: var(--primary);
  color: var(--primary);
  font-weight: 600;
}

.tab-count {
  padding: 1px 7px;
  border-radius: 10px;
  background: var(--surface-soft);
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.tab.active .tab-count {
  background: var(--primary-soft);
  color: var(--primary);
}

.identity-line {
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.identity-line strong {
  margin-left: 6px;
  color: var(--ink);
  font-weight: 600;
}

.team-table {
  width: 100%;
  border-collapse: collapse;
  font-size: var(--fs-xs);
}

.username-cell {
  padding: 2px 7px;
  border-radius: 5px;
  background: var(--surface-soft);
  color: var(--ink-2);
  font-size: var(--fs-xs);
}

.team-table th {
  padding: 10px 12px;
  border-bottom: 1px solid var(--line);
  background: var(--surface-soft);
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  font-weight: 600;
  text-align: left;
}

.team-table td {
  padding: 13px 12px;
  border-bottom: 1px solid var(--line);
  color: var(--ink-2);
}

.team-table tr.is-off {
  opacity: 0.55;
}

.member {
  display: flex;
  align-items: center;
  gap: 10px;
}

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
}

.avatar.admin {
  background: var(--beige);
  color: var(--beige-ink-strong);
}

.avatar.operator {
  background: var(--blue);
  color: var(--blue-ink);
}

.avatar.viewer {
  background: var(--gray);
  color: var(--gray-ink);
}

.role-inline {
  margin-left: 6px;
  padding: 0 6px;
  border-radius: 7px;
  background: var(--surface-soft);
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
  font-weight: 500;
}

.member-name {
  color: var(--ink);
  font-size: var(--fs-xs);
  font-weight: 600;
}

.member-mail {
  margin-top: 2px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.member-login {
  margin-top: 2px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  white-space: nowrap;
}

.pwd-badge {
  margin-left: 6px;
  padding: 1px 6px;
  border-radius: 8px;
  background: var(--beige);
  color: var(--beige-ink-strong);
  font-size: var(--fs-xs);
  font-weight: 500;
}

.current-badge {
  margin-left: 6px;
  padding: 1px 6px;
  border-radius: 8px;
  background: var(--primary-soft);
  color: var(--primary);
  font-size: var(--fs-xs);
  font-weight: 500;
}

.sys-badge {
  display: inline-block;
  padding: 3px 9px;
  border-radius: 10px;
  background: var(--primary-soft);
  color: var(--primary);
  font-size: var(--fs-xs);
  font-weight: 500;
}

.sys-badge.admin {
  background: var(--beige);
  color: var(--beige-ink-strong);
}

.sys-badge.operator {
  background: var(--blue);
  color: var(--blue-ink);
}

.sys-badge.viewer {
  background: var(--gray);
  color: var(--gray-ink);
}

.role-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
}

.role-tags .empty-dash {
  width: 100%;
  color: var(--empty-dash);
  font-weight: 400;
  text-align: center;
}

.team-table td.audit-ip.empty-dash {
  color: var(--empty-dash);
  font-weight: 400;
  text-align: center;
}

.role-tag {
  padding: 2px 8px;
  border: 1px solid var(--line);
  border-radius: 9px;
  color: var(--ink-2);
  font-size: var(--fs-xs);
}

.workload {
  color: var(--primary);
  text-decoration: none;
}

.workload:hover {
  text-decoration: underline;
}

.state-badge {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 9px;
  font-size: var(--fs-xs);
}

.state-badge.on {
  background: var(--green);
  color: var(--green-ink);
}

.state-badge.off {
  background: var(--gray);
  color: var(--gray-ink);
}

.team-table th.op-col,
.team-table td.op-col {
  text-align: center;
  white-space: nowrap;
}

.op-col {
  text-align: center;
}

.row-actions {
  display: flex;
  justify-content: center;
  align-items: center;
  gap: 12px;
}

.op-actions {
  gap: 14px;
}

.op-actions :deep(.el-dropdown) {
  line-height: 1;
}

.row-actions .link-btn + .link-btn {
  padding-left: 12px;
  border-left: 1px solid var(--line);
}

.link-btn {
  padding: 0;
  border: none;
  background: transparent;
  color: var(--primary);
  font-size: var(--fs-xs);
  cursor: pointer;
}

.link-btn:hover {
  text-decoration: underline;
}

.link-btn.danger {
  color: var(--red-ink);
}

.table-note {
  margin-top: 14px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.role-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}

.role-item {
  padding: 15px 16px;
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--surface-soft);
}

.role-item.is-off {
  opacity: 0.55;
}

.role-item-head {
  display: flex;
  align-items: center;
  gap: 8px;
}

.role-item-head strong {
  color: var(--ink);
  font-size: var(--fs-sm);
}

.role-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--primary);
}

.role-dot.external {
  background: var(--beige-ink);
}

.kind-badge {
  padding: 2px 7px;
  border-radius: 9px;
  background: var(--primary-soft);
  color: var(--primary);
  font-size: var(--fs-xs);
}

.kind-badge.external {
  background: var(--beige);
  color: var(--beige-ink-strong);
}

.role-item-desc {
  margin: 9px 0 12px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.role-item-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: var(--fs-xs);
}

.invite-form {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.invite-field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.invite-field label {
  color: var(--ink-2);
  font-size: var(--fs-xs);
  font-weight: 600;
}

.invite-field .req {
  color: var(--red-ink);
}

.invite-hint {
  margin: 0;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}

.dialog-footer {
  display: flex;
  gap: 10px;
}

@media (max-width: 1180px) {
  .role-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

.role-member-list {
  display: flex;
  flex-direction: column;
  gap: 0;
  overflow: hidden;
}

.role-member-list > .rm-form { margin-bottom: 6px; }
.role-member-list > .rm-section { margin-top: 0; }

.rm-section {
  border: 1px solid var(--line);
  border-radius: 10px;
  padding: 10px 12px;
  background: var(--surface);
}

.rm-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 6px;
}

.rm-empty {
  color: var(--muted-strong);
  font-size: var(--fs-sm);
  padding: 8px 0;
}

.rm-section.rm-list-section { margin-top: 4px; }

.rm-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.rm-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 8px;
  border-radius: var(--radius-sm);
  background: var(--surface);
  border: 1px solid var(--line);
}

.rm-info {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}

.rm-info .avatar {
  flex-shrink: 0;
}

.rm-name {
  font-size: var(--fs-sm);
  font-weight: 600;
  color: var(--ink);
  line-height: 1.4;
}

.rm-meta {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
  align-items: flex-start;
}

.rm-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}
.rm-chip {
  display: inline-block;
  padding: 1px 7px;
  font-size: var(--fs-2xs);
  line-height: 18px;
  background: var(--gray);
  color: var(--gray-ink);
  border-radius: var(--radius-pill);
}
.rm-chip-fn {
  background: var(--green);
  color: var(--green-ink);
  font-weight: 500;
}
.rm-chip-dept {
  background: var(--blue);
  color: var(--blue-ink);
}
.rm-info .avatar.faint {
  opacity: 0.55;
  filter: grayscale(40%);
}

.rm-form {
  margin-bottom: 0;
  padding: 10px 12px;
  background: var(--surface-soft);
  border-radius: var(--radius-sm);
  border: 1px solid var(--line);
}
.rm-form .rm-head { margin-bottom: 6px; }
.rm-form-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 6px 10px;
}
.rm-form-actions {
  margin-top: 8px;
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}
.rm-item-actions {
  display: flex;
  gap: 10px;
  margin-left: auto;
  flex-shrink: 0;
}
.rm-list .avatar { flex-shrink: 0; }

.rm-batch-bar {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 4px;
  padding: 3px 0;
  border-bottom: 1px dashed var(--line);
}
.rm-batch-bar .btn:last-child { margin-left: auto; }
.check-line {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: var(--fs-sm);
  color: var(--ink-2);
  cursor: pointer;
}
.rm-item {
  align-items: center;
}
.rm-item.selected {
  background: var(--primary-soft);
}
.member-check { margin-right: 6px; }
.rm-list { max-height: 170px; overflow-y: auto; }
.danger { color: var(--red-ink) !important; }
.btn-ghost.btn-small.danger { color: var(--red-ink); }
.btn-ghost.btn-small.danger:hover { background: var(--red); }

.avatar.auditor {
  background: var(--cyan);
  color: var(--cyan-ink);
}
.sys-badge.auditor {
  background: var(--cyan);
  color: var(--cyan-ink);
}
.ding-badge,
.online-badge {
  margin-left: 6px;
  padding: 1px 6px;
  border-radius: 8px;
  font-size: var(--fs-2xs);
  font-weight: 500;
}
.ding-badge {
  background: var(--blue);
  color: var(--blue-ink);
}
.online-badge {
  background: var(--green);
  color: var(--green-ink);
}
.more-btn {
  display: inline-flex;
  align-items: center;
  gap: 2px;
}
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
.invite-note :deep(svg) {
  flex: none;
  margin-top: 2px;
}
.reset-tip {
  padding: 10px 12px;
  border: 1px solid var(--line);
  border-radius: var(--radius-input);
  background: var(--beige);
  color: var(--beige-ink-strong);
  font-size: var(--fs-xs);
  line-height: 1.65;
}
.cred-box {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.cred-tip {
  color: var(--ink-2);
  font-size: var(--fs-xs);
  line-height: 1.6;
}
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
.cred-row > span:first-child {
  flex: none;
  width: 64px;
}
.cred-row code {
  color: var(--ink);
  font-family: ui-monospace, SFMono-Regular, Consolas, monospace;
  font-size: var(--fs-sm);
}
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
.cred-warn {
  color: var(--muted-strong);
  font-size: var(--fs-2xs);
  line-height: 1.55;
}
.handover-loading {
  padding: 24px 0;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  text-align: center;
}
.handover-stats {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}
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
.handover-stats strong {
  color: var(--primary);
  font-size: var(--fs-lg);
  font-weight: 700;
}
.handover-check {
  display: flex;
  align-items: center;
  gap: 8px;
  color: var(--ink-2);
  font-size: var(--fs-xs);
  cursor: pointer;
}
.handover-check input {
  width: 14px;
  height: 14px;
  accent-color: var(--primary);
}

@media (max-width: 980px) {
  .tabs {
    overflow-x: auto;
    white-space: nowrap;
    scrollbar-width: thin;
  }

  .card:has(.team-table) {
    overflow-x: auto;
    overscroll-behavior-x: contain;
  }

  .team-table {
    min-width: 860px;
  }
}

@media (max-width: 640px) {
  .audit-toolbar {
    flex-wrap: wrap;
  }

  .fp-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>

<!-- 非 scoped：append-to-body 使 dialog 脱离组件 DOM，只能用全局样式命中 -->
<style>
.danger-item {
  color: var(--red-ink) !important;
}
.role-members-dialog .el-dialog__header { padding: 10px 16px 4px !important; margin-right: 0; }
.role-members-dialog .el-dialog__body {
  padding: 4px 12px 0 !important;
  max-height: none !important;
  height: auto !important;
  overflow: visible !important;
}
.role-members-dialog .el-dialog__footer { display: none !important; }
.role-members-dialog .el-dialog { margin-top: 8vh !important; }

/* ---- 功能权限：页签与弹窗共用样式（弹窗 append-to-body，需全局命中） ---- */
.perm-layout {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.perm-layout .muted-text,
.fp-dialog .muted-text {
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}
.perm-card .card-head {
  margin-bottom: 14px;
}
.fp-groups {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.fp-group-title {
  margin-bottom: 7px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  font-weight: 600;
}
.fp-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 9px;
}
.fp-item {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 10px 11px;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: var(--surface-soft);
  cursor: pointer;
  transition: border-color 0.15s, background 0.15s;
}
.fp-item:hover {
  border-color: var(--primary);
}
.fp-item.checked {
  border-color: var(--primary);
  background: var(--primary-soft);
}
.fp-item input {
  flex-shrink: 0;
  margin-top: 2px;
  accent-color: var(--primary);
  cursor: pointer;
}
.fp-item-title {
  color: var(--ink);
  font-size: var(--fs-sm);
  font-weight: 600;
  line-height: 1.35;
}
.fp-item-desc {
  margin-top: 2px;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  line-height: 1.45;
}
.fp-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 16px;
  padding-top: 14px;
  border-top: 1px solid var(--line);
}
.fp-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
}
.fp-chip {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 9px;
  background: var(--primary-soft);
  color: var(--primary);
  font-size: var(--fs-xs);
  line-height: 1.5;
}
.perm-mode-badge {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 9px;
  background: var(--gray);
  color: var(--gray-ink);
  font-size: var(--fs-xs);
  white-space: nowrap;
}
.perm-mode-badge.custom {
  background: var(--beige);
  color: var(--beige-ink-strong);
}
.perm-mode-badge.readonly {
  background: var(--gray);
  color: var(--gray-ink);
}
.perm-empty {
  padding: 18px 12px !important;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  text-align: center;
}
.fp-dialog {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.fp-default-preview {
  display: flex;
  align-items: flex-start;
  flex-wrap: wrap;
  gap: 8px;
  padding: 10px 12px;
  border: 1px dashed var(--line);
  border-radius: 10px;
  background: var(--surface-soft);
}
.fp-dialog-tools {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.fp-tool-actions {
  display: flex;
  gap: 12px;
}
.fp-dialog-groups {
  max-height: 46vh;
  overflow-y: auto;
  padding-right: 2px;
}
.fp-dialog .fp-grid {
  grid-template-columns: repeat(2, minmax(0, 1fr));
}
@media (max-width: 1180px) {
  .fp-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

/* ---- 权限模板 ---- */
.tpl-card-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}
.tpl-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
}
.tpl-item {
  display: flex;
  flex-direction: column;
  gap: 8px;
  min-width: 0;
  padding: 12px 13px;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: var(--surface-soft);
}
.tpl-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}
.tpl-name {
  color: var(--ink);
  font-size: var(--fs-sm);
  font-weight: 650;
}
.tpl-count {
  flex: none;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
}
.tpl-desc {
  margin: 0;
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  line-height: 1.5;
}
.tpl-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-top: auto;
  padding-top: 8px;
  border-top: 1px dashed var(--line);
}
.fp-template-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 7px;
  padding: 9px 11px;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: var(--surface-soft);
}
.fp-template-btns {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.fp-template-btn {
  padding: 2px 10px;
  border: 1px solid var(--line);
  border-radius: 999px;
  background: var(--surface);
  color: var(--ink-2);
  font-size: var(--fs-xs);
  cursor: pointer;
  transition: border-color 0.15s, color 0.15s, background 0.15s;
}
.fp-template-btn:hover {
  border-color: var(--primary);
  background: var(--primary-soft);
  color: var(--primary);
}
/* ---- 操作审计 ---- */
.audit-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 10px;
}
.audit-filter {
  display: inline-flex;
  flex-wrap: wrap;
  gap: 6px;
}
.audit-filter-btn {
  padding: 4px 12px;
  border: 1px solid var(--line);
  border-radius: 999px;
  background: var(--surface);
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  cursor: pointer;
  transition: border-color 0.15s, color 0.15s, background 0.15s;
}
.audit-filter-btn:hover {
  border-color: var(--primary);
  color: var(--primary);
}
.audit-filter-btn.active {
  border-color: var(--primary);
  background: var(--primary-soft);
  color: var(--primary);
  font-weight: 600;
}
.audit-table th,
.audit-table td {
  vertical-align: top;
}
.audit-time,
.audit-ip {
  white-space: nowrap;
  color: var(--muted-strong);
}
.audit-summary {
  min-width: 240px;
  color: var(--ink-2);
  line-height: 1.55;
  word-break: break-word;
}
.audit-badge {
  display: inline-block;
  padding: 1px 8px;
  border-radius: 9px;
  background: var(--gray);
  color: var(--gray-ink);
  font-size: var(--fs-xs);
  white-space: nowrap;
}
.audit-badge.member {
  background: var(--blue);
  color: var(--blue-ink);
}
.audit-badge.permission {
  background: var(--green);
  color: var(--primary);
}
.audit-badge.template {
  background: var(--violet);
  color: var(--violet-ink);
}
.audit-badge.password {
  background: var(--beige);
  color: var(--beige-ink-strong);
}

@media (max-width: 1180px) {
  .tpl-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
