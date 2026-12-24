import { afterEach, describe, expect, it, vi } from "vitest";
import { api, extractDetail, getHealth } from "./client";

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("getHealth", () => {
  it("请求健康检查接口并返回响应数据", async () => {
    const health = { status: "ok", app: "IP Copilot" };
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: vi.fn().mockResolvedValue(health),
    });
    vi.stubGlobal("fetch", fetchMock);

    await expect(getHealth()).resolves.toEqual(health);
    expect(fetchMock.mock.calls[0][0]).toBe("/api/v1/health");
  });

  it("HTTP 请求失败时抛出包含状态码的错误", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: false, status: 503 }));

    await expect(getHealth()).rejects.toThrow("请求失败：503");
  });
});

describe("extractDetail", () => {
  it("将 FastAPI 422 校验错误数组转为可读中文提示", () => {
    const detail = extractDetail({
      detail: [
        {
          loc: ["body", "date_from"],
          msg: "Input should be a valid date or datetime, input is too short",
        },
        {
          loc: ["body", "date_to"],
          msg: "Input should be a valid date or datetime, input is too short",
        },
      ],
    });
    expect(detail).toBe("date_from：日期格式不正确；date_to：日期格式不正确");
  });

  it("保留普通字符串错误详情", () => {
    expect(extractDetail({ detail: "请先登录" })).toBe("请先登录");
  });
});

describe("exportAssets", () => {
  it("未选日期时把空日期字符串转为 null，避免 422", async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      headers: { get: () => "0" },
      blob: vi.fn().mockResolvedValue(new Blob(["zip"])),
    });
    vi.stubGlobal("fetch", fetchMock);
    vi.stubGlobal("URL", {
      ...URL,
      createObjectURL: vi.fn(() => "blob:mock"),
      revokeObjectURL: vi.fn(),
    });
    const link = { click: vi.fn() };
    vi.stubGlobal("document", {
      createElement: vi.fn(() => link),
      body: { appendChild: vi.fn(), removeChild: vi.fn() },
    });

    await api.exportAssets({
      fields: ["name"],
      search: "",
      stage: "",
      ip_type: "",
      company: "",
      center: "",
      owner: "",
      agency: "",
      date_field: "",
      date_from: "",
      date_to: "",
    });

    const body = JSON.parse(fetchMock.mock.calls[0][1].body as string);
    expect(body.date_from).toBeNull();
    expect(body.date_to).toBeNull();
  });
});
