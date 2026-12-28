import { describe, expect, it } from "vitest";
import { lifecycleDateField, lifecycleDateHint, lifecycleDateRules } from "./lifecycle";

describe("lifecycle event date rules", () => {
  it("maps rejected status to rejected_on and terminal statuses to terminated_on", () => {
    expect(lifecycleDateField("驳回")).toBe("rejected_on");
    for (const status of ["视为撤回", "主动撤回", "放弃", "未缴年费终止", "期限届满终止", "无效"]) {
      expect(lifecycleDateField(status)).toBe("terminated_on");
    }
  });

  it("keeps normal statuses without event date fields", () => {
    for (const status of ["未提交", "申请中", "已受理", "公开", "实质审查", "授权"]) {
      expect(lifecycleDateField(status)).toBe("");
    }
  });

  it("honors server-provided rules when available", () => {
    const rules = { rejected_on: ["审查驳回"], terminated_on: ["主动放弃"] };
    expect(lifecycleDateField("审查驳回", rules)).toBe("rejected_on");
    expect(lifecycleDateField("主动放弃", rules)).toBe("terminated_on");
    expect(lifecycleDateRules(rules)).toBe(rules);
  });

  it("explains the effect of each branch", () => {
    expect(lifecycleDateHint("驳回")).toContain("复审");
    expect(lifecycleDateHint("放弃")).toContain("停止年费计划");
    expect(lifecycleDateHint("授权")).toContain("申请日决定年费周期");
  });
});
