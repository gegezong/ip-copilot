/** 法律状态驱动的事件日期规则（与后端 settings_service.LIFECYCLE_DATE_RULES 保持一致） */

export const REJECTED_LEGAL_STATUS = "驳回";
export const TERMINAL_LEGAL_STATUSES = [
  "视为撤回",
  "主动撤回",
  "放弃",
  "未缴年费终止",
  "期限届满终止",
  "无效",
];

export type LifecycleDateField = "rejected_on" | "terminated_on" | "";

export function lifecycleDateRules(
  rules?: Record<string, string[]>,
): Record<string, string[]> {
  return rules && Object.keys(rules).length
    ? rules
    : { rejected_on: [REJECTED_LEGAL_STATUS], terminated_on: TERMINAL_LEGAL_STATUSES };
}

/** 按当前法律状态返回应展示的事件日期字段 */
export function lifecycleDateField(
  legalStatus: string,
  rules?: Record<string, string[]>,
): LifecycleDateField {
  const map = lifecycleDateRules(rules);
  if ((map.rejected_on ?? []).includes(legalStatus)) return "rejected_on";
  if ((map.terminated_on ?? []).includes(legalStatus)) return "terminated_on";
  return "";
}

/** 状态提示条的文案：告诉用户为什么显示/隐藏该日期，以及保存后的联动效果 */
export function lifecycleDateHint(
  legalStatus: string,
  rules?: Record<string, string[]>,
): string {
  const field = lifecycleDateField(legalStatus, rules);
  if (field === "rejected_on") {
    return "驳回不是终态：请填写驳回通知日期；后续可在流程中发起复审，复审恢复后该日期保留为历史节点。";
  }
  if (field === "terminated_on") {
    return "当前为终止 / 失效状态：请填写终止 / 失效日期；保存后将停止年费计划与缴费提醒，历史记录保留。";
  }
  return "申请日决定年费周期；法律状态为「驳回」或终止 / 失效时，会在此展开对应的事件日期。";
}
