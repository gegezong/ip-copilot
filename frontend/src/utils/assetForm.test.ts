import { describe, expect, it } from "vitest";
import { validateAssetForm, type AssetFormModel } from "./assetForm";

function makeForm(overrides: Partial<AssetFormModel> = {}): AssetFormModel {
  return {
    name: "一种自适应储能控制方法",
    case_no: "DY-002",
    ip_type: "发明专利",
    application_no: "CN202410000000.0",
    grant_no: "",
    first_inventor: "陈思远",
    inventors: "陈思远 林悦",
    applicant: "某某科技有限公司",
    company: "达利",
    center: "研发中心",
    agency: "",
    pledge_status: "否",
    rd_code: "",
    filed_on: "2024-01-10",
    granted_on: null,
    rejected_on: null,
    terminated_on: null,
    fee_due: null,
    fee_amount: 0,
    fee_status: "",
    stage: "撰写中",
    legal_status: "申请中",
    template_id: null,
    owner: "陈思远",
    due_on: null,
    note: "",
    ...overrides,
  };
}

const baseOptions = {
  requireAll: true,
  centersOf: () => [] as string[],
};

describe("validateAssetForm shared by create and edit", () => {
  it("requires the rejection notice date when legal status is 驳回", () => {
    const form = makeForm({ legal_status: "驳回", eventDateField: "rejected_on", eventDateValue: "" });
    expect(validateAssetForm(form, baseOptions)).toBe("请填写驳回通知日期");
    expect(
      validateAssetForm(
        { ...form, eventDateValue: "2023-05-01" },
        baseOptions,
      ),
    ).toBe("驳回通知日期不能早于申请日");
    expect(
      validateAssetForm(
        { ...form, eventDateValue: "2024-06-01" },
        baseOptions,
      ),
    ).toBe("");
  });

  it("enforces the same event date rules in edit mode", () => {
    const form = makeForm({
      legal_status: "驳回",
      eventDateField: "rejected_on",
      eventDateValue: "",
    });
    expect(
      validateAssetForm(form, {
        requireAll: false,
        centersOf: () => [],
        eventDateRequired: true,
      }),
    ).toBe("请填写驳回通知日期");
  });

  it("skips hidden or masked event date fields", () => {
    const form = makeForm({ legal_status: "驳回", eventDateField: "rejected_on", eventDateValue: "" });
    expect(
      validateAssetForm(form, {
        requireAll: false,
        centersOf: () => [],
        eventDateRequired: true,
        visible: (key) => key !== "rejected_on",
      }),
    ).toBe("");
  });

  it("checks date ordering consistently", () => {
    expect(
      validateAssetForm(
        makeForm({ granted_on: "2023-12-01", eventDateField: "", eventDateValue: "" }),
        baseOptions,
      ),
    ).toBe("授权日期不能早于申请日");
    expect(
      validateAssetForm(
        makeForm({ fee_due: "2023-12-01", eventDateField: "", eventDateValue: "" }),
        baseOptions,
      ),
    ).toBe("年费缴纳截止日不能早于申请日");
    expect(
      validateAssetForm(
        makeForm({
          granted_on: "2024-06-01",
          legal_status: "放弃",
          terminated_on: "2024-03-01",
          eventDateField: "terminated_on",
          eventDateValue: "2024-03-01",
        }),
        baseOptions,
      ),
    ).toBe("终止 / 失效日期不能早于授权日期");
  });

  it("requires 第一发明人 unless 发明人（全部的人）can supply it", () => {
    expect(validateAssetForm(makeForm({ first_inventor: "", inventors: "" }), baseOptions)).toBe(
      "请填写第一发明人",
    );
    expect(validateAssetForm(makeForm({ first_inventor: "" }), baseOptions)).toBe("");
    expect(
      validateAssetForm(makeForm({ first_inventor: "", inventors: "" }), {
        ...baseOptions,
        visible: (key) => key !== "first_inventor",
      }),
    ).toBe("");
  });

  it("requires center when company has children", () => {
    expect(
      validateAssetForm(makeForm({ center: "" }), {
        requireAll: true,
        centersOf: () => ["研发中心"],
      }),
    ).toBe("达利 必须选择二级公司（申请中心）");
  });
});
