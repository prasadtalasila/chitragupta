import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { h } from "vue";

import * as rendered from "@/api/rendered";
import OutputViewer from "@/outputs/OutputViewer.vue";

import { fire, opened, overlay, part, pass, press, preview, reason } from "./cite-preview-dom";
import { begin, CHAPTER, chipAt, end, matched, shownIn, sized, SURVEY } from "./cite-views-dom";
import { mountWithApp } from "./helpers";
import { FOLDER, renderedFile } from "./rendered-data";
import { chip as filter, click } from "./sources-dom";

vi.mock("@/api/sources", () => ({ getSources: vi.fn(), recheckSources: vi.fn(), runSupport: vi.fn(), acceptSources: vi.fn(), unacceptSources: vi.fn() }));

beforeEach(() => begin());
afterEach(end);

async function rest(target: HTMLElement): Promise<void> {
  fire(target, "pointerover");
  await pass(350);
}

describe("a citekey in Read view", () => {
  it.each([
    ["Markdown", SURVEY, [14, 26]],
    ["TeX", CHAPTER, [4, 16]],
  ])("previews its own sentence's passage and opens it there, in %s, with the cards hidden", async (_kind, draft, [line, column]) => {
    begin(draft);
    await shownIn("read", draft);
    const second = chipAt(line!, column!);
    expect(document.querySelector('[data-read-side] [aria-label="Cards"]')).toBeNull();
    expect(document.querySelector("[data-read]")!.hasAttribute("data-cites")).toBe(true);
    await rest(second);
    expect([part("facts"), part("says")]).toEqual(["p. 2 · wording: supported", "Evidence for citation 1."]);
    fire(second, "click", { shiftKey: true });
    expect(await matched()).toContain("Evidence for citation 1.");
    expect(preview()).toBeNull();
  });

  it("opens from a focused citekey with Enter, and gives it the focus back", async () => {
    await shownIn("read");
    const key = chipAt(10, 38).querySelector("button")!;
    key.focus();
    press("Enter");
    expect(await matched()).toContain("Evidence for citation 0.");
    press("Escape");
    await pass(1000);
    expect([overlay(), preview(), document.activeElement]).toEqual([null, null, key]);
  });

  it("opens on a screen reader's activation, a click no pointer made, and not on a plain or a modified one", async () => {
    await shownIn("read");
    const key = chipAt(14, 26).querySelector("button")!;
    for (const init of [{ detail: 1 }, { ctrlKey: true }]) expect(fire(key, "click", init).defaultPrevented).toBe(false);
    await pass(0);
    expect(overlay()).toBeNull();
    expect(fire(document.querySelector("[data-read] h1")!, "click").defaultPrevented).toBe(false);
    expect(fire(key, "click").defaultPrevented).toBe(true);
    expect(await matched()).toContain("Evidence for citation 1.");
  });

  it("answers with every filter set to hide its card", async () => {
    await shownIn("read");
    await click(document.querySelector<HTMLElement>("[data-cards-hide]")!);
    expect(document.querySelectorAll("[data-source-card]").length).toBeGreaterThan(0);
    await filter("weak");
    expect(document.querySelectorAll("[data-source-card]")).toHaveLength(0);
    await rest(chipAt(14, 26));
    expect(part("says")).toBe("Evidence for citation 1.");
  });

  it("shows no passage, and opens the paper at its start, while its cards are of other text", async () => {
    await shownIn("read", SURVEY, { fingerprint: "a".repeat(64) });
    await rest(chipAt(14, 26));
    expect([part("says"), part("facts")]).toEqual(["the shown text is out of date · reloading…", null]);
    fire(chipAt(14, 26), "click", { shiftKey: true });
    await opened();
    expect(reason()).toBe("Not checked yet. Showing the paper from its start.");
    expect(overlay()!.querySelector("[data-matched]")).toBeNull();
  });

  it("closes its preview when the view goes out of sight, and not when it only changes size", async () => {
    await shownIn("read");
    const root = "[data-read-side] > div";
    await rest(chipAt(14, 26));
    await sized(root, 700);
    expect(preview()).not.toBeNull();
    await sized(root, 0);
    expect(preview()).toBeNull();
  });

  it("previews nothing in a dossier file", async () => {
    await shownIn("read", SURVEY, {}, { name: "scope.md" });
    const chip = document.querySelector<HTMLElement>("[data-read-side] .draft-cite")!;
    expect(document.querySelector("[data-read]")!.hasAttribute("data-cites")).toBe(false);
    await rest(chip);
    fire(chip, "click", { shiftKey: true });
    await pass(0);
    expect([preview(), overlay(), chip.querySelector(".draft-cite-tip") !== null]).toEqual([null, null, true]);
  });

  it("previews nothing in a rendered file", async () => {
    vi.spyOn(rendered, "getRenderedMarkdown").mockResolvedValue({ path: `${FOLDER}/survey.md`, text: SURVEY.text });
    await mountWithApp({ render: () => h(OutputViewer, { file: renderedFile("md"), folder: FOLDER, draft: SURVEY.draft }) });
    await vi.waitFor(() => expect(document.querySelector(".draft-cite")).not.toBeNull());
    const chip = document.querySelector<HTMLElement>(".draft-cite")!;
    await rest(chip);
    fire(chip, "click", { shiftKey: true });
    await pass(0);
    expect([preview(), overlay(), chip.querySelector(".draft-cite-tip") !== null]).toEqual([null, null, true]);
  });
});
