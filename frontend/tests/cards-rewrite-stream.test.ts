import { getActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { Refusal } from "@/api/client";
import { getDraftText } from "@/api/draftText";
import { placeFeedback } from "@/api/feedback";
import { rewriteState } from "@/api/rewrite";
import { useRewriteStore } from "@/cards/rewrite/store";
import { useAgentStore } from "@/stores/agent";
import { useConnectionStore } from "@/stores/connection";

import { settle } from "./landing-dom";
import { answered, card, done, elsewhere, event, FIRST, GONE, ID, ids, names, OTHER, quotes, ready, SELECTED, setUpRewrites, tell } from "./rewrite-cards-data";
import { DRAFT } from "./sources-data";
import { button, click, deferred, reopened, tearDown, text } from "./sources-dom";

vi.mock("@/api/sources", () => ({ getSources: vi.fn(), recheckSources: vi.fn(), runSupport: vi.fn(), acceptSources: vi.fn(), unacceptSources: vi.fn() }));
vi.mock("@/api/feedback", () => ({ placeFeedback: vi.fn(), getSections: vi.fn() }));
vi.mock("@/api/rewrite", () => ({ askRewrite: vi.fn(), refineRewrite: vi.fn(), rewriteState: vi.fn(), forgetRewrites: vi.fn() }));
vi.mock("@/api/agent", async (original) => ({ ...(await original<typeof import("@/api/agent")>()), interrupt: vi.fn(async () => undefined), openSession: vi.fn(() => new Promise(() => undefined)) }));
vi.mock("@/api/uncited", () => ({ searchPassages: vi.fn(), getUncitedCards: vi.fn(() => new Promise(() => undefined)), refileUncited: vi.fn() }));
vi.mock("@/api/draftText", async (original) => {
  const real = await original<typeof import("@/api/draftText")>();
  return { ...real, saveDraftText: vi.fn(), getDraftText: vi.fn(real.getDraftText) };
});


describe("the rewrites a page holds across its stream and its editors", () => {
  beforeEach(setUpRewrites);
  afterEach(tearDown);

  it("asks what became of its threads after a reconnect, shows a reply that came meanwhile, and ends those lost", async () => {
    await ready();
    expect(rewriteState).not.toHaveBeenCalled();
    await tell(event(), elsewhere());
    useRewriteStore().asked.push({ id: "aaaaaaaaaaaaaaaa", draft: DRAFT }, { id: "bbbbbbbbbbbbbbbb", draft: "content/drafts/other.md" });
    vi.mocked(rewriteState).mockResolvedValueOnce([done(), done(FIRST, { id: "aaaaaaaaaaaaaaaa" })]);
    useConnectionStore().link = "offline";
    await settle();
    useConnectionStore().link = "connected";
    await settle();
    expect(rewriteState).toHaveBeenCalledWith(useAgentStore().tab, [ID, OTHER, "aaaaaaaaaaaaaaaa"]);
    expect(quotes()).toEqual([SELECTED, FIRST]);
    expect(ids()).toHaveLength(3);
    expect(text(card(OTHER)!.querySelector("[data-ended]"))).toBe(GONE);
    expect(names(OTHER)).toEqual(["Close"]);
  });

  it("prefers what the stream said to an older answer, and goes on when the question fails", async () => {
    await ready();
    await tell(event());
    const slow = deferred();
    vi.mocked(rewriteState).mockImplementationOnce(async () => (await slow.promise, [event()]));
    const back = async () => {
      useConnectionStore().link = "offline";
      await settle();
      useConnectionStore().link = "connected";
      await settle();
    };
    await back();
    await tell(done());
    slow.done();
    await settle();
    expect(names()).toEqual(["Accept", "Again", "Reject", "Send"]);
    vi.mocked(rewriteState).mockRejectedValueOnce(new Refusal("no answer"));
    await back();
    expect(card()!.querySelector("[data-ended]")).toBeNull();
  });

  it("does not end a thread that began while the question was on its way", async () => {
    await ready();
    useRewriteStore().asked.push({ id: ID, draft: DRAFT });
    const slow = deferred();
    vi.mocked(rewriteState).mockImplementationOnce(async () => (await slow.promise, []));
    useConnectionStore().link = "offline";
    await settle();
    useConnectionStore().link = "connected";
    await settle();
    await tell(event());
    slow.done();
    await settle();
    expect(card()!.querySelector("[data-ended]")).toBeNull();
  });

  it("keeps the cards of a new conversation and of a closed editor, and shows no other draft's", async () => {
    const { wrapper, router } = await ready();
    await answered();
    await tell(event({ id: OTHER, draft: "content/drafts/other.md" }));
    expect(ids()).toEqual([ID]);
    useAgentStore().$patch({ items: [], session: { ...useAgentStore().session!, session_id: "new" } });
    await settle();
    expect(ids()).toEqual([ID]);
    const pinia = getActivePinia()!;
    wrapper.unmount();
    await reopened(pinia, router);
    expect(ids()).toEqual([ID]);
  });

  it("says when the rewrites could not be placed, and tries again", async () => {
    vi.mocked(placeFeedback).mockRejectedValueOnce(new Refusal("no answer"));
    await ready();
    await tell(event());
    const problem = document.querySelector<HTMLElement>("[data-rewrite-problem]")!;
    expect(text(problem)).toContain("The rewrites could not be placed: The server is not answering.");
    await click(button(problem, "Try again"));
    expect(ids()).toEqual([ID]);
    expect(Object.keys(vi.mocked(placeFeedback).mock.lastCall![1])).toEqual([ID.slice(0, 8)]);
  });

  it("is absent from a dossier file's editor", async () => {
    vi.mocked(getDraftText).mockClear();
    await ready({ draft: DRAFT, name: "steering.md" });
    await tell(event());
    expect(ids()).toEqual([]);
    expect(useAgentStore().rewrites).toHaveLength(1);
  });
});
