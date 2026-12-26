import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { citationsAt, click, prepare, REVIEWS, serve } from "./citations-fixture";
import { unmountAll } from "./helpers";

beforeEach(prepare);
afterEach(unmountAll);

describe("the view bar on Citations", () => {
  it("offers Table and Graph, and keeps the filters and sort across a change of view", async () => {
    serve();
    const { router } = await citationsAt(`/corpus/citations/table?filter=${encodeURIComponent(REVIEWS)}&sort=year&desc=1`);
    const links = [...document.querySelectorAll<HTMLAnchorElement>('nav[aria-label="View"] a')];
    expect(links.map((link) => link.textContent!.trim())).toEqual(["Table", "Graph"]);
    await click(links[1]!);
    expect(router.currentRoute.value.path).toBe("/corpus/citations/graph");
    expect(router.currentRoute.value.query).toMatchObject({ filter: REVIEWS, sort: "year", desc: "1" });
  });

  it("keeps focus on the link that was activated, as the open one and the only tab stop", async () => {
    serve();
    await citationsAt();
    const links = () => [...document.querySelectorAll<HTMLAnchorElement>('nav[aria-label="View"] a')];
    links()[1]!.focus();
    await click(links()[1]!);
    expect(document.querySelector("[data-citations-view]")!.getAttribute("data-citations-view")).toBe("graph");
    expect(document.activeElement).toBe(links()[1]);
    expect(links()[1]!.getAttribute("aria-current")).toBe("page");
    expect(links().filter((found) => found.tabIndex === 0)).toEqual([links()[1]]);
  });
});
