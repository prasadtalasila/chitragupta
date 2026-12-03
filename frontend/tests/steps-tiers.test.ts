import { mount } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { h } from "vue";

import ActionButton from "@/actions/ActionButton.vue";
import { ACTIONS } from "@/actions/actions";
import { TooltipProvider } from "@/components/ui/tooltip";
import { useCorpusStore } from "@/stores/corpus";
import { useLayoutStore } from "@/stores/layout";
import { useShellStore } from "@/stores/shell";

import { answer, OVERVIEW, ROWS, summary } from "./corpus-data";
import ConfirmBind from "@/steps/ConfirmBind.vue";

import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { button, settle, stubLanding, tab, text } from "./landing-dom";
import { key, stubPage } from "./paper-dom";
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
    expect(router.currentRoute.value.query.step).toBe("output");
    button("5. Check, pending").click();
    await settle();
    expect(router.currentRoute.value.query.step).toBe("check");
    expect(useShellStore().corpusDrawerOpen).toBe(true);
  });

  it("shows the Outline step's Corpus list in its own drawer, and opens a paper from it", async () => {
    stepsServer();
    const { router } = await stepsAt(observer, 1024, {}, "?step=outline");
    button("Corpus").click();
    await settle();
    expect(document.querySelector('[role="dialog"] [data-pane="corpus"]')).not.toBeNull();
    useCorpusStore().$patch({ rows: [...ROWS] });
    await router.replace({ query: { step: "outline", paper: ROWS[0]!.citekey } });
    await settle();
    expect(text()).not.toContain("Choose a paper in the Corpus list.");
  });
});

describe("the draft steps at 375px", () => {
  it("is the Steps tab, with Continue opening the current stage full screen and Steps going back", async () => {
    await stepsAt(observer, 375);
    expect([...document.querySelectorAll('[role="tab"]')].map((found) => found.textContent?.trim())).toEqual(["Steps", "Agent"]);
    expect(tab("Steps").getAttribute("aria-selected")).toBe("true");
    expect(stages()).toHaveLength(6);
    button("Continue: Task write").click();
    await settle();
    expect(document.querySelector('[data-task="write"]')).not.toBeNull();
    button("Steps").click();
    await settle();
    expect(stages()).toHaveLength(6);
  });

  it("offers no Continue when the steps are not known", async () => {
    const entry = stepsEntry({ known: false, reason: "scope.md records no genre, so this draft's steps are not known.", stages: [], current: null });
    await stepsAt(observer, 375, { steps: stepsAnswer(entry) });
    expect(text()).toContain("scope.md records no genre");
    expect(text()).not.toContain("Continue:");
  });

  it("names a done stage's first task on Continue", async () => {
    await stepsAt(observer, 375, {}, "?step=scope");
    expect(button("Continue: Task open")).toBeDefined();
  });

  it("opens a paper from the Outline step's list full screen, and goes back to the list", async () => {
    const fetcher = stepsServer();
    fetcher.mockImplementation((path: string) => (path.startsWith("/api/corpus/ledger") ? answer({ ...summary(), view: "items", rows: [...ROWS] }) : new Promise(() => undefined)));
    const { router } = await stepsAt(observer, 375, {}, "?step=outline");
    button("Continue: Task queries").click();
    await settle();
    expect(document.querySelector('[data-pane="corpus"]')).not.toBeNull();
    await router.replace({ query: { step: "outline", paper: ROWS[0]!.citekey } });
    await settle();
    button("Back to the corpus").click();
    await settle();
    expect(router.currentRoute.value.query.paper).toBeUndefined();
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

describe("the Outline step's Corpus list", () => {
  function listbox(): HTMLElement {
    return [...document.querySelectorAll<HTMLElement>('[data-pane="corpus"] [role="listbox"]')].at(-1)!;
  }

  it("opens a paper beside the list at 1440px, and marks it in the list", async () => {
    stubPage();
    observer = stubResizeObserver();
    const { router } = await stepsAt(observer, 1440, {}, "?step=outline");
    listbox().focus();
    key(listbox(), { key: "Enter" });
    await settle();
    expect(router.currentRoute.value.query.paper).toBe(OVERVIEW);
    expect(router.currentRoute.value.path).toBe(`/draft/${DRAFT}`);
    expect(listbox().querySelector('[aria-current="true"]')).not.toBeNull();
  });

  it("closes its drawer on opening a paper at 1024px", async () => {
    stubPage();
    observer = stubResizeObserver();
    const { router } = await stepsAt(observer, 1024, {}, "?step=outline");
    button("Corpus").click();
    await settle();
    listbox().focus();
    key(listbox(), { key: "Enter" });
    await settle();
    expect(router.currentRoute.value.query.paper).toBe(OVERVIEW);
    expect(useShellStore().outlineCorpusOpen).toBe(false);
  });

  it("draws the rail in its icon form when the step's list leaves no room at 1280px", async () => {
    await stepsAt(observer, 1280, {}, "?step=outline");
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
  it("closes the Outline step's Corpus drawer on Esc", async () => {
    await stepsAt(observer, 1024, {}, "?step=outline");
    button("Corpus").click();
    await settle();
    expect(useShellStore().outlineCorpusOpen).toBe(true);
    escape();
    await settle();
    expect(useShellStore().outlineCorpusOpen).toBe(false);
  });

  it("closes the bind dialog on Esc, binding nothing", async () => {
    const fetcher = stepsServer();
    await mountWithApp(ConfirmBind, { open: true, draft: DRAFT, title: "Twins at a glance" }, "/");
    await settle();
    escape();
    await settle();
    expect(fetcher.mock.calls.filter(([path]) => path === "/api/agent/scope")).toHaveLength(0);
  });
});
