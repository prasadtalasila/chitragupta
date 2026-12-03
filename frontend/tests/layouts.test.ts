import { flushPromises } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { nextTick } from "vue";

import * as client from "@/api/client";
import { focusPane, isTextEntry } from "@/shell/panes";
import AppShell from "@/shell/AppShell.vue";
import { useLayoutStore } from "@/stores/layout";
import { useShellStore } from "@/stores/shell";

import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";

async function settle() {
  await flushPromises();
  await nextTick();
  await new Promise((done) => requestAnimationFrame(done));
}

function handle(name: string): HTMLElement {
  return document.querySelector(`[aria-label="${name}"]`) as HTMLElement;
}

function enter(target: HTMLElement): void {
  target.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true }));
}

describe("the layouts", () => {
  let observer: ReturnType<typeof stubResizeObserver>;

  beforeEach(() => {
    localStorage.clear();
    observer = stubResizeObserver();
    vi.spyOn(client, "getStatus").mockResolvedValue({ project: "demo", version: "1", min_passage_chars: 0 });
    vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockReturnValue({ width: 1440, height: 800 } as DOMRect);
  });

  afterEach(unmountAll);

  async function shellAt(width: number) {
    const mounted = await mountWithApp(AppShell);
    observer.resize(document.querySelector("body [data-tier]") as HTMLElement, width);
    await settle();
    for (const group of document.querySelectorAll("[data-panel-group-id]:not([data-panel])")) {
      observer.resize(group, width);
    }
    await settle();
    return mounted;
  }

  it("names each handle and puts a separator between the panes", async () => {
    await shellAt(1440);
    for (const name of ["Resize Corpus pane", "Resize Agent pane"]) {
      expect(handle(name).getAttribute("role")).toBe("separator");
    }
  });

  it.each([
    ["Resize Corpus pane", "corpus", "Show the Corpus pane"],
    ["Resize Agent pane", "agent", "Show the Agent pane"],
  ] as const)("collapses and restores with Enter on %s, exactly once each", async (name, pane, strip) => {
    await shellAt(1440);
    const layout = useLayoutStore();
    enter(handle(name));
    await settle();
    expect(layout.collapsed[pane]).toBe(true);
    expect(document.querySelector(`[aria-label="${strip}"]`)).not.toBeNull();
    expect(document.querySelector(`[data-pane="${pane}"]`)?.closest("[hidden]")).not.toBeNull();
    enter(handle(name));
    await settle();
    expect(layout.collapsed[pane]).toBe(false);
  });

  it("ignores keys other than Enter on a handle", async () => {
    await shellAt(1440);
    handle("Resize Agent pane").dispatchEvent(new KeyboardEvent("keydown", { key: "a", bubbles: true }));
    await settle();
    expect(useLayoutStore().collapsed.agent).toBe(false);
  });

  it("restores a pane from its strip's button", async () => {
    localStorage.setItem("chitragupta.layout.draft.agent.collapsed", "true");
    await shellAt(1440);
    (document.querySelector('[aria-label="Show the Agent pane"]') as HTMLButtonElement).click();
    await settle();
    expect(useLayoutStore().collapsed.agent).toBe(false);
  });

  it.each([["Resize Corpus pane", "corpus", 260], ["Resize Agent pane", "agent", 380]] as const)(
    "resets %s to its default on a double-click",
    async (name, pane, px) => {
      localStorage.setItem(pane === "agent" ? "chitragupta.layout.agent" : "chitragupta.layout.draft.corpus", "300");
      await shellAt(1440);
      handle(name).dispatchEvent(new MouseEvent("dblclick", { bubbles: true }));
      await settle();
      expect(useLayoutStore().widths[pane]).toBe(px);
    },
  );

  it("saves no width or collapse when a narrower window refits the panes before the shell's tier follows", async () => {
    await shellAt(1440);
    const saved = JSON.stringify(localStorage);
    for (const group of document.querySelectorAll("[data-panel-group-id]:not([data-panel])")) {
      observer.resize(group, 375);
    }
    await settle();
    expect(JSON.stringify(localStorage)).toBe(saved);
    expect(useLayoutStore().collapsed).toMatchObject({ rail: false, corpus: false, agent: false });
  });

  it.each(["keyup", "blur"])("counts a handle as in use from a key down until its %s", async (type) => {
    await shellAt(1440);
    const layout = useLayoutStore();
    const target = handle("Resize Agent pane");
    target.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowLeft", bubbles: true }));
    expect(layout.handling).toBe(true);
    target.dispatchEvent(type === "blur" ? new FocusEvent("blur") : new KeyboardEvent("keyup", { key: "ArrowLeft", bubbles: true }));
    expect(layout.handling).toBe(false);
  });

  it("resets the Agent on a medium screen too", async () => {
    localStorage.setItem("chitragupta.layout.agent", "300");
    await shellAt(1024);
    handle("Resize Agent pane").dispatchEvent(new MouseEvent("dblclick", { bubbles: true }));
    await settle();
    expect(useLayoutStore().widths.agent).toBe(380);
  });

  it("opens the Corpus drawer from the Paper pane's button on a medium screen", async () => {
    await shellAt(1024);
    const open = [...document.querySelectorAll("button")].find((b) => b.textContent?.trim() === "Corpus");
    open?.click();
    await settle();
    expect(useShellStore().outlineCorpusOpen).toBe(true);
    expect(document.activeElement?.getAttribute("data-pane")).toBe("corpus");
  });

  it("shows the Corpus side panel from its shortcut on a wide screen, however wide the saved panes", async () => {
    localStorage.setItem("chitragupta.layout.draft.corpus", "700");
    localStorage.setItem("chitragupta.layout.agent", "700");
    localStorage.setItem("chitragupta.layout.draft.corpus.collapsed", "true");
    await shellAt(1440);
    const layout = useLayoutStore();
    document.body.dispatchEvent(new KeyboardEvent("keydown", { code: "Digit1", key: "!", ctrlKey: true, shiftKey: true, bubbles: true }));
    await settle();
    expect(layout.tier).toBe("wide");
    expect(layout.collapsed.corpus).toBe(false);
    expect(useShellStore().outlineCorpusOpen).toBe(false);
    expect(useShellStore().corpusDrawerOpen).toBe(false);
    expect(document.querySelector('[data-pane="corpus"]')?.closest("[hidden]")).toBeNull();
  });

  it("switches to the Agent with the bottom tabs on a narrow screen", async () => {
    const { router } = await shellAt(375);
    const tab = [...document.querySelectorAll('[role="tab"]')].find((t) => t.textContent === "Agent") as HTMLElement;
    tab.dispatchEvent(new MouseEvent("mousedown", { bubbles: true, button: 0 }));
    await settle();
    expect(router.currentRoute.value.query.pane).toBe("agent");
  });
});

describe("panes", () => {
  it("knows a text box", () => {
    const editable = document.createElement("div");
    editable.contentEditable = "true";
    Object.defineProperty(editable, "isContentEditable", { value: true });
    expect(isTextEntry(editable)).toBe(true);
    expect(isTextEntry(document.createElement("select"))).toBe(true);
    expect(isTextEntry(document.createElement("button"))).toBe(false);
    expect(isTextEntry(null)).toBe(false);
  });

  it("focuses nothing for a pane that is not on the page", () => {
    document.body.innerHTML = "";
    expect(() => focusPane("corpus")).not.toThrow();
  });
});
