import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import type { Item } from "@/agent/reduce";
import { DELAY } from "@/search/schedule";
import AppShell from "@/shell/AppShell.vue";
import { useAgentStore } from "@/stores/agent";
import { useConnectionStore } from "@/stores/connection";
import { useCorpusStore } from "@/stores/corpus";
import { useSearchStore } from "@/stores/search";

import { SESSION } from "./agent-dom";
import { answer, HITS, ledgerAnswer } from "./corpus-data";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { articles, OVERVIEW, scroll, served, settle, stubPage } from "./paper-dom";

const ITEMS = [
  { key: 1, agent: null, kind: "prompt", turn: 1, text: "Which asset?" },
  { key: 2, agent: null, kind: "command", call: "c", tool: "Bash", subject: "ls", result: { ok: true, output: "asset.txt", truncated: false } },
  { key: 3, agent: null, kind: "text", text: "One asset.", open: false },
] as Item[];

function box(): HTMLInputElement {
  return document.querySelector("[data-search-box]") as HTMLInputElement;
}

function pane(name: string): HTMLElement {
  return document.querySelector(`[data-pane="${name}"]`) as HTMLElement;
}

function marks(name: string): HTMLElement[] {
  return [...pane(name).querySelectorAll<HTMLElement>("mark")];
}

function currentMark(name: string): HTMLElement | null {
  return pane(name).querySelector('mark[aria-current="true"]');
}

function said(): string {
  return document.querySelector("[data-search-said]")?.textContent ?? "";
}

function key(init: KeyboardEventInit, target: EventTarget = document.activeElement ?? document.body): KeyboardEvent {
  const event = new KeyboardEvent("keydown", { bubbles: true, cancelable: true, ...init });
  target.dispatchEvent(event);
  return event;
}

function nameOf(element: Element): string {
  const copy = element.cloneNode(true) as Element;
  for (const hidden of copy.querySelectorAll('[aria-hidden="true"]')) hidden.remove();
  return copy.textContent?.replace(/\s+/g, " ").trim() ?? "";
}

async function frame() {
  await settle();
  await new Promise((done) => requestAnimationFrame(done));
  await settle();
}

async function shellAt(width: number, min = 0) {
  const observer = stubResizeObserver();
  vi.spyOn(client, "getStatus").mockResolvedValue({ project: "demo", version: "7.7.9", min_passage_chars: min });
  vi.stubGlobal(
    "fetch",
    vi.fn((path: string) => {
      if (path.startsWith("/api/paper")) return served(path);
      if (path.startsWith("/api/corpus/") || path.startsWith("/api/draft/")) return answer(ledgerAnswer(path, { hits: { asset: HITS } }));
      return new Promise(() => undefined);
    }),
  );
  const mounted = await mountWithApp(AppShell);
  useAgentStore().$patch({ session: { ...SESSION }, items: ITEMS });
  useConnectionStore().link = "connected";
  observer.resize(document.querySelector("body [data-tier]") as HTMLElement, width);
  await mounted.router.push(`/workspace/${OVERVIEW}`);
  await frame();
  await vi.dynamicImportSettled();
  await frame();
  return mounted;
}

async function searchFor(text: string) {
  box().focus();
  box().value = text;
  box().dispatchEvent(new Event("input", { bubbles: true }));
  await vi.advanceTimersByTimeAsync(DELAY);
  await frame();
}

async function press(init: KeyboardEventInit, target?: EventTarget) {
  const event = key(init, target);
  await frame();
  return event;
}

beforeEach(() => {
  vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
  localStorage.clear();
  stubPage();
  Element.prototype.scrollIntoView = vi.fn();
});

afterEach(() => {
  unmountAll();
  vi.useRealTimers();
});

describe("marks and counts", () => {
  it("marks the paper, the conversation and the snippets, counts each pane, and Esc removes them all", async () => {
    await shellAt(1440);
    await searchFor("asset");
    expect(marks("paper").map((mark) => mark.textContent)).toEqual(["asset", "asset"]);
    expect(marks("agent").map((mark) => mark.textContent)).toEqual(["asset", "asset", "asset"]);
    expect(marks("corpus").length).toBeGreaterThan(0);
    expect(pane("paper").querySelector("[data-match-count]")?.textContent).toBe("2 matches");
    expect(pane("agent").querySelector("[data-match-count]")?.textContent).toBe("3 matches");
    expect(pane("corpus").querySelector("[data-corpus-count]")?.textContent).toBe("2 papers match");
    expect(said()).toBe("2 papers match. 2 matches in the paper. 3 matches in the conversation.");
    await press({ key: "Escape" });
    expect(document.querySelectorAll("mark, [data-match-count], [data-count-badge]")).toHaveLength(0);
    expect(said()).toBe("");
  });

  it("puts the counts on the tabs below 900px, each named with its count", async () => {
    await shellAt(375);
    useSearchStore().type("asset");
    await vi.advanceTimersByTimeAsync(DELAY);
    await frame();
    const tabs = [...document.querySelectorAll('[role="tab"]')];
    expect(tabs.map((tab) => tab.querySelector("[data-count-badge]")?.textContent)).toEqual(["2", "2", "3"]);
    expect(tabs.map(nameOf)).toEqual(["Corpus, 2 papers match", "Paper, 2 matches", "Agent, 3 matches"]);
  });

  it("puts the Corpus count on the drawer's button on a medium screen", async () => {
    await shellAt(1024);
    const drawer = [...pane("paper").querySelectorAll("button")].find((button) => button.textContent?.includes("Corpus")) as HTMLElement;
    expect(nameOf(drawer)).toBe("Corpus");
    await searchFor("asset");
    expect(nameOf(drawer)).toBe("Corpus, 2 papers match");
  });
});

describe("stepping", () => {
  it("steps through the Paper's marks with F3 from the box, scrolling and keeping focus there, and back with Shift+F3", async () => {
    await shellAt(1440);
    await searchFor("asset");
    scroll.to.mockClear();
    expect((await press({ key: "F3" })).defaultPrevented).toBe(true);
    expect(currentMark("paper")?.closest("[data-index]")?.getAttribute("data-index")).toBe("1");
    expect(scroll.to).toHaveBeenCalled();
    expect(document.activeElement).toBe(box());
    expect(said()).toBe("Match 1 of 2 in the paper");
    await press({ key: "F3" });
    expect(currentMark("paper")?.closest("[data-index]")?.getAttribute("data-index")).toBe("2");
    await press({ key: "F3" });
    expect(said()).toBe("Match 1 of 2 in the paper");
    await press({ key: "F3", shiftKey: true });
    expect(said()).toBe("Match 2 of 2 in the paper");
    expect(marks("paper").filter((mark) => mark.getAttribute("aria-current") === "true")).toHaveLength(1);
  });

  it("steps with Enter and Shift+Enter in the box", async () => {
    await shellAt(1440);
    await searchFor("asset");
    expect((await press({ key: "Enter" }, box())).defaultPrevented).toBe(true);
    expect(said()).toBe("Match 1 of 2 in the paper");
    await press({ key: "Enter", shiftKey: true }, box());
    expect(said()).toBe("Match 2 of 2 in the paper");
    expect(document.activeElement).toBe(box());
  });

  it("leaves Enter with a modifier, and every step key without a search, to the browser", async () => {
    await shellAt(1440);
    box().focus();
    expect((await press({ key: "Enter" }, box())).defaultPrevented).toBe(false);
    expect((await press({ key: "F3" })).defaultPrevented).toBe(false);
    await searchFor("asset");
    expect((await press({ key: "Enter", altKey: true }, box())).defaultPrevented).toBe(false);
    expect((await press({ key: "Enter", isComposing: true }, box())).defaultPrevented).toBe(false);
    expect((await press({ key: "a" }, box())).defaultPrevented).toBe(false);
    expect(said()).toBe("2 papers match. 2 matches in the paper. 3 matches in the conversation.");
  });

  it("takes F3 and says nothing while the first result is on its way", async () => {
    await shellAt(1440);
    box().focus();
    useSearchStore().type("asset");
    expect((await press({ key: "F3" })).defaultPrevented).toBe(true);
    expect([said(), currentMark("paper")]).toEqual(["", null]);
  });

  it("counts the marks in hidden short passages and shows each passage a step lands in", async () => {
    await shellAt(1440, 60);
    expect(articles().map((article) => article.dataset.index)).toEqual(["0"]);
    expect(pane("paper").textContent).toContain("2 short passages hidden");
    await searchFor("asset");
    expect(said()).toBe("2 papers match. 2 matches in the paper. 3 matches in the conversation.");
    await press({ key: "F3" });
    expect(currentMark("paper")?.closest("[data-index]")?.getAttribute("data-index")).toBe("1");
    expect(pane("paper").textContent).toContain("1 short passage hidden");
    articles()[1]?.focus();
    await press({ key: "F3" });
    expect(document.activeElement).toBe(articles()[2]);
    expect(currentMark("paper")?.closest("[data-index]")?.getAttribute("data-index")).toBe("2");
    expect(pane("paper").textContent).not.toContain("hidden");
  });

  it("focuses the passage of the match when F3 is pressed inside the Paper pane", async () => {
    await shellAt(1440);
    await searchFor("asset");
    articles()[0]?.focus();
    await press({ key: "F3" });
    expect(document.activeElement).toBe(articles()[1]);
  });

  it("follows focus to the Agent pane, opening a collapsed command item for a match in its output", async () => {
    await shellAt(1440);
    await searchFor("asset");
    pane("agent").focus();
    const details = pane("agent").querySelector("details") as HTMLDetailsElement;
    expect(details.open).toBe(false);
    await press({ key: "F3" });
    expect(said()).toBe("Match 1 of 3 in the conversation");
    expect(details.open).toBe(false);
    await press({ key: "F3" });
    expect(details.open).toBe(true);
    expect(currentMark("agent")?.closest("pre")).not.toBeNull();
    expect(Element.prototype.scrollIntoView).toHaveBeenCalledWith({ block: "nearest" });
  });

  it("moves the Corpus's active row to the next hit without opening it", async () => {
    const { router } = await shellAt(1440);
    await searchFor("asset");
    (pane("corpus").querySelector('[role="listbox"]') as HTMLElement).focus();
    await press({ key: "F3" });
    expect(useCorpusStore().active).toBe(1);
    expect(pane("corpus").querySelector('[role="listbox"]')?.getAttribute("aria-activedescendant")).toBe("corpus-row-1");
    expect(router.currentRoute.value.params.citekey).toBe(OVERVIEW);
    expect(said()).toBe("Match 2 of 2 in the list");
  });

  it("says when the step pane has no match", async () => {
    await shellAt(1440);
    useAgentStore().items = [];
    await searchFor("asset");
    pane("agent").focus();
    box().focus();
    await press({ key: "F3" });
    expect(said()).toBe("No match in the conversation");
  });

  it("leaves an empty box for the step pane", async () => {
    await shellAt(1440);
    pane("agent").focus();
    box().focus();
    await press({ key: "Escape" });
    expect(document.activeElement).toBe(pane("agent"));
  });
});
