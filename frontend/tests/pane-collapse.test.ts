import { flushPromises } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { nextTick } from "vue";

import * as client from "@/api/client";
import AppShell from "@/shell/AppShell.vue";
import PaneStrip from "@/shell/PaneStrip.vue";
import { useAgentStore } from "@/stores/agent";
import { useLayoutStore } from "@/stores/layout";
import { useShellStore } from "@/stores/shell";

import { SESSION } from "./agent-dom";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";

const READER = "/paper/sample_dt_overview_2024";

async function settle() {
  await flushPromises();
  await nextTick();
  await new Promise((done) => requestAnimationFrame(done));
}

function named(label: string): HTMLButtonElement | null {
  return document.querySelector<HTMLButtonElement>(`button[aria-label="${label}"]`);
}

function key(code: string): KeyboardEvent {
  const event = new KeyboardEvent("keydown", { code, key: code.slice(-1), ctrlKey: true, shiftKey: true, bubbles: true, cancelable: true });
  document.body.dispatchEvent(event);
  return event;
}

describe("collapsing a side pane", () => {
  let observer: ReturnType<typeof stubResizeObserver>;

  beforeEach(() => {
    localStorage.clear();
    observer = stubResizeObserver();
    vi.spyOn(client, "getStatus").mockResolvedValue({ project: "demo", version: "1", min_passage_chars: 0 });
    vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockReturnValue({ width: 1440, height: 800 } as DOMRect);
  });

  afterEach(unmountAll);

  async function shellAt(width: number, at?: string) {
    const mounted = await mountWithApp(AppShell, {}, at);
    observer.resize(document.querySelector("body [data-tier]") as HTMLElement, width);
    await settle();
    return mounted;
  }

  it.each([
    [undefined, "rail", "Hide the draft steps"],
    [READER, "list", "Hide the results list"],
    ["/corpus/ledger", "menu", "Hide the corpus menu"],
  ] as const)("hides the left pane from the end of its header at 1440px (%s)", async (at, pane, label) => {
    await shellAt(1440, at);
    const button = named(label)!;
    expect(button.closest(`[data-pane="${pane}"]`)).not.toBeNull();
    button.click();
    await settle();
    expect(useLayoutStore().collapsed[pane]).toBe(true);
  });

  it("hides the Agent pane from the start of its header, and shows its name down the strip that reopens it", async () => {
    await shellAt(1440, READER);
    const button = named("Hide the Agent pane")!;
    const header = button.closest('[data-pane="agent"] > div')!;
    expect(header.firstElementChild?.contains(button)).toBe(true);
    button.click();
    await settle();
    expect(useLayoutStore().collapsed.agent).toBe(true);
    const strip = named("Show the Agent pane")!;
    expect(strip.querySelector("[data-strip-label]")?.textContent).toBe("Agent");
    expect(strip.querySelector("[data-strip-label]")?.classList).toContain("[writing-mode:vertical-rl]");
    strip.click();
    await settle();
    expect(useLayoutStore().collapsed.agent).toBe(false);
  });

  it("offers no hide button on the left pane where it is a drawer or yields, nor below 900px", async () => {
    await shellAt(1024);
    expect(named("Hide the draft steps")).toBeNull();
    expect(named("Hide the Agent pane")).not.toBeNull();
    observer.resize(document.querySelector("body [data-tier]") as HTMLElement, 375);
    await settle();
    expect(named("Hide the Agent pane")).toBeNull();
  });

  it("toggles the side pane with Ctrl+Shift+8 and the Agent with Ctrl+Shift+9 at 1440px", async () => {
    await shellAt(1440);
    const layout = useLayoutStore();
    expect(key("Digit8").defaultPrevented).toBe(true);
    await settle();
    expect(layout.collapsed.rail).toBe(true);
    key("Digit8");
    await settle();
    expect(layout.collapsed.rail).toBe(false);
    key("Digit9");
    await settle();
    expect(layout.collapsed.agent).toBe(true);
    key("Digit9");
    await settle();
    expect(layout.collapsed.agent).toBe(false);
  });

  it("opens the drawer with Ctrl+Shift+8 at 1024px", async () => {
    await shellAt(1024);
    key("Digit8");
    await settle();
    expect(useShellStore().corpusDrawerOpen).toBe(true);
  });

  it("does nothing with either key below 900px, nor with Ctrl+Shift+8 on a screen with no side pane", async () => {
    await shellAt(375);
    expect(key("Digit8").defaultPrevented).toBe(false);
    expect(key("Digit9").defaultPrevented).toBe(false);
    unmountAll();
    await shellAt(1440, "/");
    expect(key("Digit8").defaultPrevented).toBe(false);
    expect(useShellStore().corpusDrawerOpen).toBe(false);
  });

  it("reopens the Agent pane on a screen where it was hidden while a card waits, and will not hide it then", async () => {
    localStorage.setItem("chitragupta.layout.reader.agent.collapsed", "true");
    const { router } = await shellAt(1440);
    const layout = useLayoutStore();
    const card = { kind: "approval", seq: 5, agent: null, request: "r1", call: null, tool: "Bash", subject: "ls", reason: "other_program", why: "", card: "", answers: ["once", "deny"], draft: null, bind: null, last_lines: [] };
    useAgentStore().$patch({ session: { ...SESSION }, pending: [card as never] });
    await settle();
    await router.push(READER);
    await settle();
    expect(layout.screen).toBe("reader");
    expect(layout.collapsed.agent).toBe(false);
    named("Hide the Agent pane")!.click();
    await settle();
    expect(layout.collapsed.agent).toBe(false);
    key("Digit9");
    await settle();
    expect(layout.collapsed.agent).toBe(false);
  });

  it("marks the Agent's strip while a card waits, apart from while it works", async () => {
    await mountWithApp(PaneStrip, { pane: "agent" }, "/");
    const agent = useAgentStore();
    agent.$patch({ pending: [{ kind: "approval" } as never] });
    await settle();
    expect(document.querySelector("[data-waiting]")?.textContent).toBe("A card waits for you");
    expect(document.querySelector("[data-running]")).toBeNull();
  });

  it("reopens a collapsed Agent pane when a card starts waiting", async () => {
    localStorage.setItem("chitragupta.layout.draft.agent.collapsed", "true");
    await shellAt(1440);
    const layout = useLayoutStore();
    expect(layout.collapsed.agent).toBe(true);
    const card = { kind: "approval", seq: 5, agent: null, request: "r1", call: null, tool: "Bash", subject: "ls", reason: "other_program", why: "", card: "", answers: ["once", "deny"], draft: null, bind: null, last_lines: [] };
    useAgentStore().$patch({ session: { ...SESSION }, pending: [card as never] });
    await settle();
    expect(useAgentStore().waiting).toBe(true);
    expect(layout.collapsed.agent).toBe(false);
    layout.setCollapsed("agent", true);
    useAgentStore().$patch({ pending: [] });
    await settle();
    expect(layout.collapsed.agent).toBe(true);
  });
});
