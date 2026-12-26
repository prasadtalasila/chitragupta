import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { interrupt } from "@/api/agent";
import { Refusal } from "@/api/client";
import { saveDraftText } from "@/api/draftText";
import { refineRewrite, rewriteState } from "@/api/rewrite";
import { useRewriteStore } from "@/cards/rewrite/store";
import { useConnectionStore } from "@/stores/connection";

import { RUN, save, STEP } from "./feedback-data";
import { settle } from "./landing-dom";
import { answered, begins, card, done, ends, event, FIRST, ID, ids, OTHER, press, ready, SECOND, setUpRewrites, tell, whole } from "./rewrite-cards-data";
import { DRAFT, TEXT } from "./sources-data";
import { button, deferred, tearDown, view } from "./sources-dom";

vi.mock("@/api/sources", () => ({ getSources: vi.fn(), recheckSources: vi.fn(), runSupport: vi.fn(), acceptSources: vi.fn(), unacceptSources: vi.fn() }));
vi.mock("@/api/feedback", () => ({ placeFeedback: vi.fn(), getSections: vi.fn() }));
vi.mock("@/api/rewrite", () => ({ askRewrite: vi.fn(), refineRewrite: vi.fn(), rewriteState: vi.fn(), forgetRewrites: vi.fn() }));
vi.mock("@/api/agent", async (original) => ({ ...(await original<typeof import("@/api/agent")>()), interrupt: vi.fn(async () => undefined), openSession: vi.fn(() => new Promise(() => undefined)) }));
vi.mock("@/api/uncited", () => ({ searchPassages: vi.fn(), getUncitedCards: vi.fn(() => new Promise(() => undefined)), refileUncited: vi.fn() }));
vi.mock("@/api/draftText", async (original) => {
  const real = await original<typeof import("@/api/draftText")>();
  return { ...real, saveDraftText: vi.fn(), getDraftText: vi.fn(real.getDraftText) };
});

const again = event({ asked: "Again" });
const accept = () => button(card()!, "Accept");
const doc = () => view().state.doc.toString();

function holdRefine() {
  const slow = deferred();
  vi.mocked(refineRewrite).mockImplementationOnce(async () => (await slow.promise, { id: ID }));
  return async () => {
    slow.done();
    await settle();
  };
}

async function reconnect(): Promise<void> {
  useConnectionStore().link = "offline";
  await settle();
  useConnectionStore().link = "connected";
  await settle();
}

describe("a card whose request is on its way", () => {
  beforeEach(setUpRewrites);
  afterEach(tearDown);

  it("accepts nothing from the click until the new reply is there", async () => {
    const answer = holdRefine();
    await ready();
    await answered();
    const now = accept();
    button(card()!, "Again").click();
    now.click();
    await settle();
    expect(accept().disabled).toBe(true);
    await answer();
    expect(accept().disabled).toBe(true);
    await tell(again, done(SECOND, { asked: "Again" }));
    expect(doc()).toBe(TEXT);
    await press("Accept");
    expect(doc()).toBe(TEXT.replace(STEP, whole(SECOND)));
  });

  it("accepts the earlier reply again once the request was refused", async () => {
    vi.mocked(refineRewrite).mockRejectedValueOnce(new Refusal("no answer"));
    await ready();
    await answered();
    await press("Again");
    expect(accept().disabled).toBe(false);
  });

  it("accepts again when the server says the reply is the one already shown", async () => {
    await ready();
    await answered();
    await press("Again");
    expect(accept().disabled).toBe(true);
    vi.mocked(rewriteState).mockResolvedValueOnce([done()]);
    await reconnect();
    expect(accept().disabled).toBe(false);
  });

  it("saves the reply that was accepted, whatever arrives later", async () => {
    await ready();
    await answered();
    await press("Accept");
    await tell(again, done(SECOND, { asked: "Again", run: { ...RUN, id: "rfedcba987654" } }));
    expect(card()!.querySelector("[data-settled^=accepted]")).not.toBeNull();
    await save();
    expect(vi.mocked(saveDraftText).mock.lastCall![3]).toEqual([{ id: "aaaa1111", quote: STEP, text: whole(FIRST), run: RUN, action: "tighten", label: "Tighten" }]);
  });

  it("stops the turn that begins for a card rejected meanwhile, once", async () => {
    const answer = holdRefine();
    await ready();
    await answered();
    await press("Again");
    await press("Reject");
    expect(ids()).toEqual([]);
    expect(interrupt).not.toHaveBeenCalled();
    begins(2);
    await answer();
    expect(interrupt).toHaveBeenCalledTimes(1);
  });

  it("stops it as well when the server took the request and its first event is still to come", async () => {
    await ready();
    await answered();
    await press("Again");
    await press("Reject");
    expect(interrupt).toHaveBeenCalledTimes(1);
  });

  it("does not stop twice when the event came before the answer", async () => {
    const answer = holdRefine();
    await ready();
    await answered();
    await press("Again");
    begins(2);
    await tell(again);
    await press("Reject");
    await answer();
    expect(interrupt).toHaveBeenCalledTimes(1);
  });

  it("still knows the request after a reconnect in between", async () => {
    const answer = holdRefine();
    await ready();
    await answered();
    await press("Again");
    vi.mocked(rewriteState).mockResolvedValueOnce([done()]);
    await reconnect();
    expect(accept().disabled).toBe(true);
    await press("Reject");
    await answer();
    expect(interrupt).toHaveBeenCalledTimes(1);
  });

  it("does not take an answer asked for before the request as the word on it", async () => {
    await ready();
    await answered();
    let told!: (threads: ReturnType<typeof done>[]) => void;
    vi.mocked(rewriteState).mockImplementationOnce(() => new Promise((resolve) => (told = resolve)));
    await reconnect();
    await press("Again");
    expect(accept().disabled).toBe(true);
    told([done()]);
    await settle();
    expect(accept().disabled).toBe(true);
    await tell(again, done(SECOND, { asked: "Again" }));
    expect(accept().disabled).toBe(false);
  });

  it("stops no turn when its own is over, or never began", async () => {
    const answer = holdRefine();
    await ready();
    await answered();
    await press("Again");
    await press("Reject");
    begins(2);
    await ends();
    begins(3);
    await answer();
    await tell(event({ id: OTHER }), done(FIRST, { id: OTHER }));
    const slow = deferred();
    vi.mocked(refineRewrite).mockImplementationOnce(() => slow.promise as never);
    await ends();
    await press("Again", OTHER);
    await press("Reject", OTHER);
    slow.fail(new Refusal("no answer"));
    await settle();
    expect(interrupt).not.toHaveBeenCalled();
  });
});

describe("what a reconnect asks about", () => {
  beforeEach(setUpRewrites);
  afterEach(tearDown);

  it("ends only threads it asked about", async () => {
    await ready();
    const all = Array.from({ length: 51 }, (_, at) => at.toString(16).padStart(16, "0"));
    await tell(...all.map((id) => event({ id })));
    vi.mocked(rewriteState).mockImplementationOnce(async (_tab, asked) => asked.map((id) => ({ ...event({ id }) })));
    await reconnect();
    expect(vi.mocked(rewriteState).mock.lastCall![1]).toEqual(all.slice(1));
    expect(document.querySelectorAll("[data-ended]")).toHaveLength(0);
  });

  it("takes a request out of the bar's list once the server answered about it", async () => {
    await ready();
    const store = useRewriteStore();
    store.asked.push({ id: ID, draft: DRAFT }, { id: OTHER, draft: "content/drafts/other.md" });
    vi.mocked(rewriteState).mockResolvedValueOnce([event()]);
    await reconnect();
    expect(ids()).toEqual([ID]);
    expect(store.asked).toEqual([{ id: OTHER, draft: "content/drafts/other.md" }]);
  });
});
