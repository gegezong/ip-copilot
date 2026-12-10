<template>
  <div class="page">
    <section class="page-head">
      <div>
        <h1 class="page-title">人员管理</h1>
        <p class="page-subtitle">区分系统使用者与业务角色，让权限与分工一目了然。</p>
      </div>
      <button class="btn btn-primary" type="button" @click="openMemberDialog()">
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
    </div>

    <!-- 系统成员 -->
    <section v-show="tab === 'members'" class="card member-card">
      <div class="card-head">
        <div>
          <h2 class="card-title">系统成员</h2>
          <p class="card-subtitle">
            成员与登录账号一一对应，管理员可变更流程与权限；当前操作员用于操作留痕。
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
                  </div>
                  <div class="member-mail">{{ member.email || "未填写邮箱" }}</div>
                </div>
              </div>
            </td>
            <td><code class="username-cell">{{ member.username }}</code></td>
            <td><span class="sys-badge" :class="member.system_role">{{ systemRoleLabel(member.system_role) }}</span></td>
            <td>
              <div class="role-tags">
                <span v-for="role in member.roles" :key="role" class="role-tag">{{ role }}</span>
                <span v-if="!member.roles.length" class="muted">—</span>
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
              <div class="row-actions">
                <button class="link-btn" type="button" @click="openMemberDialog(member)">编辑</button>
                <button class="link-btn" type="button" @click="toggleMember(member)">
                  {{ member.active ? "停用" : "启用" }}
                </button>
                <button class="link-btn danger" type="button" @click="removeMember(member)">删除</button>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
      <p class="table-note">
        成员与登录账号一一对应，停用后该账号将无法登录；管理员名单由系统角色自动推导，当前操作员用于操作留痕。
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
        <button class="btn btn-ghost" type="button" @click="openRoleDialog()">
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
            <div class="row-actions">
              <button class="link-btn" type="button" @click="openRoleMembersDialog(role)">查看成员</button>
              <button class="link-btn" type="button" @click="openRoleDialog(role)">编辑</button>
              <button class="link-btn danger" type="button" @click="removeRole(role)">删除</button>
            </div>
          </div>
        </div>
      </div>
    </section>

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
        <div class="invite-field">
          <label>
            {{ editingMember ? "重置密码（留空则不修改）" : "初始密码" }}
            <span v-if="!editingMember" class="req">*</span>
          </label>
          <el-input
            v-model="memberForm.password"
            type="password"
            show-password
            :placeholder="editingMember ? '留空保持原密码' : '至少 8 位'"
            maxlength="128"
          />
          <p class="invite-hint">
            {{ editingMember ? "重置后该成员的全部登录会话立即失效，需重新登录。" : "用于该成员首次登录，请告知本人并建议其尽快修改。" }}
          </p>
        </div>
        <div class="invite-field">
          <label>邮箱</label>
          <el-input v-model="memberForm.email" placeholder="name@example.com" maxlength="128" />
          <p class="invite-hint">用于接收期限与复核提醒（可选）</p>
        </div>
        <div class="invite-field">
          <label>系统角色</label>
          <el-select v-model="memberForm.system_role" style="width: 100%">
            <el-option label="管理员 · 可变更流程与权限" value="admin" />
            <el-option label="只读用户 · 仅查看" value="viewer" />
          </el-select>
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
import { computed, onMounted, reactive, ref } from "vue";
import { ElMessage, ElMessageBox } from "element-plus";
import AppIcon from "@/components/AppIcon.vue";
import { api } from "@/api/client";
import { useSessionStore } from "@/stores/session";
import type { BusinessRole, BusinessRoleMember, SystemRole, TeamMember, TeamPayload } from "@/types/ip";
import { initials } from "@/utils/format";

const session = useSessionStore();

const data = ref<TeamPayload | null>(null);
const tab = ref<"members" | "roles">("members");

const activeMembers = computed(() => (data.value?.members ?? []).filter((item) => item.active));
const activeRoles = computed(() => (data.value?.roles ?? []).filter((item) => item.active));

const systemRoleLabel = (role: SystemRole): string =>
  ({ admin: "管理员", operator: "只读用户", viewer: "只读用户" })[role] ?? "只读用户";
const isCurrentOperator = (member: TeamMember): boolean =>
  member.name === session.displayName;

// ---- 成员编辑 ----
const memberDialogVisible = ref(false);
const editingMember = ref<TeamMember | null>(null);
const saving = ref(false);
const memberForm = reactive({
  name: "",
  username: "",
  password: "",
  email: "",
  system_role: "viewer" as SystemRole,
  roles: [] as string[],
});

function openMemberDialog(member?: TeamMember) {
  editingMember.value = member ?? null;
  memberForm.name = member?.name ?? "";
  memberForm.username = member?.username ?? "";
  memberForm.password = "";
  memberForm.email = member?.email ?? "";
  memberForm.system_role = member?.system_role === "admin" ? "admin" : "viewer";
  memberForm.roles = member ? [...member.roles] : [];
  memberDialogVisible.value = true;
}

async function submitMember() {
  if (!memberForm.name.trim()) {
    ElMessage.warning("请填写成员姓名");
    return;
  }
  if (!editingMember.value && !/^[a-zA-Z][a-zA-Z0-9._-]{1,63}$/.test(memberForm.username.trim())) {
    ElMessage.warning("登录账号需为 2-64 位英文字母/数字，且以字母开头");
    return;
  }
  if (!editingMember.value && memberForm.password.trim().length < 8) {
    ElMessage.warning("初始密码长度至少 8 位");
    return;
  }
  if (editingMember.value && memberForm.password.trim() && memberForm.password.trim().length < 8) {
    ElMessage.warning("重置密码长度至少 8 位");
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
      password: memberForm.password.trim(),
      email: memberForm.email.trim(),
      system_role: memberForm.system_role,
      roles: memberForm.roles,
    };
    if (editingMember.value) {
      await api.updateMember(editingMember.value.id, { ...payload, active: editingMember.value.active });
      const newPassword = memberForm.password.trim();
      if (newPassword) {
        await api.resetMemberPassword(editingMember.value.id, newPassword);
      }
      ElMessage.success(newPassword ? "成员信息已更新，密码已重置" : "成员信息已更新");
    } else {
      const created = await api.inviteMember(payload);
      ElMessage.success(`已添加 ${created.name}，请告知其初始密码`);
    }
    memberDialogVisible.value = false;
    await load();
  } catch (exc) {
    ElMessage.error(exc instanceof Error ? exc.message : "保存失败");
  } finally {
    saving.value = false;
  }
}

async function toggleMember(member: TeamMember) {
  const enabling = !member.active;
  try {
    await ElMessageBox.confirm(
      enabling ? `确认重新启用「${member.name}」？` : `确认停用「${member.name}」？停用后将不再参与系统操作。`,
      enabling ? "启用成员" : "停用成员",
      { type: "warning", confirmButtonText: "确认", cancelButtonText: "取消" },
    );
    await api.updateMember(member.id, {
      name: member.name,
      email: member.email,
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

async function load() {
  data.value = await api.team();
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
  color: var(--muted-strong);
  font-size: var(--fs-xs);
  font-weight: 500;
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

.avatar.viewer {
  background: var(--gray);
  color: var(--gray-ink);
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

.sys-badge.viewer {
  background: var(--gray);
  color: var(--gray-ink);
}

.role-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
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

.op-col {
  text-align: center;
}

.row-actions {
  display: flex;
  justify-content: center;
  align-items: center;
  gap: 12px;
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
  color: var(--muted, #8b9388);
  font-size: 13px;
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
  border-radius: 8px;
  background: var(--bg, #ffffff);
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
  font-size: 13px;
  font-weight: 600;
  color: var(--text, #1d211e);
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
  font-size: 11px;
  line-height: 18px;
  background: #f0efe8;
  color: #6b6f6a;
  border-radius: 9px;
}
.rm-chip-fn {
  background: #e8efe4;
  color: #57714a;
  font-weight: 500;
}
.rm-chip-dept {
  background: #e6ecf2;
  color: #4b6072;
}
.rm-info .avatar.faint {
  opacity: 0.55;
  filter: grayscale(40%);
}

.rm-form {
  margin-bottom: 0;
  padding: 10px 12px;
  background: #f7f8f4;
  border-radius: 8px;
  border: 1px solid #e6e9df;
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
  border-bottom: 1px dashed #e6e9df;
}
.rm-batch-bar .btn:last-child { margin-left: auto; }
.check-line {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 13px;
  color: #5c6659;
  cursor: pointer;
}
.rm-item {
  align-items: center;
}
.rm-item.selected {
  background: #f0f5eb;
}
.member-check { margin-right: 6px; }
.rm-list { max-height: 170px; overflow-y: auto; }
.danger { color: #b84c2c !important; }
.btn-ghost.btn-small.danger { color: #b84c2c; }
.btn-ghost.btn-small.danger:hover { background: #fbebe5; }
</style>

<!-- 非 scoped：append-to-body 使 dialog 脱离组件 DOM，只能用全局样式命中 -->
<style>
.role-members-dialog .el-dialog__header { padding: 10px 16px 4px !important; margin-right: 0; }
.role-members-dialog .el-dialog__body {
  padding: 4px 12px 0 !important;
  max-height: none !important;
  height: auto !important;
  overflow: visible !important;
}
.role-members-dialog .el-dialog__footer { display: none !important; }
.role-members-dialog .el-dialog { margin-top: 8vh !important; }
</style>
