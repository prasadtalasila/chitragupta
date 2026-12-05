import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { unmountAll } from "./helpers";
import { click, groups, prepare, readout, settled, slide, switchTo, topicsAt } from "./topics-dom";
import { FakeCy, last } from "./topics-fixture";

vi.mock("cytoscape", async () => {
  const { FakeCy: Fake } = await import("./topics-fixture");
  return { default: (options: { style: unknown }) => new Fake(options) };
});

beforeEach(prepare);
afterEach(() => unmountAll());

describe("every setting survives the switch, both ways", () => {
  it("keeps the Groups cut", async () => {
    await topicsAt();
    await slide(2);
    await switchTo("graph");
    expect(readout()).toBe("2");
    expect(last().ids()).toHaveLength(3);
    await slide(5);
    await switchTo("table");
    expect(readout()).toBe("5");
    expect(groups()).toHaveLength(5);
  });

  it("keeps the table's sort and the canvas's zoom and pan, each in its own view", async () => {
    const { topics } = await topicsAt();
    await click(document.querySelector('[data-sort="papers"]') as HTMLElement);
    await switchTo("graph");
    const cy = last();
    cy.viewport({ zoom: 2, pan: { x: 30, y: -10 } });
    cy.emit("viewport", cy, null);
    await switchTo("table");
    expect(document.querySelector('[data-sort="papers"]')?.closest("th")?.getAttribute("aria-sort")).toBe("ascending");
    expect(topics.viewport).toEqual({ zoom: 2, pan: { x: 30, y: -10 } });
    await switchTo("graph");
    expect(last()).not.toBe(cy);
    expect([last().zoom(), last().pan(), last().fitted]).toEqual([2, { x: 30, y: -10 }, 0]);
  });

  it("caps the zoom a fit gives a small graph", async () => {
    vi.spyOn(FakeCy.prototype, "fit").mockImplementation(function (this: FakeCy) {
      this.zoom(3);
    });
    await topicsAt("/topics/graph");
    expect(last().zoom()).toBe(1.25);
  });

  it("restores a selected group's members in the phone's sheet after a switch", async () => {
    const { topics } = await topicsAt("/topics/graph?groups=2", 375);
    last().emit("tap", last().node("g:topic-0 +1"));
    await switchTo("table");
    expect(topics.group).toBe("topic-0 +1");
    expect(document.querySelector('[data-pane="topics"] [data-topic-details]')?.textContent).toContain("topic-0 +1");
  });

  it("opens a shared link in either view with its settings, and a bare link with the defaults", async () => {
    const { topics, router } = await topicsAt("/topics/graph?groups=2&q=twin");
    expect(topics.settings).toMatchObject({ groups: 2, q: "twin" });
    await router.push("/topics");
    await settled();
    expect(topics.settings).toMatchObject({ groups: 8, q: "" });
    topics.setGroups(3);
    await settled();
    expect(router.currentRoute.value.fullPath).toBe("/topics?groups=3");
  });
});

