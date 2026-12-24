import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { CitedSentence } from "@/api/generated/review/sources";

import { fire, opened, overlay, part, pass, preview, reason } from "./cite-preview-dom";
import { answering, begin, cardAt, CHAPTER, chipAt, editor, end, matched, saveNow, shownIn, sized, SURVEY } from "./cite-views-dom";
import { cited, mouse } from "./cited-grid";
import { SYNC } from "./corpus-data";
import { SAVED } from "./sources-data";

vi.mock("@/api/sources", () => ({ getSources: vi.fn(), recheckSources: vi.fn(), runSupport: vi.fn(), acceptSources: vi.fn(), unacceptSources: vi.fn() }));

beforeEach(() => begin());
afterEach(end);

const FIRST = "both ways [@sample_dt_overview_2024";
const SECOND = "shadows [@sample_dt_overview_2024";
const INTO = SECOND.length - 1;

describe("a citekey in Edit view", () => {
  it("previews its own sentence's passage and opens it there", async () => {
    await shownIn("edit");
    const { view, on } = editor();
    mouse(view, "mousemove", on(SECOND, INTO));
    expect(view.dom.hasAttribute("data-over-cite")).toBe(true);
    await pass(350);
    expect([part("facts"), part("says"), part("hint")]).toEqual(["p. 2 · wording: supported", "Evidence for citation 1.", "Shift+click"]);
    mouse(view, "mousedown", on(SECOND, INTO), { shiftKey: true });
    expect(await matched()).toContain("Evidence for citation 1.");
    expect(preview()).toBeNull();
    mouse(view, "mouseleave", [0, 0]);
    expect(view.dom.hasAttribute("data-over-cite")).toBe(false);
  });

  it("opens a LaTeX draft's second sentence at its passage", async () => {
    begin(CHAPTER);
    await shownIn("edit", CHAPTER);
    const { view, on } = editor();
    mouse(view, "mousedown", on(`by hours \\citep{${SYNC}}`, 20), { shiftKey: true });
    expect(await matched()).toContain("Evidence for citation 1.");
  });

  it("keeps a citekey's passage under a line typed above it", async () => {
    await shownIn("edit");
    const { view, on, insert } = editor();
    insert(0, "A new line.\n\n");
    mouse(view, "mousemove", on(SECOND, INTO));
    await pass(350);
    expect(part("says")).toBe("Evidence for citation 1.");
  });

  it("asks for a save before a new citekey is checked, and shows its passage after the check", async () => {
    await shownIn("edit");
    const typed = `Twins drift [@${SYNC}].`;
    const page = editor();
    page.insert(0, `${typed}\n\n`);
    mouse(page.view, "mousemove", page.on(`@${SYNC}`));
    await pass(350);
    expect(part("says")).toBe("Not checked yet: save to check this citation.");
    const [sentence] = cited(typed, [`@${SYNC}`, SYNC, "new"]) as [CitedSentence];
    const card = cardAt(40, { span: { from_line: 1, from_col: 0, to_line: 1, to_col: typed.length }, citekey: SYNC, key: "new", line: 1 });
    answering({ ...SURVEY, sentences: [sentence], cards: [card] }, { fingerprint: SAVED });
    saveNow();
    await pass(0);
    await pass(0);
    expect(preview()).toBeNull();
    mouse(page.view, "mouseleave", [0, 0]);
    mouse(page.view, "mousemove", page.on(`@${SYNC}`));
    await pass(350);
    expect(part("says")).toBe("Evidence for citation 40.");
  });

  it("never places sentences read from other text than it holds", async () => {
    await shownIn("edit", SURVEY, { fingerprint: "a".repeat(64) });
    const { view, on, insert } = editor();
    mouse(view, "mousemove", on(SECOND, INTO));
    await pass(350);
    expect(preview()).toBeNull();
    insert(0, `Twins drift [@${SYNC}].\n\n`);
    mouse(view, "mousedown", on(`@${SYNC}`), { shiftKey: true });
    await opened();
    expect(reason()).toBe("Not checked yet: save to check this citation. Showing the paper from its start.");
  });

  it("closes its preview when the view goes out of sight", async () => {
    await shownIn("edit");
    const { view, on } = editor();
    mouse(view, "mousemove", on(FIRST, INTO));
    await pass(350);
    expect(preview()).not.toBeNull();
    await sized("[data-editor]", 0);
    expect(preview()).toBeNull();
  });

  it("previews and opens nothing in a dossier file", async () => {
    await shownIn("edit", SURVEY, {}, { name: "scope.md" });
    const { view, on, insert } = editor();
    insert(0, `New [@${SYNC}].\n\n`);
    mouse(view, "mousemove", on(`@${SYNC}`));
    mouse(view, "mousedown", on(`@${SYNC}`), { shiftKey: true });
    await pass(1000);
    expect([preview(), overlay()]).toEqual([null, null]);
  });
});

describe("a citekey side by side", () => {
  it("is previewed and opened once, whichever side it is in", async () => {
    await shownIn("split");
    const once = () => [document.querySelectorAll("[data-cite-preview]").length, document.querySelectorAll("[data-source-overlay]").length];
    fire(chipAt(14, 26), "pointerover");
    await pass(350);
    expect(once()).toEqual([1, 0]);
    fire(chipAt(14, 26), "click", { shiftKey: true });
    expect(await matched()).toContain("Evidence for citation 1.");
    expect(once()).toEqual([0, 1]);
    document.activeElement!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    await pass(0);
    const { view, on } = editor();
    mouse(view, "mousedown", on(FIRST, FIRST.length - 1), { shiftKey: true });
    expect(await matched()).toContain("Evidence for citation 0.");
    expect(once()).toEqual([0, 1]);
  });
});
