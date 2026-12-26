import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { nextTick } from "vue";

import { useShellStore } from "@/stores/shell";

import { stubResizeObserver, unmountAll } from "./helpers";
import { stubLanding } from "./landing-dom";
import { stepButton, stepsAt } from "./steps-dom";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
});
afterEach(unmountAll);

describe("the outline page, from elsewhere", () => {
  it("opens with Retrieval from an old link, the prep strip and Send to section", async () => {
    const open = () => document.querySelector("[data-retrieval-toggle]")?.getAttribute("aria-pressed");
    const { router } = await stepsAt(observer, 1440, {}, "?step=outline");
    expect(document.querySelector("[data-step-view]")?.getAttribute("data-step-view")).toBe("outline");
    expect([open(), document.querySelector("[data-retrieval-pane]")]).toEqual(["false", null]);
    (document.querySelector('[data-prep-link="retrieval"]') as HTMLElement).click();
    await vi.waitFor(() => expect(router.currentRoute.value.query).toEqual({ step: "outline", retrieval: "open" }));
    await vi.waitFor(() => expect(document.querySelector("[data-retrieval]")).not.toBeNull());
    unmountAll();
    const old = await stepsAt(observer, 1440, {}, "?step=retrieval&section=x");
    expect(old.router.currentRoute.value.query).toEqual({ step: "outline", retrieval: "open", section: "x" });
    expect(open()).toBe("true");
    expect(document.querySelector("[data-retrieval]")).not.toBeNull();
    expect(document.querySelector('h1')!.textContent).toMatch(/^Outline · /);
    unmountAll();
    const sent = await stepsAt(observer, 1440, {}, "?step=scope");
    useShellStore().toast = { text: "Added", action: "Open outline", to: "/drafts/dt-overview/survey?step=outline&retrieval=open" };
    await nextTick();
    [...document.querySelectorAll<HTMLElement>("[data-toast] a, [data-toast] button")].find((found) => found.textContent!.includes("Open outline"))!.click();
    await vi.waitFor(() => expect(sent.router.currentRoute.value.query.retrieval).toBe("open"));
    await vi.waitFor(() => expect(open()).toBe("true"));
  });

  it.each([1440, 1000])("shows the outline when Outline is chosen from the strip or the menu while Retrieval is open, at %i px", async (width) => {
    const { router } = await stepsAt(observer, width, {}, "?step=outline&retrieval=open&section=x");
    const open = () => router.currentRoute.value.query.retrieval;
    const outline = () => document.querySelector<HTMLElement>("[data-outline-half]")!.style.display;
    (document.querySelector('[data-prep-link="outline"]') as HTMLElement).click();
    await vi.waitFor(() => expect(router.currentRoute.value.query).toEqual({ step: "outline", section: "x" }));
    await vi.waitFor(() => expect(outline()).toBe(""));
    (document.querySelector('[data-prep-link="retrieval"]') as HTMLElement).click();
    await vi.waitFor(() => expect(router.currentRoute.value.query).toEqual({ step: "outline", retrieval: "open", section: "x" }));
    if (width === 1000) {
      expect(outline()).toBe("none");
      useShellStore().corpusDrawerOpen = true;
      await vi.waitFor(() => expect(stepButton("outline")).not.toBeNull());
    }
    stepButton("outline").click();
    await vi.waitFor(() => expect(open()).toBeUndefined());
    await vi.waitFor(() => expect(outline()).toBe(""));
  });

  it("leaves Retrieval behind when another step is chosen", async () => {
    const { router } = await stepsAt(observer, 1440, {}, "?step=outline&retrieval=open");
    stepButton("scope").click();
    await vi.waitFor(() => expect(router.currentRoute.value.query).toEqual({ step: "scope" }));
  });
});
