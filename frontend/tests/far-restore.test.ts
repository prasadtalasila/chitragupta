import { flushPromises, type VueWrapper } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { nextTick } from "vue";

import * as client from "@/api/client";
import { ResizableHandle } from "@/components/ui/resizable";
import AppShell from "@/shell/AppShell.vue";
import PaneHandle from "@/shell/PaneHandle.vue";
import SidePanel from "@/shell/SidePanel.vue";
import { useLayoutStore } from "@/stores/layout";

import { mountWithApp, OUTLINE, stubResizeObserver, unmountAll } from "./helpers";

async function settle() {
  await flushPromises();
  await nextTick();
  await new Promise((done) => requestAnimationFrame(done));
  await flushPromises();
}

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  localStorage.clear();
  observer = stubResizeObserver();
  vi.spyOn(client, "getStatus").mockResolvedValue({ project: "demo", version: "7.7.9", min_passage_chars: 0 });
  vi.stubGlobal("fetch", vi.fn(() => new Promise(() => undefined)));
  vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockReturnValue({ width: 1440, height: 800 } as DOMRect);
});

afterEach(unmountAll);

async function shellAt(at: string): Promise<VueWrapper> {
  const { wrapper } = await mountWithApp(AppShell, {}, at);
  observer.resize(document.querySelector("body [data-tier]") as HTMLElement, 1440);
  await settle();
  for (const group of document.querySelectorAll("[data-panel-group-id]:not([data-panel])")) observer.resize(group, 1440);
  await settle();
  return wrapper;
}

function dragging(wrapper: VueWrapper, pane: string, on: boolean): void {
  const handle = wrapper.findAllComponents(PaneHandle).find((found) => found.props("pane") === pane)!;
  handle.findComponent(ResizableHandle).vm.$emit("dragging", on);
}

function widen(wrapper: VueWrapper, pane: string, px: number): void {
  (wrapper.findAllComponents(SidePanel).find((found) => found.props("pane") === pane)!.vm as unknown as { resize(px: number): void }).resize(px);
}

describe("a pointer drag that Reka let take a far pane's width", () => {
  it("gives the Outline step's Corpus its width back from the Agent, holding the rail's form until the drag ends", async () => {
    const wrapper = await shellAt(OUTLINE);
    const layout = useLayoutStore();
    expect(layout.inner).toBe("corpus");
    const yielded = layout.yielded;
    dragging(wrapper, "agent", true);
    layout.handle(true);
    widen(wrapper, "agent", 1000);
    await settle();
    expect(layout.collapsed.corpus).toBe(true);
    expect(layout.heldYield).toBe(yielded);
    dragging(wrapper, "agent", false);
    await settle();
    expect(layout.collapsed.corpus).toBe(false);
    expect(layout.widths.corpus).toBe(260);
    expect(layout.handling).toBe(false);
    expect(layout.heldYield).toBeNull();
  });

  it("gives the reader's results list its width back, and moves nothing when the drag took from no far pane", async () => {
    const wrapper = await shellAt("/paper/sample_dt_overview_2024");
    const layout = useLayoutStore();
    dragging(wrapper, "agent", true);
    layout.handle(true);
    widen(wrapper, "agent", 820);
    await settle();
    expect(layout.widths.list).toBeLessThan(260);
    dragging(wrapper, "agent", false);
    await settle();
    expect(layout.widths.list).toBe(260);
    const agent = layout.widths.agent;
    dragging(wrapper, "list", true);
    dragging(wrapper, "list", false);
    await settle();
    expect(layout.widths).toMatchObject({ list: 260, agent });
  });

  it("lets go of a held yield when the window changes width, since the drag that held it was dropped", async () => {
    await shellAt(OUTLINE);
    const layout = useLayoutStore();
    layout.holdYield(true);
    layout.setWidth(1440);
    expect(layout.heldYield).not.toBeNull();
    layout.setWidth(1300);
    expect(layout.heldYield).toBeNull();
  });
});
