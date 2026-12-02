// @vitest-environment node
import path from "node:path";

import { afterEach, describe, expect, it, vi } from "vitest";

import { check } from "../build/bundle-size";

vi.mock("../build/bundle-size", () => ({ check: vi.fn() }));

describe("size.mjs", () => {
  afterEach(() => {
    process.exitCode = undefined;
    vi.resetModules();
  });

  it("checks the built app and prints the report", async () => {
    vi.mocked(check).mockReturnValue({ ok: true, text: "the report" });
    const log = vi.spyOn(console, "log").mockImplementation(() => undefined);
    await import(new URL("../build/size.mjs", import.meta.url).href);
    const frontend = path.resolve(import.meta.dirname, "..");
    expect(path.resolve(String(vi.mocked(check).mock.calls[0]?.[0]))).toBe(
      path.join(frontend, "..", "assets", "webapp", "app"),
    );
    expect(log).toHaveBeenCalledWith("the report");
    expect(process.exitCode).toBeUndefined();
  });

  it("exits 1 when the budget is exceeded", async () => {
    vi.mocked(check).mockReturnValue({ ok: false, text: "over" });
    vi.spyOn(console, "log").mockImplementation(() => undefined);
    await import(new URL("../build/size.mjs", import.meta.url).href);
    expect(process.exitCode).toBe(1);
  });
});
