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
  ReviewPayload,
  TeamMember,
  TeamMemberInput,
  TeamPayload,
  TransitionInput,
  WorkflowPayload,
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
  SystemSettings,
  TemplateInput,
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

export interface HealthResponse {
  status: "ok";
  app: string;
}

export interface ReadyResponse {
  status: "ok";
  database: "ok";
}

const BASE = "/api/v1";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    credentials: "same-origin",
    ...init,
  });
  if (!response.ok) {
    let detail = "";
    try {
      const data = (await response.json()) as { detail?: string };
      detail = data.detail ?? "";
    } catch {
      detail = "";
    }
    throw new Error(detail || `请求失败：${response.status}`);
  }
  return (await response.json()) as T;
}

function query(params: Record<string, string | number | undefined>): string {
  const search = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== "") {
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
  role: "admin" | "viewer";
  is_admin: boolean;
}

export const authApi = {
  login: (username: string, password: string) =>
    request<AuthUser>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    }),
  logout: () => request<{ ok: boolean }>("/auth/logout", { method: "POST" }),
  me: () => request<AuthUser>("/auth/me"),
};

export const api = {
  overview: () => request<Overview>("/dashboard/overview"),  settings: () => request<SystemSettings>("/settings"),
  updateDict: (group: DictGroup, items: DictOptionInput[]) =>
    request<{ group: string; items: import("@/types/system").DictOption[] }>(
      `/settings/dict/${group}`,
      {
        method: "PUT",
        body: JSON.stringify({ items }),
      },
    ),
  updateAnnualFee: (rule: AnnualFeeRule) =>
    request<AnnualFeeRule>("/settings/annual-fee", {
      method: "PUT",
      body: JSON.stringify(rule),
    }),
  updateWorkflowPolicy: (policy: WorkflowPolicy) =>
    request<WorkflowPolicy>("/settings/workflow-policy", {
      method: "PUT",
      body: JSON.stringify(policy),
    }),
  syncLegalStatus: () =>
    request<{ updated: number; unmapped_stages: string[] }>(
      "/settings/workflow-policy/sync-legal-status",
      { method: "POST" },
    ),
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
        detail = ((await response.json()) as { detail?: string }).detail ?? "";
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
    page?: number;
    page_size?: number;
  }) => request<AssetPage>(`/assets${query(params)}`),
  changePassword: (oldPassword: string, newPassword: string) =>
    request<{ ok: boolean }>("/auth/change-password", {
      method: "POST",
      body: JSON.stringify({ old_password: oldPassword, new_password: newPassword }),
    }),
  resetMemberPassword: (memberId: number, newPassword: string) =>
    request<{ ok: boolean; member: string }>(`/team/${memberId}/password`, {
      method: "PUT",
      body: JSON.stringify({ new_password: newPassword }),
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
        detail = ((await response.json()) as { detail?: string }).detail ?? "";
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
        detail = ((await response.json()) as { detail?: string }).detail ?? "";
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
  workflow: () => request<WorkflowPayload>("/workflow/board"),
  deadlines: (scope = "all") =>
    request<{ metrics: Overview["metrics"]; items: import("@/types/ip").DeadlineItem[] }>(
      `/deadlines${query({ scope })}`,
    ),
  createDeadline: (payload: DeadlineCreateInput) =>
    request<import("@/types/ip").DeadlineItem>("/deadlines", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  inviteMember: (payload: TeamMemberInput) =>
    request<TeamMember>("/team", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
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
    request<{ items: ConversationSummary[]; model: string; configured: boolean }>(
      "/ai/conversations",
    ),
  createConversation: (payload: { title?: string; asset_id?: number | null }) =>
    request<ConversationSummary>("/ai/conversations", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  conversation: (id: number) => request<ConversationDetail>(`/ai/conversations/${id}`),
  deleteConversation: async (id: number) => {
    const response = await fetch(`${BASE}/ai/conversations/${id}`, { method: "DELETE" });
    if (!response.ok) {
      throw new Error(`删除失败：${response.status}`);
    }
  },
  sendMessage: (id: number, content: string) =>
    request<{
      conversation_id: number;
      title: string;
      mode: string;
      user: ConversationMessage;
      assistant: ConversationMessage;
    }>(`/ai/conversations/${id}/messages`, {
      method: "POST",
      body: JSON.stringify({ content }),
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
        detail = ((await response.json()) as { detail?: string }).detail ?? "";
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
        detail = ((await response.json()) as { detail?: string }).detail ?? "";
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
        detail = ((await response.json()) as { detail?: string }).detail ?? "";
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
    /** 是否启用 AI 分析导出（调用大模型，额外耗时约 30~90 秒） */
    use_ai?: boolean;
    /** 可选：AI 分析的自定义要求，追加到默认分析规则之上 */
    ai_prompt?: string;
  }): Promise<{ aiReport: boolean }> => {
    const response = await fetch(`${BASE}/assets/export`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "same-origin",
      body: JSON.stringify(payload),
    });
    if (!response.ok) {
      let detail = "";
      try {
        detail = ((await response.json()) as { detail?: string }).detail ?? "";
      } catch {
        detail = "";
      }
      throw new Error(detail || `导出失败：${response.status}`);
    }
    // 后端在 AI 分析实际未生成时回传 0，前端据此给出准确提示
    const aiReport = response.headers.get("X-AI-Report") === "1";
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
    return { aiReport };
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
      detail = ((await response.json()) as { detail?: string }).detail ?? "";
    } catch {
      detail = "";
    }
    throw new Error(detail || `请求失败：${response.status}`);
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
