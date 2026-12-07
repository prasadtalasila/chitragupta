import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { Refusal } from "@/api/client";
import * as topicsApi from "@/api/topics";
import AppShell from "@/shell/AppShell.vue";
import { useThemeStore } from "@/stores/theme";

import { mountWithApp, unmountAll } from "./helpers";
import { button, click, groups, heading, prepare, readout, resize, rows, settled, slide, switchTo, topicsAt } from "./topics-dom";
import { GRAPH, last, topicsServer, TWIN } from "./topics-fixture";

vi.mock("cytoscape", async () => {
  const { FakeCy: Fake } = await import("./topics-fixture");
  return { default: (options: { style: unknown }) => new Fake(options) };
});

beforeEach(prepare);
afterEach(() => unmountAll());

describe("the Topics views", () => {
  it("opens on the table, grouped under the core's cut, with the menu before it and Details beside it", async () => {
    const { fetched } = await topicsAt();
    expect(heading()).toBe("Topics · Table");
    expect(fetched.asks).toEqual([{ groups: "8", origins: undefined }]);
    expect(groups()).toEqual(["topic-0", "topic-1", "digital twin", "anomaly detection", "interoperability standards"]);
    expect(rows()).toEqual(["topic-0", "topic-1", TWIN, "anomaly detection", "interoperability standards"]);
    const twin = document.querySelector(`[data-topic-row][data-label="${TWIN}"]`) as HTMLElement;
    expect([...twin.querySelectorAll("td")].map((cell) => cell.textContent?.trim())).toEqual(["", TWIN, "5", "seed", "— · theme", "4"]);
    expect(document.querySelector('[data-split-second]')?.textContent).toContain("Choose a topic");
    expect(document.querySelector('[data-corpus-menu] [aria-current="page"]')?.textContent).toBe("Table");
    expect(document.querySelector("[data-split]")?.hasAttribute("data-tabbed")).toBe(false);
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
    expect(document.querySelector('[data-corpus-menu] [aria-current="page"]')?.textContent).toBe("Graph");
    expect(last().ids()).toEqual(["g:topic-0 +1", "g:digital twin +2", "b:semantic:g:digital twin +2|g:topic-0 +1"]);
    expect(last().layouts).toEqual(["circle", "cose"]);
    expect(last().fitted).toBe(1);
    expect(document.querySelector("#__________cytoscape_stylesheet")?.hasAttribute("hidden")).toBe(true);
    await switchTo("graph");
    expect(router.currentRoute.value.path).toBe("/corpus/topics/graph");
  });

  it("lists a clicked box's members in Details, opens it on a double-click, and selects a member from the list", async () => {
    const { topics } = await topicsAt("/corpus/topics/graph?groups=2");
    const cy = last();
    cy.emit("tap", cy.node("g:digital twin +2"));
    await settled();
    const details = document.querySelector('[data-split-second]') as HTMLElement;
    expect(details.querySelector("h3")?.textContent).toBe("digital twin +2");
    expect([...details.querySelectorAll("li")].map((item) => item.textContent?.trim())).toEqual(["topic-1", TWIN, "interoperability standards"]);
    cy.emit("dbltap", cy.node("g:digital twin +2"));
    await settled();
    expect(last().ids()).toContain(`t:${TWIN}`);
    expect(topics.expanded).toEqual(["digital twin +2"]);
    last().emit("tap", last().node("g:digital twin +2"));
    await settled();
    await click(button(TWIN, document.querySelector('[data-split-second]')!));
    expect(topics.settings.sel).toBe(TWIN);
    expect(topics.group).toBeNull();
  });

  it("selects a topic or paper on a tap, lets go on the background, and names a node on hover", async () => {
    const { topics, router } = await topicsAt("/corpus/topics/graph?groups=5&open=digital+twin");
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
    cy.emit("dbltap", cy.node("p:sample_dt_factory_2022"));
    await settled();
    expect(router.currentRoute.value.path).toBe("/paper/sample_dt_factory_2022");
  });

  it("opens and closes a topic's papers on a double-click, refusing a fourth", async () => {
    const { topics } = await topicsAt("/corpus/topics/graph?groups=5&open=topic-0&open=topic-1&open=anomaly+detection");
    const cy = last();
    cy.emit("dbltap", cy.node(`t:${TWIN}`));
    await settled();
    expect(topics.settings.open).toEqual(["topic-0", "topic-1", "anomaly detection"]);
    expect(document.querySelector("[data-topic-toolbar] [role='status']")?.textContent).toContain("three topics at a time");
    cy.emit("dbltap", cy.node("t:topic-0"));
    cy.emit("dbltap", { data: () => "edge" });
    await settled();
    expect(topics.settings.open).toEqual(["topic-1", "anomaly detection"]);
    expect(topics.capped).toBe(false);
  });

  it("repaints from the tokens when the theme changes, and lets cytoscape go on leaving the view", async () => {
    await topicsAt("/corpus/topics/graph");
    const cy = last();
    useThemeStore().cycle();
    await settled();
    expect(cy.styles).toHaveLength(2);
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
    const link = document.querySelector('[data-split-second] a') as HTMLAnchorElement;
    expect(link.getAttribute("href")).toBe("#/paper/sample_std_interop_2021");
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
  function shown(selector: string): boolean {
    return (document.querySelector(selector) as HTMLElement).style.display !== "none";
  }

  it("puts the table and Details in tabs, and shows Details when something is chosen", async () => {
    const { topics } = await topicsAt("/corpus/topics/table", 375);
    expect([...document.querySelectorAll('[role="tablist"][aria-label="Table | Details"] [role="tab"]')].map((found) => found.textContent)).toEqual(["Table", "Details"]);
    expect(shown("[data-split-first]")).toBe(true);
    expect(shown("[data-split-second]")).toBe(false);
    topics.selectGroup("topic-0");
    await settled();
    expect(shown("[data-split-second]")).toBe(true);
    expect(document.querySelector("[data-split-second] [data-topic-details]")?.textContent).toContain("topic-0");
  });

  it("fills the Graph tab with the graph and shows Details on a tap", async () => {
    await topicsAt("/corpus/topics/graph?groups=2", 375);
    expect(document.querySelector("[data-topic-canvas]")?.closest("[data-split-first] .flex-col.h-\\[60dvh\\]")).not.toBeNull();
    last().emit("tap", last().node("g:topic-0 +1"));
    await settled();
    expect(shown("[data-split-second]")).toBe(true);
    expect(document.querySelector("[data-split-second]")?.textContent).toContain("topic-0 +1");
  });

  it("says it is loading while the graph has not come", async () => {
    await topicsAt("/corpus/topics/table", 375, () => topicsServer(() => new Promise(() => {})));
    expect(document.querySelector('[data-pane="view"] [role="status"]')?.textContent).toContain("Loading the topic graph");
  });
});

describe("the ways to the Topics views", () => {
  it("are a link on the landing and the corpus menu's Topics group", async () => {
    topicsServer();
    await mountWithApp(AppShell, {}, "/");
    resize(1440);
    await settled();
    expect(document.querySelector("[data-topics-link]")?.getAttribute("href")).toBe("#/corpus/topics/table");
    unmountAll();
    await mountWithApp(AppShell, {}, "/corpus");
    resize(1440);
    await settled();
    expect([...document.querySelectorAll('[data-corpus-menu] [data-group="topics"] a')].map((found) => found.getAttribute("href"))).toEqual([
      "#/corpus/topics/table",
      "#/corpus/topics/graph",
      "#/corpus/topics/path",
      "#/corpus/topics/disagreements",
    ]);
  });
});
