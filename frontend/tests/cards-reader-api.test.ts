import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import { fileAgenda, forgetKnown, getReading, getTaught, markKnown } from "@/api/reader";

import { answer } from "./corpus-data";
import { marked, reading } from "./reader-data";
import { DRAFT } from "./sources-data";

const TAUGHT = { terms: [], no_glossary: [], drafts: [], book: "content/drafts/book", notes: [] };
const BRIEF = { verb: "review reader", command: "c", version: "1", view: "brief", card: "mine", text: "# Mine", taught: TAUGHT, known: [], notes: [] };
const CONFIRM = { title: "t", text: "x", details: [], choices: null, expect: "e".repeat(64), snapshot: false, action: "Go", blocked: false };

describe("the Reader cards' routes", () => {
  const sent: [string, unknown][] = [];
  let filed: string[] = [];
  beforeEach(() => {
    filed = ["uncited", "reader"];
    sent.length = 0;
    sessionStorage.setItem("chitragupta.token", "t");
    client.adoptToken(window);
    vi.stubGlobal(
      "fetch",
      vi.fn((path: string, init: RequestInit) => {
        sent.push([path, init.body ? JSON.parse(String(init.body)) : null]);
        if (path.startsWith("/api/review/files?")) return answer({ draft: DRAFT, folder: "f", reports: ["uncited", "reader"].map((kind) => ({ kind, md: null, json: filed.includes(kind) ? "x.json" : null, modified: null, read: null, answers: null, stale: false })) });
        if (path === "/api/confirm") return answer(CONFIRM);
        if (path === "/api/review/agenda") return answer({});
        if (path.startsWith("/api/review/reader/brief?")) return answer(BRIEF);
        if (["/api/review/reader/knows", "/api/review/reader/forgets"].includes(path)) return answer({ payload: marked(), snapshot: null, gate: null });
        return answer(reading());
      }),
    );
  });
  afterEach(() => vi.unstubAllGlobals());

  it("reads the report, and what earlier chapters taught a card's reader", async () => {
    expect((await getReading(DRAFT))!.findings).toHaveLength(3);
    expect(await getTaught(DRAFT, "mine")).toEqual(TAUGHT);
    const draft = encodeURIComponent(DRAFT);
    expect(sent.map(([path]) => path)).toEqual([`/api/review/files?draft=${draft}`, `/api/review/reader?draft=${draft}`, `/api/review/reader/brief?draft=${draft}&card=mine`]);
  });

  it("does not ask for a report that nobody has filed, which the server would refuse", async () => {
    filed = ["uncited"];
    expect(await getReading(DRAFT)).toBeNull();
    expect(sent).toHaveLength(1);
  });

  it("asks for each write's confirmation and posts it back to back", async () => {
    expect((await markKnown(DRAFT, "ece", "aaaa")).findings).toHaveLength(3);
    await forgetKnown(DRAFT, "ece", "broker");
    const [knows, forgets] = [{ draft: DRAFT, card: "ece", knows: "aaaa" }, { draft: DRAFT, card: "ece", forgets: "broker" }];
    expect(sent).toEqual([
      ["/api/confirm", { route: "/api/review/reader/knows", body: knows }],
      ["/api/review/reader/knows", { ...knows, expect: CONFIRM.expect }],
      ["/api/confirm", { route: "/api/review/reader/forgets", body: forgets }],
      ["/api/review/reader/forgets", { ...forgets, expect: CONFIRM.expect }],
    ]);
  });

  it("files the agenda again without its PDF", async () => {
    await fileAgenda(DRAFT);
    expect(sent).toEqual([["/api/review/agenda", { draft: DRAFT, formats: ["md"] }]]);
  });
});
