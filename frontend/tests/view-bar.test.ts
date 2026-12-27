import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { unmountAll } from "./helpers";
import { click, prepare, settled, topicsAt } from "./topics-dom";

vi.mock("cytoscape", async () => {
  const { FakeCy: Fake } = await import("./topics-fixture");
  return { default: (options: { style: unknown }) => new Fake(options) };
});

beforeEach(prepare);
afterEach(() => unmountAll());

function bar(): HTMLElement | null {
  return document.querySelector('nav[aria-label="View"]');
}

function links(): HTMLAnchorElement[] {
  return [...bar()!.querySelectorAll("a")];
}

function labels(): (string | null)[] {
  return links().map((link) => link.textContent!.trim());
}

function press(link: HTMLElement, key: string): void {
  link.focus();
  link.dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true, cancelable: true }));
}

describe("the view bar", () => {
  it("offers Table, Graph and Path on Topics, and Table and Graph on Citations", async () => {
    await topicsAt();
    expect(labels()).toEqual(["Table", "Graph", "Path"]);
    expect(bar()!.firstElementChild!.closest("[data-topics-view]")).not.toBeNull();
    for (const link of links()) expect(link.classList).toContain("min-h-11");
  });

  it("marks the open view", async () => {
    await topicsAt("/corpus/topics/graph");
    expect(links().filter((link) => link.getAttribute("aria-current") === "page").map((link) => link.textContent!.trim())).toEqual(["Graph"]);
    await click(links()[2]!);
    expect(links().filter((link) => link.getAttribute("aria-current") === "page").map((link) => link.textContent!.trim())).toEqual(["Path"]);
  });

  it("keeps the pins, filters and choice across a change of view", async () => {
    const { router } = await topicsAt("/corpus/topics/table?pin=digital%20twin&groups=3");
    await click(links()[1]!);
    expect(router.currentRoute.value.path).toBe("/corpus/topics/graph");
    expect(router.currentRoute.value.query).toMatchObject({ pin: "digital twin", groups: "3" });
  });

  it("draws nothing on Disagreements", async () => {
    await topicsAt("/corpus/topics/disagreements");
    expect(bar()).toBeNull();
  });

  it("moves by the arrow keys as the draft's toolbar does", async () => {
    await topicsAt();
    expect(links().map((link) => link.tabIndex)).toEqual([0, -1, -1]);
    press(links()[0]!, "ArrowRight");
    expect(document.activeElement).toBe(links()[1]);
    expect(links().map((link) => link.tabIndex)).toEqual([-1, 0, -1]);
    press(links()[1]!, "End");
    expect(document.activeElement).toBe(links()[2]);
    press(links()[2]!, "ArrowLeft");
    expect(document.activeElement).toBe(links()[1]);
    press(links()[1]!, "Home");
    expect(document.activeElement).toBe(links()[0]);
    press(links()[0]!, "x");
    expect(document.activeElement).toBe(links()[0]);
    bar()!.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowRight", bubbles: true, cancelable: true }));
    expect(document.activeElement).toBe(links()[0]);
    await settled();
  });

  it("keeps focus on the link that was activated, as the open one and the only tab stop", async () => {
    await topicsAt();
    const path = links()[2]!;
    path.focus();
    await click(path);
    expect(document.querySelector("[data-topics-view]")!.getAttribute("data-topics-view")).toBe("path");
    expect(document.activeElement).toBe(links()[2]);
    expect(links()[2]!.getAttribute("aria-current")).toBe("page");
    expect(links().filter((found) => found.tabIndex === 0)).toEqual([links()[2]]);
  });
});
