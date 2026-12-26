import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { Refusal } from "@/api/client";
import * as topicsApi from "@/api/topics";
import AppShell from "@/shell/AppShell.vue";
import { useThemeStore } from "@/stores/theme";

import { mountWithApp, unmountAll } from "./helpers";
import { button, chosen, click, groups, heading, popup, prepare, readout, resize, rows, settled, slide, switchTo, topicsAt } from "./topics-dom";
import { GRAPH, last, topicsServer, TWIN } from "./topics-fixture";

vi.mock("cytoscape", async () => {
  const { FakeCy: Fake } = await import("./topics-fixture");
  return { default: (options: { style: unknown }) => new Fake(options) };
});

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

  it("asks for a new cut only when the Groups slider is released, and says when the tree gives fewer", async () => {
    const { fetched } = await topicsAt();
    expect(readout()).toBe("8 (the tree gives 5)");
    await slide(2, false);
    expect(readout()).toContain("2");
    expect(fetched.asks).toHaveLength(1);
    await slide(2);
    expect(fetched.asks.at(-1)).toEqual({ groups: "2", origins: undefined });
    expect(readout()).toBe("2");
    expect(groups()).toEqual(["topic-0 +1", "digital twin +2"]);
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
    expect(document.querySelector('[data-corpus-menu] [aria-current="page"] [data-view-label]')?.textContent).toBe("Topics");
    expect(last().ids()).toEqual(["g:topic-0 +1", "g:digital twin +2", "b:semantic:g:digital twin +2|g:topic-0 +1"]);
    expect(last().layouts).toEqual(["circle", "cose"]);
    expect(last().fitted).toBe(1);
    expect(document.querySelector("#__________cytoscape_stylesheet")?.hasAttribute("hidden")).toBe(true);
    await switchTo("graph");
    expect(router.currentRoute.value.path).toBe("/corpus/topics/graph");
  });

  it("opens and closes a group from its details, and selects a member from the list", async () => {
    const { topics } = await topicsAt("/corpus/topics/graph?groups=2&open=topic-1");
    last().emit("tap", last().node("g:digital twin +2"));
    await settled();
    expect(chosen()).toBe("digital twin +2");
    expect([...popup()!.querySelectorAll("li")].map((item) => item.textContent?.trim())).toEqual(["topic-1", TWIN, "interoperability standards"]);
    expect(document.body.textContent).not.toMatch(/double-click/i);
    await click(button("Close group", popup()!));
    expect(topics.settings.open).toEqual([]);
    expect(last().ids()).not.toContain(`t:${TWIN}`);
    await click(button("Open group", popup()!));
    expect(topics.expanded).toEqual(["digital twin +2"]);
    expect(last().ids()).toContain(`t:${TWIN}`);
    await click(button("Close group", popup()!));
    expect(topics.expanded).toEqual([]);
    await click(button(TWIN, popup()!));
    expect(topics.settings.sel).toBe(TWIN);
    expect(topics.group).toBeNull();
    expect(chosen()).toBe(TWIN);
  });

  it("selects a topic or paper on a tap, lets go on the background, and names a node on hover", async () => {
    const { topics } = await topicsAt("/corpus/topics/graph?groups=5&open=digital+twin");
    const cy = last();
    cy.emit("tap", cy.node(`t:${TWIN}`));
    expect(topics.settings.sel).toBe(TWIN);
    cy.emit("tap", cy.node("p:sample_dt_factory_2022"));
    expect(topics.settings.paper).toBe("sample_dt_factory_2022");
    cy.emit("tap", { data: () => "edge" });
    cy.emit("tap", cy.node("p:sample_dt_factory_2022"), null);
    expect(topics.settings.sel).toBe(TWIN);
    cy.emit("tap", cy, null);
    expect(topics.settings.sel).toBeNull();
    const host = document.querySelector("[data-topic-canvas]") as HTMLElement;
    cy.emit("mouseover", cy.node("p:sample_dt_factory_2022"));
    expect(host.title).toBe(GRAPH.topics.find((topic) => topic.label === TWIN)!.members.find((member) => member.citekey === "sample_dt_factory_2022")!.title);
    cy.emit("mouseover", cy.node(`t:${TWIN}`));
    expect(host.title).toBe(TWIN);
    cy.emit("mouseout", cy.node(`t:${TWIN}`));
    expect(host.hasAttribute("title")).toBe(false);
  });

  it("does not open the reader or a topic's papers on a second click in a row", async () => {
    const { topics, router } = await topicsAt("/corpus/topics/graph?groups=5&open=digital+twin");
    for (const id of ["p:sample_dt_factory_2022", "t:topic-0"]) {
      last().emit("tap", last().node(id));
      last().emit("dbltap", last().node(id));
      await settled();
    }
    expect(router.currentRoute.value.path).toBe("/corpus/topics/graph");
    expect(topics.settings.open).toEqual([TWIN]);
  });

  it("repaints from the tokens when the theme changes, and lets cytoscape go on leaving the view", async () => {
    await topicsAt("/corpus/topics/graph");
    const cy = last();
    useThemeStore().toggle();
    await settled();
    expect(cy.styles).toHaveLength(2);
    useThemeStore().$patch({ mode: "system", systemDark: false });
    await settled();
    useThemeStore().$patch({ systemDark: true });
    await settled();
    expect(cy.styles).toHaveLength(4);
    await switchTo("table");
    expect(cy.destroyed).toBe(true);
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
    expect(last().ids().filter((id) => id.startsWith("t:"))).toHaveLength(5);
  });

  it("marks a path the route walked, and nothing for another answer", async () => {
    const pair = `pin=${encodeURIComponent(TWIN)}&pin=interoperability+standards`;
    const { topics } = await topicsAt(`/corpus/topics/graph?${pair}&ask=path-semantic`);
    expect(last().classesOf(`t:${TWIN}`)).toContain("path");
    topics.ask("why");
    await settled();
    expect(last().classesOf(`t:${TWIN}`)).not.toContain("path");
  });

  it("selects a topic from its row", async () => {
    const { topics } = await topicsAt();
    await click(button(TWIN, document.querySelector(`[data-topic-row][data-label="${TWIN}"]`)!));
    expect(topics.settings.sel).toBe(TWIN);
    expect(document.querySelector(`[data-topic-row][data-label="${TWIN}"]`)?.getAttribute("aria-selected")).toBe("true");
  });

  it("lays a pinned topic's neighbours out in rings", async () => {
    await topicsAt(`/corpus/topics/graph?pin=${encodeURIComponent(TWIN)}`);
    expect(last().layouts).toEqual(["circle", "concentric"]);
  });
});

describe("the Topics views on a phone", () => {
  it("fills the pane with the graph, at a fixed height, and opens the popup on a tap", async () => {
    await topicsAt("/corpus/topics/graph?groups=2", 375);
    expect(document.querySelector('[data-split], [role="tablist"][aria-label*="Details"]')).toBeNull();
    expect(document.querySelector("[data-topic-canvas]")?.closest(".flex-col.h-\\[60dvh\\]")).not.toBeNull();
    last().emit("tap", last().node("g:topic-0 +1"));
    await settled();
    expect(chosen()).toBe("topic-0 +1");
  });

  it("says it is loading while the graph has not come", async () => {
    await topicsAt("/corpus/topics/table", 375, () => topicsServer(() => new Promise(() => {})));
    expect(document.querySelector('[data-pane="view"] [role="status"]')?.textContent).toContain("Loading the topic graph");
  });
});

describe("the ways to the Topics views", () => {
  it("are the corpus menu's two Topics entries", async () => {
    topicsServer();
    await mountWithApp(AppShell, {}, "/corpus");
    resize(1440);
    await settled();
    expect([...document.querySelectorAll('[data-corpus-menu] [data-group="topics"] a')].map((found) => found.getAttribute("href"))).toEqual([
      "#/corpus/topics/table",
      "#/corpus/topics/disagreements",
    ]);
  });
});
