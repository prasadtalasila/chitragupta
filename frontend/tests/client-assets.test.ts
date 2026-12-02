import { describe, expect, it, vi } from "vitest";

import { adoptToken, getAsset, getAssetText, type Validator } from "@/api/client";

function answer(body: unknown) {
  return vi.fn().mockResolvedValue({ ok: true, status: 200, json: () => Promise.resolve(body) });
}

function emptyAnswer(status: number) {
  const json = () => Promise.reject(new SyntaxError("Unexpected end of JSON input"));
  return vi.fn().mockResolvedValue({ ok: false, status, json });
}

describe("getAsset and getAssetText", () => {
  it("fetch a built file uncached and with no token, since the static mount asks for none", async () => {
    sessionStorage.clear();
    adoptToken(window);
    const fetcher = answer([{ title: "Home", slug: "readme" }]);
    vi.stubGlobal("fetch", fetcher);
    const validate = ((doc: unknown) => Array.isArray(doc)) as Validator<unknown[]>;
    await expect(getAsset("help/index.json", validate)).resolves.toEqual([{ title: "Home", slug: "readme" }]);
    expect(fetcher).toHaveBeenCalledWith("help/index.json", { cache: "no-store" });
    await expect(getAsset("help/index.json", (() => false) as unknown as Validator<never>)).rejects.toMatchObject({
      code: "shape",
    });
  });

  it("returns a fragment's text, and refuses a missing one with its status", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: true, status: 200, text: () => Promise.resolve("<p>x</p>") }));
    await expect(getAssetText("help/readme.html")).resolves.toBe("<p>x</p>");
    vi.stubGlobal("fetch", emptyAnswer(404));
    await expect(getAssetText("help/gone.html")).rejects.toMatchObject({ code: "404" });
  });
});
