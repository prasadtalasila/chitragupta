import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { bufferKey, buffers } from "@/editor/buffers";
import { useConfirmStore } from "@/stores/confirm";
import { useLayoutStore } from "@/stores/layout";

import { answer } from "./corpus-data";
import { stubResizeObserver, unmountAll } from "./helpers";
import { settle, stubLanding } from "./landing-dom";
import { DRAFT, stepsAnswer, stepsEntry, type StepsPlan } from "./steps-data";
import { calls, menu, stepsAt } from "./steps-dom";

const ROUTE = "/api/draft/dossier/set-language";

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

const find = (selector: string) => document.querySelector<HTMLElement>(selector);
const said = () => find("[data-language]")!.textContent!.replace(/\s+/g, " ").trim();
const button = () => find("[data-change-language]") as HTMLButtonElement;
const box = () => find('[data-confirm-write] input[name="language"]') as HTMLInputElement;

function scope(language: string | null, plan: StepsPlan = {}, query = "") {
  return stepsAt(observer, 1440, { steps: stepsAnswer(stepsEntry({ language })), ...plan }, `?step=scope${query}`);
}

async function change(): Promise<void> {
  button().click();
  await vi.waitFor(() => expect(find("[data-confirm-write]")).not.toBeNull());
}

function recorded(fetcher: Awaited<ReturnType<typeof stepsAt>>["fetcher"]) {
  const before = fetcher.getMockImplementation()!;
  let written = false;
  fetcher.mockImplementation(((path: string) => {
    if (path === ROUTE) written = true;
    if (written && path.startsWith("/api/draft/dossier/file?")) return answer({ draft: DRAFT, name: "scope.md", text: "# Scope\n\n- language: en-US\n", expect: "f".repeat(64), editable: true });
    if (written && path.includes("steps=true")) return answer(stepsAnswer(stepsEntry({ language: "en-US" })));
    return before(path);
  }) as typeof before);
}

describe("the language above Scope", () => {
  it.each([["en-GB", "Language: en-GB"], [null, "Language: Not set"]])("says it: %s", async (language, words) => {
    await scope(language);
    expect(said()).toBe(words);
    expect(button().textContent!.trim()).toBe("Change…");
    expect(button().getAttribute("aria-label")).toBe("Change language…");
    expect(document.body.textContent).toContain("Scope");
  });

  it("waits for the steps, and shows on Scope alone", async () => {
    await scope(null, { steps: "never" });
    expect(find("[data-language]")).toBeNull();
    unmountAll();
    observer = stubLanding();
    await stepsAt(observer);
    expect(find("[data-language]")).toBeNull();
  });

  it("starts at the present tag and takes another, suggested ones too", async () => {
    await scope("en-GB");
    await change();
    expect(box().value).toBe("en-GB");
    expect([...document.querySelectorAll("[data-suggest]")].map((found) => found.textContent!.trim())).toEqual(["en-GB", "en-US", "en-IN"]);
    document.querySelectorAll<HTMLElement>("[data-suggest]")[1]!.click();
    await settle();
    expect(box().value).toBe("en-US");
    expect(useConfirmStore().body).toEqual({ draft: DRAFT, language: "en-US" });
  });

  it("asks for a tag first where none is set", async () => {
    await scope(null);
    await change();
    expect(box().value).toBe("");
    expect(find("[data-confirm-write]")!.textContent).toContain("Give the language first.");
  });

  it.each(["", "&mode=edit"])("reads Scope's file and the steps again once it is written, in the view: %s", async (query) => {
    const { fetcher } = await scope("en-GB", {}, query);
    recorded(fetcher);
    const text = () => find(query ? ".cm-content" : "[data-read-side]")?.textContent;
    await vi.waitFor(() => expect(text()).toContain("Scope"), { timeout: 3000 });
    await change();
    await vi.waitFor(() => expect(useConfirmStore().confirmation).not.toBeNull(), { timeout: 5000 });
    await useConfirmStore().go();
    await vi.waitFor(() => expect(said()).toBe("Language: en-US"));
    await vi.waitFor(() => expect(text()).toContain("language: en-US"));
    expect(useLayoutStore().consoleShown).toBe(false);
  });

  it("does nothing on Cancel, and says a refusal beside the line", async () => {
    const none = "No scope.md for this draft.";
    const { fetcher } = await scope("en-GB", { writes: { [ROUTE]: { status: 404, body: { refusal: { reason: "not_found", message: none, exit_code: 1 } } } } });
    await change();
    useConfirmStore().cancel();
    await settle();
    expect(calls(fetcher, ROUTE)).toBe(0);
    await change();
    await vi.waitFor(() => expect(useConfirmStore().confirmation).not.toBeNull(), { timeout: 5000 });
    await useConfirmStore().go();
    await vi.waitFor(() => expect(find('[data-scope-language] [role="alert"]')?.textContent).toBe(none));
    expect(useLayoutStore().consoleShown).toBe(false);
  });

  it("waits for Save while Scope has unsaved edits", async () => {
    buffers.set(bufferKey(DRAFT, "scope.md"), { text: "# Mine\n", expect: "e".repeat(64) });
    await scope("en-GB");
    expect(button().disabled).toBe(true);
    expect(document.getElementById(button().getAttribute("aria-describedby")!)!.textContent).toBe("Save first: the editor has unsaved changes.");
  });

  it("opens from the old Language link, and is no step of its own", async () => {
    const { router } = await stepsAt(observer, 1440, {}, "?step=language");
    expect(router.currentRoute.value.query.step).toBe("scope");
    expect(menu().join()).not.toContain("Language");
  });
});
