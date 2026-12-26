import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { h, reactive } from "vue";

import SelectionBar from "@/carry/SelectionBar.vue";
import type { Lines } from "@/carry/where";

import { settle } from "./agent-dom";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";

const TEXT = "## One\n\nPara one.\n\n![x](y.png)\n\nPara two.\n";

beforeEach(() => {
  stubResizeObserver();
  Range.prototype.getBoundingClientRect = () => ({ bottom: 120 }) as DOMRect;
});
afterEach(() => {
  document.getSelection()!.removeAllRanges();
  unmountAll();
});

function document_(): { host: HTMLElement; root: HTMLElement; outside: HTMLElement } {
  const host = document.createElement("div");
  host.setAttribute("data-document", "");
  host.getBoundingClientRect = () => ({ top: 20 }) as DOMRect;
  const root = document.createElement("div");
  root.innerHTML = '<h2 data-line="1">One</h2><p data-line="3">Para one.</p><p data-line="5">x</p><p data-line="7">Para two.</p>';
  const outside = document.createElement("p");
  outside.textContent = "Elsewhere";
  host.append(root);
  document.body.append(host, outside);
  return { host, root, outside };
}

async function bar(fields: Record<string, unknown> = {}) {
  const props = reactive({ root: null as HTMLElement | null, text: TEXT, editLines: null as Lines | null, pickEdit: vi.fn((): Lines | null => ({ first: 3, last: 7 })), blocked: null as string | null, moveBlocked: null as string | null, narrow: false, ...fields });
  const carry = vi.fn();
  const mounted = await mountWithApp({ setup: () => () => h(SelectionBar, { ...props, onCarry: carry }) });
  return { props, carry, ...mounted };
}

async function select(start: Node, startOffset: number, end: Node, endOffset: number): Promise<void> {
  document.getSelection()!.setBaseAndExtent(start, startOffset, end, endOffset);
  document.dispatchEvent(new Event("selectionchange"));
  await settle();
}

function shown(): HTMLElement | null {
  return document.querySelector("[data-selection-bar]");
}

describe("the selection bar", () => {
  it("shows for an editor selection, pinned to the bottom, and takes its lines from the editor when clicked", async () => {
    const { props, carry } = await bar();
    expect(shown()).toBeNull();
    props.editLines = { first: 3, last: 5 };
    await settle();
    expect(shown()!.className).toContain("bottom-2");
    expect(document.querySelector("[data-selection-count]")!.textContent).toBe("2 blocks, 1 figure selected");
    document.querySelector<HTMLButtonElement>("[data-selection-bar] [data-carry-copy]")!.click();
    expect(carry.mock.calls).toEqual([[{ kind: "blocks", value: "3-7" }, false]]);
    props.pickEdit.mockReturnValue(null);
    document.querySelector<HTMLButtonElement>("[data-selection-bar] [data-carry-move]")!.click();
    expect(carry).toHaveBeenCalledTimes(1);
    props.editLines = { first: 3, last: 3 };
    await settle();
    expect(document.querySelector("[data-selection-count]")!.textContent).toBe("1 block selected");
    props.editLines = { first: 1, last: 7 };
    props.text = "![a](b)\n\n![c](d)\n\nThree\n\nFour\n";
    await settle();
    expect(document.querySelector("[data-selection-count]")!.textContent).toBe("4 blocks, 2 figures selected");
  });

  it("shows below a selection in the Read pane, works its blocks out again on the click, and keeps the selection", async () => {
    const { root, outside } = document_();
    const { carry } = await bar({ root });
    await select(root.children[1]!.firstChild!, 2, root.children[3]!.firstChild!, 3);
    expect(shown()!.style.top).toBe("108px");
    expect(document.querySelector("[data-selection-count]")!.textContent).toBe("3 blocks, 1 figure selected");
    const down = new MouseEvent("mousedown", { bubbles: true, cancelable: true });
    shown()!.dispatchEvent(down);
    expect(down.defaultPrevented).toBe(true);
    document.querySelector<HTMLButtonElement>("[data-selection-bar] [data-carry-move]")!.click();
    expect(carry.mock.calls).toEqual([[{ kind: "blocks", value: "3-7" }, true]]);
    expect(document.getSelection()!.toString()).toBe("ra one.xPar");
    await select(outside.firstChild!, 0, outside.firstChild!, 3);
    expect(shown()).toBeNull();
    await select(root.children[1]!.firstChild!, 2, root.children[1]!.firstChild!, 2);
    expect(shown()).toBeNull();
  });

  it("pins a Read selection's bar to the bottom on the narrow tier, and hides it with no pane to read", async () => {
    const { root } = document_();
    const { props } = await bar({ root, narrow: true });
    await select(root.children[1]!.firstChild!, 0, root.children[1]!.firstChild!, 3);
    expect(shown()!.className).toContain("bottom-2");
    props.root = null;
    await settle();
    document.dispatchEvent(new Event("selectionchange"));
    await settle();
    expect(shown()).toBeNull();
  });

  it("hides a Read selection's place when the pane is outside the draft panel", async () => {
    const root = document.createElement("div");
    root.innerHTML = '<p data-line="3">Para one.</p>';
    document.body.append(root);
    await bar({ root });
    await select(root.firstChild!.firstChild!, 0, root.firstChild!.firstChild!, 3);
    expect(shown()).toBeNull();
  });

  it("disables both buttons until the draft is saved, and Move while the agent writes it", async () => {
    const { props } = await bar({ editLines: { first: 3, last: 3 }, moveBlocked: "The agent is writing this draft. Stop its turn or wait." });
    const buttons = () => [...document.querySelectorAll<HTMLButtonElement>("[data-selection-bar] button")].map((found) => [found.disabled, found.title]);
    expect(buttons()).toEqual([[false, ""], [true, "The agent is writing this draft. Stop its turn or wait."]]);
    expect(shown()!.textContent).toContain("Move: The agent is writing this draft.");
    const lines = () => [...document.querySelectorAll("[data-selection-bar] button")].map((found) => document.getElementById(found.getAttribute("aria-describedby") ?? "")?.textContent);
    expect(lines()).toEqual([undefined, "Move: The agent is writing this draft. Stop its turn or wait."]);
    props.blocked = "Save first: the editor has unsaved changes.";
    await settle();
    expect(buttons()).toEqual([[true, "Save first: the editor has unsaved changes."], [true, "Save first: the editor has unsaved changes."]]);
    expect(lines()).toEqual(Array(2).fill("Save first: the editor has unsaved changes."));
  });

  it("says why Move is off once, and Move points at it in the row and under ⋯", async () => {
    let room = 1000;
    vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(100);
    vi.spyOn(HTMLElement.prototype, "clientWidth", "get").mockImplementation(() => room);
    const observer = stubResizeObserver();
    const why = "The agent is writing this draft. Stop its turn or wait.";
    await bar({ editLines: { first: 3, last: 3 }, moveBlocked: why });
    const line = document.getElementById("carry-unavailable")!;
    const move = document.querySelector("[data-selection-bar] [data-carry-move]")!;
    expect([line.textContent, move.getAttribute("aria-describedby")]).toEqual([`Move: ${why}`, line.id]);
    room = 200;
    observer.resize(document.querySelector("[data-bar-row]")!, room);
    await settle();
    expect(document.querySelector("[data-selection-bar] [data-carry-move]")).toBeNull();
    document.querySelector<HTMLElement>("[data-more]")!.click();
    await settle();
    const under = document.querySelector<HTMLButtonElement>('[data-more-item="move"]')!;
    expect([under.disabled, document.getElementById(under.getAttribute("aria-describedby")!)]).toEqual([true, line]);
    expect(document.body.textContent!.split(why)).toHaveLength(2);
    vi.restoreAllMocks();
  });

  it("stops listening when it goes", async () => {
    const removed = vi.spyOn(document, "removeEventListener");
    const { wrapper } = await bar();
    wrapper.unmount();
    expect(removed.mock.calls.some(([name]) => name === "selectionchange")).toBe(true);
  });
});
