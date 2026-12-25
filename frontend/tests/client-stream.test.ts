import { beforeEach, describe, expect, it, vi } from "vitest";

import { adoptToken, openStream, Refusal } from "@/api/client";

beforeEach(() => {
  sessionStorage.setItem("chitragupta.token", "t");
  adoptToken(window);
});

describe("a stream whose message cannot be read", () => {
  it("is closed, so the server no longer counts the tab as attached", async () => {
    const cancel = vi.fn();
    const body = new ReadableStream<Uint8Array>({ start: (c) => c.enqueue(new TextEncoder().encode("data: a\n\n")), cancel });
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: true, status: 200, body }));
    const read = await openStream("/s", {}, new AbortController().signal);
    await expect(
      read(() => {
        throw new Refusal("shape", "/");
      }),
    ).rejects.toMatchObject({ code: "shape" });
    expect(cancel).toHaveBeenCalledOnce();
  });
});
