/** 新建案件与案件详情编辑共用的表单契约与校验规则 */

export interface AssetFormModel {
  name: string;
  case_no: string;
  ip_type: string;
  application_no: string;
  grant_no: string;
  first_inventor: string;
  inventors: string;
  applicant: string;
  company: string;
  center: string;
  agency: string;
  pledge_status: string;
  rd_code: string;
  filed_on: string | null;
  granted_on: string | null;
  rejected_on: string | null;
  terminated_on: string | null;
  fee_due: string | null;
  fee_amount: number | null;
  fee_status: string;
  stage: string;
  legal_status: string;
  template_id: number | null;
  owner: string;
  due_on: string | null;
  note: string;
  /** 由表单计算后供校验使用 */
  eventDateField?: string | null;
  eventDateValue?: string | null;
}

export type AssetFormLike = AssetFormModel;

export interface AssetFormValidateOptions {
  /** 新建正式提交时校验全部必填项；草稿与编辑态只校验核心字段 */
  requireAll: boolean;
  centersOf: (company: string) => string[];
  /** 编辑态按字段权限跳过不可见 / 脱敏字段 */
  visible?: (key: string) => boolean;
  /** 编辑态在法律状态切换到驳回 / 终态时同样要求补填事件日期 */
  eventDateRequired?: boolean;
}

/** 返回第一条校验错误文案；空字符串表示通过 */
export function validateAssetForm(
  form: AssetFormLike,
  options: AssetFormValidateOptions,
): string {
  const visible = options.visible ?? (() => true);
  const eventKey = form.eventDateField || "";
  const eventValue = form.eventDateValue || "";
  const eventLabel = eventKey === "rejected_on" ? "驳回通知日期" : "终止 / 失效日期";

  if (!form.name.trim()) return "请填写案件名称";
  if (options.requireAll) {
    if (visible("ip_type") && !form.ip_type) return "请选择专利类型";
    // 第一发明人为必填；若只填了「发明人（全部的人）」，提交时取首位兜底
    if (
      visible("first_inventor") &&
      !form.first_inventor.trim() &&
      !(form.inventors || "").trim()
    ) {
      return "请填写第一发明人";
    }
    if (visible("applicant") && !form.applicant.trim()) return "请填写申请人 / 申请单位";
    if (visible("company") && !form.company) return "请选择所属公司";
    if (visible("center") && visible("company")) {
      const children = options.centersOf(form.company);
      if (children.length && !children.includes(form.center)) {
        return `${form.company} 必须选择二级公司（申请中心）`;
      }
    }
    if (visible("owner") && !form.owner) return "请选择案件负责人";
    if (visible("stage") && !form.stage) return "请选择生命周期状态";
  }

  if (form.filed_on && form.granted_on && form.granted_on < form.filed_on) {
    return "授权日期不能早于申请日";
  }
  if (form.fee_due && form.filed_on && form.fee_due < form.filed_on) {
    return "年费缴纳截止日不能早于申请日";
  }
  if (
    (options.eventDateRequired ?? options.requireAll) &&
    eventKey &&
    visible(eventKey) &&
    !eventValue
  ) {
    return `请填写${eventLabel}`;
  }
  if (eventValue && form.filed_on && eventValue < form.filed_on) {
    return `${eventLabel}不能早于申请日`;
  }
  if (eventKey === "terminated_on" && eventValue && form.granted_on && eventValue < form.granted_on) {
    return "终止 / 失效日期不能早于授权日期";
  }
  return "";
}
