import { describe, expect, it, vi } from "vitest";

import { Refusal } from "@/api/client";
import { dismissStyle, restoreStyle } from "@/api/draftText";

vi.mock("@/api/authored", () => ({
  askConfirm: vi.fn(async () => ({ expect: "e".repeat(64) })),
  postAuthored: vi.fn(async () => ({ payload: { verb: "draft style dismiss" }, snapshot: null, gate: null })),
}));

describe("a style dismissal or restore", () => {
  it("refuses a payload its route's schema does not hold", async () => {
    await expect(dismissStyle("d.md", "a.0001", "")).rejects.toBeInstanceOf(Refusal);
    await expect(restoreStyle("d.md", "a.0001")).rejects.toThrow("shape");
  });
});
