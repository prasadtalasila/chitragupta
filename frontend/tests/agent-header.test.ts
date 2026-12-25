import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { nextTick } from "vue";

import { agentKey, PROMPT_ID } from "@/agent/keys";
import * as client from "@/api/client";
import AppShell from "@/shell/AppShell.vue";
import PaneStrip from "@/shell/PaneStrip.vue";
import { useAgentStore } from "@/stores/agent";
import { useConnectionStore } from "@/stores/connection";
import { useShellStore } from "@/stores/shell";

import { button, pane, promptBox, SESSION, settle } from "./agent-dom";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";

beforeEach(() => {
  stubResizeObserver();
  sessionStorage.clear();
});

afterEach(unmountAll);

describe("the Agent pane's header", () => {
  it("shows the session id's first eight characters, copies the whole id, and says so", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    vi.stubGlobal("navigator", { ...navigator, platform: "", clipboard: { writeText } });
    await pane();
    const copy = button("Copy session id 01234567");
    expect(copy.textContent?.trim()).toBe("01234567");
    copy.click();
    await settle();
    expect(writeText).toHaveBeenCalledWith("0123456789abcdef");
    expect(document.querySelector('[role="status"]')?.textContent).toBe("Session id copied");
    copy.focus();
    await settle();
    expect(document.querySelector('[role="tooltip"]')?.textContent).toBe("Copy session id 0123456789abcdef");
  });

  it("copies the resume command when the server sends one, keeping the id's eight characters", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    vi.stubGlobal("navigator", { ...navigator, platform: "", clipboard: { writeText } });
    const resume = "CODEX_HOME=/home/a/.codex/chitragupta-webapp/0123456789abcdef codex resume 0123456789abcdef";
    await pane({ session: { ...SESSION, harness: "codex", resume } });
    const copy = button("Copy resume command for session 01234567");
    expect(copy.textContent?.trim()).toBe("01234567");
    copy.click();
    await settle();
    expect(writeText).toHaveBeenCalledWith(resume);
    expect(document.querySelector('[role="status"]')?.textContent).toBe("Resume command copied");
    copy.focus();
    await settle();
    expect(document.querySelector('[role="tooltip"]')?.textContent).toBe(`Copy resume command: ${resume}`);
  });

  it("says so when the browser refuses the clipboard", async () => {
    vi.stubGlobal("navigator", { ...navigator, platform: "", clipboard: { writeText: vi.fn().mockRejectedValue(new Error("denied")) } });
    await pane();
    button("Copy session id 01234567").click();
    await settle();
    expect(document.querySelector('[role="status"]')?.textContent).toBe("The browser did not allow copying");
  });

  it("shows no session id before the agent has one", async () => {
    await pane({ session: { ...SESSION, session_id: null } });
    expect([...document.querySelectorAll("button")].some((found) => found.getAttribute("aria-label")?.startsWith("Copy"))).toBe(false);
  });

  it("asks before starting a new conversation, and cancelling changes nothing", async () => {
    const { agent } = await pane();
    const startNew = vi.spyOn(agent, "startNew").mockResolvedValue();
    button("New conversation").click();
    await settle();
    expect(useShellStore().anyOpen).toBe(true);
    expect(document.querySelector('[role="dialog"]')?.textContent).toContain(
      "The agent forgets this one, and any card waiting is denied.",
    );
    button("Cancel").click();
    await settle();
    expect(useShellStore().newConversationOpen).toBe(false);
    expect(startNew).not.toHaveBeenCalled();
    button("New conversation").click();
    await settle();
    button("Start a new conversation").click();
    await settle();
    expect(startNew).toHaveBeenCalledOnce();
    expect(useShellStore().newConversationOpen).toBe(false);
  });
});

describe("agentKey", () => {
  function store(fields: Record<string, unknown>) {
    return { running: false, background: false, draftText: "", stop: vi.fn(), send: vi.fn(), recall: vi.fn(), ...fields } as never;
  }

  const box = { id: PROMPT_ID } as Element;
  const elsewhere = { id: "other" } as Element;

  it("stops from anywhere, only while a turn runs", () => {
    const running = store({ running: true });
    expect(agentKey("stop", running, null)).toBe(true);
    expect((running as { stop: ReturnType<typeof vi.fn> }).stop).toHaveBeenCalled();
    expect(agentKey("stop", store({}), null)).toBe(false);
  });

  it("stops from anywhere while only a background subagent runs", () => {
    const background = store({ background: true });
    expect(agentKey("stop", background, null)).toBe(true);
    expect((background as { stop: ReturnType<typeof vi.fn> }).stop).toHaveBeenCalled();
  });

  it("sends only from the prompt box", () => {
    const agent = store({});
    expect(agentKey("send", agent, elsewhere)).toBe(false);
    expect(agentKey("send", agent, null)).toBe(false);
    expect(agentKey("send", agent, box)).toBe(true);
    expect((agent as { send: ReturnType<typeof vi.fn> }).send).toHaveBeenCalledOnce();
  });

  it("recalls only into an empty prompt box, and leaves other keys alone", () => {
    expect(agentKey("recall", store({ draftText: "typed" }), box)).toBe(false);
    const empty = store({});
    expect(agentKey("recall", empty, box)).toBe(true);
    expect((empty as { recall: ReturnType<typeof vi.fn> }).recall).toHaveBeenCalled();
    expect(agentKey("escape", empty, box)).toBe(false);
  });
});

describe("the Agent pane in the shell", () => {
  async function shell() {
    const observer = stubResizeObserver();
    vi.spyOn(client, "getStatus").mockResolvedValue({ project: "demo", version: "7.7.9", min_passage_chars: 0 });
    const mounted = await mountWithApp(AppShell);
    const agent = useAgentStore();
    const detach = vi.spyOn(agent, "detach");
    await settle();
    agent.$patch({ session: { ...SESSION }, problem: null });
    useConnectionStore().link = "connected";
    observer.resize(document.querySelector("body [data-tier]") as HTMLElement, 1440);
    await settle();
    await new Promise((done) => requestAnimationFrame(done));
    return { ...mounted, agent, detach };
  }

  function key(init: KeyboardEventInit, target: EventTarget): KeyboardEvent {
    const event = new KeyboardEvent("keydown", { bubbles: true, cancelable: true, ...init });
    target.dispatchEvent(event);
    return event;
  }

  it("lands the Agent pane's shortcut in the prompt box", async () => {
    await shell();
    key({ code: "Digit3", key: "#", ctrlKey: true, shiftKey: true }, document.body);
    await settle();
    await new Promise((done) => requestAnimationFrame(done));
    expect(document.activeElement).toBe(promptBox());
  });

  it("sends with Ctrl+Enter from the prompt box, and lets go of the stream when unmounted", async () => {
    const { agent, wrapper, detach } = await shell();
    const send = vi.spyOn(agent, "send").mockResolvedValue();
    promptBox().focus();
    expect(key({ key: "Enter", ctrlKey: true }, promptBox()).defaultPrevented).toBe(true);
    expect(send).toHaveBeenCalled();
    promptBox().blur();
    expect(key({ key: "Enter", ctrlKey: true }, document.body).defaultPrevented).toBe(false);
    wrapper.unmount();
    expect(detach).toHaveBeenCalled();
  });
});

describe("the collapsed Agent strip", () => {
  it("shows a dot while a turn runs, and only for the Agent", async () => {
    await mountWithApp(PaneStrip, { pane: "agent" });
    const agent = useAgentStore();
    expect(document.querySelector("[data-running]")).toBeNull();
    agent.running = true;
    await nextTick();
    expect(document.querySelector("[data-running]")?.textContent).toBe("The agent is working");
    unmountAll();
    await mountWithApp(PaneStrip, { pane: "corpus" });
    useAgentStore().running = true;
    await nextTick();
    expect(document.querySelector("[data-running]")).toBeNull();
  });
});
