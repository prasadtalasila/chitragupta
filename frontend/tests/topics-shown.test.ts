import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { Refusal } from "@/api/client";

import { unmountAll } from "./helpers";
import { key } from "./paper-dom";
import { button, chosen, click, popup, prepare, rows, settled, switchTo, topicsAt } from "./topics-dom";
import { ANOMALY, answerFor, element, filtered, GRAPH, last, topicsServer, TWIN } from "./topics-fixture";

vi.mock("cytoscape", async (original) => (await import("./topics-fixture")).headless(original));

const into = vi.fn(function (this: Element) {
  return this;
});

beforeEach(() => {
  prepare();
  into.mockClear();
  Element.prototype.scrollIntoView = into as never;
});
afterEach(() => unmountAll());

const sel = `sel=${encodeURIComponent(TWIN)}`;
const row = (label = TWIN) => button(label, document.querySelector(`[data-topic-row][data-label="${label}"]`)!);
const marked = () => [...document.querySelectorAll('[data-topic-row][aria-selected="true"]')].map((found) => found.getAttribute("data-label"));
const canvas = () => document.querySelector("[data-topic-canvas]") as HTMLElement;
const esc = () => key(document.activeElement!, { key: "Escape" });

describe("a topic shown on the other view, marked and with its popup closed", () => {
  it("Open in table goes to the table with the row chosen and in view, and the popup closed", async () => {
    const { router } = await topicsAt(`/corpus/topics/graph?${sel}&groups=2&edges=semantic`);
    await click(button("Open in table", popup()!));
    expect(router.currentRoute.value.path).toBe("/corpus/topics/table");
    expect(router.currentRoute.value.query).toEqual({ sel: TWIN, groups: "2", edges: "semantic", show: "row" });
    expect([popup(), marked(), document.activeElement]).toEqual([null, [TWIN], row()]);
    expect(into.mock.contexts).toEqual([row()]);
    router.back();
    await vi.waitFor(() => expect(chosen()).toBe(TWIN));
    expect(router.currentRoute.value.path).toBe("/corpus/topics/graph");
  });

  it("keeps the second press on Open in table from the row it lands on, and leaves the next press alone", async () => {
    const { topics } = await topicsAt(`/corpus/topics/graph?${sel}`);
    const press = async (target: HTMLElement) => {
      for (const type of ["pointerdown", "click"]) target.dispatchEvent(new MouseEvent(type, { bubbles: true, cancelable: true, clientX: 50, clientY: 50, detail: 1 }));
      await settled();
    };
    const now = vi.spyOn(performance, "now").mockReturnValue(1_000);
    await press(button("Open in table", popup()!));
    now.mockReturnValue(1_200);
    await press(row(ANOMALY));
    expect([topics.settings.sel, popup()]).toEqual([TWIN, null]);
    now.mockReturnValue(2_000);
    await press(row(ANOMALY));
    expect(chosen()).toBe(ANOMALY);
  });

  it("the table's popup offers Open in graph instead, which draws the graph around the topic", async () => {
    const { router, topics } = await topicsAt(`/corpus/topics/table?${sel}&groups=2`);
    await click(button("Open in graph", popup()!));
    expect(router.currentRoute.value.query).toEqual({ pin: [TWIN], sel: TWIN, groups: "2", show: "node" });
    expect([popup(), document.activeElement]).toEqual([null, canvas()]);
    expect(element(`t:${TWIN}`).classes()).toEqual(expect.arrayContaining(["selected", "chosen"]));
    topics.togglePin(TWIN);
    topics.togglePin(ANOMALY);
    await settled();
    expect(topics.settings.pins).toEqual([ANOMALY]);
  });

  it("keeps the choice when the graph cannot be read, and adds the topic once it can", async () => {
    const down = () => {
      const server = topicsServer();
      server.asked.mockImplementation((ask) => (ask.around && failing ? Promise.reject(new Refusal("no answer")) : Promise.resolve(answerFor(ask))));
      return server;
    };
    let failing = true;
    const { topics } = await topicsAt(`/corpus/topics/graph?pin=${encodeURIComponent(TWIN)}&${sel}&show=node`, 1440, down);
    expect(topics.settings.pins).toEqual([TWIN]);
    failing = false;
    await click(button("Try again"));
    expect(topics.settings.pins).toEqual([TWIN]);
    expect(element(`t:${TWIN}`).hasClass("selected")).toBe(true);
  });

  it("opens the group that hides the topic, where the groups are shown", async () => {
    const { topics } = await topicsAt(`/corpus/topics/graph?groups=2&grouped=1&${sel}&show=node`);
    expect([topics.settings.pins, topics.settings.opened, document.activeElement]).toEqual([[], ["digital twin +2"], canvas()]);
    expect(element(`t:${TWIN}`).hasClass("selected")).toBe(true);
  });

  it("only marks a topic the graph draws already, and brings it into the pane", async () => {
    const { topics, router } = await topicsAt(`/corpus/topics/graph?pin=${encodeURIComponent(ANOMALY)}`);
    vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockReturnValue({ left: 0, top: 0, right: 900, bottom: 700 } as DOMRect);
    last().panBy({ x: 2000, y: 0 });
    await router.push(`/corpus/topics/graph?pin=${encodeURIComponent(ANOMALY)}&${sel}&show=node`);
    await settled();
    expect([topics.settings.pins, document.activeElement]).toEqual([[ANOMALY], canvas()]);
    expect(element(`t:${TWIN}`).renderedPosition().x).toBeLessThan(900);
  });

  it("unfolds the group and clears the filter text that hide the row", async () => {
    const { router, topics } = await topicsAt("/corpus/topics/table?groups=2");
    await click(document.querySelector('[data-group="digital twin +2"] [aria-expanded]') as HTMLElement);
    await router.push(`/corpus/topics/table?groups=2&q=anomaly&${sel}&show=row`);
    await settled();
    expect([topics.settings.q, router.currentRoute.value.query]).toEqual(["", { groups: "2", sel: TWIN, show: "row" }]);
    expect([rows().includes(TWIN), document.activeElement, popup()]).toEqual([true, row(), null]);
  });

  it("leaves a filter text that keeps the row, and other groups folded", async () => {
    const { router, topics } = await topicsAt("/corpus/topics/table?groups=2");
    await click(document.querySelector('[data-group="topic-0 +1"] [aria-expanded]') as HTMLElement);
    await router.push(`/corpus/topics/table?groups=2&q=twin&${sel}&show=row`);
    await settled();
    expect([topics.settings.q, rows()]).toEqual(["twin", [TWIN, "topic-1"]]);
  });

  it("opens the popup from the marked row, and closing it there leaves nothing chosen", async () => {
    const { router } = await topicsAt(`/corpus/topics/table?${sel}&show=row`);
    expect(popup()).toBeNull();
    await click(row());
    expect([chosen(), router.currentRoute.value.query]).toEqual([TWIN, { sel: TWIN }]);
    esc();
    await settled();
    expect([popup(), marked(), router.currentRoute.value.query]).toEqual([null, [], {}]);
  });

  it("opens the popup from the marked node", async () => {
    const { router } = await topicsAt(`/corpus/topics/graph?groups=5&${sel}&show=node`);
    expect(popup()).toBeNull();
    element(`t:${TWIN}`).emit("tap");
    await settled();
    expect([chosen(), router.currentRoute.value.query]).toEqual([TWIN, { groups: "5", pin: [TWIN], sel: TWIN }]);
  });

  it("drops the mark with the next choice, whose popup opens without moving the table", async () => {
    const { router } = await topicsAt(`/corpus/topics/table?${sel}&show=row`);
    into.mockClear();
    await click(row(ANOMALY));
    expect([chosen(), router.currentRoute.value.query]).toEqual([ANOMALY, { sel: ANOMALY }]);
    expect(into).not.toHaveBeenCalled();
  });

  it("keeps the mark over another setting, and neither moves the table nor takes the focus again", async () => {
    const { topics, router } = await topicsAt(`/corpus/topics/table?${sel}&show=row`);
    into.mockClear();
    const slider = document.querySelector("[data-topic-search] input") as HTMLElement;
    slider.focus();
    topics.setGroups(2);
    topics.togglePin(ANOMALY);
    await settled();
    expect(router.currentRoute.value.query).toEqual({ sel: TWIN, groups: "2", pin: [ANOMALY], show: "row" });
    expect([popup(), marked(), document.activeElement]).toEqual([null, [TWIN], slider]);
    expect(into).not.toHaveBeenCalled();
  });

  it("lets the topic go by Esc on its row, not on another", async () => {
    const { topics, router } = await topicsAt(`/corpus/topics/table?${sel}&show=row`);
    key(row(ANOMALY), { key: "Escape" });
    await settled();
    expect(topics.settings.sel).toBe(TWIN);
    const taken = new KeyboardEvent("keydown", { key: "Escape", bubbles: true, cancelable: true });
    taken.preventDefault();
    row().dispatchEvent(taken);
    expect(topics.settings.sel).toBe(TWIN);
    esc();
    await settled();
    expect([topics.settings.sel, router.currentRoute.value.query, document.activeElement]).toEqual([null, {}, row()]);
  });

  it.each(["Esc", "a press on empty canvas"])("lets the topic go on the graph by %s, and does nothing with none marked", async (way) => {
    const { topics, router } = await topicsAt(`/corpus/topics/graph?groups=5&${sel}&show=node`);
    const go = async () => {
      if (way === "Esc") key(canvas(), { key: "Escape" });
      else last().emit("tap");
      await settled();
    };
    expect(topics.settings.sel).toBe(TWIN);
    await go();
    expect([topics.settings.sel, popup(), router.currentRoute.value.query]).toEqual([null, null, { groups: "5", pin: [TWIN] }]);
    await go();
    expect(topics.settings.sel).toBeNull();
  });

  it("opens the popup for what is no topic of the view, or marked for the other one", async () => {
    const { router } = await topicsAt(`/corpus/topics/table?${sel}&show=node`);
    expect(chosen()).toBe(TWIN);
    await router.push("/corpus/topics/table?sel=gone&show=row");
    await settled();
    expect(chosen()).toBe("gone");
  });

  it("shows the answer asked for over a marked topic", async () => {
    const uncovered = { ...GRAPH, uncovered: ["sample_std_interop_2021"] };
    await topicsAt(`/corpus/topics/table?${sel}&show=row`, 1440, () => topicsServer(() => Promise.resolve(uncovered)));
    await click(document.querySelector('[data-ask="uncovered"]') as HTMLElement);
    expect(chosen()).toBe("Uncovered papers");
  });

  it("waits for the groups before it takes the focus, and leaves it with a person who types", async () => {
    const mounted = await topicsAt("/corpus/topics/table?groups=2", 1440, () => topicsServer((origins) => Promise.resolve(filtered(origins))));
    const prompt = document.querySelector("textarea") ?? document.body.appendChild(document.createElement("textarea"));
    prompt.focus();
    await mounted.router.push(`/corpus/topics/table?${sel}&show=row`);
    await settled();
    expect(into.mock.contexts).toEqual([row()]);
    expect(document.activeElement).toBe(prompt);
  });

  it("opens the popup again on another view of the entry", async () => {
    await topicsAt(`/corpus/topics/table?${sel}&show=row`);
    await switchTo("graph");
    expect(chosen()).toBe(TWIN);
  });
});
