import { redo, undo } from "@codemirror/commands";
import { getActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { saveDraftText } from "@/api/draftText";
import { getSources, recheckSources } from "@/api/sources";

import { FACTORY, INTEROP } from "./corpus-data";
import { card, comment, openCard, RUN, save, setUpFeedback, tell, told, WRAPPED } from "./feedback-data";
import { settle } from "./landing-dom";
import { sources } from "./sources-data";
import { button, click, deferred, opened, reopened, row, tearDown, view } from "./sources-dom";

vi.mock("@/api/sources", () => ({ getSources: vi.fn(), recheckSources: vi.fn(), runSupport: vi.fn(), acceptSources: vi.fn(), unacceptSources: vi.fn() }));
vi.mock("@/api/feedback", () => ({ placeFeedback: vi.fn(), getSections: vi.fn() }));
vi.mock("@/api/draftText", async (original) => {
  const real = await original<typeof import("@/api/draftText")>();
  return { ...real, saveDraftText: vi.fn(), getDraftText: vi.fn(real.getDraftText) };
});

const ID = "aaaa1111";
const LONGER = `Factories plan maintenance with annealers [@${FACTORY}].`;
const doc = () => view().state.doc.toString();
const beside = () => [row(INTEROP).dataset.state, row(INTEROP).querySelector("[data-settled]")];
const settledOwn = () => card(ID)!.querySelector("[data-settled]")?.textContent ?? null;

async function step(move: typeof undo): Promise<void> {
  move(view());
  await settle();
}

describe("a card whose sentence a wrap beside it broke elsewhere", () => {
  beforeEach(() => {
    setUpFeedback();
    vi.mocked(getSources).mockImplementation(async () => sources());
  });
  afterEach(tearDown);

  async function accepted() {
    const mounted = await opened();
    await tell(told([comment(ID, { kind: "rewrite", quote: WRAPPED, text: LONGER })]));
    await click(button(await openCard(ID), "Accept"));
    expect(doc()).toContain(`Lines run three shifts\n[@${INTEROP}].`);
    return mounted;
  }

  it("is neither settled nor folded, after the wrap, its Undo and its Redo", async () => {
    await accepted();
    expect([beside(), settledOwn()]).toEqual([["check", null], "accepted, save to keep"]);
    await step(undo);
    expect([beside(), settledOwn()]).toEqual([["check", null], null]);
    await step(redo);
    expect([beside(), settledOwn()]).toEqual([["check", null], "accepted, save to keep"]);
  });

  it("stays so in a draft closed and opened again, and through a Save, which names the words that went in", async () => {
    const { wrapper, router } = await accepted();
    const pinia = getActivePinia()!;
    wrapper.unmount();
    await reopened(pinia, router);
    expect([beside(), settledOwn()]).toEqual([["check", null], "accepted, save to keep"]);
    vi.mocked(recheckSources).mockReturnValueOnce(deferred().promise);
    await save();
    expect(beside()).toEqual(["check", null]);
    expect(row(FACTORY).dataset.state).toBe("edited");
    expect(document.querySelectorAll('[data-source-card][data-state="edited"]')).toHaveLength(1);
    const [, text, , credited] = vi.mocked(saveDraftText).mock.lastCall!;
    expect(credited).toEqual([{ id: ID, quote: WRAPPED, text: LONGER, run: RUN }]);
    expect(text).toContain(LONGER);
  });
});
