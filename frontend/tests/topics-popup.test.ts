import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { Refusal } from "@/api/client";

import { unmountAll } from "./helpers";
import { button, chosen, click, popup, prepare, resize, settled, topicsAt } from "./topics-dom";
import { ANOMALY, answerFor, FACTORY, last, topicsServer, TWIN } from "./topics-fixture";

vi.mock("cytoscape", async () => {
  const { FakeCy: Fake } = await import("./topics-fixture");
  return { default: (options: { style: unknown }) => new Fake(options) };
});

beforeEach(prepare);
afterEach(() => unmountAll());

describe("the details popup of the Topics views", () => {
  const close = () => click(document.querySelector('[data-detail-popup] [aria-label="Close"]') as HTMLElement);
  const row = (label: string) => button(label, document.querySelector(`[data-topic-row][data-label="${label}"]`)!);
  const pair = `pin=${encodeURIComponent(TWIN)}&pin=interoperability+standards`;

  it("opens on a click, closes on ✕ and lets the choice go, with the focus back on the row", async () => {
    const { topics, router } = await topicsAt();
    row(TWIN).focus();
    await click(row(TWIN));
    expect(popup()!.contains(document.activeElement)).toBe(true);
    expect(document.querySelector("[data-topic-toolbar]")!.closest("[inert]")).not.toBeNull();
    expect(document.querySelector("[data-view-bar]")!.closest("[inert]")).toBeNull();
    await close();
    expect([topics.settings.sel, popup()]).toEqual([null, null]);
    expect(router.currentRoute.value.query).toEqual({});
    expect(document.activeElement).toBe(row(TWIN));
  });

  it("gives the focus to the graph after a node chosen on it", async () => {
    await topicsAt("/corpus/topics/graph");
    last().emit("tap", last().node(`t:${TWIN}`));
    await settled();
    await close();
    expect(document.activeElement).toBe(document.querySelector("[data-topic-canvas]"));
  });

  it("keeps a path drawn when its answer is closed, and shows the answer again only once another is asked for", async () => {
    const { topics } = await topicsAt(`/corpus/topics/graph?${pair}&ask=path-semantic&sel=topic-0`);
    expect(chosen()).toBe(`${TWIN} and interoperability standards`);
    await close();
    expect(popup()).toBeNull();
    expect(topics.settings.answer).toBe("path-semantic");
    expect(last().classesOf(`t:${TWIN}`)).toContain("path");
    topics.select("topic-1");
    await settled();
    expect(chosen()).toBe("topic-1");
    await close();
    topics.ask("why");
    await settled();
    expect(popup()!.querySelector("h3")?.textContent).toBe("Why no edge?");
  });

  it("keeps a closed Disagreements answer closed when a topic is pinned, and opens it again from a later link", async () => {
    const { topics, router } = await topicsAt("/corpus/topics/table?ask=grid");
    expect(chosen()).toBe("Disagreements");
    await close();
    topics.togglePin(TWIN);
    await settled();
    expect(popup()).toBeNull();
    resize(1024);
    await settled();
    expect(popup()).toBeNull();
    await router.push("/corpus/usage");
    await settled();
    await router.push("/corpus/topics/table?ask=grid");
    await settled();
    expect(chosen()).toBe("Disagreements");
  });

  it("does not bring back a group left open on another page", async () => {
    const { router } = await topicsAt("/corpus/topics/graph?groups=2");
    last().emit("tap", last().node("g:topic-0 +1"));
    await settled();
    await router.push("/corpus/usage");
    await settled();
    await router.push("/corpus/topics/graph?groups=2");
    await settled();
    expect(popup()).toBeNull();
  });

  it.each(["removed", "closed"])("closes when the chosen paper's node goes, its topic %s, and keeps one that another topic holds", async (how) => {
    const { topics } = await topicsAt(`/corpus/topics/graph?groups=5&open=${encodeURIComponent(TWIN)}&open=${encodeURIComponent(ANOMALY)}`);
    last().emit("tap", last().node(`p:${FACTORY}`));
    await settled();
    topics.toggleOpen(ANOMALY);
    await settled();
    expect(chosen()).toBe(FACTORY);
    if (how === "closed") topics.toggleOpen(TWIN);
    else topics.setOrigin("seed", false);
    await settled();
    expect([topics.settings.paper, popup()]).toEqual([null, null]);
  });

  it.each([
    ["a pasted link", []],
    ["the browser's Back", ["back"]],
    ["another page", ["/corpus/usage"]],
  ])("shows a linked paper whose topic was open before, by %s", async (_, by) => {
    const open = encodeURIComponent(TWIN);
    const link = `?groups=5&sel=${open}&paper=${FACTORY}`;
    const first = by[0] === "back" ? `/corpus/topics/graph${link}` : `/corpus/topics/graph?groups=5&open=${open}`;
    const { topics, router } = await topicsAt(first);
    if (by[0] === "back") {
      await router.push(`/corpus/topics/graph?groups=5&open=${open}&paper=${FACTORY}`);
      await settled();
      router.back();
      await new Promise((done) => setTimeout(done, 20));
    } else {
      if (by[0]) await router.push(by[0]);
      await settled();
      await router.push(`/corpus/topics/${by[0] ? "table" : "graph"}${link}`);
    }
    await settled();
    expect(router.currentRoute.value.query.open).toBeUndefined();
    expect([topics.settings.paper, topics.settings.sel, chosen()]).toEqual([FACTORY, TWIN, FACTORY]);
  });

  it("keeps a linked topic and paper that the link's own Nodes choice hides, and lets the topic go once a graph that held it loses it", async () => {
    const { topics, router } = await topicsAt(`/corpus/topics/graph?groups=5&open=${encodeURIComponent(TWIN)}`);
    await router.push(`/corpus/topics/graph?groups=5&origins=emergent&open=${encodeURIComponent(TWIN)}&sel=${encodeURIComponent(TWIN)}&paper=${FACTORY}`);
    await settled();
    expect([topics.settings.paper, topics.settings.sel]).toEqual([FACTORY, TWIN]);
    await router.push(`/corpus/topics/graph?groups=5&sel=${encodeURIComponent(TWIN)}`);
    await settled();
    expect(chosen()).toBe(TWIN);
    topics.setOrigin("seed", false);
    await settled();
    expect(popup()).toBeNull();
  });

  it("keeps a linked paper that no graph drew", async () => {
    await topicsAt(`/corpus/topics/graph?groups=5&paper=${FACTORY}`);
    expect(chosen()).toBe(FACTORY);
  });

  it("closes when a filter removes the choice", async () => {
    const { topics } = await topicsAt(`/corpus/topics/table?sel=${encodeURIComponent(TWIN)}`);
    expect(chosen()).toBe(TWIN);
    topics.setOrigin("seed", false);
    await settled();
    expect([topics.settings.sel, popup()]).toEqual([null, null]);
  });

  it("closes when a new cut no longer has the group, and stays closed when the group is back", async () => {
    const { topics } = await topicsAt("/corpus/topics/graph?groups=2");
    last().emit("tap", last().node("g:topic-0 +1"));
    await settled();
    topics.setOrigin("seed", false);
    await settled();
    expect(chosen()).toBe("topic-0 +1");
    for (const groups of [5, 2]) {
      topics.setGroups(groups);
      await settled();
      expect(popup()).toBeNull();
    }
  });

  it("says why a linked topic cannot be shown, and closes", async () => {
    const gone = () => {
      const server = topicsServer();
      server.asked.mockImplementation((ask) => (ask.phrase ? Promise.reject(new Refusal("404", "", { reason: "not_found", message: "No topic matched", exit_code: 1 })) : Promise.resolve(answerFor(ask))));
      return server;
    };
    const { topics } = await topicsAt("/corpus/topics/table?sel=no+such+topic", 1440, gone);
    expect(chosen()).toBe("no such topic");
    expect(popup()!.textContent).toContain("No topic matched");
    await close();
    expect([topics.settings.sel, popup()]).toEqual([null, null]);
  });

  it("shows a linked topic in place of a group left open", async () => {
    const { router } = await topicsAt("/corpus/topics/graph?groups=2");
    last().emit("tap", last().node("g:topic-0 +1"));
    await settled();
    await router.push(`/corpus/topics/table?sel=${encodeURIComponent(TWIN)}`);
    await settled();
    expect(chosen()).toBe(TWIN);
  });

  it("has the focus after a link from another page, with the graph already read", async () => {
    const { router } = await topicsAt();
    await router.push("/corpus/usage");
    await settled();
    await router.push(`/corpus/topics/table?sel=${encodeURIComponent(TWIN)}`);
    await settled();
    expect(document.activeElement).toBe(document.querySelector("[data-popup-body]"));
  });

  it("keeps the choice when the window changes tier with the popup open", async () => {
    const { topics } = await topicsAt(`/corpus/topics/graph?sel=${encodeURIComponent(TWIN)}`);
    for (const width of [1024, 375, 1440]) {
      resize(width);
      await settled();
      expect([topics.settings.sel, chosen()]).toEqual([TWIN, TWIN]);
      expect(popup()!.contains(document.activeElement)).toBe(true);
    }
  });

  it("leaves Esc to the popup and Ctrl+K to the search box", async () => {
    const { topics } = await topicsAt(`/corpus/topics/table?sel=${encodeURIComponent(TWIN)}`);
    document.activeElement!.dispatchEvent(new KeyboardEvent("keydown", { key: "k", ctrlKey: true, bubbles: true }));
    await vi.waitFor(() => expect(document.activeElement?.closest("[data-search-box]")).not.toBeNull());
    expect(chosen()).toBe(TWIN);
    (document.querySelector("[data-popup-body]") as HTMLElement).focus();
    document.activeElement!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    await settled();
    expect(topics.settings.sel).toBeNull();
  });

  it("moves the graph so the chosen node is not under the popup, the group's own node for a topic in a closed one", async () => {
    const { topics } = await topicsAt("/corpus/topics/graph?groups=2");
    vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockImplementation(function (this: HTMLElement) {
      const popped = this.matches("[data-detail-popup]");
      return { left: popped ? 500 : 0, top: 0, right: 800, bottom: 600 } as DOMRect;
    });
    last().boxes["g:digital twin +2"] = { x1: 480, y1: 100, x2: 540, y2: 160 };
    last().emit("tap", last().node("g:digital twin +2"));
    await settled();
    topics.select(TWIN);
    await settled();
    expect(last().panned).toContainEqual({ x: -48, y: 0 });
    const moves = last().panned.length;
    topics.selectPaper(FACTORY);
    await settled();
    expect(last().panned).toHaveLength(moves);
  });
});
