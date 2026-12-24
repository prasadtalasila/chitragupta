import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { getSources } from "@/api/sources";
import { bufferKey, buffers } from "@/editor/buffers";
import { useConfirmStore } from "@/stores/confirm";

import { answer } from "./corpus-data";
import { settle } from "./landing-dom";
import { BARE, DRAFT, LOOP, NOTHING_LEFT, PICK, SYNC, TEXT } from "./skeleton-data";
import { card, CONFIRM, doc, dropped, problem, serveDrop, shown } from "./skeleton-dom";
import { sources } from "./sources-data";
import { button, click, disk, setUp, tearDown, text, view } from "./sources-dom";

vi.mock("@/api/sources", () => ({ getSources: vi.fn(), recheckSources: vi.fn(), runSupport: vi.fn(), acceptSources: vi.fn(), unacceptSources: vi.fn() }));
vi.mock("@/api/skeleton", async (original) => ({ ...(await original<typeof import("@/api/skeleton")>()), getPoints: vi.fn(), settlePoint: vi.fn() }));

describe("a pick no point uses", () => {
  beforeEach(() => {
    setUp();
    disk.text = TEXT;
    vi.mocked(getSources).mockResolvedValue({ ...sources(), cards: [] });
  });
  afterEach(tearDown);

  it("starts a point that cites the pick, the cursor where its words go", async () => {
    await shown();
    await click(card("pick").querySelector<HTMLElement>("[data-add-point]")!);
    expect(doc()).toContain(`**Point:** \n“${LOOP}” [@${SYNC}, p. 1].`);
    const { head } = view().state.selection.main;
    expect(view().state.doc.lineAt(head).text).toBe("**Point:** ");
    expect(view().state.doc.lineAt(head).to).toBe(head);
  });

  it("adds no point where the line is gone from the open text", async () => {
    await shown({ entries: [{ ...PICK, text: "Other words" }, BARE], uncertain: [] });
    await click(card("pick").querySelector<HTMLElement>("[data-add-point]")!);
    expect(doc()).toBe(TEXT);
    await click(card("pick").querySelector<HTMLElement>("[data-drop-both]")!);
    expect(document.querySelector("[data-drop-pick]")).toBeNull();
  });

  it("offers only the line itself where no pick of the outline matches it", async () => {
    await shown({ unused_picks: [{ line: 14, citekey: null, page: null, words: "", heading: null, digest: null }] });
    expect(text(card("pick"))).toContain("only the line can go");
    expect(card("pick").querySelector("[data-add-point]")).toBeNull();
    await click(card("pick").querySelector<HTMLElement>("[data-drop]")!);
    expect(doc()).not.toContain("Unused pick");
  });

  it("shows both lines before a pick goes from both files, and says what can be pruned", async () => {
    await shown();
    serveDrop(() => answer(CONFIRM), () => answer(dropped({ prunable: true })));
    await click(card("pick").querySelector<HTMLElement>("[data-drop-both]")!);
    await vi.waitFor(() => expect(document.querySelector("[data-outline-line]")?.textContent).toBe(CONFIRM.details[0]));
    expect(document.querySelector("[data-skeleton-line]")!.textContent).toBe(`Unused pick: ${PICK.text}`);
    expect(text(document.querySelector("[data-drop-pick]"))).toContain("outline.md changes now.");
    await click(document.querySelector<HTMLElement>("[data-drop-go]")!);
    await vi.waitFor(() => expect(doc()).not.toContain("Unused pick"));
    await settle();
    expect(document.querySelector("[data-drop-pick]")).toBeNull();
    expect(document.querySelector("[data-skeleton-note]")!.textContent).toContain(`Nothing cites ${SYNC} now`);
    expect(card("pick")).toBeNull();
  });

  it("says nothing of pruning while the paper is still used", async () => {
    await shown({ unused_picks: [{ line: 14, citekey: SYNC, page: null, words: LOOP, heading: "How old", digest: "0123456789ab" }] });
    expect(text(card("pick"))).toContain(`Pick not used · ${SYNC}“`);
    serveDrop(() => answer(CONFIRM));
    await click(card("pick").querySelector<HTMLElement>("[data-drop-both]")!);
    await vi.waitFor(() => expect(document.querySelector("[data-drop-go]:not([disabled])")).not.toBeNull());
    await click(document.querySelector<HTMLElement>("[data-drop-go]")!);
    await vi.waitFor(() => expect(document.querySelector("[data-drop-pick]")).toBeNull());
    expect(document.querySelector("[data-skeleton-note]")).toBeNull();
  });

  it("keeps the line when the drop is cancelled or refused", async () => {
    await shown();
    const refusal = { refusal: { reason: "conflict", message: "This changed after you confirmed it.", exit_code: 1 } };
    serveDrop(() => answer(CONFIRM), () => answer(refusal, 409));
    await click(card("pick").querySelector<HTMLElement>("[data-drop-both]")!);
    await vi.waitFor(() => expect(document.querySelector("[data-drop-go]:not([disabled])")).not.toBeNull());
    await click(document.querySelector<HTMLElement>("[data-drop-go]")!);
    await vi.waitFor(() => expect(document.querySelector('[data-drop-pick] [role="alert"]')?.textContent).toBe("This changed after you confirmed it."));
    await click(button(document.querySelector("[data-drop-pick]")!, "Cancel"));
    expect(document.querySelector("[data-drop-pick]")).toBeNull();
    expect(doc()).toBe(TEXT);
    serveDrop(() => answer(refusal, 404));
    await click(card("pick").querySelector<HTMLElement>("[data-drop-both]")!);
    await vi.waitFor(() => expect(document.querySelector('[data-drop-pick] [role="alert"]')).not.toBeNull());
    expect(document.querySelector<HTMLButtonElement>("[data-drop-go]")!.disabled).toBe(true);
  });

  it("stays open while the drop is being written", async () => {
    await shown();
    let done!: () => void;
    serveDrop(() => answer(CONFIRM), () => new Promise((resolve) => (done = () => resolve(answer(dropped())))));
    await click(card("pick").querySelector<HTMLElement>("[data-drop-both]")!);
    await vi.waitFor(() => expect(document.querySelector("[data-drop-go]:not([disabled])")).not.toBeNull());
    await click(document.querySelector<HTMLElement>("[data-drop-go]")!);
    await click(button(document.querySelector("[data-drop-pick]")!, "Cancel"));
    expect(document.querySelector("[data-drop-pick]")).not.toBeNull();
    await vi.waitFor(() => expect(done).toBeDefined());
    done();
    await vi.waitFor(() => expect(document.querySelector("[data-drop-pick]")).toBeNull());
  });

  it("writes to outline.md from no card while the outline has unsaved edits", async () => {
    await shown();
    buffers.set(bufferKey(DRAFT, "outline.md"), { text: "x", expect: "e" });
    await click(card("pick").querySelector<HTMLElement>("[data-drop-both]")!);
    expect(problem()).toBe("Save or discard the outline first.");
    await click(card("heading").querySelector<HTMLElement>("[data-use-drafts]")!);
    expect(useConfirmStore().pending).toBeNull();
  });

  it("cites in LaTeX in a thesis chapter", async () => {
    const tex = "content/drafts/chapter.tex";
    disk.text = `\\section{How old}\n\n\\textbf{Unused pick:} ${SYNC}, p. 1: ${LOOP}\n`;
    const entry = { ...PICK, line: 3, last: 3, text: `${SYNC}, p. 1: ${LOOP}` };
    await shown({ ...NOTHING_LEFT, genre: "thesis-chapter", entries: [entry], unused_picks: [{ line: 3, citekey: SYNC, page: 1, words: LOOP, heading: "How old", digest: null }] }, tex);
    await click(card("pick").querySelector<HTMLElement>("[data-add-point]")!);
    expect(doc()).toContain(`\\citep[p.~1]{${SYNC}}`);
  });
});
