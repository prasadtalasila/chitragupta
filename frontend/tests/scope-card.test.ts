import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { bufferKey, buffers } from "@/editor/buffers";
import { useConfirmStore } from "@/stores/confirm";
import { useLayoutStore } from "@/stores/layout";
import { useStepsStore } from "@/stores/steps";

import { answer } from "./corpus-data";
import { stubResizeObserver, unmountAll } from "./helpers";
import { settle, stubLanding } from "./landing-dom";
import { CARD_ROWS, cardList } from "./reader-data";
import { change } from "./reader-dom";
import { DRAFT, stepsAnswer, stepsEntry, type StepsPlan } from "./steps-data";
import { calls, stepsAt } from "./steps-dom";

const ROUTE = "/api/draft/dossier/set-card";

let observer: ReturnType<typeof stubResizeObserver>;
beforeEach(() => {
  observer = stubLanding();
});
afterEach(() => {
  useConfirmStore().cancel();
  buffers.clear();
  unmountAll();
});

const find = <T extends HTMLElement>(selector: string) => document.querySelector<T>(selector);
const row = () => find("[data-scope-card]")!;
const list = () => find<HTMLSelectElement>("[data-scope-card-pick]")!;
const options = () => [...list().options].map((one) => [one.text.trim(), one.disabled]);
const chosen = () => list().selectedOptions[0]!.text.trim();
const link = () => row().querySelector("a");
const words = () => row().textContent!.replace(/\s+/g, " ");

function scope(card: string | null, known_words = 0, plan: StepsPlan = {}, query = "") {
  return stepsAt(observer, 1440, { steps: stepsAnswer(stepsEntry({ card, known_words })), cards: cardList(CARD_ROWS), ...plan }, `?step=scope${query}`);
}

async function picked(name: string): Promise<void> {
  await change(list(), name);
  await vi.waitFor(() => expect(useConfirmStore().confirmation).not.toBeNull(), { timeout: 5000 });
}

describe("the reader card above Scope", () => {
  it("is No card until one is chosen, and lists the author's own before the samples", async () => {
    await scope(null);
    expect(row().querySelector("label")!.childNodes[0]!.textContent!.trim()).toBe("Reader card");
    expect(chosen()).toBe("No card");
    expect(options()).toEqual([["No card", false], ["ECE + ME (yours)", false], ["Broken (has problems)", true], ["ECE (sample)", false]]);
    expect(link()).toBeNull();
    expect(words()).not.toContain("marked");
  });

  it.each([[1, "1 word marked as known"], [3, "3 words marked as known"]])("shows the draft's card, a link to it and its known words: %i", async (count, said) => {
    await scope("ece", count);
    expect(chosen()).toBe("ECE (sample)");
    expect([link()!.textContent!.trim(), link()!.getAttribute("href")]).toEqual(["Open the card ▸", "#/profiles/readers/cards/ece"]);
    expect(words()).toContain(said);
    expect(words()).not.toMatch(/book|chapter/i);
  });

  it("leaves a count of 0 out", async () => {
    await scope("ece");
    expect(words()).not.toContain("marked");
  });

  it("is on Scope alone, once the steps are known", async () => {
    await scope(null, 0, { steps: "never" });
    expect(row()).toBeNull();
    unmountAll();
    observer = stubLanding();
    await stepsAt(observer);
    expect(row()).toBeNull();
  });

  it("names a card that is gone, with no link, and another can be chosen", async () => {
    await scope("ece-me", 1);
    expect(chosen()).toBe("ece-me (cannot be used)");
    expect(options()[1]).toEqual(["ece-me (cannot be used)", true]);
    expect(link()).toBeNull();
    await picked("ece");
    expect(useConfirmStore().body).toEqual({ draft: DRAFT, card: "ece" });
  });

  it("names a card that is broken once, and links to it, where it can be mended", async () => {
    await scope("broken");
    expect(chosen()).toBe("broken (cannot be used)");
    expect(options()).toHaveLength(4);
    expect(link()!.getAttribute("href")).toBe("#/profiles/readers/cards/broken");
  });

  it.each(["", "&mode=edit"])("records the choice, then reads Scope's file and the steps again, in the view: %s", async (query) => {
    const { fetcher } = await scope(null, 0, {}, query);
    const before = fetcher.getMockImplementation()!;
    let written = false;
    fetcher.mockImplementation(((path: string) => {
      if (path === ROUTE) written = true;
      if (written && path.startsWith("/api/draft/dossier/file?")) return answer({ draft: DRAFT, name: "scope.md", text: "# Scope\n\n- card: mine\n", expect: "f".repeat(64), editable: true });
      if (written && path.includes("steps=true")) return answer(stepsAnswer(stepsEntry({ card: "mine", known_words: 2 })));
      return before(path);
    }) as typeof before);
    const shown = () => find(query ? ".cm-content" : "[data-read-side]")?.textContent;
    await vi.waitFor(() => expect(shown()).toContain("Scope"), { timeout: 3000 });
    await picked("mine");
    await useConfirmStore().go();
    await settle();
    expect(chosen()).toBe("ECE + ME (yours)");
    await vi.waitFor(() => expect(words()).toContain("2 words marked as known"));
    await vi.waitFor(() => expect(shown()).toContain("card: mine"));
    expect(useLayoutStore().consoleShown).toBe(false);
  });

  it("goes back on Cancel to the card last written, where the steps could not be read after it", async () => {
    const { fetcher } = await scope(null);
    const before = fetcher.getMockImplementation()!;
    let written = false;
    fetcher.mockImplementation(((path: string) => {
      if (path === ROUTE) written = true;
      return written && path.includes("steps=true") ? answer({}, 500) : before(path);
    }) as typeof before);
    await picked("mine");
    await useConfirmStore().go();
    await vi.waitFor(() => expect(useStepsStore().drafts[DRAFT]!.state).toBe("error"));
    expect(chosen()).toBe("ECE + ME (yours)");
    await picked("ece");
    useConfirmStore().cancel();
    await settle();
    expect(chosen()).toBe("ECE + ME (yours)");
  });

  it("sends null for No card, and goes back to the card on Cancel", async () => {
    const { fetcher } = await scope("ece");
    await picked("");
    expect(useConfirmStore().body).toEqual({ draft: DRAFT, card: null });
    useConfirmStore().cancel();
    await settle();
    expect(chosen()).toBe("ECE (sample)");
    expect(calls(fetcher, ROUTE)).toBe(0);
  });

  it.each([["not_found", 404, false], ["conflict", 409, true]])("says a refusal beside the list and goes back to the card: %s", async (reason, status, again) => {
    const said = "It was refused.";
    const { fetcher } = await scope("ece", 0, { writes: { [ROUTE]: { status, body: { refusal: { reason, message: said, exit_code: 1 } } } } });
    await picked("mine");
    const read = calls(fetcher, "dossier/file?");
    await useConfirmStore().go();
    await vi.waitFor(() => expect(row().querySelector('[role="alert"]')?.textContent).toBe(said));
    expect(chosen()).toBe("ECE (sample)");
    expect(calls(fetcher, "dossier/file?") > read).toBe(again);
    expect(useLayoutStore().consoleShown).toBe(false);
  });

  it("waits for Save while Scope has unsaved edits", async () => {
    buffers.set(bufferKey(DRAFT, "scope.md"), { text: "# Mine\n", expect: "e".repeat(64) });
    await scope("ece");
    expect(list().disabled).toBe(true);
    expect(document.getElementById(list().getAttribute("aria-describedby")!)!.textContent).toBe("Save first: the editor has unsaved changes.");
  });

  it("says why the cards could not be read, and still names the draft's own", async () => {
    await scope("ece", 0, { cards: 500 });
    expect(chosen()).toBe("ece");
    expect(row().querySelector('[role="alert"]')!.textContent).not.toBe("");
  });
});
