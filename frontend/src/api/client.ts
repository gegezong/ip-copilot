import type {
  AiConfig,
  AssetBrief,
  AssetCreateInput,
  AssetDetail,
  AssetPage,
  AssetTransition,
  BatchTransitionInput,
  BatchTransitionResult,
  BusinessRole,
  BusinessRoleMember,
  BusinessRoleMemberInput,
  ChatPayload,
  CommunicationLog,
  ConversationDetail,
  ConversationMessage,
  ConversationSummary,
  DeadlineCreateInput,
  Overview,
  ProgressEvent,
  ProgressEventInput,
  AuditLogItem,
  PermissionTemplate,
  ReviewPayload,
  TeamMember,
  TeamMemberInput,
  TeamPayload,
  TransitionInput,
} from "@/types/ip";
import type {
  DuplicateStrategy,
  ImportCommitResult,
  ImportPreview,
  ImportRow,
} from "@/types/import";
import type {
  AnnualFeeRule,
  DictGroup,
  DictOptionInput,
  OverdueCleanupConfig,
  OverdueCleanupRule,
  SystemSettings,
  TemplateInput,
  UsefulLinkGroup,
  WorkflowPolicy,
  WorkflowTemplate,
} from "@/types/system";
import type {
  NotifyChannel,
  NotifyChannelInput,
  NotifyDelivery,
  NotifyDispatchResult,
  NotifyEventPreview,
  NotifyPolicy,
} from "@/types/notify";
import type {
  TodoBatchInput,
  TodoCreateInput,
  TodoDecision,
  TodoDetail,
  TodoPage,
  TodoPatch,
  TodoRulesConfig,
  TodoTag,
  TodoTagInput,
} from "@/types/todo";

export interface HealthResponse {
  status: "ok";
  app: string;
}

export interface ReadyResponse {
  status: "ok";
  database: "ok";
}

const BASE = "/api/v1";

/** 把 FastAPI 的 detail（字符串或 422 校验错误数组）转成可读提示 */
export function extractDetail(data: unknown): string {
  if (typeof data === "string") return data.trim();
  if (!data || typeof data !== "object") return "";
  const detail = (data as { detail?: unknown }).detail;
  if (typeof detail === "string") return detail.trim();
  if (Array.isArray(detail)) {
    const messages = detail
      .map((item) => {
        if (!item || typeof item !== "object") return "";
        const { loc, msg } = item as { loc?: unknown; msg?: unknown };
        const field = Array.isArray(loc) ? String(loc[loc.length - 1] ?? "") : "";
        let text = typeof msg === "string" ? msg : "";
        if (/valid date/i.test(text)) text = "日期格式不正确";
        else if (/Field required/i.test(text)) text = "缺少必填项";
        else if (/should be a (valid )?(integer|number)/i.test(text)) text = "请输入有效数字";
        return text ? (field ? `${field}：${text}` : text) : "";
      })
      .filter(Boolean);
    return messages.slice(0, 3).join("；");
  }
  if (detail && typeof detail === "object" && "message" in detail) {
    const message = (detail as { message?: unknown }).message;
    return typeof message === "string" ? message.trim() : "";
  }
  return "";
}

function normalizeError(status: number, detail: string): string {
  const message = (detail || "").trim();
  if (message && message.toLowerCase() !== "not found") return message;
  const fallback: Record<number, string> = {
    400: "提交的内容不合法",
    401: "登录状态已失效，请重新登录",
    403: "当前账号没有该操作权限",
    404: "接口不存在，请重启后端服务后刷新",
    409: "该事项已被处理，请刷新后重试",
    422: "提交的参数不合法",
    500: "服务端出错，请稍后重试",
  };
  return fallback[status] || `请求失败：${status}`;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    credentials: "same-origin",
    ...init,
  });
  if (!response.ok) {
    let detail = "";
    try {
      detail = extractDetail(await response.json());
    } catch {
      detail = "";
    }
    throw new Error(normalizeError(response.status, detail));
  }
  return (await response.json()) as T;
}

function query(params: object): string {
  const search = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "") {
      search.set(key, String(value));
    }
  });
  const text = search.toString();
  return text ? `?${text}` : "";
}

export function getHealth(): Promise<HealthResponse> {
  return request<HealthResponse>("/health");
}

export function getReady(): Promise<ReadyResponse> {
  return request<ReadyResponse>("/ready");
}

export interface AuthUser {
  id: number;
  username: string;
  display_name: string;
  role: "admin" | "auditor" | "operator" | "viewer";
  is_admin: boolean;
  /** 当前账号生效的功能权限 key 列表；管理员为全部功能，只读用户固定仅查看与导出 */
  permissions: string[];
  permission_mode: "admin" | "viewer" | "default" | "custom";
  /** 首次登录或密码被重置后为 true，需先修改密码 */
  must_change_password: boolean;
  last_login_at: string | null;
  last_login_ip: string;
  dingtalk_bound: boolean;
  dingtalk_nick: string;
  /** 仅登录响应返回：上一次成功登录的时间与 IP */
  previous_login_at?: string | null;
  previous_login_ip?: string;
}

export interface AuthSessionItem {
  id: number;
  created_at: string | null;
  expires_at: string | null;
  client_ip: string;
  user_agent: string;
  current: boolean;
  active: boolean;
}

export const authApi = {
  login: (username: string, password: string) =>
    request<AuthUser>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    }),
  logout: () => request<{ ok: boolean }>("/auth/logout", { method: "POST" }),
  me: () => request<AuthUser>("/auth/me"),
  providers: () => request<{ dingtalk: boolean }>("/auth/providers"),
  dingtalkLoginUrl: (redirect = "/dashboard") =>
    request<{ url: string }>(
      `/auth/dingtalk/login-url${query({ redirect })}`,
    ),
  dingtalkBindUrl: () => request<{ url: string }>("/auth/dingtalk/bind-url"),
  unbindDingtalk: () => request<{ ok: boolean }>("/auth/dingtalk/bind", { method: "DELETE" }),
  sessions: () => request<{ items: AuthSessionItem[] }>("/auth/sessions"),
  revokeSession: (id: number) =>
    request<{ ok: boolean }>(`/auth/sessions/${id}`, { method: "DELETE" }),
};

export const api = {
  overview: () => request<Overview>("/dashboard/overview"),
  activities: (params: {
    category?: string;
    keyword?: string;
    asset_id?: number;
    date_from?: string;
    date_to?: string;
    page?: number;
    page_size?: number;
  } = {}) => {
    const query = new URLSearchParams();
    for (const [key, value] of Object.entries(params)) {
      if (value !== undefined && value !== null && value !== "") {
        query.set(key, String(value));
      }
    }
    const suffix = query.toString();
    return request<import("@/types/ip").ActivityFeed>(
      `/activities${suffix ? `?${suffix}` : ""}`,
    );
  },
  settings: () => request<SystemSettings>("/settings"),
  updateDict: (group: DictGroup, items: DictOptionInput[]) =>
    request<{ group: string; items: import("@/types/system").DictOption[] }>(
      `/settings/dict/${group}`,
      {
        method: "PUT",
        body: JSON.stringify({ items }),
      },
    ),
  updateUsefulLinks: (groups: UsefulLinkGroup[]) =>
    request<{ groups: UsefulLinkGroup[] }>("/settings/useful-links", {
      method: "PUT",
      body: JSON.stringify({ groups }),
    }),
  lifecycleChart: () =>
    request<import("@/types/system").LifecycleChartConfig>("/settings/lifecycle-chart"),
  updateLifecycleChart: (config: import("@/types/system").LifecycleChartConfig) =>
    request<import("@/types/system").LifecycleChartConfig>("/settings/lifecycle-chart", {
      method: "PUT",
      body: JSON.stringify(config),
    }),
  assetColumns: () =>
    request<import("@/types/system").AssetColumnsConfig>("/settings/asset-columns"),
  updateAssetColumns: (config: import("@/types/system").AssetColumnsConfig) =>
    request<import("@/types/system").AssetColumnsConfig>("/settings/asset-columns", {
      method: "PUT",
      body: JSON.stringify(config),
    }),
  updateAnnualFee: (rule: AnnualFeeRule) =>
    request<AnnualFeeRule>("/settings/annual-fee", {
      method: "PUT",
      body: JSON.stringify(rule),
    }),
  overdueCleanup: () => request<OverdueCleanupConfig>("/settings/overdue-cleanup"),
  saveOverdueCleanup: (rule: OverdueCleanupRule) =>
    request<OverdueCleanupConfig>("/settings/overdue-cleanup", {
      method: "PUT",
      body: JSON.stringify(rule),
    }),
  runOverdueCleanup: () =>
    request<{
      cutoff: string;
      deleted_deadlines: number;
      deleted_todos: number;
      total: number;
    }>("/settings/overdue-cleanup/run", { method: "POST" }),
  updateWorkflowPolicy: (policy: WorkflowPolicy) =>
    request<WorkflowPolicy>("/settings/workflow-policy", {
      method: "PUT",
      body: JSON.stringify(policy),
    }),
  createTemplate: (payload: TemplateInput) =>
    request<WorkflowTemplate>("/settings/templates", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateTemplate: (id: number, payload: TemplateInput) =>
    request<WorkflowTemplate>(`/settings/templates/${id}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  deleteTemplate: async (id: number) => {
    const response = await fetch(`${BASE}/settings/templates/${id}`, { method: "DELETE" });
    if (!response.ok) {
      let detail = "";
      try {
        detail = extractDetail(await response.json());
      } catch {
        detail = "";
      }
      throw new Error(detail || `删除失败：${response.status}`);
    }
  },
  assets: (params: {
    search?: string;
    stage?: string;
    ip_type?: string;
    company?: string;
    center?: string;
    agency?: string;
    owner?: string;
    legal_status?: string;
    /** 日期筛选字段：受理日期 filed_on / 授权日期 granted_on / 缴费日期 fee_due */
    date_field?: string;
    date_from?: string;
    date_to?: string;
    page?: number;
    page_size?: number;
    /** 服务端排序字段（空串=默认申请日期倒序） */
    order_by?: string;
    order_dir?: "asc" | "desc";
    /** 多维表格式条件筛选（JSON 字符串） */
    conditions?: string;
    /** 多条排序规则（JSON 字符串，数组顺序即优先级） */
    sort_rules?: string;
    /** 工具条搜索词与选中字段范围（逗号分隔） */
    search_text?: string;
    search_fields?: string;
  }) => request<AssetPage>(`/assets${query(params)}`),
  assetIds: (params: {
    search?: string;
    stage?: string;
    ip_type?: string;
    company?: string;
    center?: string;
    agency?: string;
    owner?: string;
    legal_status?: string;
    date_field?: string;
    date_from?: string;
    date_to?: string;
    conditions?: string;
    search_text?: string;
    search_fields?: string;
  }) => request<{ ids: number[]; total: number }>(`/assets/ids${query(params)}`),
  changePassword: (oldPassword: string, newPassword: string) =>
    request<{ ok: boolean }>("/auth/change-password", {
      method: "POST",
      body: JSON.stringify({ old_password: oldPassword, new_password: newPassword }),
    }),
  resetMemberPassword: (memberId: number, adminPassword: string, reason = "") =>
    request<{
      ok: boolean;
      member: string;
      temp_password: string;
      temp_password_expires_at: string;
    }>(`/team/${memberId}/password`, {
      method: "PUT",
      body: JSON.stringify({ admin_password: adminPassword, reason }),
    }),
  memberHandover: (memberId: number) =>
    request<import("@/types/ip").MemberHandoverSummary>(`/team/${memberId}/handover`),
  handoverMember: (memberId: number, toMemberId: number, disable: boolean) =>
    request<import("@/types/ip").MemberHandoverResult>(`/team/${memberId}/handover`, {
      method: "POST",
      body: JSON.stringify({ to_member_id: toMemberId, disable }),
    }),
  forceLogoutMember: (memberId: number) =>
    request<{ ok: boolean; revoked: number }>(`/team/${memberId}/sessions`, {
      method: "DELETE",
    }),
  asset: (id: number) => request<AssetDetail>(`/assets/${id}`),
  createAsset: (payload: AssetCreateInput) =>
    request<AssetBrief>("/assets", { method: "POST", body: JSON.stringify(payload) }),
  updateAsset: (id: number, payload: Record<string, unknown>) =>
    request<AssetBrief>(`/assets/${id}`, { method: "PATCH", body: JSON.stringify(payload) }),
  listTransitions: (id: number) =>
    request<{ items: AssetTransition[] }>(`/assets/${id}/transitions`),
  applyTransition: (id: number, payload: TransitionInput) =>
    request<AssetDetail>(`/assets/${id}/transitions`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  handleOverdue: (
    id: number,
    payload: {
      action: "延期" | "已处理" | "转失效" | "指派跟进";
      new_due_on?: string;
      assignee?: string;
      note?: string;
    },
  ) =>
    request<AssetDetail>(`/assets/${id}/overdue-handle`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  batchTransition: (payload: BatchTransitionInput) =>
    request<BatchTransitionResult>("/assets/batch-transition", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  deleteAsset: async (id: number) => {
    const response = await fetch(`${BASE}/assets/${id}`, { method: "DELETE" });
    if (!response.ok) {
      throw new Error(`删除失败：${response.status}`);
    }
  },
  /** 导入向导第一步：解析 Excel，只返回预览数据，不写入资产库。 */
  previewImport: async (file: File): Promise<ImportPreview> => {
    const form = new FormData();
    form.append("file", file);
    const response = await fetch(`${BASE}/assets/import/preview`, {
      method: "POST",
      body: form,
    });
    if (!response.ok) {
      let detail = "";
      try {
        detail = extractDetail(await response.json());
      } catch {
        detail = "";
      }
      throw new Error(detail || `解析失败：${response.status}`);
    }
    return (await response.json()) as ImportPreview;
  },
  /** 导入向导第二步：提交勾选的行并写入资产库。 */
  commitImport: (rows: ImportRow[], onDuplicate: DuplicateStrategy) =>
    request<ImportCommitResult>("/assets/import/commit", {
      method: "POST",
      body: JSON.stringify({ rows, on_duplicate: onDuplicate }),
    }),
  /** 旧的一键导入通道（保留兼容）。 */
  importAssets: async (file: File) => {
    const form = new FormData();
    form.append("file", file);
    const response = await fetch(`${BASE}/assets/import`, { method: "POST", body: form });
    if (!response.ok) {
      let detail = "";
      try {
        detail = extractDetail(await response.json());
      } catch {
        detail = "";
      }
      throw new Error(detail || `导入失败：${response.status}`);
    }
    return (await response.json()) as {
      created: number;
      updated: number;
      skipped: number;
      deadlines: number;
      warnings: string[];
      sheets: {
        name: string;
        rows: number;
        created: number;
        updated: number;
        skipped: number;
        deadlines: number;
      }[];
    };
  },
  deadlines: (scope = "all", category?: string) =>
    request<{
      metrics: Overview["metrics"];
      category_counts?: { workflow: number; fee: number };
      items: import("@/types/ip").DeadlineItem[];
    }>(`/deadlines${query({ scope, category })}`),
  deadline: (id: number) =>
    request<import("@/types/ip").DeadlineItem>(`/deadlines/${id}`),
  createDeadline: (payload: DeadlineCreateInput) =>
    request<import("@/types/ip").DeadlineItem>("/deadlines", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateDeadline: (id: number, payload: import("@/types/ip").DeadlineUpdateInput) =>
    request<import("@/types/ip").DeadlineItem>(`/deadlines/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deleteDeadline: (id: number) =>
    request<{ deleted: number }>(`/deadlines/${id}`, { method: "DELETE" }),
  handleDeadlineOverdue: (id: number, payload: import("@/types/ip").DeadlineOverdueInput) =>
    request<import("@/types/ip").DeadlineItem>(`/deadlines/${id}/overdue-handle`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  handleDeadline: (id: number, payload: import("@/types/ip").DeadlineHandleInput) =>
    request<import("@/types/ip").DeadlineItem>(`/deadlines/${id}/handle`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  fees: (params: { year?: number; fee_type?: string; status?: string; keyword?: string } = {}) =>
    request<import("@/types/fee").FeePage>(`/fees${query(params)}`),
  feePlanCandidates: (sourceYear: number, targetYear: number) =>
    request<import("@/types/fee").FeePlanCandidates>(
      `/fees/plan-candidates${query({ source_year: sourceYear, target_year: targetYear })}`,
    ),
  createFee: (payload: import("@/types/fee").FeeRecordInput & { asset_id: number }) =>
    request<import("@/types/fee").FeeRecord>("/fees", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateFee: (id: number, payload: import("@/types/fee").FeeRecordInput) =>
    request<import("@/types/fee").FeeRecord>(`/fees/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  payFee: (id: number, payload: { paid: boolean; paid_on?: string | null }) =>
    request<import("@/types/fee").FeeRecord>(`/fees/${id}/pay`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  deleteFee: (id: number) =>
    request<{ id: number }>(`/fees/${id}`, { method: "DELETE" }),
  generateFeePlan: (payload: {
    source_year: number;
    target_year: number;
    ids?: number[];
    growth_percent?: number;
  }) =>
    request<import("@/types/fee").FeePlanResult>("/fees/generate-plan", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  inviteMember: (payload: TeamMemberInput) =>
    request<TeamMember>("/team", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  // 说明：返回体中的 temp_password / temp_password_expires_at 仅本次响应返回一次
  updateMember: (id: number, payload: TeamMemberInput & { active: boolean }) =>
    request<TeamMember>(`/team/${id}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  deleteMember: (id: number) =>
    request<{ deleted: string }>(`/team/${id}`, { method: "DELETE" }),
  businessRoles: () => request<{ items: BusinessRole[] }>("/team/roles"),
  createBusinessRole: (payload: { name: string; desc: string; kind: string }) =>
    request<BusinessRole>("/team/roles", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateBusinessRole: (
    id: number,
    payload: { name: string; desc: string; kind: string; active: boolean },
  ) =>
    request<BusinessRole>(`/team/roles/${id}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  setBusinessRoleActive: (id: number, active: boolean) =>
    request<BusinessRole>(`/team/roles/${id}/active`, {
      method: "POST",
      body: JSON.stringify({ active }),
    }),
  deleteBusinessRole: (id: number) =>
    request<{ deleted: string }>(`/team/roles/${id}`, { method: "DELETE" }),
  addBusinessRoleMember: (roleId: number, payload: BusinessRoleMemberInput) =>
    request<BusinessRoleMember>(`/team/roles/${roleId}/members`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateBusinessRoleMember: (roleId: number, memberId: number, payload: BusinessRoleMemberInput) =>
    request<BusinessRoleMember>(`/team/roles/${roleId}/members/${memberId}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  removeBusinessRoleMember: (roleId: number, memberId: number) =>
    request<{ deleted: string }>(`/team/roles/${roleId}/members/${memberId}`, { method: "DELETE" }),
  syncRoleMembersFromOwners: (roleId: number) =>
    request<{ message: string; added: number }>(`/team/roles/${roleId}/members/sync-from-owners`, { method: "POST" }),
  team: () => request<TeamPayload>("/team"),
  updateDefaultPermissions: (features: string[]) =>
    request<{ features: string[] }>("/team/permission-defaults", {
      method: "PUT",
      body: JSON.stringify({ features }),
    }),
  updateMemberPermissions: (memberId: number, payload: { mode: "default" | "custom"; features: string[] }) =>
    request<{
      ok: boolean;
      member_id: number;
      mode: "admin" | "default" | "custom";
      custom: string[] | null;
      effective: string[];
    }>(`/team/${memberId}/permissions`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  createPermissionTemplate: (payload: { name: string; desc: string; features: string[] }) =>
    request<PermissionTemplate>("/team/permission-templates", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updatePermissionTemplate: (
    id: string,
    payload: { name: string; desc: string; features: string[] },
  ) =>
    request<PermissionTemplate>(`/team/permission-templates/${id}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  deletePermissionTemplate: (id: string) =>
    request<{ deleted: string }>(`/team/permission-templates/${id}`, {
      method: "DELETE",
    }),
  auditLogs: (params: { limit?: number; action?: string } = {}) =>
    request<{ items: AuditLogItem[] }>(`/audit${query(params)}`),
  reviews: (status = "待复核") => request<ReviewPayload>(`/reviews${query({ status })}`),
  decideReview: (id: number, payload: { decision: string; note: string }) =>
    request<{ id: number; status: string }>(`/reviews/${id}/decision`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  chat: (payload: { question: string; asset_id?: number }) =>
    request<ChatPayload>("/ai/chat", { method: "POST", body: JSON.stringify(payload) }),
  aiConfig: () => request<AiConfig>("/ai/config"),
  conversations: () =>
    request<{
      items: ConversationSummary[];
      groups: string[];
      model: string;
      configured: boolean;
    }>("/ai/conversations"),
  createConversation: (payload: {
    title?: string;
    asset_id?: number | null;
    group?: string;
  }) =>
    request<ConversationSummary>("/ai/conversations", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateConversation: (
    id: number,
    payload: { title?: string; group?: string; pinned?: boolean },
  ) =>
    request<ConversationSummary>(`/ai/conversations/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  conversation: (id: number) => request<ConversationDetail>(`/ai/conversations/${id}`),
  deleteConversation: async (id: number) => {
    const response = await fetch(`${BASE}/ai/conversations/${id}`, { method: "DELETE" });
    if (!response.ok) {
      throw new Error(`删除失败：${response.status}`);
    }
  },
  sendMessage: (id: number, content: string, model?: string) =>
    request<{
      conversation_id: number;
      title: string;
      mode: string;
      model?: string;
      user: ConversationMessage;
      assistant: ConversationMessage;
    }>(`/ai/conversations/${id}/messages`, {
      method: "POST",
      body: JSON.stringify({ content, ...(model ? { model } : {}) }),
    }),
  parseFilter: (payload: {
    text: string;
    fields: { value: string; label: string; kind?: string; options?: string[] }[];
    value_options: Record<string, string[]>;
  }) =>
    request<{
      logic: "and" | "or";
      conditions: { field: string; op: string; value: string }[];
      mode: string;
      model: string;
    }>("/ai/parse-filter", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  uploadDocument: async (assetId: number, file: File, category = "技术交底书") => {
    const form = new FormData();
    form.append("file", file);
    form.append("category", category);
    const response = await fetch(`${BASE}/assets/${assetId}/documents`, {
      method: "POST",
      body: form,
    });
    if (!response.ok) {
      let detail = "";
      try {
        detail = extractDetail(await response.json());
      } catch {
        detail = "";
      }
      throw new Error(detail || `上传失败：${response.status}`);
    }
    return (await response.json()) as AssetDetail["documents"][number];
  },
  deleteDocument: async (assetId: number, documentId: number) => {
    const response = await fetch(`${BASE}/assets/${assetId}/documents/${documentId}`, {
      method: "DELETE",
    });
    if (!response.ok) {
      throw new Error(`删除失败：${response.status}`);
    }
  },
  downloadDocument: async (assetId: number, documentId: number): Promise<void> => {
    const response = await fetch(`${BASE}/assets/${assetId}/documents/${documentId}`);
    if (!response.ok) {
      let detail = "";
      try {
        detail = extractDetail(await response.json());
      } catch {
        detail = "";
      }
      throw new Error(detail || `下载失败：${response.status}`);
    }
    const blob = await response.blob();

    // 解析 Content-Disposition，兼容 RFC5987 和传统格式
    let filename = "download";
    const disposition = response.headers.get("Content-Disposition") || "";
    const utf8Match = disposition.match(/filename\*=UTF-8''([^;]+)/i);
    const plainMatch = disposition.match(/filename="?([^";]+)"?/i);
    if (utf8Match?.[1]) {
      try {
        filename = decodeURIComponent(utf8Match[1]);
      } catch {
        filename = utf8Match[1];
      }
    } else if (plainMatch?.[1]) {
      filename = plainMatch[1];
    }
    filename = filename.replace(/^"|"$/g, "").trim() || "download";

    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  },
  createCommunication: async (
    assetId: number,
    payload: {
      kind: string;
      contact: string;
      happened_on: string;
      summary: string;
      content: string;
      created_by: string;
    },
    file?: File | null,
  ) => {
    const form = new FormData();
    form.append("kind", payload.kind);
    form.append("contact", payload.contact);
    form.append("happened_on", payload.happened_on);
    form.append("summary", payload.summary);
    form.append("content", payload.content);
    form.append("created_by", payload.created_by);
    if (file) form.append("file", file);
    const response = await fetch(`${BASE}/assets/${assetId}/communications`, {
      method: "POST",
      body: form,
    });
    if (!response.ok) {
      let detail = "";
      try {
        detail = extractDetail(await response.json());
      } catch {
        detail = "";
      }
      throw new Error(detail || `保存失败：${response.status}`);
    }
    return (await response.json()) as CommunicationLog;
  },
  deleteCommunication: async (assetId: number, logId: number) => {
    const response = await fetch(`${BASE}/assets/${assetId}/communications/${logId}`, {
      method: "DELETE",
    });
    if (!response.ok) {
      throw new Error(`删除失败：${response.status}`);
    }
  },
  // ------------------------------------------------------------------
  // 进展地图：自主进展事件
  // ------------------------------------------------------------------
  listProgressEvents: (assetId: number) =>
    request<{ items: ProgressEvent[] }>(`/assets/${assetId}/progress-events`),
  createProgressEvent: (assetId: number, payload: ProgressEventInput) =>
    request<ProgressEvent>(`/assets/${assetId}/progress-events`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateProgressEvent: (
    assetId: number,
    eventId: number,
    payload: Partial<ProgressEventInput>,
  ) =>
    request<ProgressEvent>(`/assets/${assetId}/progress-events/${eventId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deleteProgressEvent: (assetId: number, eventId: number) =>
    requestNoContent(`/assets/${assetId}/progress-events/${eventId}`, {
      method: "DELETE",
    }),
  /** 按字段导出案件 ZIP（Excel + HTML 可视化报告 + PNG 图表） */
  exportAssets: async (payload: {
    fields: string[];
    search: string;
    stage: string;
    ip_type: string;
    company: string;
    center: string;
    owner: string;
    agency: string;
    legal_status?: string;
    date_field?: string;
    date_from?: string;
    date_to?: string;
    /** 是否启用 AI 分析导出（调用大模型，额外耗时约 30~90 秒） */
    use_ai?: boolean;
    /** 可选：AI 分析的自定义要求，追加到默认分析规则之上 */
    ai_prompt?: string;
  }): Promise<{ aiReport: boolean; aiModel: string }> => {
    const response = await fetch(`${BASE}/assets/export`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "same-origin",
      // 未选日期时列表页会传空字符串，后端日期字段只接受 YYYY-MM-DD 或 null
      body: JSON.stringify({
        ...payload,
        date_from: payload.date_from || null,
        date_to: payload.date_to || null,
      }),
    });
    if (!response.ok) {
      let detail = "";
      try {
        detail = extractDetail(await response.json());
      } catch {
        detail = "";
      }
      throw new Error(detail || `导出失败：${response.status}`);
    }
    // 后端回传 AI 报告是否生成及实际使用的模型（主模型失败时会自动切备选）
    const aiReport = response.headers.get("X-AI-Report") === "1";
    let aiModel = "";
    try {
      aiModel = decodeURIComponent(response.headers.get("X-AI-Model") || "");
    } catch {
      aiModel = response.headers.get("X-AI-Model") || "";
    }
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    const now = new Date();
    const pad = (n: number) => String(n).padStart(2, "0");
    const stamp = `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
    link.download = `专利案件导出_${stamp}.zip`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
    return { aiReport, aiModel };
  },

  /** 局部导出：仅导出勾选案件的纯 Excel 表格（无图表与 AI 分析） */
  exportSelection: async (ids: number[], fields: string[]): Promise<void> => {
    const response = await fetch(`${BASE}/assets/export-selection`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "same-origin",
      body: JSON.stringify({ ids, fields }),
    });
    if (!response.ok) {
      let detail = "";
      try {
        detail = extractDetail(await response.json());
      } catch {
        detail = "";
      }
      throw new Error(detail || `局部导出失败：${response.status}`);
    }
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    const now = new Date();
    const pad = (n: number) => String(n).padStart(2, "0");
    const stamp = `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
    link.download = `局部导出_${stamp}.xlsx`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
  },

  communicationFileUrl: (assetId: number, logId: number) =>
    `${BASE}/assets/${assetId}/communications/${logId}/file`,
};

async function requestNoContent(path: string, init: RequestInit): Promise<void> {
  const response = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    credentials: "same-origin",
    ...init,
  });
  if (!response.ok) {
    let detail = "";
    try {
      detail = extractDetail(await response.json());
    } catch {
      detail = "";
    }
    throw new Error(normalizeError(response.status, detail));
  }
}

/** 消息通知：渠道、策略、预览、投递与日志。 */
export const notifyApi = {
  channels: () => request<{ items: NotifyChannel[] }>("/notify/channels"),
  createChannel: (payload: NotifyChannelInput) =>
    request<NotifyChannel>("/notify/channels", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateChannel: (id: number, payload: NotifyChannelInput) =>
    request<NotifyChannel>(`/notify/channels/${id}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  deleteChannel: (id: number) =>
    requestNoContent(`/notify/channels/${id}`, { method: "DELETE" }),
  testChannel: (id: number) =>
    request<{ ok: boolean; error: string }>(`/notify/channels/${id}/test`, {
      method: "POST",
    }),
  policy: () => request<NotifyPolicy>("/notify/policy"),
  updatePolicy: (payload: NotifyPolicy) =>
    request<NotifyPolicy>("/notify/policy", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  preview: () => request<{ total: number; items: NotifyEventPreview[] }>("/notify/preview"),
  dispatch: () => request<NotifyDispatchResult>("/notify/dispatch", { method: "POST" }),
  deliveries: (limit = 20) =>
    request<{ items: NotifyDelivery[] }>(`/notify/deliveries${query({ limit })}`),
  deleteDelivery: async (id: number) => {
    const response = await fetch(`${BASE}/notify/deliveries/${id}`, { method: "DELETE" });
    if (!response.ok) {
      throw new Error(`删除失败：${response.status}`);
    }
  },
  deleteAllDeliveries: () =>
    request<{ deleted: number }>("/notify/deliveries", { method: "DELETE" }),
};

/** 待办中心：案件驱动的统一待办、复核决策、标签与规则配置。 */
export interface TodoQuery {
  view?: string;
  status?: string;
  source_type?: string;
  asset_id?: number;
  tag?: string;
  keyword?: string;
  due_range?: string;
  sort?: string;
  page?: number;
  page_size?: number;
}

export const todoApi = {
  list: (params: TodoQuery = {}) => request<TodoPage>(`/todos${query(params)}`),
  summary: () => request<Record<string, number>>("/todos/summary"),
  detail: (id: number) => request<TodoDetail>(`/todos/${id}`),
  create: (payload: TodoCreateInput) =>
    request<TodoDetail>("/todos", { method: "POST", body: JSON.stringify(payload) }),
  patch: (id: number, payload: TodoPatch) =>
    request<TodoDetail>(`/todos/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deleteTodo: (id: number) => requestNoContent(`/todos/${id}`, { method: "DELETE" }),
  batch: (payload: TodoBatchInput) =>
    request<{ updated: number }>("/todos/batch", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  decide: (id: number, payload: TodoDecision) =>
    request<{ todo_id: number; status: string; review_status: string; stage: string }>(
      `/todos/${id}/decision`,
      { method: "POST", body: JSON.stringify(payload) },
    ),
  tags: () => request<{ items: TodoTag[] }>("/todo-tags"),
  saveTag: (payload: TodoTagInput, id?: number) =>
    request<TodoTag>(id ? `/todo-tags/${id}` : "/todo-tags", {
      method: id ? "PATCH" : "POST",
      body: JSON.stringify(payload),
    }),
  deleteTag: (id: number) => requestNoContent(`/todo-tags/${id}`, { method: "DELETE" }),
  rules: () => request<TodoRulesConfig>("/settings/todo-rules"),
  saveRules: (payload: TodoRulesConfig) =>
    request<TodoRulesConfig>("/settings/todo-rules", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
};
