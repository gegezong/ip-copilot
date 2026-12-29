export interface HealthResponse {
  status: "ok";
  app: string;
}

export interface ReadyResponse {
  status: "ok";
  database: "ok";
}

export type DictGroup =
  | "ip_type"
  | "legal_status"
  | "stage"
  | "company"
  | "center"
  | "agency";

export interface DictOption {
  id: number;
  name: string;
  color: string;
  hint: string;
  /** 二级公司所属的一级公司名称，仅 center 分组使用 */
  parent_name: string;
  sort_order: number;
  enabled: boolean;
  usage_count: number;
}

export interface DictOptionInput {
  id?: number | null;
  name: string;
  color?: string;
  hint?: string;
  parent_name?: string;
  enabled?: boolean;
}

export interface AnnualFeeRule {
  enabled: boolean;
  warning_days: number;
  urgent_days: number;
  include_overdue: boolean;
  notify_email: string;
}

export interface OverdueCleanupRule {
  enabled: boolean;
  overdue_days: number;
  include_deadlines: boolean;
  include_todos: boolean;
}

export interface OverdueCleanupConfig extends OverdueCleanupRule {
  preview: {
    cutoff: string;
    deadlines: number;
    todos: number;
    total: number;
  };
}

export interface WorkflowTemplate {
  id: number;
  name: string;
  description: string;
  stages: string[];
  usage_count: number;
}

export interface TemplateInput {
  name: string;
  description: string;
  stages: string[];
}

export interface WorkflowPolicy {
  admins: string[];
  current_operator?: string;
  allow_back: boolean;
  require_note: boolean;
  stage_status_map: Record<string, string>;
}

export interface UsefulLink {
  name: string;
  desc: string;
  url: string;
}

/** 预设配色 key 或色盘「更多颜色」选择的自定义十六进制色 */
export type LinkTone = "green" | "blue" | "amber" | "violet" | `#${string}`;

export interface UsefulLinkGroup {
  key: string;
  title: string;
  subtitle: string;
  icon: string;
  tone: LinkTone;
  links: UsefulLink[];
}

export interface LifecycleGroup {
  key: string;
  name: string;
  color: string;
  /** 归入该分组的进行中阶段（草稿/撰写中/…） */
  stages: string[];
  visible: boolean;
}

export interface LifecycleClosed {
  key: string;
  name: string;
  color: string;
  visible: boolean;
}

export interface LifecycleChartConfig {
  groups: LifecycleGroup[];
  closed: LifecycleClosed[];
}

export interface AssetColumn {
  key: string;
  label: string;
  visible: boolean;
  fixed: boolean;
  builtin?: boolean;
  field_type?: "text" | "date" | "number";
}

export interface AssetColumnsConfig {
  columns: AssetColumn[];
}

export interface SystemSettings {
  dicts: Record<DictGroup, DictOption[]>;
  annual_fee: AnnualFeeRule;
  overdue_cleanup?: OverdueCleanupRule;
  templates: WorkflowTemplate[];
  workflow_policy: WorkflowPolicy;
  useful_links: UsefulLinkGroup[];
  todo_rules?: import("@/types/todo").TodoRulesConfig;
  lifecycle_chart?: LifecycleChartConfig;
  asset_columns?: AssetColumnsConfig;
  lifecycle_date_rules?: Record<string, string[]>;
  lifecycle_event_types?: {
    key: string;
    label: string;
    group: string;
    date_label: string;
    to_status: string;
    tone: string;
    hint: string;
    recommended: boolean;
  }[];
}
