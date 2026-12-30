import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { adoptToken, getPayload, getStatus, isConflict, postFile, postJson, type Validator } from "@/api/client";
import { busy, full } from "@/cards/sources/runs";

const REFUSAL = { refusal: { reason: "not_found", message: "missing.md: no such draft", exit_code: 2 } };

function answer(body: unknown, ok = true, status = 200) {
  return vi.fn().mockResolvedValue({ ok, status, json: () => Promise.resolve(body) });
}

describe("what a refusal is told by", () => {
  beforeEach(() => {
    sessionStorage.setItem("chitragupta.token", "t");
    adoptToken(window);
  });

  afterEach(() => void vi.unstubAllGlobals());

  it.each([
    ["busy", 503],
    ["busy", 409],
    ["queue_full", 409],
    ["queue_full", 503],
    ["changed", 409],
    ["conflict", 409],
  ])("tells a conflict by the reason %s, whatever its status (%i) and its words", async (reason, status) => {
    vi.stubGlobal("fetch", answer({ refusal: { reason, message: "Reworded.", exit_code: 1 } }, false, status));
    const error = await getStatus().catch((each: unknown) => each);
    expect(error).toMatchObject({ code: reason, refusal: { reason } });
    expect([isConflict(error), busy(error), full(error)]).toEqual([true, reason === "busy", reason === "queue_full"]);
  });

  it("takes no other failure for a conflict", async () => {
    vi.stubGlobal("fetch", answer(REFUSAL, false, 404));
    expect(isConflict(await getStatus().catch((each: unknown) => each))).toBe(false);
    vi.stubGlobal("fetch", answer(null, false, 409));
    expect(isConflict(await getStatus().catch((each: unknown) => each))).toBe(false);
    expect(isConflict(new Error("conflict"))).toBe(false);
  });

  it("marks what a POST could not do, its answer's shape included, and no read", async () => {
    const no = (() => false) as unknown as Validator<never>;
    vi.stubGlobal("fetch", answer({ detail: "boom" }, false, 500));
    await expect(postJson("/api/x", {})).rejects.toMatchObject({ code: "500", posted: true });
    await expect(postFile("/api/x", new Blob(), no, new AbortController().signal)).rejects.toMatchObject({ posted: true });
    await expect(getStatus()).rejects.toMatchObject({ code: "500", posted: false });
    vi.stubGlobal("fetch", answer({}));
    await expect(postJson("/api/x", {}, no)).rejects.toMatchObject({ code: "shape", posted: true });
    await expect(postFile("/api/x", new Blob(), no, new AbortController().signal)).rejects.toMatchObject({ code: "shape", posted: true });
    await expect(getPayload("/api/x", no)).rejects.toMatchObject({ code: "shape", posted: false });
  });
});
