import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { bufferKey, buffers } from "@/editor/buffers";
import { useConfirmStore } from "@/stores/confirm";
import { useLayoutStore } from "@/stores/layout";
import { useStepsStore } from "@/stores/steps";

import { answer } from "./corpus-data";
import { stubResizeObserver, unmountAll } from "./helpers";
import { settle, stubLanding } from "./landing-dom";
import { type } from "./new-draft-dom";
import { change } from "./reader-dom";
import { DRAFT, stepsAnswer, stepsEntry, type StepsPlan } from "./steps-data";
import { calls, menu, stepsAt } from "./steps-dom";

const ROUTE = "/api/draft/dossier/set-language";
const LISTED = ["British English (en-GB)", "American English (en-US)", "Indian English (en-IN)", "Other…"];

const RECT = { x: 0, y: 0, top: 0, left: 0, right: 0, bottom: 0, width: 0, height: 0, toJSON: () => ({}) };
Range.prototype.getClientRects = () => [] as unknown as DOMRectList;
Range.prototype.getBoundingClientRect = () => RECT as DOMRect;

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
const row = () => find("[data-scope-language]")!;
const list = () => find<HTMLSelectElement>("[data-scope-language-pick]")!;
const options = () => [...list().options].map((one) => one.text.trim());
const chosen = () => list().selectedOptions[0]!.text.trim();
const box = () => find<HTMLInputElement>('[data-confirm-write] input[name="language"]');

function scope(language: string | null, plan: StepsPlan = {}, query = "") {
  return stepsAt(observer, 1440, { steps: stepsAnswer(stepsEntry({ language })), ...plan }, `?step=scope${query}`);
}

const asked = () => vi.waitFor(() => expect(useConfirmStore().confirmation).not.toBeNull(), { timeout: 5000 });

async function picked(tag: string): Promise<void> {
  await change(list(), tag);
  await asked();
}

async function other(tag: string): Promise<void> {
  await change(list(), "Other…");
  await vi.waitFor(() => expect(box()).not.toBeNull());
  type(box()!, tag);
  await settle();
  await asked();
}

type Fetcher = Awaited<ReturnType<typeof stepsAt>>["fetcher"];

function afterWrite(fetcher: Fetcher, later: (path: string) => ReturnType<typeof answer> | null): void {
  const before = fetcher.getMockImplementation()!;
  let written = false;
  fetcher.mockImplementation((async (path: string, init?: RequestInit) => {
    if (path === ROUTE) {
      written = true;
      const standing = (await ((await before(path)) as Response).json()) as { payload: Record<string, unknown> };
      standing.payload.language = JSON.parse(String(init!.body)).language;
      return answer(standing);
    }
    return (written ? later(path) : null) ?? before(path);
  }) as unknown as typeof before);
}

describe("the language above Scope", () => {
  it.each([
    [null, "Not set", ["Not set", ...LISTED]],
    ["en-GB", LISTED[0], LISTED],
    ["de-DE", "de-DE", ["de-DE", ...LISTED]],
  ])("is a list that shows what is recorded: %s", async (language, shown, listed) => {
    await scope(language);
    expect(row().querySelector("label")!.childNodes[0]!.textContent!.trim()).toBe("Language");
    expect(chosen()).toBe(shown);
    expect(options()).toEqual(listed);
  });

  it("stands on one line with the reader card", async () => {
    await scope(null);
    expect(row().parentElement).toBe(find("[data-scope-card]")!.parentElement);
  });

  it("waits for the steps, and shows on Scope alone", async () => {
    await scope(null, { steps: "never" });
    expect(row()).toBeNull();
    unmountAll();
    observer = stubLanding();
    await stepsAt(observer);
    expect(row()).toBeNull();
  });

  it("asks before it records the one chosen, with no box to fill", async () => {
    await scope("de-DE");
    await picked("en-US");
    expect(useConfirmStore().body).toEqual({ draft: DRAFT, language: "en-US" });
    expect(box()).toBeNull();
    expect(chosen()).toBe(LISTED[1]);
    expect(options()).toContain("de-DE");
  });

  it("opens the window for another tag, starting at the present one", async () => {
    await scope("en-GB");
    await change(list(), "Other…");
    await vi.waitFor(() => expect(box()).not.toBeNull());
    expect([box()!.value, chosen()]).toEqual(["en-GB", "Other…"]);
    type(box()!, "de-DE");
    await settle();
    expect(useConfirmStore().body).toEqual({ draft: DRAFT, language: "de-DE" });
  });

  it("asks for a tag first where none is set", async () => {
    await scope(null);
    await change(list(), "Other…");
    await vi.waitFor(() => expect(box()).not.toBeNull());
    expect(box()!.value).toBe("");
    expect(find("[data-confirm-write]")!.textContent).toContain("Give the language first.");
  });

  it.each(["", "&mode=edit"])("reads Scope's file and the steps again once it is written, in the view: %s", async (query) => {
    const { fetcher } = await scope("en-GB", {}, query);
    afterWrite(fetcher, (path) => {
      if (path.startsWith("/api/draft/dossier/file?")) return answer({ draft: DRAFT, name: "scope.md", text: "# Scope\n\n- language: en-US\n", expect: "f".repeat(64), editable: true });
      return path.includes("steps=true") ? answer(stepsAnswer(stepsEntry({ language: "en-US" }))) : null;
    });
    const text = () => find(query ? ".cm-content" : "[data-read-side]")?.textContent;
    await vi.waitFor(() => expect(text()).toContain("Scope"), { timeout: 3000 });
    await picked("en-US");
    await useConfirmStore().go();
    await settle();
    expect(chosen()).toBe(LISTED[1]);
    await vi.waitFor(() => expect(text()).toContain("language: en-US"));
    expect(useLayoutStore().consoleShown).toBe(false);
  });

  it("keeps the tag last written where the steps could not be read after it, on Cancel too", async () => {
    const { fetcher } = await scope(null);
    afterWrite(fetcher, (path) => (path.includes("steps=true") ? answer({}, 500) : null));
    await other("de-DE");
    await useConfirmStore().go();
    await vi.waitFor(() => expect(useStepsStore().drafts[DRAFT]!.state).toBe("error"));
    expect([chosen(), options()]).toEqual(["de-DE", ["de-DE", ...LISTED]]);
    await picked("en-IN");
    useConfirmStore().cancel();
    await settle();
    expect(chosen()).toBe("de-DE");
  });

  it.each(["en-US", "Other…"])("goes back on Cancel, and sends nothing: %s", async (choice) => {
    const { fetcher } = await scope(null);
    await change(list(), choice);
    await vi.waitFor(() => expect(find("[data-confirm-write]")).not.toBeNull());
    expect(chosen()).not.toBe("Not set");
    useConfirmStore().cancel();
    await settle();
    expect(chosen()).toBe("Not set");
    expect(calls(fetcher, ROUTE)).toBe(0);
  });

  it.each([["not_found", 404, false], ["conflict", 409, true]])("says a refusal beside the list and goes back: %s", async (reason, status, again) => {
    const said = "It was refused.";
    const { fetcher } = await scope("en-GB", { writes: { [ROUTE]: { status, body: { refusal: { reason, message: said, exit_code: 1 } } } } });
    await picked("en-US");
    const read = calls(fetcher, "dossier/file?");
    await useConfirmStore().go();
    await vi.waitFor(() => expect(row().querySelector('[role="alert"]')?.textContent).toBe(said));
    expect(chosen()).toBe(LISTED[0]);
    expect(calls(fetcher, "dossier/file?") > read).toBe(again);
    expect(useLayoutStore().consoleShown).toBe(false);
  });

  it("waits for Save while Scope has unsaved edits", async () => {
    buffers.set(bufferKey(DRAFT, "scope.md"), { text: "# Mine\n", expect: "e".repeat(64) });
    await scope("en-GB");
    expect(list().disabled).toBe(true);
    expect(document.getElementById(list().getAttribute("aria-describedby")!)!.textContent).toBe("Save first: the editor has unsaved changes.");
  });

  it("opens from the old Language link, and is no step of its own", async () => {
    const { router } = await stepsAt(observer, 1440, {}, "?step=language");
    expect(router.currentRoute.value.query.step).toBe("scope");
    expect(menu().join()).not.toContain("Language");
  });
});
