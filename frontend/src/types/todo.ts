export type TodoSourceType = "review" | "deadline" | "material" | "manual" | "system";
export type TodoStatus =
  | "待处理"
  | "处理中"
  | "待复核"
  | "稍后处理"
  | "已完成"
  | "已取消";
export type TodoPriority = "高" | "普通" | "低";
export type TodoView =
  | "assigned"
  | "priority"
  | "starred"
  | "done"
  | "created"
  | "participated"
  | "later"
  | "all";

export interface TodoCountSet {
  assigned: number;
  priority: number;
  starred: number;
  done: number;
  created: number;
  participated: number;
  later: number;
  overdue: number;
}

export interface TodoFacet {
  value: string;
  label?: string;
  count: number;
}

export interface TodoItem {
  id: number;
  title: string;
  source_type: TodoSourceType;
  source_tag: string;
  source_label: string;
  /** 待办类型：复核 / 缴费提醒 / 流程提醒 / 手动待办 等 */
  kind: string;
  /** 期限提醒所属业务线：fee=缴费期限 workflow=案件流程 */
  deadline_category?: "fee" | "workflow" | "";
  is_deadline_reminder?: boolean;
  source_id: number | null;
  rule_key: string;
  asset_id: number | null;
  asset_name: string;
  case_no: string;
  stage: string;
  owner: string;
  assignee: string;
  external_owner: string;
  reviewer: string;
  created_by: string;
  status: TodoStatus;
  review_status: string;
  priority: TodoPriority;
  due_on: string | null;
  due_label: string;
  days_left: number | null;
  starred: boolean;
  tags: string[];
  note: string;
  /** 到期闹钟：null=跟随系统默认 */
  reminder_enabled: boolean | null;
  reminder_days_before: number | null;
  reminder_time: string;
  checklist: string[];
  checklist_checked: boolean[];
  manual_override: boolean;
  can_decide: boolean;
  created_at: string | null;
  updated_at: string | null;
  completed_at: string | null;
  actions: string[];
}

export interface TodoPage {
  items: TodoItem[];
  total: number;
  page: number;
  page_size: number;
  counts: TodoCountSet;
  facets: {
    source_types: TodoFacet[];
    tags: TodoFacet[];
    assignees: TodoFacet[];
  };
}

export interface TodoHistory {
  title: string;
  detail: string;
  created_at: string | null;
}

export interface TodoAssetSummary {
  id: number;
  case_no: string;
  name: string;
  stage: string;
  ip_type: string;
  owner: string;
  due_on: string | null;
}

export interface TodoDeadlineSummary {
  id: number;
  title: string;
  kind: string;
  category: "fee" | "workflow";
  due_on: string;
  status: string;
  amount: number | null;
  note: string;
  days_left: number | null;
  due_label: string;
  overdue: boolean;
  overdue_days: number;
}

export interface TodoDetail extends TodoItem {
  review: {
    status: string;
    note: string;
    decided_by: string;
    decided_at: string | null;
  } | null;
  /** 期限提醒对应的期限详情；非期限提醒为 null */
  deadline: TodoDeadlineSummary | null;
  history: TodoHistory[];
  asset_summary: TodoAssetSummary | null;
}

export interface TodoDecision {
  decision: "通过复核" | "退回修改";
  note: string;
  checklist_checked: boolean[];
}

export interface TodoCreateInput {
  title: string;
  asset_id?: number | null;
  assignee?: string;
  external_owner?: string;
  priority?: TodoPriority;
  due_on?: string | null;
  tags?: string[];
  note?: string;
  reminder_enabled?: boolean | null;
  reminder_days_before?: number | null;
  reminder_time?: string;
}

export interface TodoPatch {
  status?: TodoStatus;
  starred?: boolean;
  priority?: TodoPriority;
  due_on?: string | null;
  assignee?: string;
  external_owner?: string;
  title?: string;
  note?: string;
  tags?: string[];
  reminder_enabled?: boolean | null;
  reminder_days_before?: number | null;
  reminder_time?: string;
}

export interface TodoBatchInput {
  ids: number[];
  op:
    | "complete"
    | "star"
    | "unstar"
    | "later"
    | "tag"
    | "untag"
    | "cancel"
    | "assign"
    | "todo";
  value?: string;
}

export interface TodoTag {
  id: number;
  name: string;
  color: string;
  sort_order: number;
  enabled: boolean;
}

export interface TodoTagInput {
  name: string;
  color: string;
  sort_order?: number;
  enabled?: boolean;
}

export interface TodoRulesConfig {
  enabled: boolean;
  default_due_days: number;
  require_all_checklist: boolean;
  auto_back_stage_on_return: boolean;
  checklists: Record<string, string[]>;
  rules: {
    key: string;
    name: string;
    enabled: boolean;
    event: string;
    conditions: Record<string, unknown>;
    action: Record<string, unknown>;
    dedupe: string;
  }[];
}
