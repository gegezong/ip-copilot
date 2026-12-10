export interface HealthResponse {
  status: "ok";
  app: string;
}

export interface ReadyResponse {
  status: "ok";
  database: "ok";
}

export type DictGroup = "ip_type" | "legal_status" | "stage";

export interface DictOption {
  id: number;
  name: string;
  color: string;
  hint: string;
  sort_order: number;
  enabled: boolean;
  usage_count: number;
}

export interface DictOptionInput {
  id?: number | null;
  name: string;
  color?: string;
  hint?: string;
  enabled?: boolean;
}

export interface AnnualFeeRule {
  enabled: boolean;
  warning_days: number;
  urgent_days: number;
  include_overdue: boolean;
  notify_email: string;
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

export interface SystemSettings {
  dicts: Record<DictGroup, DictOption[]>;
  annual_fee: AnnualFeeRule;
  templates: WorkflowTemplate[];
  workflow_policy: WorkflowPolicy;
}
