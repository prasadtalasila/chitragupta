import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { adoptToken, getStatus } from "@/api/client";

function refusing(detail: unknown) {
  return vi.fn().mockResolvedValue({ ok: false, status: 422, json: () => Promise.resolve({ detail }) });
}

beforeEach(() => {
  sessionStorage.setItem("chitragupta.token", "t");
  adoptToken(window);
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("a refusal's detail", () => {
  it("reads FastAPI's list detail as each entry's field and message", async () => {
    vi.stubGlobal(
      "fetch",
      refusing([
        { type: "int_parsing", loc: ["query", "k"], msg: "Input should be a valid integer" },
        { type: "missing", loc: ["query", "draft"], msg: "Field required" },
        { type: "value_error", msg: "Value error, too long" },
      ]),
    );
    await expect(getStatus()).rejects.toMatchObject({
      code: "422",
      detail: "k: Input should be a valid integer; draft: Field required; Value error, too long",
    });
  });

  it("names a list field, not its index, for an item's error", async () => {
    vi.stubGlobal("fetch", refusing([{ type: "string_too_long", loc: ["query", "queries", 0], msg: "String should have at most 512 characters" }]));
    await expect(getStatus()).rejects.toMatchObject({ detail: "queries: String should have at most 512 characters" });
  });

  it("drops an entry with no message", async () => {
    vi.stubGlobal("fetch", refusing([null, 7, { msg: 3 }]));
    await expect(getStatus()).rejects.toMatchObject({ code: "422", detail: "" });
  });
});
