/** Excel 台账导入向导：解析预览 / 提交结果的数据类型。 */

export type ImportVerdict = "可导入" | "需确认" | "无法导入" | "已跳过";

export interface ImportRow {
  key: string;
  sheet: string;
  excel_row: number;
  name: string;
  patent_no: string;
  ip_type: string;
  raw_type: string;
  legal_status: string;
  stage: string;
  filed_on: string;
  granted_on: string;
  agency: string;
  fee_due: string;
  fee_verified: boolean;
  company: string;
  center: string;
  first_inventor: string;
  inventors: string;
  note: string;
  pledge: boolean;
  source_kind: string;
  verdict: ImportVerdict;
  reason: string;
  duplicate: boolean;
  selected: boolean;
  /** Excel 新增列：自定义字段键 -> 单元格值 */
  custom?: Record<string, string>;
  /** Excel 新增列：自定义字段键 -> 原始列名 */
  custom_labels?: Record<string, string>;
}

export interface ImportSheetStat {
  name: string;
  rows: number;
  importable: number;
  needs_confirm: number;
  invalid: number;
  skipped: number;
  duplicates: number;
}

export interface ImportPreview {
  total_rows: number;
  submittable: number;
  duplicates: number;
  sheets: ImportSheetStat[];
  rows: ImportRow[];
  warnings: string[];
  discovered_columns?: { key: string; label: string }[];
}

export interface ImportFailure {
  excel_row: number;
  sheet: string;
  name: string;
  reason: string;
}

export interface ImportCommitResult {
  submitted: number;
  created: number;
  updated: number;
  skipped: number;
  deadlines: number;
  failures: ImportFailure[];
}

export type DuplicateStrategy = "skip" | "update";
