import { flushPromises } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { nextTick } from "vue";

import * as client from "@/api/client";
import AppShell from "@/shell/AppShell.vue";
import { useLayoutStore } from "@/stores/layout";
import { useShellStore } from "@/stores/shell";

import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";

function shellRoot(): HTMLElement {
  return document.querySelector("body [data-tier]") as HTMLElement;
}

function pane(name: string): HTMLElement {
  return document.querySelector(`[data-pane="${name}"]`) as HTMLElement;
}

function key(init: KeyboardEventInit, target: EventTarget = document.body): KeyboardEvent {
  const event = new KeyboardEvent("keydown", { bubbles: true, cancelable: true, ...init });
  target.dispatchEvent(event);
  return event;
}

async function settle() {
  await flushPromises();
  await nextTick();
  await new Promise((done) => requestAnimationFrame(done));
}

describe("AppShell", () => {
  let observer: ReturnType<typeof stubResizeObserver>;

  beforeEach(() => {
    localStorage.clear();
    observer = stubResizeObserver();
    vi.spyOn(client, "getStatus").mockResolvedValue({ project: "demo", version: "7.7.9", min_passage_chars: 0 });
  });

  afterEach(unmountAll);

  async function shellAt(width: number) {
    const mounted = await mountWithApp(AppShell);
    observer.resize(shellRoot(), width);
    await settle();
    return mounted;
  }

  it("lays the panes out by the shell's own width and keeps each pane's element across tiers", async () => {
    const { wrapper } = await shellAt(1440);
    expect(shellRoot().dataset.tier).toBe("wide");
    expect(document.documentElement.dataset.tier).toBe("wide");
    const agent = pane("agent");
    expect(document.getElementById("host-draft-wide-agent")?.contains(agent)).toBe(true);
    for (const [width, tier] of [[1024, "medium"], [375, "narrow"], [1440, "wide"]] as const) {
      observer.resize(shellRoot(), width);
      await settle();
      expect(shellRoot().dataset.tier).toBe(tier);
      expect(document.getElementById(`host-draft-${tier}-agent`)?.contains(agent)).toBe(true);
      expect(pane("agent")).toBe(agent);
    }
    expect(wrapper.exists()).toBe(true);
  });

  it("uses a header, a main region and one labelled section per pane", async () => {
    await shellAt(1440);
    expect(document.querySelector("header")).not.toBeNull();
    expect(document.querySelector("main")).not.toBeNull();
    for (const [name, title] of [["rail", "Steps"], ["step", "Outline · content/drafts/notes.md"], ["agent", "Agent"]] as const) {
      const section = pane(name);
      expect(section.tagName).toBe("SECTION");
      expect(document.getElementById(section.getAttribute("aria-labelledby") as string)?.textContent).toBe(title);
    }
    expect(pane("rail").querySelector('[role="status"]')).not.toBeNull();
  });

  it("starts with a skip link to the screen's heading", async () => {
    await shellAt(1440);
    const links = [...document.querySelectorAll("a")].slice(0, 2);
    expect(links.map((link) => link.textContent)).toEqual(["Skip to the main content", "Skip to the Agent pane"]);
    const hash = window.location.hash;
    links[0]!.click();
    await settle();
    expect(document.activeElement).toBe(document.querySelector("[data-screen-heading]"));
    expect(window.location.hash).toBe(hash);
  });

  it("opens the content's own tab for that link on a narrow screen", async () => {
    const { router } = await shellAt(375);
    await router.replace({ path: router.currentRoute.value.path, query: { ...router.currentRoute.value.query, pane: "agent" } });
    await settle();
    document.querySelector("a")!.click();
    await settle();
    expect(router.currentRoute.value.query.pane).toBeUndefined();
    expect(document.activeElement).toBe(document.querySelector("[data-screen-heading]"));
  });

  it("follows it with a skip link to the Agent pane", async () => {
    await shellAt(1440);
    const skip = document.querySelectorAll("a")[1] as HTMLAnchorElement;
    expect(skip.getAttribute("href")).toBe("#agent-pane");
    skip.click();
    await settle();
    expect(document.activeElement).toBe(pane("agent"));
    expect(window.location.hash).not.toContain("agent-pane");
  });

  it("focuses a pane with Ctrl+Shift+1/2/3 from inside a text box, by code", async () => {
    await shellAt(1440);
    const box = document.createElement("textarea");
    pane("step").append(box);
    box.focus();
    const event = key({ code: "Digit3", key: "#", ctrlKey: true, shiftKey: true }, box);
    await settle();
    expect(event.defaultPrevented).toBe(true);
    expect(document.activeElement).toBe(pane("agent"));
    key({ code: "Digit2", key: "@", ctrlKey: true, shiftKey: true });
    await settle();
    expect(document.activeElement).toBe(pane("step"));
    key({ code: "Digit1", key: "!", ctrlKey: true, shiftKey: true });
    await settle();
    expect(document.activeElement).toBe(pane("rail"));
  });

  it("focuses the rail and the step with Ctrl+Shift+1/2 on a step other than the Outline", async () => {
    const { router } = await shellAt(1440);
    await router.replace({ path: router.currentRoute.value.path, query: { step: "scope" } });
    await settle();
    key({ code: "Digit1", key: "!", ctrlKey: true, shiftKey: true });
    await settle();
    expect(document.activeElement).toBe(pane("rail"));
    key({ code: "Digit2", key: "@", ctrlKey: true, shiftKey: true });
    await settle();
    expect(document.activeElement).toBe(pane("step"));
  });

  it("opens the rail's sheet for Ctrl+Shift+1 at a medium width, and focuses the rail", async () => {
    await shellAt(1024);
    key({ code: "Digit1", key: "!", ctrlKey: true, shiftKey: true });
    await settle();
    expect(useShellStore().corpusDrawerOpen).toBe(true);
    expect(document.activeElement).toBe(pane("rail"));
  });

  it("expands a collapsed pane it is asked to focus", async () => {
    localStorage.setItem("chitragupta.layout.draft.rail.collapsed", "true");
    await shellAt(1440);
    key({ code: "Digit1", key: "!", ctrlKey: true, shiftKey: true });
    await settle();
    expect(useLayoutStore().collapsed.rail).toBe(false);
  });

  it("switches to the screen's own tab on a narrow screen, through the route", async () => {
    const { router } = await shellAt(375);
    await router.replace({ path: router.currentRoute.value.path, query: { ...router.currentRoute.value.query, pane: "agent" } });
    await settle();
    expect(document.querySelector('[role="tablist"][aria-label="Screens"]')).not.toBeNull();
    key({ code: "Digit2", key: "@", ctrlKey: true, shiftKey: true });
    await settle();
    expect(router.currentRoute.value.query.pane).toBeUndefined();
    expect(document.activeElement).toBe(pane("step"));
    key({ code: "Digit1", key: "!", ctrlKey: true, shiftKey: true });
    await settle();
    expect(router.currentRoute.value.query.pane).toBe("steps");
    expect(document.activeElement).toBe(pane("rail"));
    expect(pane("agent").closest("[hidden]")).not.toBeNull();
  });

  it("leaves a text box for its pane on Esc, and leaves Esc alone otherwise", async () => {
    await shellAt(1440);
    const box = document.createElement("input");
    pane("step").append(box);
    box.focus();
    expect(key({ key: "Escape" }, box).defaultPrevented).toBe(true);
    expect(document.activeElement).toBe(pane("step"));
    expect(key({ key: "Escape" }).defaultPrevented).toBe(false);
  });

  it("lets an open sheet take Esc", async () => {
    await shellAt(1024);
    useShellStore().corpusDrawerOpen = true;
    await settle();
    const box = document.createElement("input");
    pane("rail").append(box);
    box.focus();
    expect(key({ key: "Escape" }, box).defaultPrevented).toBe(false);
  });

  it("closes an open sheet when the tier changes, so Esc leaves a text box again", async () => {
    await shellAt(1024);
    const shell = useShellStore();
    shell.corpusDrawerOpen = true;
    shell.menuOpen = true;
    observer.resize(shellRoot(), 1440);
    await settle();
    expect(shell.anyOpen).toBe(false);
    const box = document.createElement("input");
    pane("step").append(box);
    box.focus();
    expect(key({ key: "Escape" }, box).defaultPrevented).toBe(true);
  });

  it("ignores keys that are no shortcut", async () => {
    await shellAt(1440);
    expect(key({ key: "j", code: "KeyJ", ctrlKey: true }).defaultPrevented).toBe(false);
  });

  it("stops listening once unmounted", async () => {
    const { wrapper } = await shellAt(1440);
    wrapper.unmount();
    expect(key({ code: "Digit3", ctrlKey: true, shiftKey: true }).defaultPrevented).toBe(false);
  });

  it("shows the no-token text in the Agent pane", async () => {
    vi.mocked(client.getStatus).mockRejectedValue(new client.Refusal("no token"));
    await shellAt(1440);
    expect(pane("agent").textContent).toContain("This page has no token.");
  });
});
