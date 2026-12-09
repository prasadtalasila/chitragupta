import { EditorView } from "@codemirror/view";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { h, ref } from "vue";

import MarkdownRead from "@/document/MarkdownRead.vue";
import TexRead from "@/document/TexRead.vue";
import { createTexView } from "@/document/tex";
import { useLedgerTitlesStore } from "@/stores/ledgerTitles";

import { withToken } from "./agent-server";
import { answer, ledgerAnswer, OVERVIEW, SYNC } from "./corpus-data";
import { mountWithApp, unmountAll } from "./helpers";
import { settle } from "./landing-dom";

const DRAFT = "content/drafts/dt-overview/survey.md";
const PNG = new Uint8Array([0x89, 0x50, 0x4e, 0x47]);
const RECT = { x: 0, y: 0, top: 0, left: 0, right: 0, bottom: 0, width: 0, height: 0, toJSON: () => ({}) };
Range.prototype.getClientRects = () => [] as unknown as DOMRectList;
Range.prototype.getBoundingClientRect = () => RECT as DOMRect;

const SOURCE = [
  "# Twins",
  "",
  `A twin [@${OVERVIEW}; @${SYNC}] with $x^2$.`,
  "",
  "<!-- figure: figures/loop -->",
  "The loop.",
  "",
  "![A plot](figures/plot.png) ![Gone](figures/gone.png)",
].join("\n");

function blob(body: BlobPart, type: string) {
  return Promise.resolve({ ok: true, status: 200, blob: () => Promise.resolve(new Blob([body], { type })) });
}

function serve() {
  const fetcher = vi.fn((path: string) => {
    if (path.startsWith("/api/corpus/")) return answer(ledgerAnswer(path));
    if (path.includes("figures%2Floop.txt")) return blob("+--+", "text/plain");
    if (path.includes("figures%2Fplot.png")) return blob(PNG, "image/png");
    return answer({ refusal: { reason: "not_found", message: "No figure.", exit_code: 1 } }, 404);
  });
  vi.stubGlobal("fetch", fetcher);
  return fetcher;
}

beforeEach(withToken);
afterEach(() => {
  unmountAll();
  vi.restoreAllMocks();
});

async function markdown(text = SOURCE, unknown: string[] = []) {
  const edit = vi.fn();
  const scrolled = vi.fn();
  const exposed = ref<InstanceType<typeof MarkdownRead> | null>(null);
  const shown = ref(text);
  await mountWithApp({ setup: () => () => h(MarkdownRead, { draft: DRAFT, text: shown.value, unknown, onEdit: edit, onScrolled: scrolled, ref: exposed }) });
  await vi.waitFor(() => expect(document.querySelector("[data-read] img")).not.toBeNull());
  await settle();
  return { edit, scrolled, exposed, shown, root: document.querySelector<HTMLElement>("[data-read]")! };
}

describe("MarkdownRead", () => {
  it("draws the draft with chips titled from one ledger read, its figures through the route, and no style attribute", async () => {
    const fetcher = serve();
    const { root } = await markdown(SOURCE, [SYNC]);
    expect(root.querySelector("h1")?.textContent).toBe("Twins");
    expect(root.querySelector(`[data-citekey="${OVERVIEW}"] .draft-cite-tip`)?.textContent).toBe("Digital Twins: Definitions, Distinctions, and a Short Taxonomy");
    expect(root.querySelector(`[data-citekey="${SYNC}"]`)?.hasAttribute("data-unknown")).toBe(true);
    expect(root.querySelector("math")).not.toBeNull();
    expect(root.querySelector("figure pre")?.textContent).toBe("+--+");
    expect(root.querySelector("img")?.getAttribute("src")).toMatch(/^data:image\/png;base64,/);
    expect(root.textContent).toContain("Gone gone.png");
    expect(root.querySelector("[style]")).toBeNull();
    const asked = fetcher.mock.calls.map(([path]) => String(path));
    expect(asked.filter((path) => path.startsWith("/api/corpus/ledger"))).toEqual(["/api/corpus/ledger?list=true"]);
    expect(asked.filter((path) => path.startsWith("/api/draft/figure"))).toHaveLength(3);
    expect((fetcher.mock.calls[0] as unknown as [string, RequestInit])[1].headers).toMatchObject({ Authorization: "Bearer abc" });
  });

  it("asks for each figure once, however often it redraws", async () => {
    const fetcher = serve();
    const { shown } = await markdown();
    shown.value = `${SOURCE}\n\nMore.`;
    await settle();
    expect(fetcher.mock.calls.filter(([path]) => String(path).includes("plot.png"))).toHaveLength(1);
  });

  it("puts one block in the tab order, moves along them by arrow, and edits a block's line on Enter or a double-click", async () => {
    serve();
    const { edit, root } = await markdown();
    const blocks = [...root.querySelectorAll<HTMLElement>(":scope > [data-line]")];
    expect(blocks.map((found) => found.tabIndex)).toEqual([0, -1, -1, -1]);
    blocks[0]!.focus();
    blocks[0]!.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowDown", bubbles: true }));
    expect(document.activeElement).toBe(blocks[1]);
    expect(blocks.map((found) => found.tabIndex)).toEqual([-1, 0, -1, -1]);
    blocks[1]!.dispatchEvent(new KeyboardEvent("keydown", { key: "x", bubbles: true }));
    expect(document.activeElement).toBe(blocks[1]);
    blocks[1]!.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
    expect(edit).toHaveBeenLastCalledWith(3);
    root.querySelector("button")!.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
    expect(edit).toHaveBeenCalledTimes(1);
    root.querySelector("figure pre")!.dispatchEvent(new MouseEvent("dblclick", { bubbles: true }));
    expect(edit).toHaveBeenLastCalledWith(5);
    root.dispatchEvent(new MouseEvent("dblclick", { bubbles: true }));
    expect(edit).toHaveBeenCalledTimes(2);
  });

  it("says its top line and scrolls to a line's block, telling of each scroll", async () => {
    serve();
    const { exposed, root, scrolled } = await markdown();
    const blocks = [...root.querySelectorAll<HTMLElement>(":scope > [data-line]")];
    blocks.forEach((block, index) => {
      vi.spyOn(block, "getBoundingClientRect").mockReturnValue({ ...RECT, bottom: index * 10 } as DOMRect);
      vi.spyOn(block, "offsetTop", "get").mockReturnValue(index * 100);
    });
    expect(exposed.value!.topLine()).toBe(3);
    exposed.value!.scrollToLine(6);
    expect(root.scrollTop).toBe(200);
    exposed.value!.scrollToLine(0);
    expect(root.scrollTop).toBe(0);
    vi.spyOn(root, "getBoundingClientRect").mockReturnValue({ ...RECT, top: 1000 } as DOMRect);
    expect(exposed.value!.topLine()).toBe(1);
    root.dispatchEvent(new Event("scroll"));
    expect(scrolled).toHaveBeenCalledOnce();
  });
  it("scrolls to and focuses the heading an in-draft link names, leaving the route alone, and does nothing for one with no heading", async () => {
    serve();
    const text = `${SOURCE}\n\n## Methods {#how}\n\nSee [how](#how), [nowhere](#gone), [broken](#a%C3) and [Clés](#cl%C3%A9s), [q](#quoted).\n\n## Clés\n\n> ## Quoted`;
    const { root } = await markdown(text);
    const before = window.location.hash;
    const [how, gone, broken, cles, quoted] = [...root.querySelectorAll<HTMLAnchorElement>("p a")];
    const heading = root.querySelector<HTMLElement>("[data-anchor='how']")!;
    vi.spyOn(heading, "offsetTop", "get").mockReturnValue(400);
    const clicked = new MouseEvent("click", { bubbles: true, cancelable: true });
    how!.dispatchEvent(clicked);
    expect(clicked.defaultPrevented).toBe(true);
    expect(root.scrollTop).toBe(400);
    expect(document.activeElement).toBe(heading);
    expect(heading.tabIndex).toBe(0);
    expect([...root.querySelectorAll<HTMLElement>(":scope > [data-line]")].filter((found) => found.tabIndex === 0)).toEqual([heading]);
    for (const link of [gone!, broken!]) {
      const ignored = new MouseEvent("click", { bubbles: true, cancelable: true });
      link.dispatchEvent(ignored);
      expect(ignored.defaultPrevented).toBe(true);
      expect(document.activeElement).toBe(heading);
    }
    cles!.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true }));
    expect(document.activeElement).toBe(root.querySelector("[data-anchor='clés']"));
    quoted!.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true }));
    expect(document.activeElement).toBe(root.querySelector("blockquote h2"));
    expect(window.location.hash).toBe(before);
  });

  it("keeps the followed heading focused when the ledger's titles arrive after it", async () => {
    let release: () => void = () => undefined;
    const held = new Promise<void>((done) => (release = done));
    const served = serve();
    const fetcher = vi.fn(async (path: string) => {
      if (path.startsWith("/api/corpus/")) await held;
      return served(path);
    });
    vi.stubGlobal("fetch", fetcher);
    const text = `${SOURCE}\n\n## Methods {#how}\n\nSee [how](#how).`;
    const shown = ref(text);
    await mountWithApp({ setup: () => () => h(MarkdownRead, { draft: DRAFT, text: shown.value, unknown: [] }) });
    await vi.waitFor(() => expect(document.querySelector("[data-read] img")).not.toBeNull());
    const root = document.querySelector<HTMLElement>("[data-read]")!;
    root.querySelector<HTMLAnchorElement>("p a[href='#how']")!.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true }));
    expect(document.activeElement?.textContent).toBe("Methods");
    release();
    await vi.waitFor(() => expect(root.querySelector(`[data-citekey="${OVERVIEW}"] .draft-cite-tip`)?.textContent).toContain("Digital Twins"));
    await settle();
    const heading = root.querySelector<HTMLElement>("[data-anchor='how']")!;
    expect(document.activeElement).toBe(heading);
    expect([...root.querySelectorAll<HTMLElement>(":scope > [data-line]")].filter((found) => found.tabIndex === 0)).toEqual([heading]);
  });

  it("keeps a focused heading inside a block, or the block, across a redraw, and lets go of one whose line is gone", async () => {
    serve();
    const { root, shown } = await markdown(`${SOURCE}\n\nSee [q](#quoted).\n\n> ## Quoted\n\nLast.`);
    root.querySelector<HTMLAnchorElement>("p a[href='#quoted']")!.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true }));
    shown.value = `${shown.value}\n\nMore.`;
    await settle();
    expect(document.activeElement).toBe(root.querySelector("blockquote h2"));
    const last = [...root.querySelectorAll<HTMLElement>(":scope > [data-line]")].find((found) => found.textContent === "Last.")!;
    last.focus();
    shown.value = `${shown.value}\n\nMore again.`;
    await settle();
    expect(document.activeElement?.textContent).toBe("Last.");
    shown.value = "# Only";
    await settle();
    expect(document.activeElement).toBe(document.body);
    expect([...root.querySelectorAll<HTMLElement>(":scope > [data-line]")].map((found) => found.tabIndex)).toEqual([0]);
  });

  it("leaves an in-app route, an outside link and a click off any link to the browser", async () => {
    serve();
    const { root } = await markdown(`${SOURCE}\n\n[draft](#/draft/x.md) [out](https://example.org)`);
    const seen: boolean[] = [];
    const after = (event: Event) => {
      seen.push(event.defaultPrevented);
      event.preventDefault();
    };
    document.addEventListener("click", after);
    for (const target of [...root.querySelectorAll("p a"), root.querySelector("h1")!]) target.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true }));
    document.removeEventListener("click", after);
    expect(seen).toEqual([false, false, false]);
  });
});

describe("the ledger's titles", () => {
  it("reads once, keeps no title for a ledger with none, and reads again after a failure", async () => {
    const fetcher = vi.fn(() => Promise.reject(new TypeError("network")));
    vi.stubGlobal("fetch", fetcher);
    await mountWithApp({ render: () => null });
    const ledger = useLedgerTitlesStore();
    await ledger.load();
    expect(ledger.asked).toBe(false);
    fetcher.mockImplementation(() => answer(ledgerAnswer("/api/corpus/ledger", { absent: true })) as never);
    await ledger.load();
    await ledger.load();
    expect(ledger.titles).toEqual({});
    expect(ledger.keys).toEqual(new Set());
    expect(fetcher).toHaveBeenCalledTimes(2);
  });
});

const TEX = ["\\section{Twins}", `A twin \\citep{${OVERVIEW}, ${SYNC}} and \\citet[p.~3]{${OVERVIEW}}.`, "Inline $x^2$ and \\$5.", "\\[ a = b \\]", "\\begin{equation}", "c = d", "\\end{equation}", "$$e$$ \\subsection*{Two}"].join("\n");

describe("the TeX view", () => {
  afterEach(() => (document.body.innerHTML = ""));

  it("draws headings, math and citation chips in the read-only source, under the page's nonce", () => {
    const parent = document.body.appendChild(document.createElement("div"));
    const view = createTexView(parent, TEX, { titles: { [OVERVIEW]: "Digital Twins" }, unknown: new Set(), figures: {} }, "n0nce");
    expect(parent.querySelector(".cm-content")?.getAttribute("contenteditable")).toBe("false");
    expect(parent.querySelector(".cm-content")?.getAttribute("tabindex")).toBe("0");
    expect(parent.querySelectorAll(".draft-tex-heading")).toHaveLength(1);
    expect(parent.querySelectorAll("math")).toHaveLength(4);
    expect(parent.querySelectorAll("div.draft-math")).toHaveLength(3);
    expect([...parent.querySelectorAll<HTMLElement>(".draft-cite")].map((found) => found.dataset.citekey)).toEqual([OVERVIEW, SYNC, OVERVIEW]);
    expect(parent.querySelector(".draft-cite-tip")?.textContent).toBe("Digital Twins");
    expect(parent.querySelector("[style*='color']")).toBeNull();
    view.setContext({ titles: {}, unknown: new Set([SYNC]), figures: {} });
    expect(parent.querySelector(`[data-citekey="${SYNC}"]`)?.hasAttribute("data-unknown")).toBe(true);
    expect([...document.querySelectorAll("style")].some((found) => found.nonce === "n0nce" || found.getAttribute("nonce") === "n0nce")).toBe(true);
    view.destroy();
  });

  it("says the line at a point, the top line, and scrolls to a line", () => {
    const parent = document.body.appendChild(document.createElement("div"));
    const view = createTexView(parent, TEX, { titles: {}, unknown: new Set(), figures: {} }, undefined);
    const at = vi.spyOn(EditorView.prototype, "posAtCoords").mockReturnValueOnce(null).mockReturnValueOnce(TEX.indexOf("Inline"));
    expect(view.lineAt(1, 1)).toBeNull();
    expect(view.lineAt(1, 1)).toBe(3);
    at.mockRestore();
    expect(view.topLine()).toBe(1);
    view.scrollToLine(99);
    expect(view.scroller).toBe(parent.querySelector(".cm-scroller"));
    view.destroy();
  });
});

async function texRead(text = TEX) {
  serve();
  const edit = vi.fn();
  const scrolled = vi.fn();
  const shown = ref(text);
  const unknown = ref<string[]>([]);
  const exposed = ref<InstanceType<typeof TexRead> | null>(null);
  await mountWithApp({ setup: () => () => h(TexRead, { text: shown.value, unknown: unknown.value, onEdit: edit, onScrolled: scrolled, ref: exposed }) });
  await settle();
  return { edit, scrolled, shown, unknown, exposed, host: document.querySelector<HTMLElement>("[data-tex-read]")! };
}

describe("TexRead", () => {
  it("edits at a double-clicked line, or at the first line in view on Enter", async () => {
    const { edit, host } = await texRead();
    const at = vi.spyOn(EditorView.prototype, "posAtCoords").mockReturnValueOnce(null).mockReturnValueOnce(0);
    host.dispatchEvent(new MouseEvent("dblclick", { bubbles: true }));
    expect(edit).not.toHaveBeenCalled();
    host.dispatchEvent(new MouseEvent("dblclick", { bubbles: true }));
    expect(edit).toHaveBeenLastCalledWith(1);
    at.mockRestore();
    host.querySelector(".cm-content")!.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
    expect(edit).toHaveBeenCalledTimes(2);
    host.querySelector(".cm-content")!.dispatchEvent(new KeyboardEvent("keydown", { key: "a", bubbles: true }));
    host.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
    expect(edit).toHaveBeenCalledTimes(2);
  });

  it("follows new text and the gate, scrolls by line, and tells of a scroll", async () => {
    const { scrolled, shown, unknown, exposed, host } = await texRead();
    expect(exposed.value!.topLine()).toBe(1);
    exposed.value!.scrollToLine(2);
    host.querySelector(".cm-scroller")!.dispatchEvent(new Event("scroll"));
    expect(scrolled).toHaveBeenCalledOnce();
    unknown.value = [OVERVIEW];
    await settle();
    expect(host.querySelector(`[data-citekey="${OVERVIEW}"]`)?.hasAttribute("data-unknown")).toBe(true);
    shown.value = "\\section{Other}";
    await settle();
    expect(host.querySelectorAll(".cm-editor")).toHaveLength(1);
    expect(host.textContent).toContain("Other");
  });
});
