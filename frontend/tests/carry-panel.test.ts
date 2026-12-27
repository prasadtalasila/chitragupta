import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import CarriesPanel from "@/carry/CarriesPanel.vue";
import { bufferKey, buffers } from "@/editor/buffers";
import { useCarryStore } from "@/stores/carry";
import { useConsoleStore } from "@/stores/console";

import { settle } from "./agent-dom";
import { withToken } from "./agent-server";
import { bodies, CHAPTER, carried, conflict, DOSSIER, listed, server, SYNC, undone } from "./carry-data";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";

const LIST = "/api/draft/carry/list";
const UNDO = "/api/draft/carry/undo";
const OLDER = listed({
  id: "20261211-091200-cd56",
  at: "2026-12-11T09:12:00",
  kind: "move",
  selection: { kind: "blocks", value: "4-9", start: 4, end: 12, snapped: true },
  position: { kind: "end", heading: null, line: 99 },
  citekeys: ["sample_dt_overview_2024", SYNC],
  figures: ["figures/a", "figures/b"],
  glossary: [],
  written: [CHAPTER, `${DOSSIER}/evidence.md`],
  created: [`${DOSSIER}/math.md`],
  choices: [],
  removed_rejected_rows: [],
  undoable: false,
  changed: `${DOSSIER}/evidence.md`,
  reason: "content/dossiers/dt-overview/staleness-chapter/evidence.md changed after the carry; Undo would overwrite that edit, so nothing was undone.",
});
const ODD = listed({ id: "20261210-080000-ef78", at: "2026-12-10T08:00:00", undoable: false, changed: null, reason: "The snapshot holds no copy of evidence.md; nothing was undone.", figures: ["figures/a"], glossary: ["A", "B"] });

beforeEach(() => {
  stubResizeObserver();
  withToken();
});
afterEach(unmountAll);

async function panel() {
  const changed = vi.fn();
  await mountWithApp(CarriesPanel, { draft: CHAPTER, onChanged: changed });
  await settle();
  return changed;
}

function rows(): string[][] {
  return [...document.querySelectorAll("[data-carry-row]")].map((row) => [...row.querySelectorAll("td")].map((cell) => cell.textContent!.replace(/\s+/g, " ").trim()));
}

function words(selector: string): string {
  const walker = document.createTreeWalker(document.querySelector(selector)!, NodeFilter.SHOW_TEXT);
  const found: string[] = [];
  while (walker.nextNode()) found.push(walker.currentNode.textContent!);
  return found.join(" ").replace(/\s+/g, " ").trim();
}

function text(selector: string): string {
  return document.querySelector(selector)!.textContent!.replace(/\s+/g, " ").trim();
}

describe("the Carries step", () => {
  it("lists the carries into the draft, newest first, with Undo while it holds and why not otherwise", async () => {
    server({ [LIST]: [{ body: { draft: CHAPTER, carries: [listed(), OLDER, ODD], unfinished: [] } }] });
    await panel();
    expect(rows()).toEqual([
      ["14 Dec 10:15", "Copy", "survey.md “1. Introduction” → before “3.2 Definitions” 1 citekey · 0 figures · 1 glossary term", "Undo"],
      ["11 Dec 09:12", "Move", "survey.md lines 4–12 → at the end 2 citekeys · 2 figures · 0 glossary terms", "Undo unavailable: evidence.md changed since"],
      ["10 Dec 08:00", "Copy", "survey.md “1. Introduction” → before “3.2 Definitions” 1 citekey · 1 figure · 2 glossary terms", "Undo unavailable: The snapshot holds no copy of evidence.md; nothing was undone."],
    ]);
    expect(text("[data-carry-detail] h3")).toBe("The selected carry · 20261214-101500-ab12");
    expect(words("[data-carry-files]")).toBe("Files it wrote dt-overview/staleness-chapter.md ✓ unchanged since dt-overview/staleness-chapter/evidence.md ✓ unchanged since Created: none");
    expect(words("[data-carry-audit]")).toBe("Audit Removed from rejected.md: | `sample_dt_overview_2024` | q | off topic | Choices taken: --on-duplicate-figure drop Snapshots: 001-carry-before-20261214-101500-cd34");
    document.querySelectorAll<HTMLButtonElement>("[data-carry-row] button[aria-pressed]")[1]!.click();
    await settle();
    expect(words("[data-carry-files]")).toBe("Files it wrote dt-overview/staleness-chapter.md ✓ unchanged since dt-overview/staleness-chapter/evidence.md changed since Created: dt-overview/staleness-chapter/math.md");
    expect(words("[data-carry-audit]")).toBe("Audit Choices taken: none met Snapshots: 001-carry-before-20261214-101500-cd34");
  });

  it("undoes a carry on a click, says so in the console, and reads the list again", async () => {
    const fetcher = server({ [LIST]: [{ body: { draft: CHAPTER, carries: [listed()], unfinished: [] } }, { body: { draft: CHAPTER, carries: [], unfinished: [] } }], [UNDO]: [{ body: undone({ restored: [] }) }] });
    const store = useCarryStore();
    const changed = await panel();
    useCarryStore().carried(carried());
    document.querySelector<HTMLButtonElement>("[data-row-undo]")!.click();
    await settle();
    expect(bodies(fetcher, UNDO)).toEqual([{ draft: CHAPTER, carry: "20261214-101500-ab12" }]);
    expect(useConsoleStore().entries.at(-1)).toMatchObject({ title: "webapp: undo carry", text: `Restored: none.\nDeleted: ${DOSSIER}/carries/20261214-101500-ab12.json.` });
    expect(changed).toHaveBeenCalled();
    expect(store.result).toBeNull();
    expect(text("[data-carries-empty]")).toContain("No carry has come into this draft.");
  });

  it("keeps the carry it shows when the list read again still holds it", async () => {
    server({ [LIST]: [{ body: { draft: CHAPTER, carries: [ODD, listed({ id: "20261209-080000-aa11" })], unfinished: [] } }], [UNDO]: [{ body: undone() }] });
    await panel();
    document.querySelectorAll<HTMLButtonElement>("[data-carry-row] button[aria-pressed]")[1]!.click();
    await settle();
    document.querySelector<HTMLButtonElement>("[data-row-undo]")!.click();
    await settle();
    expect(text("[data-carry-detail] h3")).toBe("The selected carry · 20261209-080000-aa11");
  });

  it("shows Undo's refusal and a list that could not load", async () => {
    server({ [LIST]: [{ body: { draft: CHAPTER, carries: [listed()], unfinished: [] } }], [UNDO]: [conflict("evidence.md changed after the carry; Undo would overwrite that edit, so nothing was undone.")] });
    const changed = await panel();
    document.querySelector<HTMLButtonElement>("[data-row-undo]")!.click();
    await settle();
    expect(text('[role="alert"]')).toContain("Undo would overwrite that edit");
    expect(changed).not.toHaveBeenCalled();
    unmountAll();
    server({ [LIST]: [conflict("No such draft.")] });
    await panel();
    expect(text('[role="alert"]')).toBe("No such draft.");
    unmountAll();
    server({ [LIST]: [() => Promise.reject(new Error("down"))] });
    await panel();
    expect(text('[role="alert"]')).toBe("The server is not answering.");
    unmountAll();
    server({});
    await panel();
    expect(text('[role="status"]')).toBe("Loading the carries…");
  });

  it("lists a record Undo cannot read by its time, with the reason and no detail to pick", async () => {
    const broken = listed({ id: "20261212-070000-bb22", at: "2026-12-12T07:00:00", readable: false, undoable: false, source: "", reason: "20261212-070000-bb22.json is not a whole carry record: its written is missing or malformed; nothing was undone." });
    server({ [LIST]: [{ body: { draft: CHAPTER, carries: [broken], unfinished: [] } }] });
    await panel();
    expect(rows()).toEqual([["12 Dec 07:00", "?", "A carry record Undo cannot read", "Undo unavailable: 20261212-070000-bb22.json is not a whole carry record: its written is missing or malformed; nothing was undone."]]);
    expect(document.querySelector("[data-carry-detail]")).toBeNull();
  });

  it("shows a time it cannot read as the record wrote it", async () => {
    const odd = listed({ id: "20261212-070000-bb22", at: "yesterday", readable: false, undoable: false, source: "", reason: "not a whole carry record" });
    server({ [LIST]: [{ body: { draft: CHAPTER, carries: [odd], unfinished: [] } }] });
    await panel();
    expect(rows()[0]?.[0]).toBe("yesterday");
  });

  it("holds Undo while the draft has unsaved changes, and shows Undo's warnings", async () => {
    server({ [LIST]: [{ body: { draft: CHAPTER, carries: [listed()], unfinished: [] } }, { body: { draft: CHAPTER, carries: [listed()], unfinished: [] } }, { body: { draft: CHAPTER, carries: [], unfinished: [] } }], [UNDO]: [{ body: undone({ warnings: ["figures/a.tex was deleted, and notes.md uses it."] }) }] });
    buffers.set(bufferKey(CHAPTER), { text: "y", expect: "e" });
    await panel();
    expect(document.querySelector<HTMLButtonElement>("[data-row-undo]")!.disabled).toBe(true);
    expect(text("[data-undo-blocked]")).toBe("Save first: the editor has unsaved changes.");
    expect([...document.querySelectorAll("[data-row-undo]")].every((undo) => document.getElementById(undo.getAttribute("aria-describedby")!)?.hasAttribute("data-undo-blocked"))).toBe(true);
    buffers.clear();
    unmountAll();
    await panel();
    document.querySelector<HTMLButtonElement>("[data-row-undo]")!.click();
    await settle();
    expect(text("[data-undo-warnings]")).toBe("figures/a.tex was deleted, and notes.md uses it.");
  });
  it("names a carry the journal has not finished, and an Undo that still has files to place", async () => {
    server({ [LIST]: [{ body: { draft: CHAPTER, carries: [listed()], unfinished: ["20261214-101500-ab12"] } }], [UNDO]: [{ body: undone({ notes: ["[warning] Carry, Undo or rollback x was finished over an edit made since to y."], overwritten: [`${DOSSIER}/evidence.md`], unplaced: [{ path: CHAPTER, reason: "disk full" }] }) }] });
    await panel();
    expect(text("[data-carries-unfinished]")).toBe("Unfinished carry, Undo or rollback 20261214-101500-ab12: the next carry, Undo or rollback on this draft, or the next webapp start, finishes it.");
    document.querySelector<HTMLButtonElement>("[data-row-undo]")!.click();
    await settle();
    expect([...document.querySelectorAll("[data-undo-warnings] li")].map((found) => found.textContent)).toEqual([
      "Carry, Undo or rollback x was finished over an edit made since to y.",
      `These files were changed after the Undo began and were overwritten by it: ${DOSSIER}/evidence.md.`,
      `Undone, but these files are still to be placed: ${CHAPTER}. The next carry, Undo or rollback on these drafts, or the next webapp start, places them.`,
    ]);
  });

  it("names an unfinished carry even when no record is left", async () => {
    server({ [LIST]: [{ body: { draft: CHAPTER, carries: [], unfinished: ["20261214-101500-ab12"] } }] });
    await panel();
    expect(document.querySelector("[data-carries-unfinished]")).not.toBeNull();
    expect(document.querySelector("[data-carries-empty]")).not.toBeNull();
  });
});
