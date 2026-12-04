import { readdirSync } from "node:fs";
import path from "node:path";

import { beforeEach, describe, expect, it, vi } from "vitest";

import { getView, validatorFor } from "@/api/commands";
import { adoptToken, Refusal } from "@/api/client";

import { DOCTOR_VIEW, dossierList, LIST_VIEW, VIEW } from "./commands-data";

function answer(body: unknown, ok = true, status = 200) {
  return vi.fn().mockResolvedValue({ ok, status, json: () => Promise.resolve(body) });
}

beforeEach(() => {
  const win = { location: { hash: "#token=t", pathname: "/" }, history: { replaceState: vi.fn() }, sessionStorage: { setItem: vi.fn() } };
  adoptToken(win as unknown as Window);
});

describe("getView", () => {
  it("sends the query in its order, repeating a list, and checks the leaf's payload", async () => {
    const fetch = answer(dossierList(["a"]));
    vi.stubGlobal("fetch", fetch);
    const payload = await getView(LIST_VIEW, { draft: "content/drafts/a b.md", query: ["one", "two"], check: "true" });
    expect(payload.dossiers).toHaveLength(1);
    expect(fetch.mock.calls[0]![0]).toBe("/api/draft/dossier/list?draft=content%2Fdrafts%2Fa+b.md&query=one&query=two&check=true");
  });

  it("asks with no query string when nothing was given", async () => {
    const fetch = answer(dossierList());
    vi.stubGlobal("fetch", fetch);
    await getView(LIST_VIEW, {});
    expect(fetch.mock.calls[0]![0]).toBe("/api/draft/dossier/list");
  });

  it("refuses a payload of another shape", async () => {
    vi.stubGlobal("fetch", answer({ verb: "doctor" }));
    await expect(getView(DOCTOR_VIEW, {})).rejects.toBeInstanceOf(Refusal);
  });

  it("refuses a leaf with no schema before asking", async () => {
    const fetch = answer({});
    vi.stubGlobal("fetch", fetch);
    await expect(getView(VIEW, {})).rejects.toThrow("No schema for review sample.");
    expect(fetch).not.toHaveBeenCalled();
  });
});

describe("validatorFor", () => {
  it("loads the validator of every leaf's schema", async () => {
    const root = path.resolve(__dirname, "../src/api/generated");
    const leaves = readdirSync(root, { recursive: true, encoding: "utf8" })
      .filter((name) => name.endsWith(".validate.js") && !name.startsWith("api") && name !== "refusal.validate.js")
      .map((name) => name.slice(0, -".validate.js".length).split(path.sep).join(" "));
    expect(leaves).toContain("review coverage");
    for (const validate of await Promise.all(leaves.map((leaf) => validatorFor(leaf)))) expect(typeof validate).toBe("function");
  });
});
