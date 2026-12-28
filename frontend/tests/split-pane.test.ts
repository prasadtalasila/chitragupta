import { afterEach, expect, it } from "vitest";
import { nextTick } from "vue";

import SplitPane from "@/outline/SplitPane.vue";
import { useLayoutStore } from "@/stores/layout";

import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";

afterEach(unmountAll);

it("measures itself where no pane holds it, and is two tabs, one shown, below two halves' width", async () => {
  const observer = stubResizeObserver();
  await mountWithApp(SplitPane, { labels: ["Paper", "Outline"] });
  useLayoutStore().setWidth(1440);
  const root = document.querySelector<HTMLElement>("[data-split]")!;
  observer.resize(root, 1000);
  await nextTick();
  expect(root.hasAttribute("data-tabbed")).toBe(false);
  observer.resize(root, 700);
  await nextTick();
  expect(root.querySelector('[role="tablist"]')!.getAttribute("aria-label")).toBe("Paper | Outline");
  const shown = () => ["first", "second"].filter((half) => root.querySelector<HTMLElement>(`[data-split-${half}]`)!.style.display !== "none");
  expect(shown()).toEqual(["first"]);
  root.querySelectorAll('[role="tab"]')[1]!.dispatchEvent(new MouseEvent("mousedown", { bubbles: true }));
  await nextTick();
  expect(shown()).toEqual(["second"]);
});
