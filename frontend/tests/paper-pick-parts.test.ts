import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { defaultDraft, lastSection, LAST_SECTIONS, preselected, remember, saidOf } from "@/paper/pick";
import ToastNote from "@/shell/ToastNote.vue";
import { useShellStore } from "@/stores/shell";

import { mountWithApp, unmountAll } from "./helpers";
import { articles, FACTORY, OVERVIEW, pickButtons, reader, settle, stubPage } from "./paper-dom";

const SURVEY = "content/drafts/survey.md";
const NOTES = "content/drafts/notes.md";
const SECTIONS = ["1. Introduction", "2. Keeping the twin true", "3. Gaps"].map((heading, index) => ({
  number: index + 1,
  heading,
  picks: 0,
  in_outline: true,
  in_draft: true,
}));

function picked(fields: Record<string, unknown> = {}) {
  return { draft: SURVEY, outline: "o", heading: SECTIONS[1]!.heading, section: 2, added: true, skeleton: false, entry: "- x", command: "python -m chitragupta.draft dossier pick --json", notes: [], expect: "f".repeat(64), ...fields };
}

beforeEach(() => {
  stubPage();
  localStorage.clear();
});

afterEach(unmountAll);

describe("Pick on a passage", () => {
  it("says on the passage where its last pick went", async () => {
    await reader();
    useShellStore().picked = { [`${OVERVIEW}#1`]: "✓ Picked into §2 Gaps" };
    articles()[1]?.click();
    await settle();
    expect(articles()[1]?.querySelector("[data-picked]")?.textContent).toBe("✓ Picked into §2 Gaps");
    expect(articles()[1]?.textContent).toContain("Pick");
  });

  it("keeps Pick disabled on a whole page, with why", async () => {
    await reader(FACTORY);
    articles()[0]?.click();
    await settle();
    const pick = pickButtons()[0] as HTMLButtonElement;
    expect(pick.getAttribute("aria-disabled")).toBe("true");
    pick.focus();
    await settle();
    expect(document.querySelector('[role="tooltip"]')?.textContent).toBe("A whole page is not quotable");
  });

});

describe("the pick's own helpers", () => {
  it("defaults to the screen's draft, then the bound one, then the last one picked into", () => {
    expect(defaultDraft(null, null)).toBeNull();
    remember(SURVEY, "Gaps");
    expect(defaultDraft(null, null)).toBe(SURVEY);
    expect(defaultDraft(null, NOTES)).toBe(NOTES);
    expect(defaultDraft("content/drafts/a.md", NOTES)).toBe("content/drafts/a.md");
    expect(lastSection(SURVEY)).toBe("Gaps");
    expect(lastSection(NOTES)).toBeNull();
  });

  it("reads a damaged memory as none", () => {
    localStorage.setItem(LAST_SECTIONS, "[1]");
    expect(lastSection(SURVEY)).toBeNull();
    localStorage.setItem(LAST_SECTIONS, "{");
    expect(lastSection(SURVEY)).toBeNull();
    localStorage.setItem(LAST_SECTIONS, '{"content/drafts/survey.md": 3}');
    expect(lastSection(SURVEY)).toBeNull();
  });

  it("preselects the last section used, else the first, else none", () => {
    expect(preselected(SECTIONS, SECTIONS[2]!.heading)).toBe(SECTIONS[2]!.heading);
    expect(preselected(SECTIONS, "Gone")).toBe(SECTIONS[0]!.heading);
    expect(preselected([], null)).toBeNull();
  });

  it("says where a pick went, or that it was already there", () => {
    expect(saidOf(picked() as never)).toBe("✓ Picked into §2 2. Keeping the twin true");
    expect(saidOf(picked({ added: false }) as never)).toBe("Already picked under §2: nothing added");
  });
});

describe("the toast", () => {
  it("opens the outline and hides by itself", async () => {
    vi.useFakeTimers();
    const { router } = await mountWithApp(ToastNote);
    const shell = useShellStore();
    shell.toast = { text: "Picked", action: "Open outline", to: `/draft/${SURVEY}?step=outline` };
    await settle();
    (document.querySelector("[data-toast] button") as HTMLButtonElement).click();
    await settle();
    expect(router.currentRoute.value.fullPath).toBe(`/draft/${SURVEY}?step=outline`);
    expect(shell.toast).toBeNull();
    shell.toast = { text: "Again", action: "Open outline", to: "/" };
    await settle();
    shell.toast = { text: "Third", action: "Open outline", to: "/" };
    await settle();
    vi.advanceTimersByTime(8000);
    expect(shell.toast).toBeNull();
    shell.toast = { text: "Fourth", action: "Open outline", to: "/" };
    await settle();
    (document.querySelector('[aria-label="Dismiss"]') as HTMLButtonElement).click();
    expect(shell.toast).toBeNull();
    vi.useRealTimers();
  });
});
