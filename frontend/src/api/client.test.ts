import { afterEach, describe, expect, it, vi } from "vitest";
import { getHealth } from "./client";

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
