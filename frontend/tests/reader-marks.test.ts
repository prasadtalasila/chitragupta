import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import type { Item } from "@/agent/reduce";
import AppShell from "@/shell/AppShell.vue";
import { useAgentStore } from "@/stores/agent";
import { useLayoutStore } from "@/stores/layout";
import { useMarksStore } from "@/stores/marks";
import { useShellStore } from "@/stores/shell";

import { SESSION } from "./agent-dom";
import { answer, HITS, ledgerAnswer } from "./corpus-data";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { articles, key, OVERVIEW, paperRead, scroll, served, settle, stubPage, SYNC } from "./paper-dom";

const ITEMS = [{ key: 3, agent: null, kind: "text", text: "One asset.", open: false }] as Item[];

function pane(name: string): HTMLElement {
  return document.querySelector(`[data-pane="${name}"]`) as HTMLElement;
}

function marked(name = "paper"): string[] {
  return [...pane(name).querySelectorAll("mark")].map((mark) => mark.textContent!);
}

function currentIndex(): string | null {
  return pane("paper").querySelector('mark[aria-current="true"]')?.closest("[data-index]")?.getAttribute("data-index") ?? null;
}

function said(): string {
  return document.querySelector("[data-ask-said]")?.textContent ?? "";
}

async function frame() {
  await settle();
  await new Promise((done) => requestAnimationFrame(done));
  await settle();
}

async function press(init: KeyboardEventInit, target: Element = document.activeElement ?? document.body) {
  const event = key(target, init);
  await frame();
  return event;
}

let asked: string[];

async function paperAt(path: string, { min = 0, search }: { min?: number; search?: (path: string) => unknown } = {}) {
  const observer = stubResizeObserver();
  asked = [];
  vi.spyOn(client, "getStatus").mockResolvedValue({ project: "demo", version: "7.7.9", min_passage_chars: min });
  vi.stubGlobal(
    "fetch",
    vi.fn((url: string) => {
      if (url.startsWith("/api/draft/retrieve/search")) {
        asked.push(url);
        return search?.(url) ?? answer(ledgerAnswer(url, { hits: { asset: HITS } }));
      }
      if (paperRead(url)) return served(url);
      if (url.startsWith("/api/corpus/")) return answer(ledgerAnswer(url, {}));
      return new Promise(() => undefined);
    }),
  );
  const mounted = await mountWithApp(AppShell, {}, path);
  useAgentStore().$patch({ session: { ...SESSION }, items: ITEMS });
  observer.resize(document.querySelector("body [data-tier]") as HTMLElement, 1440);
  await frame();
  await vi.dynamicImportSettled();
  await frame();
  return mounted;
}

beforeEach(() => {
  localStorage.clear();
  stubPage();
  Element.prototype.scrollIntoView = vi.fn();
});

afterEach(unmountAll);

const MARKED = `/paper/${OVERVIEW}?mark=asset`;

describe("a paper opened from a keyword query", () => {
  it("asks the core for the query's words, marks them in the paper alone and counts them", async () => {
    await paperAt(MARKED);
    expect(asked).toEqual(["/api/draft/retrieve/search?q=asset&k=1&chars=1"]);
    expect(marked()).toEqual(["asset", "asset"]);
    expect(marked("agent")).toEqual([]);
    expect(pane("paper").querySelector("[data-match-count]")?.textContent).toBe("2 matches");
    expect(pane("agent").querySelector("[data-match-count]")).toBeNull();
  });

  it("marks nothing without a query, and nothing when the core refuses", async () => {
    await paperAt(`/paper/${OVERVIEW}`);
    expect([asked, marked()]).toEqual([[], []]);
    unmountAll();
    await paperAt(MARKED, { search: () => answer({ detail: "boom" }, 500) });
    expect(marked()).toEqual([]);
    expect(useMarksStore().active).toBe(false);
  });

  it("steps with F3 and back with Shift+F3, keeping focus, and says each step", async () => {
    await paperAt(MARKED);
    scroll.to.mockClear();
    expect((await press({ key: "F3" })).defaultPrevented).toBe(true);
    expect([currentIndex(), said()]).toEqual(["1", "Match 1 of 2 in the paper"]);
    expect(scroll.to).toHaveBeenCalled();
    await press({ key: "F3" });
    expect(currentIndex()).toBe("2");
    await press({ key: "F3", shiftKey: true });
    expect(said()).toBe("Match 1 of 2 in the paper");
  });

  it("focuses the match's passage when F3 is pressed inside the paper", async () => {
    await paperAt(MARKED);
    articles()[0]?.focus();
    await press({ key: "F3" });
    expect(document.activeElement).toBe(articles()[1]);
  });

  it("keeps the caret in the search bar drawn inside the paper's pane", async () => {
    await paperAt(MARKED);
    useLayoutStore().setWidth(390);
    useShellStore().searchOpen = true;
    await frame();
    const box = pane("paper").querySelector<HTMLElement>("[data-search-box]")!;
    box.focus();
    await press({ key: "F3" });
    expect([document.activeElement, currentIndex()]).toEqual([box, "1"]);
  });

  it("shows a hidden short passage a step lands in", async () => {
    await paperAt(MARKED, { min: 60 });
    expect(articles().map((article) => article.dataset.index)).toEqual(["0"]);
    await press({ key: "F3" });
    expect(currentIndex()).toBe("1");
    expect(pane("paper").textContent).toContain("1 short passage hidden");
  });

  it("says when no word is in the paper", async () => {
    await paperAt(`/paper/${OVERVIEW}?mark=zebra`, { search: (url) => answer({ ...(ledgerAnswer(url, {}) as object), terms: ["zebra"] }) });
    await press({ key: "F3" });
    expect(said()).toBe("No match in the paper");
  });

  it("clears the marks on Esc before Esc leaves the paper, and F3 is the browser's again", async () => {
    const { router } = await paperAt(MARKED);
    (document.activeElement as HTMLElement | null)?.blur();
    await press({ key: "Escape" });
    expect(marked()).toEqual([]);
    expect(router.currentRoute.value.name).toBe("paper");
    expect((await press({ key: "F3" })).defaultPrevented).toBe(false);
  });

  it("clears them when another paper is opened, and when the reader is left", async () => {
    const { router } = await paperAt(MARKED);
    await router.push(`/paper/${SYNC}`);
    await frame();
    expect(useMarksStore().active).toBe(false);
    await router.push(MARKED);
    await frame();
    expect(useMarksStore().active).toBe(true);
    await router.push("/corpus/tokens");
    await frame();
    expect(useMarksStore().active).toBe(false);
  });

  it("drops words that arrive after another paper was opened", async () => {
    let late!: (value: unknown) => void;
    const { router } = await paperAt(MARKED, { search: () => new Promise((done) => (late = done)) });
    await router.push(`/paper/${SYNC}`);
    late(await answer(ledgerAnswer("/api/draft/retrieve/search?q=asset&k=1&chars=1", { hits: { asset: HITS } })));
    await frame();
    expect(useMarksStore().active).toBe(false);
  });

  it("goes back to the Query page it was opened from", async () => {
    const { router } = await paperAt("/corpus/query");
    await router.push(MARKED);
    await frame();
    const back = vi.spyOn(router, "back");
    document.querySelector<HTMLButtonElement>("[data-results-back]")!.click();
    await frame();
    expect(back).toHaveBeenCalled();
    expect(router.currentRoute.value.path).toBe("/corpus/query");
  });
});
