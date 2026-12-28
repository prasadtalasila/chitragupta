import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Router } from "vue-router";

import { unmountAll } from "./helpers";
import { button, chosen, click, popup, prepare, resize, settled, topicsAt } from "./topics-dom";
import { ANOMALY, element, filtered, topicsServer, TWIN } from "./topics-fixture";

vi.mock("cytoscape", async (original) => (await import("./topics-fixture")).headless(original));

const into = vi.fn();

beforeEach(() => {
  prepare();
  into.mockClear();
  Element.prototype.scrollIntoView = into as never;
});
afterEach(() => unmountAll());

const sel = `sel=${encodeURIComponent(TWIN)}`;
const SHOWN = `/corpus/topics/table?${sel}&show=row`;
const row = (label = TWIN) => button(label, document.querySelector(`[data-topic-row][data-label="${label}"]`)!);
const place = (router: Router) => (router.options.history.state as { position: number }).position;

async function type(text: string) {
  const box = document.querySelector("[data-topic-search] input") as HTMLInputElement;
  box.focus();
  box.value = text;
  box.dispatchEvent(new Event("input"));
  await settled();
}

async function goes(router: Router, way: "back" | "forward", path: string) {
  router[way]();
  await vi.waitFor(() => expect(router.currentRoute.value.path).toBe(path));
  await settled();
}

describe("the arrival of a topic shown on a view", () => {
  it("is handled once, so a new width keeps the filter, the place and the focus", async () => {
    const { router, topics } = await topicsAt(SHOWN);
    expect(into).toHaveBeenCalledTimes(1);
    await type("anomaly");
    for (const width of [1000, 390, 1440]) {
      resize(width);
      await settled();
      expect([topics.settings.q, router.currentRoute.value.query]).toEqual(["anomaly", { sel: TWIN, q: "anomaly", show: "row" }]);
      expect(document.activeElement?.closest("[data-topic-row]") ?? null).toBeNull();
    }
    expect(into).toHaveBeenCalledTimes(1);
  });

  it("is placed once when the width changes while the graph is still loading", async () => {
    let answer!: () => void;
    const late = new Promise<void>((resolve) => (answer = resolve));
    await topicsAt(SHOWN, 1440, () => topicsServer(() => late.then(() => filtered())));
    expect(into).not.toHaveBeenCalled();
    resize(1000);
    await settled();
    resize(390);
    await settled();
    answer();
    await settled();
    expect([into.mock.calls.length, document.activeElement, popup()]).toEqual([1, row(), null]);
    resize(1440);
    await settled();
    expect(into).toHaveBeenCalledTimes(1);
  });

  it("keeps closed at a new width the group closed on the graph since", async () => {
    const { topics } = await topicsAt(`/corpus/topics/graph?groups=2&grouped=1&${sel}&show=node`);
    expect(topics.settings.opened).toEqual(["digital twin +2"]);
    topics.closeAll();
    await settled();
    resize(1000);
    await settled();
    expect(topics.settings.opened).toEqual([]);
    expect(element("g:digital twin +2").hasClass("group")).toBe(true);
  });

  it("is handled again after a reload", async () => {
    await topicsAt(SHOWN);
    const { position } = window.history.state as { position: number };
    unmountAll();
    const { router } = await topicsAt(SHOWN);
    expect([place(router), into.mock.calls.length]).toEqual([position, 2]);
  });

  it("is handled again by a new Open in table to the same topic", async () => {
    await topicsAt(`/corpus/topics/graph?${sel}`);
    await click(button("Open in table", popup()!));
    await click(row());
    await click(button("Open in graph", popup()!));
    element(`t:${TWIN}`).emit("tap");
    await settled();
    await click(button("Open in table", popup()!));
    expect(into).toHaveBeenCalledTimes(2);
    expect(document.activeElement).toBe(row());
  });

  it("is handled again by the browser's Back and Forward onto it, from another page too", async () => {
    const { router } = await topicsAt(`/corpus/topics/graph?${sel}`);
    await click(button("Open in table", popup()!));
    await goes(router, "back", "/corpus/topics/graph");
    await goes(router, "forward", "/corpus/topics/table");
    expect(into).toHaveBeenCalledTimes(2);
    await router.push("/corpus/usage");
    await settled();
    await goes(router, "back", "/corpus/topics/table");
    expect(into).toHaveBeenCalledTimes(3);
    expect([popup(), document.activeElement]).toEqual([null, row()]);
  });

  it("is handled for each of two entries at one place in the history", async () => {
    const { router } = await topicsAt("/corpus/usage");
    await router.push(SHOWN);
    await settled();
    const at = place(router);
    await goes(router, "back", "/corpus/usage");
    await router.push(SHOWN);
    await settled();
    expect(place(router)).toBe(at);
    expect(into).toHaveBeenCalledTimes(2);
  });

  it("is handled again for the same link pasted after its popup was opened, or for another topic", async () => {
    const { router } = await topicsAt(SHOWN);
    await click(row());
    expect(chosen()).toBe(TWIN);
    await router.replace(SHOWN);
    await settled();
    expect(into).toHaveBeenCalledTimes(2);
    await router.replace(`/corpus/topics/table?sel=${encodeURIComponent(ANOMALY)}&show=row`);
    await settled();
    expect(into).toHaveBeenCalledTimes(3);
    expect(document.activeElement).toBe(row(ANOMALY));
  });
});
