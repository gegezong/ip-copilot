import { describe, expect, it } from "vitest";
import { formatInventors, splitInventors } from "./format";

describe("formatInventors", () => {
  it("把顿号/逗号/分号/斜杠等分隔统一规范为单空格", () => {
    expect(formatInventors("钱学铭、魏璐瑶，陶尧定;刘玉民/余乐")).toBe(
      "钱学铭 魏璐瑶 陶尧定 刘玉民 余乐",
    );
  });

  it("折叠人名内部多余空白，丢弃空段", () => {
    expect(formatInventors("  甲  乙 、， 丙 ")).toBe("甲 乙 丙");
  });

  it("空值返回空串", () => {
    expect(formatInventors("")).toBe("");
    expect(formatInventors(null)).toBe("");
  });
});

describe("splitInventors", () => {
  it("按空格拆分为名字数组", () => {
    expect(splitInventors("齐红勇,肖娜娜")).toEqual(["齐红勇", "肖娜娜"]);
    expect(splitInventors("黄健夫 陈建达")).toEqual(["黄健夫", "陈建达"]);
  });

  it("空值返回空数组", () => {
    expect(splitInventors("")).toEqual([]);
    expect(splitInventors(undefined)).toEqual([]);
  });
});
