import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { unmountAll } from "./helpers";
import { button, chosen, click, popup, prepare, resize, settled, topicsAt } from "./topics-dom";
import { element, last, TWIN } from "./topics-fixture";

vi.mock("cytoscape", async (original) => (await import("./topics-fixture")).headless(original));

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
    await topicsAt(`/corpus/topics/graph?pin=${encodeURIComponent(TWIN)}`);
    element(`t:${TWIN}`).emit("tap");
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
    expect(element(`t:${TWIN}`).hasClass("path")).toBe(true);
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
    const { router } = await topicsAt("/corpus/topics/graph?grouped=1&groups=2");
    element("g:topic-0 +1").emit("tap");
    await settled();
    await router.push("/corpus/usage");
    await settled();
    await router.push("/corpus/topics/graph?grouped=1&groups=2");
    await settled();
    expect(popup()).toBeNull();
  });

  it("keeps a linked topic that the link's own filter hides, and lets it go once a graph that held it loses it", async () => {
    const { topics, router } = await topicsAt("/corpus/topics/table");
    await router.push(`/corpus/topics/table?origins=emergent&sel=${encodeURIComponent(TWIN)}`);
    await settled();
    expect(chosen()).toBe(TWIN);
    await router.push(`/corpus/topics/table?sel=${encodeURIComponent(TWIN)}`);
    await settled();
    topics.setOrigin("seed", false);
    await settled();
    expect(popup()).toBeNull();
  });

  it("closes when a filter removes the choice", async () => {
    const { topics } = await topicsAt(`/corpus/topics/table?sel=${encodeURIComponent(TWIN)}`);
    expect(chosen()).toBe(TWIN);
    topics.setOrigin("seed", false);
    await settled();
    expect([topics.settings.sel, popup()]).toEqual([null, null]);
  });

  it("closes when a new cut no longer has the group, and stays closed when the group is back", async () => {
    const { topics } = await topicsAt("/corpus/topics/graph?grouped=1&groups=2");
    element("g:topic-0 +1").emit("tap");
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

  it("says that a linked topic is gone, and closes", async () => {
    const { topics } = await topicsAt("/corpus/topics/table?sel=no+such+topic");
    expect(chosen()).toBe("no such topic");
    expect(popup()!.textContent).toContain("This topic is no longer in the graph.");
    await close();
    expect([topics.settings.sel, popup()]).toEqual([null, null]);
  });

  it("shows a linked topic in place of a group left open", async () => {
    const { router } = await topicsAt("/corpus/topics/graph?grouped=1&groups=2");
    element("g:topic-0 +1").emit("tap");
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
    const { topics } = await topicsAt("/corpus/topics/graph?grouped=1&groups=2");
    const group = element("g:digital twin +2");
    const { x1 } = group.renderedBoundingBox();
    vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockImplementation(function (this: HTMLElement) {
      return { left: this.matches("[data-detail-popup]") ? x1 + 20 : 0, top: 0, right: 900, bottom: 700 } as DOMRect;
    });
    group.emit("tap");
    await settled();
    expect(group.renderedBoundingBox().x2).toBeLessThanOrEqual(x1 + 20);
    const pan = { ...last().pan() };
    topics.select(TWIN);
    await settled();
    expect(last().pan()).toEqual(pan);
    topics.select("gone");
    await settled();
    expect(last().pan()).toEqual(pan);
  });
});
