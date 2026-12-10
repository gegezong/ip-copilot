export interface Metric {
  key?: string;
  label: string;
  value: number;
  hint: string;
}

export interface AssetBrief {
  id: number;
  case_no: string;
  name: string;
  ip_type: string;
  stage: string;
  stage_tone: string;
  legal_status: string;
  company: string;
  center: string;
  agency: string;
  owner: string;
  first_inventor: string;
  inventors: string;
  applicant: string;
  application_no: string;
  grant_no: string;
  filed_on: string | null;
  granted_on: string | null;
  due_on: string | null;
  due_label: string;
  days_left: number | null;
  fee_due: string | null;
  fee_status: string;
  fee_amount: number;
  pledge_status: string;
  rd_code: string;
  note: string;
  document_count: number;
}

export interface AssetPage {
  items: AssetBrief[];
  total: number;
  page: number;
  page_size: number;
  filters: {
    stages: string[];
    types: string[];
    companies: string[];
    agencies: string[];
    owners: string[];
  };
}

export interface StageFlowItem {
  index: string;
  name: string;
  hint: string;
  state: string;
  /** 所属抽象阶段（卡片层） */
  stage?: string;
  /** step = 普通节点，gateway = 判定网关，condition = 条件事件 */
  kind?: "step" | "gateway" | "condition";
  /** 该节点完成/进入日期 yyyy.mm.dd */
  date?: string;
  /** 节点内联子步骤标签 */
  chips?: string[];
  /** 网关判定结果 */
  result?: string;
}

export interface StageGroupChip {
  label: string;
  state: string;
}

export interface StageGroup {
  index: string;
  name: string;
  hint: string;
  state: string;
  date: string;
  summary: string;
  chips: StageGroupChip[];
  done: number;
  total: number;
}

export interface FlowLane {
  name: string;
  nodes: string[];
}

export interface AssetTransition {
  id: number;
  action: string;
  action_label: string;
  from_stage: string;
  to_stage: string;
  from_status: string;
  to_status: string;
  operator: string;
  note: string;
  due_on: string | null;
  follow_up: string;
  contact: string;
  created_at: string;
}

export interface WorkflowContext {
  template_id: number | null;
  template_name: string;
  stages: string[];
  all_stages: string[];
  legal_statuses: string[];
  close_stages: string[];
  current_stage: string;
  current_status: string;
  current_index: number | null;
  next_stage: string;
  prev_stage: string;
  is_closed: boolean;
  can_advance: boolean;
  can_back: boolean;
  reopen_stage: string;
  policy: {
    admins: string[];
    current_operator: string;
    allow_back: boolean;
    require_note: boolean;
    stage_status_map: Record<string, string>;
    is_admin: boolean;
  };
}

export interface AssetDetail extends AssetBrief {
  deadlines: {
    id: number;
    title: string;
    kind: string;
    due_on: string;
    status: string;
    verified: boolean;
  }[];
  tasks: {
    id: number;
    title: string;
    assignee: string;
    status: string;
    priority: string;
    due_on: string | null;
    kind: string;
  }[];
  documents: {
    id: number;
    name: string;
    category: string;
    version: string;
    size_bytes: number;
    created_at: string;
  }[];
  communications: CommunicationLog[];
  activities: {
    id: number;
    title: string;
    detail: string;
    created_at: string;
  }[];
  next_action: {
    title: string;
    due_on: string | null;
    assignee: string;
    kind: string;
  };
  stage_flow: StageFlowItem[];
  stage_groups: StageGroup[];
  flow_lanes: FlowLane[];
  flow_condition: StageFlowItem | null;
  workflow: WorkflowContext;
  transitions: AssetTransition[];
}

export interface CommunicationLog {
  id: number;
  kind: string;
  contact: string;
  happened_on: string;
  summary: string;
  content: string;
  file_name: string;
  mime_type: string;
  size_bytes: number;
  created_by: string;
  created_at: string;
}

export interface DeadlineItem {
  id: number;
  asset_id: number;
  asset_name: string;
  case_no: string;
  owner: string;
  title: string;
  kind: string;
  due_on: string;
  days_left: number | null;
  due_label: string;
  status: string;
  verified: boolean;
}

export interface Overview {
  metrics: Metric[];
  stage_distribution: { stage: string; count: number; hint: string }[];
  status_distribution: { name: string; value: number; tone: string }[];
  ip_type_distribution: { name: string; value: number }[];
  grant_rates: {
    overall: number | null;
    year: number | null;
    month: number | null;
    granted: number;
    total: number;
    year_granted: number;
    year_filed: number;
    month_granted: number;
    month_filed: number;
    year_label: string;
    month_label: string;
  };
  case_flow: { stage: string; count: number; hint: string }[];
  rejected_count: number;
  expired_count: number;
  annual_fees: {
    id: number;
    asset_id: number;
    asset_name: string;
    case_no: string;
    title: string;
    due_on: string;
    days_left: number | null;
    status: string;
    state: string;
    tone: string;
  }[];
  priority_tasks: {
    id: number;
    asset_id: number | null;
    title: string;
    asset_name: string;
    assignee: string;
    due_on: string | null;
    status: string;
    priority: string;
  }[];
  recent_assets: AssetBrief[];
  upcoming_deadlines: {
    id: number;
    asset_id: number;
    asset_name: string;
    case_no: string;
    title: string;
    kind: string;
    due_on: string;
    days_left: number | null;
    due_label: string;
    verified: boolean;
  }[];
  recent_activities: {
    id: number;
    title: string;
    detail: string;
    asset_name: string;
    created_at: string;
  }[];
  total_assets: number;
}

export interface WorkflowPayload {
  columns: {
    stage: string;
    count: number;
    hint: string;
    remaining: number;
    items: (AssetBrief & { progress: string })[];
  }[];
  summary: { stage: string; count: number }[];
  metrics: Metric[];
}

export type SystemRole = "admin" | "operator" | "viewer";

export interface TeamMember {
  id: number;
  username: string;
  name: string;
  email: string;
  system_role: SystemRole;
  role: string;
  roles: string[];
  active: boolean;
  workload: number;
  last_active: string | null;
}

export interface BusinessRoleMember {
  member_id: number;
  name: string;
  company: string;
  department: string;
  function: string;
}

export interface BusinessRoleMemberInput {
  name: string;
  company?: string;
  department?: string;
  function?: string;
}

export interface BusinessRole {
  id: number;
  name: string;
  desc: string;
  kind: "internal" | "external";
  active: boolean;
  builtin: boolean;
  member_count: number;
  members?: BusinessRoleMember[];
}

export interface TeamPayload {
  metrics: Metric[];
  members: TeamMember[];
  roles: BusinessRole[];
  distribution: { name: string; count: number }[];
  policy: { admins: string[]; current_operator: string };
}

export interface ReviewPayload {
  items: {
    id: number;
    asset_id: number;
    asset_name: string;
    case_no: string;
    owner: string;
    title: string;
    status: string;
    checklist: string[];
    note: string;
    created_at: string;
    stage?: string;
    due_on?: string | null;
    ip_type?: string;
    document_count?: number;
  }[];
  counts: { pending: number; approved: number; returned: number };
}

export interface ChatPayload {
  answer: string;
  sources: { label: string; asset_id: number }[];
  suggestions: string[];
  mode: string;
}

export interface ConversationSummary {
  id: number;
  title: string;
  asset_id: number | null;
  updated_at: string;
  message_count: number;
  preview: string;
}

export interface ConversationMessage {
  id: number;
  role: "user" | "assistant";
  content: string;
  sources: { label: string; asset_id: number }[];
  created_at: string;
}

export interface ConversationDetail {
  id: number;
  title: string;
  asset_id: number | null;
  messages: ConversationMessage[];
}

export interface AiConfig {
  model: string;
  base_url: string;
  configured: boolean;
}

export interface DeadlineCreateInput {
  asset_id: number;
  title: string;
  kind: string;
  due_on: string;
  status?: string;
  amount?: number;
  verified?: boolean;
  note?: string;
}

export interface TeamMemberInput {
  name: string;
  username?: string;
  password?: string;
  email: string;
  role?: string;
  system_role: SystemRole;
  roles: string[];
}

export type TransitionAction =
  | "advance"
  | "back"
  | "set_stage"
  | "set_type"
  | "close"
  | "reopen";

export interface TransitionInput {
  action: TransitionAction;
  target?: string;
  ip_type?: string;
  operator?: string;
  note?: string;
  due_on?: string;
  follow_up?: string;
  contact?: string;
}

export interface BatchTransitionInput extends TransitionInput {
  asset_ids: number[];
}

export interface BatchTransitionResult {
  updated: number[];
  skipped: { asset_id: number; reason: string }[];
  failed: { asset_id: number; reason: string }[];
}

/** 新建专利案件表单提交体（与后端 AssetCreate 对齐） */
export interface AssetCreateInput {
  name: string;
  ip_type: string;
  company: string;
  center?: string;
  agency?: string;
  first_inventor?: string;
  inventors?: string;
  applicant?: string;
  owner?: string;
  application_no?: string;
  grant_no?: string;
  filed_on?: string | null;
  granted_on?: string | null;
  rd_code?: string;
  pledge_status?: string;
  due_on?: string | null;
  note?: string;
  stage?: string;
  legal_status?: string;
  template_id?: number | null;
  fee_due?: string | null;
  fee_amount?: number;
  fee_status?: string;
}
