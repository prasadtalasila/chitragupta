import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { interrupt } from "@/api/agent";
import { Refusal } from "@/api/client";
import { forgetRewrites, refineRewrite } from "@/api/rewrite";
import { useAgentStore } from "@/stores/agent";
import { useShellStore } from "@/stores/shell";

import { save } from "./feedback-data";
import { settle } from "./landing-dom";
import { answered, begins, box, card, done, ends, event, failed, FIRST, GONE, ID, ids, names, OTHER, press, quotes, ready, refine, SECOND, SELECTED, setUpRewrites, tell, whole } from "./rewrite-cards-data";
import { button, deferred, tearDown, text, view } from "./sources-dom";

vi.mock("@/api/sources", () => ({ getSources: vi.fn(), recheckSources: vi.fn(), runSupport: vi.fn(), acceptSources: vi.fn(), unacceptSources: vi.fn() }));
vi.mock("@/api/feedback", () => ({ placeFeedback: vi.fn(), getSections: vi.fn() }));
vi.mock("@/api/rewrite", () => ({ askRewrite: vi.fn(), refineRewrite: vi.fn(), rewriteState: vi.fn(), forgetRewrites: vi.fn() }));
vi.mock("@/api/agent", async (original) => ({ ...(await original<typeof import("@/api/agent")>()), interrupt: vi.fn(async () => undefined), openSession: vi.fn(() => new Promise(() => undefined)) }));
vi.mock("@/api/uncited", () => ({ searchPassages: vi.fn(), getUncitedCards: vi.fn(() => new Promise(() => undefined)), refileUncited: vi.fn() }));
vi.mock("@/api/draftText", async (original) => {
  const real = await original<typeof import("@/api/draftText")>();
  return { ...real, saveDraftText: vi.fn(), getDraftText: vi.fn(real.getDraftText) };
});

const type = async (at: number, insert: string) => {
  view().dispatch({ changes: { from: at, insert } });
  await settle();
};
const SAVE_FIRST = "Save first: the agent reads the saved file";
const BUSY = "The agent is busy. Wait for it, or stop it.";

describe("refining and rejecting a rewrite", () => {
  beforeEach(setUpRewrites);
  afterEach(tearDown);

  it("sends the person's words, keeps the focus in the box, and empties it", async () => {
    await ready();
    await answered();
    await refine(" lead with the delay ");
    expect(vi.mocked(refineRewrite).mock.lastCall!.slice(1, 3)).toEqual([ID, "lead with the delay"]);
    expect(document.activeElement).toBe(box());
    expect(box().value).toBe("");
    begins(2);
    await tell(event({ asked: "lead with the delay" }));
    expect(document.activeElement).toBe(box());
    await tell(done(SECOND, { asked: "lead with the delay" }));
    expect(document.activeElement).toBe(box());
    expect(useShellStore().said).toBe(`Suggested: ${whole(SECOND)}`);
  });

  it("keeps what is typed while the request is on its way, and sends nothing twice or for no words", async () => {
    await ready();
    await answered();
    expect(button(card()!, "Send").disabled).toBe(true);
    box().form!.dispatchEvent(new Event("submit", { cancelable: true }));
    await settle();
    expect(refineRewrite).not.toHaveBeenCalled();
    const slow = deferred();
    vi.mocked(refineRewrite).mockImplementationOnce(async () => (await slow.promise, { id: ID }));
    await refine("one");
    await refine("two");
    slow.done();
    await settle();
    expect(refineRewrite).toHaveBeenCalledTimes(1);
    expect(box().value).toBe("two");
  });

  it("turns Again and Send off with unsaved text or a busy agent, and says why", async () => {
    await ready();
    await answered();
    const why = () => ["Again", "Send"].map((name) => [button(card()!, name).disabled, button(card()!, name).title]);
    await type(0, "x");
    expect(why()).toEqual([[true, SAVE_FIRST], [true, SAVE_FIRST]]);
    await save();
    begins();
    await settle();
    expect(why()).toEqual([[true, BUSY], [true, BUSY]]);
    await ends();
    expect(why()).toEqual([[false, ""], [true, ""]]);
    await tell(event());
    expect(why()).toEqual([[true, BUSY], [true, BUSY]]);
  });

  it("shows why a request was refused, on the card, until the next one", async () => {
    vi.mocked(refineRewrite).mockRejectedValueOnce(new Refusal("conflict", "The agent is answering.", { reason: "conflict", message: "The agent is answering.", exit_code: 1 }));
    await ready();
    await answered();
    await refine("shorter");
    expect(text(card()!.querySelector("[role=alert]"))).toBe("The agent is answering.");
    expect(box().value).toBe("shorter");
    await press("Again");
    expect(card()!.querySelector("[role=alert]")).toBeNull();
  });

  it("says a thread the server lost has ended and offers Close, with its reply still acceptable", async () => {
    vi.mocked(refineRewrite).mockRejectedValueOnce(new Refusal("not_found", GONE, { reason: "not_found", message: GONE, exit_code: 1 }));
    await ready();
    await answered();
    await press("Again");
    expect(text(card()!.querySelector("[data-ended]"))).toBe(GONE);
    expect(names()).toEqual(["Accept", "Close"]);
    await press("Close");
    expect(ids()).toEqual([]);
  });

  it("rejects at once, stopping the turn first when it is this thread's", async () => {
    const calls: string[] = [];
    const slow = deferred();
    vi.mocked(interrupt).mockImplementationOnce(async () => (await slow.promise, void calls.push("stop")));
    vi.mocked(forgetRewrites).mockImplementationOnce(async () => void calls.push("forget"));
    await ready();
    begins();
    await tell(event());
    await press("Reject");
    expect(ids()).toEqual([]);
    expect(calls).toEqual([]);
    slow.done();
    await settle();
    expect(calls).toEqual(["stop", "forget"]);
    await tell(failed("The turn was stopped before the rewrite was finished."));
    expect(ids()).toEqual([]);
  });

  it("stops no turn but its own: neither one begun since, nor for a thread that has its reply", async () => {
    await ready();
    begins();
    await tell(event());
    await ends();
    begins(2);
    await settle();
    expect(names()).toEqual(["Reject"]);
    await press("Reject");
    await tell(event({ id: OTHER }), done(FIRST, { id: OTHER }));
    await press("Reject", OTHER);
    expect(interrupt).not.toHaveBeenCalled();
    expect(forgetRewrites).toHaveBeenCalledTimes(2);
  });

  it("keeps the earlier reply through a failed round, and Again asks once more", async () => {
    await ready();
    await answered();
    await tell(event({ asked: "Again" }), failed("Not shown: it changes nothing.", { asked: "Again" }));
    expect(quotes()).toEqual([SELECTED, FIRST]);
    expect(text(card()!.querySelector("[data-why]"))).toBe("Not shown: it changes nothing.");
    expect(names()).toEqual(["Accept", "Again", "Reject", "Send"]);
    await press("Again");
    expect(refineRewrite).toHaveBeenCalledWith(useAgentStore().tab, ID, null, useAgentStore().choice);
    expect(document.activeElement).toBe(card()!.querySelector("[data-row-toggle]"));
  });

  it("is said politely when a request, a reply or a refusal arrives, and leaves the focus in the editor", async () => {
    await ready();
    view().focus();
    const said = [];
    for (const each of [event(), done(), event({ asked: "Again" }), failed("The agent wrote no rewrite.", { asked: "Again" }), event({ asked: "Again" }), failed("Not shown: it changes nothing.", { asked: "Again" })]) {
      await tell(each);
      said.push(useShellStore().said);
    }
    expect(said).toEqual(["Tighten: the agent is writing. The card is beside the text.", `Suggested: ${whole(FIRST)}`, "Tighten: the agent is writing. The card is beside the text.", "No rewrite: The agent wrote no rewrite.", "Tighten: the agent is writing. The card is beside the text.", "No rewrite: it changes nothing."]);
    expect(document.activeElement).toBe(view().contentDOM);
  });
});
