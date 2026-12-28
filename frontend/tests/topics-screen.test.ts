import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { Refusal } from "@/api/client";
import * as topicsApi from "@/api/topics";
import AppShell from "@/shell/AppShell.vue";

import { mountWithApp, unmountAll } from "./helpers";
import { button, chosen, click, groups, heading, popup, prepare, resize, rows, settled, switchTo, topicsAt } from "./topics-dom";
import { element, GRAPH, ids, topicsServer, TWIN } from "./topics-fixture";

vi.mock("cytoscape", async (original) => (await import("./topics-fixture")).headless(original));

beforeEach(prepare);
afterEach(() => unmountAll());

describe("the Topics views", () => {
  it("opens on the table, grouped under the core's cut, over the whole pane, with the menu before it", async () => {
    const { fetched } = await topicsAt();
    expect(heading()).toBe("Topics");
    expect(fetched.asks).toEqual([{ groups: "8", origins: undefined }]);
    expect(groups()).toEqual(["topic-0", "topic-1", "digital twin", "anomaly detection", "interoperability standards"]);
    expect(rows()).toEqual(["topic-0", "topic-1", TWIN, "anomaly detection", "interoperability standards"]);
    const twin = document.querySelector(`[data-topic-row][data-label="${TWIN}"]`) as HTMLElement;
    expect([...twin.querySelectorAll("td")].map((cell) => cell.textContent?.trim())).toEqual(["", TWIN, "5", "seed", "— · theme", "4"]);
    expect(popup()).toBeNull();
    expect(document.querySelector('[data-corpus-menu] [aria-current="page"] [data-view-label]')?.textContent).toBe("Topics");
    expect(document.querySelector("[data-split]")).toBeNull();
    expect(document.querySelector("[data-topic-canvas]")).toBeNull();
  });

  it("sorts within each group by a header, reverses on a second click, and folds a group", async () => {
    await topicsAt("/corpus/topics/table?groups=2");
    await click(document.querySelector('[data-sort="papers"]') as HTMLElement);
    expect(rows()).toEqual(["anomaly detection", "topic-0", "topic-1", "interoperability standards", TWIN]);
    expect(document.querySelector('[data-sort="papers"]')?.closest("th")?.getAttribute("aria-sort")).toBe("ascending");
    await click(document.querySelector('[data-sort="papers"]') as HTMLElement);
    expect(rows()).toEqual(["topic-0", "anomaly detection", TWIN, "interoperability standards", "topic-1"]);
    expect(document.querySelector('[data-sort="papers"]')?.closest("th")?.getAttribute("aria-sort")).toBe("descending");
    expect(document.querySelector('[data-sort="topic"]')?.closest("th")?.getAttribute("aria-sort")).toBe("none");
    const fold = document.querySelector('[data-group="topic-0 +1"] [aria-expanded]') as HTMLElement;
    await click(fold);
    expect(fold.getAttribute("aria-expanded")).toBe("false");
    expect(rows()).toEqual([TWIN, "interoperability standards", "topic-1"]);
    await click(fold);
    expect(rows()).toHaveLength(5);
  });

  it("goes to the graph from the menu, carrying the query, and draws the cut as boxes", async () => {
    const { router } = await topicsAt("/corpus/topics/table?groups=2");
    await switchTo("graph");
    expect(router.currentRoute.value.fullPath).toBe("/corpus/topics/graph?groups=2");
    await click(button("Show groups"));
    expect(document.querySelector('[data-corpus-menu] [aria-current="page"] [data-view-label]')?.textContent).toBe("Topics");
    expect(ids()).toEqual(["g:topic-0 +1", "g:digital twin +2", "b:semantic:g:digital twin +2|g:topic-0 +1"]);
    expect(document.querySelector("#__________cytoscape_stylesheet")?.hasAttribute("hidden")).toBe(true);
    await switchTo("graph");
    expect(router.currentRoute.value.path).toBe("/corpus/topics/graph");
  });

  it("opens and closes a group from its details, and selects a member from the list", async () => {
    const { topics } = await topicsAt("/corpus/topics/graph?groups=2&grouped=1&opened=digital+twin+%2B2");
    element("g:digital twin +2").emit("tap");
    await settled();
    expect(chosen()).toBe("digital twin +2");
    expect([...popup()!.querySelectorAll("li")].map((item) => item.textContent?.trim())).toEqual(["topic-1", TWIN, "interoperability standards"]);
    expect(document.body.textContent).not.toMatch(/double-click/i);
    await click(button("Close group", popup()!));
    expect(topics.settings.opened).toEqual([]);
    expect(ids()).not.toContain(`t:${TWIN}`);
    await click(button("Open group", popup()!));
    expect(topics.settings.opened).toEqual(["digital twin +2"]);
    expect(ids()).toContain(`t:${TWIN}`);
    await click(button(TWIN, popup()!));
    expect(topics.settings.sel).toBe(TWIN);
    expect(topics.group).toBeNull();
    expect(chosen()).toBe(TWIN);
  });

  it("says the graph is loading, why it failed and that the server is silent, with Try again", async () => {
    let fail: (error: Error) => void = () => {};
    await topicsAt("/corpus/topics/table", 1440, () => topicsServer(() => new Promise((_, reject) => (fail = reject))));
    expect(document.querySelector('[data-pane="view"] [role="status"]')?.textContent).toContain("Loading the topic graph");
    fail(new Refusal("500", "boom"));
    await settled();
    expect(document.querySelector('[data-pane="view"] [role="status"]')?.textContent).toContain("could not load (500: boom)");
    vi.spyOn(topicsApi, "getTopicGraph").mockRejectedValue(new Refusal("no answer"));
    await click(button("Try again"));
    expect(document.querySelector('[data-pane="view"] [role="status"]')?.textContent).toContain("not answering");
    vi.spyOn(topicsApi, "getTopicGraph").mockResolvedValue(GRAPH);
    await click(button("Try again"));
    expect(rows()).toHaveLength(5);
  });

  it("lists the uncovered papers, and hides the button when there are none", async () => {
    expect(document.querySelector('[data-ask="uncovered"]')).toBeNull();
    const uncovered = { ...GRAPH, uncovered: ["sample_std_interop_2021"] };
    const { topics } = await topicsAt("/corpus/topics/table", 1440, () => topicsServer(() => Promise.resolve(uncovered)));
    await click(document.querySelector('[data-ask="uncovered"]') as HTMLElement);
    expect(topics.settings.answer).toBe("uncovered");
    const link = popup()!.querySelector("a") as HTMLAnchorElement;
    expect(link.getAttribute("href")).toBe("#/paper/sample_std_interop_2021");
    expect(chosen()).toBe("Uncovered papers");
    await click(document.querySelector('[data-detail-popup] [aria-label="Close"]') as HTMLElement);
    expect([topics.settings.answer, popup()]).toEqual([null, null]);
  });
});

describe("the topic screen without a cut", () => {
  it("lists every topic under one heading, and draws each topic alone, when the cut cannot load", async () => {
    vi.spyOn(topicsApi, "getTopicGraph").mockResolvedValue(GRAPH);
    const server = () => ({ asks: [], ...vi.spyOn(topicsApi, "discover").mockRejectedValue(new Refusal("500")) });
    await topicsAt("/corpus/topics/table", 1440, server as never);
    expect(groups()).toEqual(["All topics"]);
    await switchTo("graph");
    await click(button("Show groups"));
    expect(ids().filter((id) => id.startsWith("t:"))).toHaveLength(5);
  });

  it("marks a path the route walked, and nothing for another answer", async () => {
    const pair = `pin=${encodeURIComponent(TWIN)}&pin=interoperability+standards`;
    const { topics } = await topicsAt(`/corpus/topics/graph?${pair}&ask=path-semantic`);
    expect(element(`t:${TWIN}`).hasClass("path")).toBe(true);
    topics.ask("why");
    await settled();
    expect(element(`t:${TWIN}`).hasClass("path")).toBe(false);
  });

  it("selects a topic from its row", async () => {
    const { topics } = await topicsAt();
    await click(button(TWIN, document.querySelector(`[data-topic-row][data-label="${TWIN}"]`)!));
    expect(topics.settings.sel).toBe(TWIN);
    expect(document.querySelector(`[data-topic-row][data-label="${TWIN}"]`)?.getAttribute("aria-selected")).toBe("true");
  });
});

describe("the Topics views on a phone", () => {
  it("fills the pane with the graph, at a fixed height, and opens the popup on a tap", async () => {
    await topicsAt("/corpus/topics/graph?groups=2&grouped=1", 375);
    expect(document.querySelector('[data-split], [role="tablist"][aria-label*="Details"]')).toBeNull();
    expect(document.querySelector("[data-topic-canvas]")?.closest(".min-h-\\[60dvh\\]")).not.toBeNull();
    element("g:topic-0 +1").emit("tap");
    await settled();
    expect(chosen()).toBe("topic-0 +1");
  });

  it("says it is loading while the graph has not come", async () => {
    await topicsAt("/corpus/topics/table", 375, () => topicsServer(() => new Promise(() => {})));
    expect(document.querySelector('[data-pane="view"] [role="status"]')?.textContent).toContain("Loading the topic graph");
  });
});

describe("the ways to the Topics views", () => {
  it("are the corpus menu's three Topics entries", async () => {
    topicsServer();
    await mountWithApp(AppShell, {}, "/corpus");
    resize(1440);
    await settled();
    expect([...document.querySelectorAll('[data-corpus-menu] [data-group="topics"] a')].map((found) => found.getAttribute("href"))).toEqual([
      "#/corpus/topics/table",
      "#/corpus/topics/disagreements",
      "#/corpus/discover",
    ]);
  });
});
