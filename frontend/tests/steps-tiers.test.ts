import { mount } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { h } from "vue";

import ActionButton from "@/actions/ActionButton.vue";
import { ACTIONS } from "@/actions/actions";
import { TooltipProvider } from "@/components/ui/tooltip";
import { useLayoutStore } from "@/stores/layout";
import { useShellStore } from "@/stores/shell";

import ConfirmBind from "@/steps/ConfirmBind.vue";

import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { button, settle, stubLanding, tab, text } from "./landing-dom";
import { DRAFT, stepsAnswer, stepsEntry, stepsServer } from "./steps-data";
import { menu, stepsAt } from "./steps-dom";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
});

afterEach(unmountAll);

describe("the draft steps at 1024px", () => {
  it("draws one icon per shown group, opens that group's steps in a sheet that a choice closes, and the whole menu from the arrow", async () => {
    const { router } = await stepsAt(observer, 1024);
    expect(useLayoutStore().tier).toBe("medium");
    const icons = document.querySelector('nav[aria-label="Draft steps, icons"]')!;
    expect([...icons.querySelectorAll("button")].map((found) => found.getAttribute("aria-label"))).toEqual(["Show the draft steps", "Prepare", "Draft", "Review", "Cost", "Backup"]);
    expect(icons.querySelector('[aria-current="true"]')?.getAttribute("aria-label")).toBe("Draft");
    const review = button("Review");
    review.focus();
    review.click();
    await settle();
    expect(useShellStore().corpusDrawerOpen).toBe(true);
    expect(menu(document.querySelector('[role="dialog"]')!)).toEqual(["Review: Style: Text overlap: ✓Report, done"]);
    document.querySelector<HTMLButtonElement>('[role="dialog"] [data-step-id="style"]')!.click();
    await settle();
    expect(useShellStore().corpusDrawerOpen).toBe(false);
    expect(router.currentRoute.value.query.step).toBe("style");
    button("Show the draft steps").click();
    await settle();
    expect(menu(document.querySelector('[role="dialog"]')!)).toHaveLength(5);
  });

  it("opens the palette from the sheet, closing the sheet first", async () => {
    await stepsAt(observer, 1024);
    button("Show the draft steps").click();
    await settle();
    button("Advanced").click();
    await settle();
    button("+ Add a step").click();
    await settle();
    expect(useShellStore().corpusDrawerOpen).toBe(false);
    expect(document.querySelector("[data-step-palette]")).not.toBeNull();
  });
});

describe("the draft steps at 375px", () => {
  it("has a Steps tab with the menu, a Draft tab with the step, and the Agent; a choice goes to the Draft tab", async () => {
    const { router } = await stepsAt(observer, 375);
    expect([...document.querySelectorAll('[role="tab"]')].map((found) => found.textContent?.trim())).toEqual(["Steps", "Draft", "Agent"]);
    expect(tab("Draft").getAttribute("aria-selected")).toBe("true");
    expect(menu()).toHaveLength(5);
    expect(router.currentRoute.value.query.pane).toBeUndefined();
    expect(document.querySelector('[role="toolbar"][aria-label="Draft"]')).not.toBeNull();
    tab("Steps").dispatchEvent(new MouseEvent("mousedown", { bubbles: true }));
    await settle();
    expect(router.currentRoute.value.query.pane).toBe("steps");
    document.querySelector<HTMLButtonElement>('[data-step-id="report"]')!.click();
    await settle();
    expect(router.currentRoute.value.query).toMatchObject({ step: "report" });
    expect(router.currentRoute.value.query.pane).toBeUndefined();
    tab("Steps").dispatchEvent(new MouseEvent("mousedown", { bubbles: true }));
    await settle();
    button("Advanced").click();
    await settle();
    expect(button("+ Add a step")).toBeDefined();
  });

  it("says why the steps are not known", async () => {
    const entry = stepsEntry({ known: false, reason: "scope.md records no genre, so this draft's steps are not known.", stages: [], current: null });
    await stepsAt(observer, 375, { steps: stepsAnswer(entry) });
    expect(text()).toContain("scope.md records no genre");
  });
});

describe("an action button", () => {
  it("renders a write the same whether it is ready or not, but for the three marks of an unavailable one", () => {
    for (const found of ACTIONS.filter((each) => each.kind === "write")) {
      const render = (ready: boolean) =>
        mount({ render: () => h(TooltipProvider, () => h(ActionButton, { action: { ...found, ready } })) }).html()
          .replace(/ aria-disabled="true"| aria-describedby="unavailable-why"| border-dashed/g, "");
      expect(render(false)).toBe(render(true));
    }
  });

  it("runs a ready action on a click", async () => {
    const wrapper = mount(ActionButton, { props: { action: { ...ACTIONS[0]!, ready: true }, busy: true }, global: { stubs: { Tooltip: { template: "<div><slot /></div>" }, TooltipTrigger: { template: "<div><slot /></div>" }, TooltipContent: true } } });
    expect(wrapper.find("button").attributes("aria-busy")).toBe("true");
    await wrapper.find("button").trigger("click");
    expect(wrapper.emitted("run")).toHaveLength(1);
  });

  it("does nothing on a click while the action is unavailable, and says why on focus", async () => {
    const wrapper = mount({ render: () => h(TooltipProvider, () => h(ActionButton, { action: { ...ACTIONS[0]!, ready: false } })) }, { attachTo: document.body });
    await wrapper.find("button").trigger("click");
    expect(wrapper.findComponent(ActionButton).emitted("run")).toBeUndefined();
    await wrapper.find("button").trigger("focus");
    await vi.waitFor(() => expect(document.querySelector('[role="tooltip"]')?.textContent).toBe("Not yet available in the webapp"));
    wrapper.unmount();
  });
});

describe("the draft steps at 1280px", () => {
  it("draws the menu in its icon form when a wide Agent leaves the step too little room", async () => {
    localStorage.setItem("chitragupta.layout.agent", "700");
    await stepsAt(observer, 1280);
    expect([useLayoutStore().tier, useLayoutStore().yielded]).toEqual(["wide", true]);
    expect(document.querySelector('nav[aria-label="Draft steps, icons"]')).not.toBeNull();
  });
});

describe("closing what the steps open", () => {
  it("closes the palette on Esc", async () => {
    await stepsAt(observer);
    button("Advanced").click();
    await settle();
    button("+ Add a step").click();
    await settle();
    escape();
    await settle();
    expect(document.querySelector("[data-step-palette]")).toBeNull();
  });
});
function escape(): void {
  document.activeElement?.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
}

describe("closing the drawers and the dialog", () => {
  it("closes the bind dialog on Esc, binding nothing", async () => {
    const fetcher = stepsServer();
    await mountWithApp(ConfirmBind, { open: true, draft: DRAFT, title: "Twins at a glance" }, "/");
    await settle();
    escape();
    await settle();
    expect(fetcher.mock.calls.filter(([path]) => path === "/api/agent/scope")).toHaveLength(0);
  });
});
