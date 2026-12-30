import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import { fileAgenda, getReading, getTaught, markKnown, moveFindings } from "@/api/reader";

import { answer } from "./corpus-data";
import { reading } from "./reader-data";
import { DRAFT } from "./sources-data";

const TAUGHT = { terms: [], no_glossary: [], drafts: [], book: "content/drafts/book", notes: [] };
const BRIEF = { verb: "review reader", command: "c", version: "1", view: "brief", card: "mine", text: "# Mine", taught: TAUGHT, notes: [] };
const KNOWS = { verb: "profile card knows", command: "c", version: "1", name: "mine", path: "/p", expect: "2".repeat(64), notes: [] };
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
        if (path.startsWith("/api/review/files?")) return answer({ draft: DRAFT, folder: "f", reports: ["uncited", "reader"].map((kind) => ({ kind, md: null, json: filed.includes(kind) ? "x.json" : null, modified: null, read: null, stale: false })) });
        if (path === "/api/confirm") return answer(CONFIRM);
        if (path === "/api/review/agenda") return answer({});
        if (path.startsWith("/api/review/reader/brief?")) return answer(BRIEF);
        if (path === "/api/profile/card/knows") return answer({ payload: KNOWS, snapshot: null, gate: null });
        if (path === "/api/review/reader/move") return answer({ payload: reading(), snapshot: null, gate: null });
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
    expect((await markKnown("mine", ["broker"])).expect).toBe(KNOWS.expect);
    await moveFindings(DRAFT, "ece", "my-ece");
    const [knows, move] = [{ name: "mine", terms: ["broker"] }, { draft: DRAFT, card: "ece", move_to: "my-ece" }];
    expect(sent).toEqual([
      ["/api/confirm", { route: "/api/profile/card/knows", body: knows }],
      ["/api/profile/card/knows", { ...knows, expect: CONFIRM.expect }],
      ["/api/confirm", { route: "/api/review/reader/move", body: move }],
      ["/api/review/reader/move", { ...move, expect: CONFIRM.expect }],
    ]);
  });

  it("files the agenda again without its PDF", async () => {
    await fileAgenda(DRAFT);
    expect(sent).toEqual([["/api/review/agenda", { draft: DRAFT, formats: ["md"] }]]);
  });
});
