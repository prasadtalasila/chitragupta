import { mount } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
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
import { stages, stepsAt } from "./steps-dom";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
});

afterEach(unmountAll);

describe("the draft steps at 1024px", () => {
  it("draws the rail's icon form, and opens the full rail in a sheet that a choice closes", async () => {
    const { router } = await stepsAt(observer, 1024);
    expect(useLayoutStore().tier).toBe("medium");
    const icons = document.querySelector('nav[aria-label="Draft steps, icons"]')!;
    expect([...icons.querySelectorAll("button")].map((found) => found.getAttribute("aria-label"))).toEqual([
      "Steps",
      "1. Scope, done",
      "2. Evidence, done",
      "3. Outline, not used",
      "4. Draft, current",
      "5. Check, pending",
      "6. Output, pending",
    ]);
    expect(icons.querySelector('[aria-current="step"]')?.getAttribute("aria-label")).toBe("4. Draft, current");
    const opener = button("Steps");
    opener.focus();
    opener.click();
    await settle();
    expect(useShellStore().corpusDrawerOpen).toBe(true);
    expect(stages()).toHaveLength(6);
    [...document.querySelectorAll<HTMLButtonElement>('[role="dialog"] [data-stage]')].at(-1)!.click();
    await settle();
    expect(useShellStore().corpusDrawerOpen).toBe(false);
    expect(router.currentRoute.value.query.step).toBe("render");
    button("5. Check, pending").click();
    await settle();
    expect(router.currentRoute.value.query.step).toBe("report");
    expect(useShellStore().corpusDrawerOpen).toBe(true);
  });

});

describe("the draft steps at 375px", () => {
  it("has a Steps tab with the rail and the step's body, a Draft tab with the document, and the Agent", async () => {
    const { router } = await stepsAt(observer, 375);
    expect([...document.querySelectorAll('[role="tab"]')].map((found) => found.textContent?.trim())).toEqual(["Steps", "Draft", "Agent"]);
    expect(tab("Steps").getAttribute("aria-selected")).toBe("true");
    expect(stages()).toHaveLength(6);
    expect(document.querySelector('[data-task="write"]')).not.toBeNull();
    tab("Draft").dispatchEvent(new MouseEvent("mousedown", { bubbles: true }));
    await settle();
    expect(router.currentRoute.value.query.pane).toBe("draft");
    expect(document.querySelector('[role="toolbar"][aria-label="Draft"]')).not.toBeNull();
    tab("Steps").dispatchEvent(new MouseEvent("mousedown", { bubbles: true }));
    await settle();
    expect(router.currentRoute.value.query.pane).toBeUndefined();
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
});

describe("the draft steps at 1280px", () => {
  it("draws the rail in its icon form when a wide Agent leaves the step too little room", async () => {
    localStorage.setItem("chitragupta.layout.agent", "700");
    await stepsAt(observer, 1280);
    expect([useLayoutStore().tier, useLayoutStore().yielded]).toEqual(["wide", true]);
    expect(document.querySelector('nav[aria-label="Draft steps, icons"]')).not.toBeNull();
  });
});

describe("closing what the steps open", () => {
  it("closes a read's sheet, the agenda and the confirmation on Esc", async () => {
    await stepsAt(observer, 1440, { steps: stepsAnswer(stepsEntry({ agenda: null })) }, "?step=check");
    button("Gate").click();
    await settle();
    escape();
    await settle();
    expect(document.querySelector('[role="dialog"]')).toBeNull();
    button("Show agenda").click();
    await settle();
    expect(text()).toContain("No agenda filed for this draft.");
    escape();
    await settle();
    expect(document.querySelector('[role="dialog"]')).toBeNull();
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
