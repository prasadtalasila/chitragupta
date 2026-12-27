import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { estimate } from "@/paper/estimate";
import { useConnectionStore } from "@/stores/connection";
import { usePaperStore } from "@/stores/paper";

import { unmountAll } from "./helpers";
import { articles, FACTORY, OVERVIEW, PAPERS, reader, settle, stubPage, SYNC } from "./paper-dom";

beforeEach(stubPage);

afterEach(unmountAll);

describe("the place a paper is read at", () => {
  it("returns to the passage that was at the top, whatever height the passages before it had", async () => {
    const { key: citekey } = await reader(FACTORY);
    usePaperStore().remember(OVERVIEW, 9_000, { index: 1, part: 0.5 });
    citekey.value = OVERVIEW;
    await settle();
    const [first, second] = PAPERS[OVERVIEW]!.passages.map((passage) => estimate(passage)) as [number, number];
    expect((document.querySelector('[role="feed"]')?.parentElement as HTMLElement).scrollTop).toBe(first + second / 2);
  });

  it("remembers the passage at the top and how much of it is above", async () => {
    vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(100);
    await reader();
    const scroller = document.querySelector('[role="feed"]')?.parentElement as HTMLElement;
    scroller.scrollTop = 150;
    scroller.dispatchEvent(new Event("scroll"));
    expect(usePaperStore().place[OVERVIEW]).toEqual({ index: 1, part: 0.5 });
  });

  it("mounts with every passage hidden again after a place among them was kept", async () => {
    PAPERS[SYNC] = { ...PAPERS[OVERVIEW]!, citekey: SYNC, passages: PAPERS[OVERVIEW]!.passages.slice(1) };
    const { key: citekey } = await reader(SYNC);
    useConnectionStore().minPassageChars = 10_000;
    await settle();
    expect(articles()).toEqual([]);
    usePaperStore().remember(SYNC, 120, { index: 1, part: 0.5 });
    citekey.value = FACTORY;
    await settle();
    citekey.value = SYNC;
    await settle();
    delete PAPERS[SYNC];
    expect(document.querySelector('[role="feed"]')?.getAttribute("aria-label")).toBe(`Passages of ${SYNC}`);
    expect(articles()).toEqual([]);
  });
});
