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
  rejected_on: string | null;
  terminated_on: string | null;
  due_on: string | null;
  due_label: string;
  days_left: number | null;
  overdue: boolean;
  overdue_days: number;
  overdue_action: string;
  overdue_note: string;
  overdue_handled_at: string | null;
  overdue_handled_by: string;
  fee_due: string | null;
  fee_status: string;
  fee_amount: number;
  pledge_status: string;
  rd_code: string;
  note: string;
  custom_fields?: Record<string, string>;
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

/** 生命周期事件账本：只追加，不可编辑或删除 */
export interface LifecycleEvent {
  id: number;
  asset_id: number;
  event_type: string;
  event_label: string;
  occurred_on: string | null;
  date_field: string;
  from_status: string;
  to_status: string;
  from_stage: string;
  to_stage: string;
  operator: string;
  note: string;
  source: string;
  source_label: string;
  created_by: string;
  created_at: string;
}

export interface LifecycleAction {
  key: string;
  label: string;
  group: string;
  date_label: string;
  to_status: string;
  tone: string;
  hint: string;
  requires_date: boolean;
  requires_note: boolean;
  recommended: boolean;
  allow_due: boolean;
  follow_up_title: string;
}

export interface LifecycleSummary {
  total: number;
  latest: LifecycleEvent | null;
  has_rejection: boolean;
  has_review: boolean;
  is_terminal: boolean;
  is_rejected: boolean;
  headline: string;
  hint: string;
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
  /** 推进弹窗的「建议法律状态」默认值（可修改，阶段与法律状态已解耦） */
  next_legal_suggestion: string;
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
  template_id?: number | null;
  deadlines: {
    id: number;
    title: string;
    kind: string;
    due_on: string;
    status: string;
    verified: boolean;
    amount: number;
    note: string;
    days_left: number | null;
    due_label: string;
    overdue: boolean;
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
    operator: string;
    category: ActivityCategory;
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
  lifecycle_events: LifecycleEvent[];
  lifecycle_actions: LifecycleAction[];
  lifecycle_summary: LifecycleSummary;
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
  category?: "workflow" | "fee";
  due_on: string;
  days_left: number | null;
  due_label: string;
  status: string;
  verified: boolean;
  amount?: number;
  note?: string;
  overdue?: boolean;
  overdue_days?: number;
}

export interface DeadlineUpdateInput {
  title?: string;
  kind?: string;
  category?: "workflow" | "fee";
  due_on?: string;
  status?: string;
  amount?: number;
  note?: string;
}

export interface DeadlineOverdueInput {
  action: "延期" | "已处理" | "指派跟进";
  new_due_on?: string;
  assignee?: string;
  note?: string;
}

/** 期限办理：办结 / 延期 / 指派跟进，不要求已逾期 */
export interface DeadlineHandleInput {
  action: "办结" | "延期" | "指派跟进";
  new_due_on?: string;
  assignee?: string;
  note?: string;
}

/** 期限办理弹窗所需的最小期限信息，兼容 DeadlineItem 与案件详情里的精简期限 */
export interface DeadlineHandleItem {
  id: number;
  title: string;
  kind?: string;
  due_on: string;
  status?: string;
  asset_name?: string;
  case_no?: string;
  owner?: string;
  note?: string;
  days_left?: number | null;
  due_label?: string;
  overdue?: boolean;
  overdue_days?: number;
}

export interface Overview {
  metrics: Metric[];
  stage_distribution: { stage: string; count: number; hint: string }[];
  status_distribution: {
    key?: string;
    name: string;
    value: number;
    tone: string;
    color?: string;
    hint?: string;
  }[];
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
    asset_stage: string;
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
  recent_activities: ActivityItem[];
  activity_total: number;
  total_assets: number;
  action_queue: WorkQueueItem[];
}

/** 概览页统一工作队列。期限提醒和非期限待办在这里按紧急程度合并展示。 */
export interface WorkQueueItem {
  id: number;
  asset_id: number | null;
  asset_name: string;
  case_no: string;
  title: string;
  source: "fee" | "deadline" | "todo";
  source_label: string;
  action_label: string;
  assignee: string;
  due_on: string | null;
  days_left: number | null;
  due_label: string;
  priority: "urgent" | "high" | "normal";
}

export type ActivityCategory = "案件" | "流程" | "待办" | "期限" | "系统";

export interface ActivityItem {
  id: number;
  title: string;
  detail: string;
  asset_id: number | null;
  asset_name: string;
  operator: string;
  category: ActivityCategory;
  source: "案件" | "系统";
  created_at: string;
}

export interface ActivityFeed {
  items: ActivityItem[];
  total: number;
  page: number;
  page_size: number;
  categories: { name: ActivityCategory; count: number }[];
}

export type AccountType = "admin" | "operator" | "viewer";

export type PermissionMode = "admin" | "viewer" | "default" | "custom";

export interface CatalogItem {
  key: string;
  label: string;
  group: string;
  desc: string;
  sensitive?: boolean;
  mask?: string;
  always?: boolean;
}

export interface AccountTypeOption {
  key: AccountType;
  label: string;
  desc: string;
}

export interface LimitOption {
  value: number;
  label: string;
}

export interface PermissionPolicy {
  pages: string[];
  features: string[];
  case_fields: string[];
  case_masked_fields: string[];
  case_list_limit: number;
}

export interface PermissionTemplate extends PermissionPolicy {
  id: string;
  name: string;
  desc: string;
  features: string[];
}

export interface AuditLogItem {
  id: number;
  actor_name: string;
  action: string;
  entity_type: string;
  entity_id: string;
  summary: string;
  detail: string;
  client_ip: string;
  request_id: string;
  created_at: string;
}

export interface TeamMember {
  id: number;
  username: string;
  name: string;
  email: string;
  system_role: AccountType;
  account_type: AccountType;
  role: string;
  active: boolean;
  workload: number;
  last_active: string | null;
  permission_mode: PermissionMode;
  permissions_custom: PermissionPolicy | string[] | null;
  permissions_effective: string[];
  permission_policy: PermissionPolicy;
  must_change_password: boolean;
  last_login_at: string | null;
  last_login_ip: string;
  active_sessions: number;
  dingtalk_bound: boolean;
  dingtalk_nick: string;
  dingtalk_mobile: string;
  temp_password_expires_at: string | null;
  /** 仅新增成员响应返回一次：系统生成的一次性临时密码 */
  temp_password?: string;
}

export interface MemberHandoverSummary {
  member_id: number;
  name: string;
  username: string;
  active: boolean;
  asset_count: number;
  task_count: number;
}

export interface MemberHandoverResult {
  member_id: number;
  name: string;
  to_member_id: number;
  to_name: string;
  asset_count: number;
  task_count: number;
  disabled: boolean;
}

export interface TeamPayload {
  metrics: Metric[];
  members: TeamMember[];
  distribution: { name: string; count: number }[];
  policy: { admins: string[]; current_operator: string };
  permission_account_types: AccountTypeOption[];
  permission_page_catalog: CatalogItem[];
  permission_feature_catalog: CatalogItem[];
  permission_case_field_catalog: CatalogItem[];
  permission_limit_options: LimitOption[];
  permission_defaults: string[];
  permission_default_pages: string[];
  permission_default_case_fields: string[];
  permission_default_masked_fields: string[];
  permission_default_list_limit: number;
  permission_viewer_default_policy: PermissionPolicy;
  permission_templates: PermissionTemplate[];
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
  group: string;
  pinned: boolean;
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

export interface AiModelOption {
  id: string;
  label: string;
  configured: boolean;
}

export interface AiConfig {
  model: string;
  models: AiModelOption[];
  base_url: string;
  configured: boolean;
}

export interface DeadlineCreateInput {
  asset_id: number;
  title: string;
  kind: string;
  category?: "workflow" | "fee";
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
  dingtalk_mobile?: string;
  role?: string;
  system_role: AccountType;
}

export type TransitionAction =
  | "advance"
  | "back"
  | "set_stage"
  | "set_type"
  | "close"
  | "reopen"
  | "set_status";

export interface TransitionInput {
  action: TransitionAction;
  target?: string;
  ip_type?: string;
  /** 显式指定的目标法律状态；缺省时由后端按阶段带出建议值 */
  legal_status?: string;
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
  rejected_on?: string | null;
  terminated_on?: string | null;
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

/** 进展地图：用户自由登记的跟进事件 */
export interface ProgressEvent {
  id: number;
  asset_id: number;
  event_type: string;
  /** ISO 时间字符串（UTC naive，前端按本地时区渲染） */
  occurred_at: string;
  source: string;
  source_detail: string;
  handler: string;
  stage_from: string;
  stage_to: string;
  content: string;
  materials: string[];
  created_by: string;
  created_at: string;
  updated_at: string | null;
}

export interface ProgressEventInput {
  event_type: string;
  /** ISO 8601（带时区偏移） */
  occurred_at: string;
  source: string;
  source_detail?: string;
  handler?: string;
  stage_to?: string;
  content?: string;
  materials?: string[];
}
