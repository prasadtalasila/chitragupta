import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { h, ref } from "vue";

import MarkdownRead from "@/document/MarkdownRead.vue";
import { useLedgerTitlesStore } from "@/stores/ledgerTitles";

import { withToken } from "./agent-server";
import { answer, INTEROP, ledgerAnswer, OVERVIEW, ROWS } from "./corpus-data";
import { mountWithApp, unmountAll } from "./helpers";
import { settle } from "./landing-dom";

const TEXT = [
  "# Survey",
  "",
  "## 1. First",
  "",
  "brief: one, then [inner](#inner)",
  "",
  "picks:",
  `- \`${OVERVIEW}\`, p. 1: One.`,
  `- \`${INTEROP}\`, p. ?: Two.`,
  "",
  "### Inner",
  "",
  "claim: deep",
  "",
  "## 2. Second",
  "",
  "claim: two",
  "picks:",
  `- \`${INTEROP}\`, p. 2: Three.`,
  "",
  "## 3. Bare",
].join("\n");

beforeEach(() => {
  withToken();
  vi.stubGlobal("fetch", vi.fn((path: string) => answer(ledgerAnswer(path, { rows: ROWS.filter((found) => found.citekey !== INTEROP) }))));
});
afterEach(unmountAll);

async function read(text = TEXT, outline = true) {
  const edit = vi.fn();
  const exposed = ref<InstanceType<typeof MarkdownRead> | null>(null);
  const shown = ref(text);
  await mountWithApp({ setup: () => () => h(MarkdownRead, { draft: "content/drafts/survey.md", text: shown.value, unknown: [], outline, onEdit: edit, ref: exposed }) });
  await vi.waitFor(() => expect(useLedgerTitlesStore().keys).not.toBeNull());
  await settle();
  return { edit, exposed, shown };
}

function block(line: number): HTMLElement {
  return document.querySelector<HTMLElement>(`[data-read] > [data-line="${line}"]`)!;
}

function toggle(line: number): HTMLButtonElement {
  return block(line).querySelector<HTMLButtonElement>("[data-fold]")!;
}

describe("an outline in Read", () => {
  it("shows its picks as a count with those the ledger lacks, and the picks on a click", async () => {
    const { edit } = await read();
    expect(toggle(7).textContent).toBe("picks: 2 · 1 not parsed in your corpus ▸");
    expect(toggle(7).getAttribute("aria-expanded")).toBe("false");
    expect(block(8).hidden).toBe(true);
    toggle(7).click();
    expect(toggle(7).textContent).toBe("picks: 2 · 1 not parsed in your corpus ▾");
    expect(toggle(7).getAttribute("aria-expanded")).toBe("true");
    expect(block(8).hidden).toBe(false);
    expect(block(7).tabIndex).toBe(0);
    expect(block(8).querySelectorAll("[data-absent]")).toHaveLength(1);
    expect(block(8).querySelector('[data-line="9"]')!.textContent).toContain(`${INTEROP}Not a parsed paper in your corpus, p. ?`);
    toggle(7).dispatchEvent(new MouseEvent("dblclick", { bubbles: true }));
    expect(edit).not.toHaveBeenCalled();
  });

  it("counts a pick whose row the core says no draft may cite, parsed or not, as one the ledger lacks", async () => {
    const rows = ROWS.map((found) => (found.citekey === OVERVIEW ? { ...found, status: "parsed", citable: false } : found));
    vi.stubGlobal("fetch", vi.fn((path: string) => answer(ledgerAnswer(path, { rows }))));
    await read();
    expect(toggle(7).textContent).toBe("picks: 2 · 2 not parsed in your corpus ▸");
    expect(useLedgerTitlesStore().titles[OVERVIEW]).toBe(ROWS.find((found) => found.citekey === OVERVIEW)!.title);
  });

  it("folds a whole section from its heading, and passes over what is folded by arrow", async () => {
    await read();
    toggle(3).click();
    expect([5, 7, 8, 11, 13].map((line) => block(line).hidden)).toEqual([true, true, true, true, true]);
    expect(block(15).hidden).toBe(false);
    block(3).focus();
    block(3).dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowDown", bubbles: true }));
    expect(document.activeElement).toBe(block(15));
    toggle(3).click();
    expect(block(5).hidden).toBe(false);
    expect(block(8).hidden).toBe(true);
    expect(toggle(21)).toBeNull();
  });

  it("keeps focus on the button pressed", async () => {
    await read();
    for (const line of [7, 3]) {
      toggle(line).focus();
      const pressed = document.activeElement;
      toggle(line).click();
      expect(document.activeElement).toBe(pressed);
      expect(toggle(line)).toBe(pressed);
    }
  });

  it("leaves open a list whose label is drawn as part of the text above it, and still labels its picks", async () => {
    await read();
    expect(toggle(17)).toBeNull();
    expect(block(19).hidden).toBe(false);
    expect(block(19).querySelector("[data-absent]")).not.toBeNull();
  });

  it("opens the folds over a line or a heading gone to", async () => {
    const { exposed } = await read();
    exposed.value!.target(9, INTEROP);
    expect(block(8).hidden).toBe(false);
    toggle(3).click();
    toggle(7).click();
    expect(block(5).hidden).toBe(true);
    exposed.value!.target(13, "deep");
    expect(block(13).hidden).toBe(false);
    exposed.value!.target(15, "Second");
    document.querySelector<HTMLAnchorElement>('[data-read] a[href="#inner"]')!.click();
    expect(block(11).hidden).toBe(false);
  });

  it("keeps an opened list open over a redraw, and drops the button of one that is gone", async () => {
    const { shown } = await read();
    toggle(7).click();
    shown.value = `${TEXT}\n\nbrief: more\n`;
    await settle();
    expect(block(8).hidden).toBe(false);
    expect(toggle(21).textContent).toBe("▾");
    shown.value = "# Survey\n\n## 1. First\n\nbrief: one, then [inner](#inner)\n\npicks:\n";
    await settle();
    expect(block(7).textContent).toBe("picks:");
    shown.value = "# Survey\n\n## 1. First\n";
    await settle();
    expect(block(3).textContent).toBe("1. First");
  });

  it("folds nothing in another file", async () => {
    await read(TEXT, false);
    expect(document.querySelector("[data-fold], [data-absent]")).toBeNull();
  });
});
