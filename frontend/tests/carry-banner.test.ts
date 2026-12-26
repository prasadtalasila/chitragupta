import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { Carried } from "@/api/generated/api/carried";
import CarryBanner from "@/carry/CarryBanner.vue";
import { useCarryStore } from "@/stores/carry";
import { useConsoleStore } from "@/stores/console";

import { settle } from "./agent-dom";
import { withToken } from "./agent-server";
import { bodies, CHAPTER, carried, conflict, DOSSIER, server, undone } from "./carry-data";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";

beforeEach(() => {
  stubResizeObserver();
  withToken();
});
afterEach(unmountAll);

async function banner(result: Carried, blocked: string | null = null) {
  const undoneSeen = vi.fn();
  const changes = vi.fn();
  await mountWithApp(CarryBanner, { result, blocked, onUndone: undoneSeen, onChanges: changes });
  const store = useCarryStore();
  store.carried(result);
  return { undoneSeen, changes, store };
}

function text(selector: string): string {
  return document.querySelector(selector)!.textContent!.replace(/\s+/g, " ").trim();
}

function click(selector: string): void {
  document.querySelector<HTMLButtonElement>(selector)!.click();
}

describe("the banner on a carry's target", () => {
  it("says what was carried and from where, with what is left for the author", async () => {
    await banner(carried({ left_for_you: ["Renumber the heading: “1.” sits among 3.x", "Define “DT” before its first use here"] }));
    expect(text('[role="status"]')).toBe("Copied “1. Introduction” from survey.md. 3 blocks · 1 figure marker · 2 citekeys · 1 paper reopened · citations checked");
    expect(text("[data-left-for-you] legend")).toBe("Left for you · 2 items");
    expect(document.querySelectorAll('[data-left-for-you] input[type="checkbox"]')).toHaveLength(2);
  });

  it("names a moved run of blocks, one item left and an agent that has not been told", async () => {
    await banner(carried({ kind: "move", selection: { kind: "blocks", value: "4-6", start: 4, end: 9, snapped: true }, left_for_you: ["One thing"], agent_bound: true }));
    expect(text('[role="status"]')).toContain("Moved lines 4–9 from survey.md.");
    expect(text('[role="status"]')).toContain("The agent bound to this draft has not been told.");
    expect(text("[data-left-for-you] legend")).toBe("Left for you · 1 item");
  });

  it("undoes the carry on Undo, offers its changes and closes", async () => {
    const fetcher = server({ "/api/draft/carry/undo": [{ body: undone() }] });
    const { undoneSeen, changes, store } = await banner(carried());
    expect(document.querySelector("[data-left-for-you]")).toBeNull();
    click("[data-carry-changes]");
    expect(changes).toHaveBeenCalled();
    click("[data-carry-undo]");
    await settle();
    expect(bodies(fetcher, "/api/draft/carry/undo")).toEqual([{ draft: CHAPTER, carry: "20261214-101500-ab12" }]);
    expect(useConsoleStore().entries.at(-1)).toMatchObject({ title: "webapp: undo carry", text: `Restored: ${CHAPTER}.\nDeleted: content/dossiers/dt-overview/staleness-chapter/carries/20261214-101500-ab12.json.` });
    expect([undoneSeen.mock.calls.length, store.result, store.chips[CHAPTER]]).toEqual([1, null, undefined]);
    store.carried(carried());
    click("[data-carry-close]");
    expect(store.result).toBeNull();
  });

  it("shows Undo's refusal and keeps the carry", async () => {
    server({ "/api/draft/carry/undo": [conflict("staleness-chapter.md changed after the carry; Undo would overwrite that edit, so nothing was undone.")] });
    const { undoneSeen, store } = await banner(carried());
    click("[data-carry-undo]");
    await settle();
    expect(text('[role="alert"]')).toContain("Undo would overwrite that edit");
    expect([undoneSeen.mock.calls.length, store.result?.carry]).toEqual([0, "20261214-101500-ab12"]);
  });

  it("holds Undo while the draft has unsaved changes, saying why", async () => {
    await banner(carried(), "Save first: the editor has unsaved changes.");
    const undo = document.querySelector<HTMLButtonElement>("[data-carry-undo]")!;
    expect([undo.disabled, undo.title]).toEqual([true, "Save first: the editor has unsaved changes."]);
    expect(text("[data-undo-blocked]")).toBe("Save first: the editor has unsaved changes.");
    expect(document.getElementById(undo.getAttribute("aria-describedby")!)).toBe(document.querySelector("[data-undo-blocked]"));
  });

  it("puts Undo's warnings in the console", async () => {
    server({ "/api/draft/carry/undo": [{ body: undone({ warnings: ["figures/a.tex was deleted, and notes.md uses it."] }) }] });
    await banner(carried());
    click("[data-carry-undo]");
    await settle();
    expect(useConsoleStore().entries.at(-1)!.text).toContain("\nfigures/a.tex was deleted, and notes.md uses it.");
  });
  it("names the files a carry still has to place", async () => {
    await banner(carried({ unplaced: [{ path: CHAPTER, reason: "disk full" }, { path: `${DOSSIER}/evidence.md`, reason: "disk full" }] }));
    expect(text("[data-carry-note]")).toBe(`Carried, but these files are still to be placed: ${CHAPTER}, ${DOSSIER}/evidence.md. The next carry, Undo or rollback on these drafts, or the next webapp start, places them.`);
  });

  it("says what recovery found before the carry", async () => {
    await banner(carried({ notes: [`[warning] Carry, Undo or rollback 20261214-090000-cd34 was finished over an edit made since to ${CHAPTER}.`] }));
    expect(text("[data-carry-note]")).toBe(`Carry, Undo or rollback 20261214-090000-cd34 was finished over an edit made since to ${CHAPTER}.`);
  });

  it("names the files a carry overwrote after it began, and those it still has to place", async () => {
    await banner(carried({ overwritten: [CHAPTER], unplaced: [{ path: `${DOSSIER}/evidence.md`, reason: "disk full" }] }));
    expect([...document.querySelectorAll("[data-carry-note]")].map((found) => found.textContent)).toEqual([
      `These files were changed after the carry began and were overwritten by it: ${CHAPTER}.`,
      `Carried, but these files are still to be placed: ${DOSSIER}/evidence.md. The next carry, Undo or rollback on these drafts, or the next webapp start, places them.`,
    ]);
  });

  it("keeps the banner after an Undo that overwrote a file, saying which, until it is closed", async () => {
    server({ "/api/draft/carry/undo": [{ body: undone({ overwritten: [CHAPTER, `${DOSSIER}/evidence.md`] }) }] });
    const { store } = await banner(carried());
    click("[data-carry-undo]");
    await settle();
    expect(text("[data-carry-note]")).toBe(`These files were changed after the Undo began and were overwritten by it: ${CHAPTER}, ${DOSSIER}/evidence.md.`);
    expect([store.result?.carry, document.querySelector("[data-carry-undo]")]).toEqual(["20261214-101500-ab12", null]);
    click("[data-carry-close]");
    expect(store.result).toBeNull();
  });

  it("keeps the banner after an Undo that still has files to place, until it is closed", async () => {
    server({ "/api/draft/carry/undo": [{ body: undone({ unplaced: [{ path: CHAPTER, reason: "disk full" }] }) }] });
    const { undoneSeen, store } = await banner(carried());
    expect(document.querySelector("[data-carry-note]")).toBeNull();
    click("[data-carry-undo]");
    await settle();
    expect(text("[data-carry-note]")).toBe(`Undone, but these files are still to be placed: ${CHAPTER}. The next carry, Undo or rollback on these drafts, or the next webapp start, places them.`);
    expect([undoneSeen.mock.calls.length, store.result?.carry, document.querySelector("[data-carry-undo]")]).toEqual([1, "20261214-101500-ab12", null]);
    click("[data-carry-close]");
    expect([store.result, store.chips[CHAPTER]]).toEqual([null, undefined]);
  });
});
