export type FeeType =
  | "专利年费"
  | "专利授权费"
  | "软著登记费"
  | "商标注册费"
  | "其他费用";

export type FeeStatus = "待缴费" | "已缴费" | "已逾期" | "已终止";

export interface FeeRecord {
  id: number;
  asset_id: number;
  deadline_id: number | null;
  asset_name: string;
  case_no: string;
  title: string;
  fee_type: FeeType;
  patent_no: string;
  department: string;
  fee_year: number;
  annuity_year: number;
  due_on: string;
  original_amount: number;
  saved_amount: number;
  payable: number;
  status: FeeStatus;
  paid_on: string | null;
  remark: string;
  countdown_days: number;
  countdown_label: string;
  updated_at: string;
}

export interface FeePage {
  items: FeeRecord[];
  total: number;
  years: number[];
  departments: string[];
  fee_types: FeeType[];
  latest_updated_at: string;
}

export interface FeeRecordInput {
  asset_id?: number;
  title?: string;
  fee_type?: FeeType;
  patent_no?: string;
  department?: string;
  annuity_year?: number;
  due_on?: string;
  original_amount?: number;
  saved_amount?: number;
  status?: "待缴费" | "已缴费";
  paid_on?: string | null;
  remark?: string;
}

export interface FeePlanCandidate {
  id: number;
  asset_id: number;
  title: string;
  patent_no: string;
  asset_name: string;
  case_no: string;
  department: string;
  fee_type: FeeType;
  fee_year: number;
  annuity_year: number;
  due_on: string;
  original_amount: number;
  saved_amount: number;
  payable: number;
  next_annuity_year: number;
  next_due_on: string;
}

export interface FeePlanCandidates {
  source_year: number;
  target_year: number;
  candidates: FeePlanCandidate[];
  existing_count: number;
}

export interface FeePlanResult {
  created: FeeRecord[];
  skipped: { id: number; reason: string }[];
  target_year: number;
}
