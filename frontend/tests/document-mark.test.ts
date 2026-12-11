import { readFileSync } from "node:fs";
import path from "node:path";

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { h, ref } from "vue";

import MarkdownRead from "@/document/MarkdownRead.vue";
import { scrollViewTo } from "@/editor/codemirror";
import { names } from "@/document/focus";
import { citedLines } from "@/document/tex";
import TexRead from "@/document/TexRead.vue";

import { withToken } from "./agent-server";
import { answer, FACTORY, ledgerAnswer, OVERVIEW, SYNC } from "./corpus-data";
import { mountWithApp, unmountAll } from "./helpers";
import { settle } from "./landing-dom";

vi.mock("@/editor/codemirror", async (original) => ({ ...(await original<typeof import("@/editor/codemirror")>()), scrollViewTo: vi.fn() }));

const DRAFT = "content/drafts/dt-overview/survey.md";
const RECT = { x: 0, y: 0, top: 0, left: 0, right: 0, bottom: 0, width: 0, height: 0, toJSON: () => ({}) };
Range.prototype.getClientRects = () => [] as unknown as DOMRectList;
Range.prototype.getBoundingClientRect = () => RECT as DOMRect;
const TRUST = readFileSync(path.resolve(__dirname, "../../docs/examples/sample-project/content/drafts/dt-overview/trust-chapter.tex"), "utf8");
const SOURCE = [
  "# Twins",
  "",
  `One [@${SYNC}; @${OVERVIEW}].`,
  "",
  `Two [@${OVERVIEW}].`,
  "",
  `| Paper | Note |`,
  `| --- | --- |`,
  `| [@${SYNC}] | first |`,
  `| other | second |`,
  "",
  `Mentions ${SYNC} in words.`,
].join("\n");

beforeEach(() => {
  withToken();
  vi.stubGlobal("fetch", vi.fn((path: string) => answer(ledgerAnswer(path))));
});
afterEach(() => {
  unmountAll();
  vi.restoreAllMocks();
});

type Props = { marked?: string; only?: string; onMatched?: (count: number) => void };

async function markdown(props: Props = {}, text = SOURCE) {
  const exposed = ref<InstanceType<typeof MarkdownRead> | null>(null);
  const shown = ref(text);
  const only = ref(props.only);
  await mountWithApp({ setup: () => () => h(MarkdownRead, { draft: DRAFT, text: shown.value, unknown: [], marked: props.marked, only: only.value, onMatched: props.onMatched, ref: exposed }) });
  await settle();
  return { exposed, shown, only, root: document.querySelector<HTMLElement>("[data-read]")! };
}

function lineOf(root: HTMLElement, selector: string): string[] {
  return [...root.querySelectorAll<HTMLElement>(selector)].map((found) => found.dataset.line ?? found.closest<HTMLElement>("[data-line]")!.dataset.line!);
}

describe("names", () => {
  it("finds the key with the punctuation around it, and only that key", () => {
    for (const text of [`[@${SYNC}].`, `(@${SYNC}).`, `\`${SYNC}\`: no text`, `${SYNC}: a claim`, `${SYNC}, then`, `- ${SYNC}`, `ends ${SYNC}.`]) expect(names(text, SYNC)).toBe(true);
    for (const text of [`[@${FACTORY}; @${OVERVIEW}].`, `${FACTORY}: ${OVERVIEW}.`, ""]) expect(names(text, SYNC)).toBe(false);
    expect(names(`[@${FACTORY}; @${SYNC}]`, FACTORY)).toBe(true);
  });
});

describe("MarkdownRead at a citekey", () => {
  it("marks every chip of the key and no other, and says the blocks that cite it", async () => {
    const { exposed, root } = await markdown({ marked: SYNC });
    expect([...root.querySelectorAll<HTMLElement>("[data-marked]")].map((found) => found.dataset.citekey)).toEqual([SYNC, SYNC]);
    expect(root.querySelectorAll(".draft-cite")).toHaveLength(4);
    expect(exposed.value!.citedLines(SYNC)).toEqual([3, 7]);
    expect(exposed.value!.citedLines(OVERVIEW)).toEqual([3, 5]);
    expect(exposed.value!.citedLines("sample_std_interop_2021")).toEqual([]);
  });

  it("scrolls to and focuses the element with the line, marking it, and keeps the mark across a redraw", async () => {
    const { exposed, root, shown } = await markdown({ marked: SYNC });
    vi.spyOn(root, "getBoundingClientRect").mockReturnValue({ ...RECT, top: 100 } as DOMRect);
    const row = root.querySelector<HTMLElement>('tr[data-line="9"]')!;
    vi.spyOn(row, "getBoundingClientRect").mockReturnValue({ ...RECT, top: 400 } as DOMRect);
    exposed.value!.target(9, SYNC);
    expect(root.scrollTop).toBe(300);
    expect(lineOf(root, "[data-target]")).toEqual(["9"]);
    expect(row.tagName).toBe("TR");
    expect(document.activeElement).toBe(row);
    exposed.value!.target(5, SYNC);
    expect(lineOf(root, "[data-target]")).toEqual(["5"]);
    shown.value = `${SOURCE}\n\nMore.`;
    await settle();
    expect(lineOf(root, "[data-target]")).toEqual(["5"]);
  });

  it("finds the first block naming the key without a line, the block before a line with none, and nothing when nothing names it", async () => {
    const { exposed, root } = await markdown({}, `# Log\n\n- a query\n  - hit ${FACTORY}\n  - hit ${SYNC} (0.9)\n\nMore ${SYNC}.`);
    exposed.value!.target(null, SYNC);
    expect(root.querySelector("[data-target]")?.textContent).toBe(`hit ${SYNC} (0.9)`);
    exposed.value!.target(2, SYNC);
    expect(lineOf(root, "[data-target]")).toEqual(["1"]);
    exposed.value!.target(null, "sample_std_interop_2021");
    expect(root.querySelector("[data-target]")).toBeNull();
    exposed.value!.target(0, SYNC);
    expect(root.querySelector("[data-target]")).toBeNull();
  });

  it("keeps only the entries naming a key, headings kept, and shows every entry again without it", async () => {
    const matched = vi.fn();
    const { only, root } = await markdown({ only: SYNC, onMatched: matched });
    const hidden = (selector: string) => [...root.querySelectorAll<HTMLElement>(selector)].map((found) => found.hidden);
    expect(hidden("p")).toEqual([false, true, false]);
    expect(hidden("tbody tr")).toEqual([false, true]);
    expect(hidden("thead tr")).toEqual([false]);
    expect(hidden("h1")).toEqual([false]);
    expect(matched).toHaveBeenLastCalledWith(3);
    only.value = undefined;
    await settle();
    expect(root.querySelectorAll("[hidden]")).toHaveLength(0);
    only.value = "sample_std_interop_2021";
    await settle();
    expect(matched).toHaveBeenLastCalledWith(0);
  });

  it("counts a list item by its own text and leaves its lead paragraph to it", async () => {
    const matched = vi.fn();
    const { root } = await markdown({ only: SYNC, onMatched: matched }, `# R\n\n- one ${SYNC}\n\n  said here\n- two\n- ${FACTORY}`);
    expect([...root.querySelectorAll<HTMLElement>("li")].map((found) => found.hidden)).toEqual([false, true, true]);
    expect([...root.querySelectorAll<HTMLElement>("li > p")].every((found) => !found.hidden)).toBe(true);
    expect(matched).toHaveBeenLastCalledWith(1);
  });
});

describe("TexRead at a citekey", () => {
  it("reads the lines whose citation names the key", () => {
    const expected = TRUST.split("\n").flatMap((line, index) => (new RegExp(`\\\\cite[pt]?\\{[^}]*\\b${SYNC}\\b`).test(line) ? [index + 1] : []));
    expect(expected.length).toBeGreaterThan(0);
    expect(citedLines(TRUST, SYNC)).toEqual(expected);
    expect(citedLines("\\citep{a, b}\n\\citet[p. 2]{b}\n\\citep{b}", "b")).toEqual([1, 2, 3]);
    expect(citedLines("\\citep{a}", "b")).toEqual([]);
  });

  it("marks the key's chips and scrolls to the line, or to its first citation", async () => {
    const text = `\\section{Trust}\nA twin \\citep{${SYNC}, ${OVERVIEW}}.\n\nAgain \\citet{${SYNC}}.`;
    const exposed = ref<InstanceType<typeof TexRead> | null>(null);
    await mountWithApp({ setup: () => () => h(TexRead, { text, unknown: [], marked: SYNC, ref: exposed }) });
    await settle();
    const root = document.querySelector<HTMLElement>("[data-tex-read]")!;
    expect([...root.querySelectorAll<HTMLElement>("[data-marked]")].map((found) => found.dataset.citekey)).toEqual([SYNC, SYNC]);
    expect(root.querySelectorAll(".draft-cite")).toHaveLength(3);
    expect(exposed.value!.citedLines(SYNC)).toEqual([2, 4]);
    exposed.value!.target(3, SYNC);
    exposed.value!.target(null, SYNC);
    exposed.value!.target(null, "sample_std_interop_2021");
    expect(vi.mocked(scrollViewTo).mock.calls.map(([, line]) => line)).toEqual([3, 2, 1]);
  });
});
