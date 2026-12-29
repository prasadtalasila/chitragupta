import { readFileSync } from "node:fs";
import path from "node:path";

import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { forgetRewrites } from "@/api/rewrite";
import { drop, forgetAll, hold, latest, NO_SUPPORT, take, threadsOf } from "@/cards/rewrite/held";
import { useRewriteStore } from "@/cards/rewrite/store";
import { useAgentStore } from "@/stores/agent";

import { RUN } from "./feedback-data";
import { done, event, failed, FIRST, ID, NONE, OTHER, reply, SECOND } from "./rewrite-cards-data";
import { DRAFT } from "./sources-data";

vi.mock("@/api/rewrite", () => ({ forgetRewrites: vi.fn(async () => undefined), refineRewrite: vi.fn(), rewriteState: vi.fn() }));

const ELSEWHERE = "content/drafts/other.md";
const held = () => threadsOf(DRAFT)[0]!;
const rounds = () => held().rounds.map((one) => [one.asked, one.reply?.words ?? null, one.why]);
let seq = 0;

function told(...events: ReturnType<typeof event>[]) {
  const agent = useAgentStore();
  for (const each of events) agent.receive({ ...each, seq: ++seq });
  return take(DRAFT);
}

describe("the threads the page holds", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
    seq = 0;
    forgetAll();
    vi.clearAllMocks();
  });

  it("takes this draft's events in order and leaves the others'", () => {
    expect(told(event(), event({ id: OTHER, draft: ELSEWHERE }), done()).map((one) => one.state)).toEqual(["writing", "done"]);
    expect(held()).toMatchObject({ id: ID, draft: DRAFT, action: "tighten", label: "Tighten", state: "ready", accepted: false, run: RUN });
    expect(rounds()).toEqual([[event().asked, FIRST, null]]);
    expect(useAgentStore().rewrites.map((one) => one.id)).toEqual([OTHER]);
    expect(threadsOf(ELSEWHERE)).toEqual([]);
  });

  it("adds a round for each request and keeps the last reply's run through a failed one", () => {
    told(event(), done(), event({ asked: "Again" }), failed("It drops a number.", { asked: "Again" }));
    expect(rounds()).toEqual([[event().asked, FIRST, null], ["Again", null, "It drops a number."]]);
    expect(held()).toMatchObject({ state: "failed", run: RUN });
    expect(latest(held())!.words).toBe(FIRST);
    told(event({ asked: "Again" }), done(SECOND, { asked: "Again" }));
    expect(latest(held())!.words).toBe(SECOND);
    expect(held().rounds).toHaveLength(3);
  });

  it("offers no reply after an answer that nothing supports it, nor before one", () => {
    told(event());
    expect(latest(held())).toBeNull();
    told(done(), event({ asked: "Again" }), failed(NONE, { asked: "Again" }));
    expect(latest(held())).toBeNull();
  });

  it("knows no support by the core's own sentence", () => {
    expect(NO_SUPPORT).toBe(NONE);
    expect(readFileSync(path.resolve(__dirname, "../../chitragupta/core/review/feedback/rewrite.py"), "utf8")).toContain(`_UNSUPPORTED = "${NONE}"`);
  });

  it("adds nothing for a state it was told already, and fills or adds a round for one it missed", () => {
    told(event());
    hold(event(), 5);
    expect(rounds()).toHaveLength(1);
    hold(done(), 5);
    hold(done(), 5);
    expect(rounds()).toEqual([[event().asked, FIRST, null]]);
    hold(done(SECOND, { asked: "Again" }), 5);
    expect(rounds()).toHaveLength(2);
    hold(event({ id: OTHER }), 5);
    expect(threadsOf(DRAFT).map((one) => [one.id, one.since])).toEqual([[ID, 1], [OTHER, 5]]);
  });

  it("never brings back a thread that was dropped, and tells the server to forget it", async () => {
    told(event());
    drop(DRAFT, [ID]);
    await Promise.resolve();
    expect(threadsOf(DRAFT)).toEqual([]);
    expect(forgetRewrites).toHaveBeenCalledWith(useAgentStore().tab, [ID]);
    expect(told(done())).toEqual([]);
    expect(threadsOf(DRAFT)).toEqual([]);
    drop(DRAFT, []);
    await Promise.resolve();
    expect(forgetRewrites).toHaveBeenCalledTimes(1);
  });

  it("drops one all the same when the server does not answer", async () => {
    told(event());
    vi.mocked(forgetRewrites).mockRejectedValueOnce(new Error("no"));
    drop(DRAFT, [ID]);
    await new Promise((later) => setTimeout(later));
    expect(threadsOf(DRAFT)).toEqual([]);
  });

  it("takes a request out of the bar's list once it holds or dropped the thread", () => {
    const store = useRewriteStore();
    store.asked.push({ id: ID, draft: DRAFT }, { id: OTHER, draft: DRAFT });
    told(event());
    expect(store.asked).toEqual([{ id: OTHER, draft: DRAFT }]);
    drop(DRAFT, [OTHER]);
    expect(store.asked).toEqual([]);
  });

  it("keeps where the sentence was last told to be", () => {
    told(event());
    const place = { id: ID, line: 9, span: { from_line: 9, from_col: 0, to_line: 9, to_col: 4 }, quote: "Else" };
    told(event({ state: "done", reply: reply(FIRST), run: RUN, place }));
    expect(held()).toMatchObject({ line: 9, quote: "Else" });
  });
});
