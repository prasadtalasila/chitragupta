import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { h, ref } from "vue";

import MarkdownRead from "@/document/MarkdownRead.vue";

import { withToken } from "./agent-server";
import { answer, ledgerAnswer, OVERVIEW } from "./corpus-data";
import { mountWithApp, unmountAll } from "./helpers";
import { settle } from "./landing-dom";

const DRAFT = "content/drafts/dt-overview/survey.md";
const SOURCE = `# Twins\n\nA twin [@${OVERVIEW}].\n\n## Methods {#how}\n\nSee [how](#how) and [q](#quoted).\n\n> ## Quoted\n\nLast.`;

beforeEach(withToken);
afterEach(() => {
  unmountAll();
  vi.restoreAllMocks();
});

async function markdown(held: Promise<void> = Promise.resolve()) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (path: string) => {
      await held;
      return answer(ledgerAnswer(path));
    }),
  );
  const shown = ref(SOURCE);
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

  it("keeps every block the ledger's titles leave alone, replacing only the one whose chip they title", async () => {
    let release: () => void = () => undefined;
    const { root } = await markdown(new Promise<void>((done) => (release = done)));
    const before = [...root.childNodes];
    const cited = root.querySelector(`[data-citekey="${OVERVIEW}"]`)!.closest("p")!;
    release();
    await vi.waitFor(() => expect(root.querySelector(`[data-citekey="${OVERVIEW}"] .draft-cite-tip`)?.textContent).toContain("Digital Twins"));
    await settle();
    expect(cited.isConnected).toBe(false);
    expect([...root.childNodes].filter((node) => !before.includes(node))).toEqual([root.querySelector(`[data-citekey="${OVERVIEW}"]`)!.closest("p")]);
    expect(before.filter((node) => node !== cited).every((node) => node.isConnected)).toBe(true);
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
