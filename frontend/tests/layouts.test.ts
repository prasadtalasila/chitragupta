import { flushPromises } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { nextTick } from "vue";

import * as client from "@/api/client";
import { focusPane, isTextEntry, paneOf } from "@/shell/panes";
import AppShell from "@/shell/AppShell.vue";
import { useLayoutStore } from "@/stores/layout";
import { useShellStore } from "@/stores/shell";

import { mountWithApp, pointerDrag, stubResizeObserver, unmountAll } from "./helpers";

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
    expect(document.getElementById(`host-workspace-wide-${pane}`)?.hidden).toBe(true);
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
    localStorage.setItem("chitragupta.layout.workspace.agent.collapsed", "true");
    await shellAt(1440);
    (document.querySelector('[aria-label="Show the Agent pane"]') as HTMLButtonElement).click();
    await settle();
    expect(useLayoutStore().collapsed.agent).toBe(false);
  });

  it.each([["Resize Corpus pane", "corpus", 260], ["Resize Agent pane", "agent", 380]] as const)(
    "resets %s to its default on a double-click",
    async (name, pane, px) => {
      localStorage.setItem(pane === "agent" ? "chitragupta.layout.agent" : "chitragupta.layout.workspace.corpus", "300");
      await shellAt(1440);
      handle(name).dispatchEvent(new MouseEvent("dblclick", { bubbles: true }));
      await settle();
      expect(useLayoutStore().widths[pane]).toBe(px);
    },
  );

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
    expect(useShellStore().corpusDrawerOpen).toBe(true);
    expect(document.activeElement?.getAttribute("data-pane")).toBe("corpus");
  });

  it("shows the Corpus side panel from its shortcut on a wide screen, however wide the saved panes", async () => {
    localStorage.setItem("chitragupta.layout.workspace.corpus", "700");
    localStorage.setItem("chitragupta.layout.agent", "700");
    localStorage.setItem("chitragupta.layout.workspace.corpus.collapsed", "true");
    await shellAt(1440);
    const layout = useLayoutStore();
    document.body.dispatchEvent(new KeyboardEvent("keydown", { code: "Digit1", key: "!", ctrlKey: true, shiftKey: true, bubbles: true }));
    await settle();
    expect(layout.tier).toBe("wide");
    expect(layout.collapsed.corpus).toBe(false);
    expect(useShellStore().corpusDrawerOpen).toBe(false);
    expect(document.getElementById("host-workspace-wide-corpus")?.hidden).toBe(false);
  });

  it("switches panes with the bottom tabs on a narrow screen", async () => {
    const { router } = await shellAt(375);
    const tab = [...document.querySelectorAll('[role="tab"]')].find((t) => t.textContent === "Corpus") as HTMLElement;
    tab.dispatchEvent(new MouseEvent("mousedown", { bubbles: true, button: 0 }));
    await settle();
    expect(router.currentRoute.value.query.pane).toBe("corpus");
  });

  it("restores a far side pane changed during a pointer drag and ignores unchanged or collapsed ones", async () => {
    await shellAt(1440);
    const layout = useLayoutStore();
    await pointerDrag("Resize Agent pane", "corpus", 260, 40, () => layout.resize("agent", 1018));
    expect(layout.widths).toMatchObject({ corpus: 260, agent: 798 });
    handle("Resize Agent pane").dispatchEvent(new MouseEvent("dblclick", { bubbles: true }));
    await settle();
    await pointerDrag("Resize Corpus pane", "agent", 380, 40, () => layout.resize("corpus", 1018));
    expect(layout.widths).toMatchObject({ agent: 380, corpus: 678 });
    await pointerDrag("Resize Agent pane", "corpus", 260, 260);
    await pointerDrag("Resize Agent pane", "corpus", 40, 40);
    expect(layout.widths.corpus).toBe(678);
  });
});

describe("panes", () => {
  it("reads the narrow tab from the route, defaulting to the Agent", () => {
    expect(paneOf("paper")).toBe("paper");
    expect(paneOf("nonsense")).toBe("agent");
    expect(paneOf(undefined)).toBe("agent");
  });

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
