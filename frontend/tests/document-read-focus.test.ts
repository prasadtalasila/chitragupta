import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { h, ref } from "vue";

import MarkdownRead from "@/document/MarkdownRead.vue";

import { withToken } from "./agent-server";
import { answer, ledgerAnswer, OVERVIEW, SYNC } from "./corpus-data";
import { mountWithApp, unmountAll } from "./helpers";
import { settle } from "./landing-dom";

const DRAFT = "content/drafts/dt-overview/survey.md";
const SOURCE = `# Twins\n\nA twin [@${OVERVIEW}].\n\n## Methods {#how}\n\nSee [how](#how) and [q](#quoted).\n\n> ## Quoted\n\nLast.`;

beforeEach(withToken);
afterEach(() => {
  unmountAll();
  vi.restoreAllMocks();
});

async function markdown(held: Promise<void> = Promise.resolve(), text = SOURCE) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (path: string) => {
      await held;
      return answer(ledgerAnswer(path));
    }),
  );
  const shown = ref(text);
  await mountWithApp({ setup: () => () => h(MarkdownRead, { draft: DRAFT, text: shown.value, unknown: [] }) });
  await settle();
  return { shown, root: document.querySelector<HTMLElement>("[data-read]")! };
}

function follow(root: HTMLElement, href: string): void {
  root.querySelector(`p a[href='${href}']`)!.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true }));
}

describe("MarkdownRead's focus across a redraw", () => {
  it("keeps the followed heading focused when the ledger's titles arrive after it", async () => {
    let release: () => void = () => undefined;
    const { root } = await markdown(new Promise<void>((done) => (release = done)));
    follow(root, "#how");
    expect(document.activeElement?.textContent).toBe("Methods");
    release();
    await vi.waitFor(() => expect(root.querySelector(`[data-citekey="${OVERVIEW}"] .draft-cite-tip`)?.textContent).toContain("Digital Twins"));
    await settle();
    const heading = root.querySelector<HTMLElement>("[data-anchor='how']")!;
    expect(document.activeElement).toBe(heading);
    expect([...root.querySelectorAll<HTMLElement>(":scope > [data-line]")].filter((found) => found.tabIndex === 0)).toEqual([heading]);
  });

  it("replaces only the blocks whose chips the ledger's titles change, keeping an uncited heading between them", async () => {
    let release: () => void = () => undefined;
    const { root } = await markdown(new Promise<void>((done) => (release = done)), `# T\n\nA [@${OVERVIEW}].\n\n## Mid\n\nB [@${SYNC}].\n\nEnd.`);
    const before = [...root.querySelectorAll(":scope > *")];
    const cited = before.filter((block) => block.querySelector("[data-citekey]"));
    const mid = root.querySelector("h2")!;
    release();
    await vi.waitFor(() => expect(root.querySelector(`[data-citekey="${SYNC}"] .draft-cite-tip`)?.textContent).toContain("State"));
    await settle();
    expect(mid.isConnected).toBe(true);
    expect(cited.map((block) => block.isConnected)).toEqual([false, false]);
    expect(before.filter((block) => !cited.includes(block)).every((block) => block.isConnected)).toBe(true);
    expect([...root.querySelectorAll(":scope > *")].map((block) => block.tagName)).toEqual(["H1", "P", "H2", "P", "P"]);
  });

  it("leaves the focus on a link in a block the titles keep, and puts it on the redrawn block for a chip they replace", async () => {
    let release: () => void = () => undefined;
    const { root, shown } = await markdown(new Promise<void>((done) => (release = done)));
    const link = root.querySelector<HTMLElement>("p a[href='#how']")!;
    link.focus();
    release();
    await vi.waitFor(() => expect(root.querySelector(`[data-citekey="${OVERVIEW}"] .draft-cite-tip`)?.textContent).toContain("Digital Twins"));
    await settle();
    expect(document.activeElement).toBe(link);
    root.querySelector<HTMLElement>(`[data-citekey="${OVERVIEW}"] button`)!.focus();
    shown.value = shown.value.replace("A twin", "One twin");
    await settle();
    expect(document.activeElement).toBe(root.querySelector(`[data-citekey="${OVERVIEW}"]`)!.closest("p"));
  });

  it("keeps a focused heading inside a block, or the block, and lets go of one whose line is gone", async () => {
    const { root, shown } = await markdown();
    follow(root, "#quoted");
    shown.value = `${shown.value}\n\nMore.`;
    await settle();
    expect(document.activeElement).toBe(root.querySelector("blockquote h2"));
    [...root.querySelectorAll<HTMLElement>(":scope > [data-line]")].find((found) => found.textContent === "Last.")!.focus();
    shown.value = `${shown.value}\n\nMore again.`;
    await settle();
    expect(document.activeElement?.textContent).toBe("Last.");
    shown.value = "# Only";
    await settle();
    expect(document.activeElement).toBe(document.body);
    expect([...root.querySelectorAll<HTMLElement>(":scope > [data-line]")].map((found) => found.tabIndex)).toEqual([0]);
  });
});
