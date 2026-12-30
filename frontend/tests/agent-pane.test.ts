import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { h, nextTick } from "vue";

import { PROMPT_ID } from "@/agent/keys";
import type { Item } from "@/agent/reduce";
import PaneSection from "@/panes/PaneSection.vue";

import { button, pane, paneText, promptBox, SESSION } from "./agent-dom";
import { mountWithApp, stubIntersectionObserver, stubResizeObserver, unmountAll } from "./helpers";

let scrollTo: ReturnType<typeof vi.fn>;

beforeEach(() => {
  stubResizeObserver();
  sessionStorage.clear();
  scrollTo = vi.fn();
  HTMLElement.prototype.scrollTo = scrollTo as never;
  vi.stubGlobal("matchMedia", (query: string) => ({ matches: false, media: query }));
});

afterEach(unmountAll);

describe("the Agent pane's states", () => {
  it("is loading while connecting with no session", async () => {
    await pane({ session: null }, "connecting");
    expect(paneText()).toContain("Starting the agent…");
    expect(promptBox()).not.toBeNull();
  });

  it("shows the agent's note while it starts, and Send stays disabled", async () => {
    const note = "Starting OpenCode. It can take a few minutes.";
    const { agent } = await pane({ session: { ...SESSION, session_id: null, state: "starting", note }, draftText: "hi" });
    expect([...document.querySelectorAll('[role="status"]')].map((found) => found.textContent)).toContain(note);
    expect(paneText()).not.toContain("Starting the agent…");
    expect(agent.view).toBe("loading");
    expect(button("Send").disabled).toBe(true);
    agent.session = { ...SESSION };
    await nextTick();
    expect(paneText()).not.toContain(note);
    expect(button("Send").disabled).toBe(false);
  });

  it("says the agent is starting when the starting session has no note", async () => {
    await pane({ session: { ...SESSION, state: "starting" } });
    expect(paneText()).toContain("Starting the agent…");
  });

  it("is empty, saying what the agent can do and that it asks before writing", async () => {
    await pane();
    expect(paneText()).toContain("It asks you before it writes anything but a reader report.");
  });

  it("shows the problem and tries again", async () => {
    const { agent } = await pane({ problem: "The agent could not start (422)." });
    const tryAgain = vi.spyOn(agent, "tryAgain").mockResolvedValue();
    expect(document.querySelector('[role="alert"]')?.textContent).toBe("The agent could not start (422).");
    expect(promptBox()).toBeNull();
    agent.notice = "this tab has no agent session";
    await nextTick();
    expect(paneText()).toContain("this tab has no agent session");
    button("Try again").click();
    expect(tryAgain).toHaveBeenCalled();
  });

  it("says the conversation is open in another tab, and offers to start one here", async () => {
    const { agent } = await pane({ superseded: true });
    const takeOver = vi.spyOn(agent, "takeOver").mockResolvedValue();
    expect(paneText()).toContain("This conversation is open in another tab.");
    button("Start a new one in this tab").click();
    expect(takeOver).toHaveBeenCalled();
  });

  it("says the server is not answering, over the last items", async () => {
    await pane({ items: [{ kind: "text", key: 2, agent: null, text: "so far", open: true }] }, "offline");
    expect(paneText()).toContain("The server is not answering. Trying again…");
    expect(paneText()).toContain("so far");
  });
});

describe("the Agent pane's scrolling body", () => {
  const body = () => document.querySelector<HTMLElement>('[data-pane="agent"] [data-pane-body]')!;

  it.each([
    ["a text-only conversation", { items: [{ kind: "text", key: 1, agent: null, text: "x", open: false }] }],
    ["no conversation", {}],
    ["no session", { session: null }],
  ])("is a named tab stop with %s, where nothing in it takes focus", async (_, state) => {
    await pane(state);
    expect(body().querySelector("button, summary, a, input")).toBeNull();
    expect([body().tabIndex, body().getAttribute("role"), body().getAttribute("aria-label")]).toEqual([0, "group", "Agent messages"]);
  });

  it("is no tab stop in a pane that says nothing of its own scrolling", async () => {
    await mountWithApp({ render: () => h(PaneSection, { pane: "view", title: "Corpus" }) });
    const other = document.querySelector("[data-pane-body]")!;
    expect(["tabindex", "role", "aria-label"].map((name) => other.getAttribute(name))).toEqual([null, null, null]);
  });
});

describe("the conversation's items", () => {
  it.each([
    [{ kind: "prompt", key: 1, agent: null, turn: 1, text: "line one\nline two" }, "You: line one\nline two"],
    [{ kind: "text", key: 1, agent: "sub-1", text: "<b>not markup</b>", open: false }, "subagent<b>not markup</b>"],
    [{ kind: "command", key: 1, agent: null, call: "c", tool: "Bash", subject: "ls -la", result: null }, "ls -laRunning…"],
    [{ kind: "command", key: 1, agent: null, call: "c", tool: "Bash", subject: "ls", result: { ok: true, output: "a.md", truncated: false } }, "lsa.md"],
    [{ kind: "command", key: 1, agent: null, call: "c", tool: "Bash", subject: "ls", result: { ok: false, output: "no", truncated: true } }, "lsIt failed.no(output truncated)"],
    [{ kind: "refusal", key: 1, agent: null, subject: "rm -rf x", message: "That is never allowed.", by: "policy" }, "rm -rf xThat is never allowed."],
    [{ kind: "error", key: 1, agent: null, message: "An odd line." }, "An odd line."],
    [{ kind: "end", key: 1, agent: null, stop: "interrupted" }, "Stopped"],
    [{ kind: "end", key: 1, agent: null, stop: "error" }, "The turn ended with an error"],
  ] as [Item, string][])("shows a %s item as text", async (item, text) => {
    await pane({ items: [item] });
    const list = document.querySelector('[aria-label="Conversation"]') as HTMLElement;
    expect(list.textContent?.replace(/\s+/g, "")).toBe(text.replace(/\s+/g, ""));
    expect(list.querySelector("b")).toBeNull();
  });

  it("shows nothing for a turn that ended normally", async () => {
    await pane({ items: [{ kind: "end", key: 1, agent: null, stop: "done" }] });
    expect(document.querySelectorAll('[aria-label="Conversation"] li')).toHaveLength(0);
  });

  it("puts a command's result in a details element under its subject", async () => {
    await pane({ items: [{ kind: "command", key: 1, agent: null, call: "c", tool: "Bash", subject: "ls", result: { ok: true, output: "x", truncated: false } }] });
    expect(document.querySelector("details summary")?.textContent).toBe("ls");
    expect(document.querySelector("details pre")?.textContent).toBe("x");
  });

  it("says earlier turns are not shown when it joined a conversation under way", async () => {
    await pane({ earlier: true, items: [{ kind: "text", key: 1, agent: null, text: "x", open: true }] });
    expect(paneText()).toContain("Earlier turns are not shown here; the agent still has them.");
  });
});

describe("following the stream", () => {
  it("scrolls to the end on each change while the end is in view, and offers Jump to latest otherwise", async () => {
    const observer = stubIntersectionObserver();
    const { agent } = await pane({ items: [{ kind: "text", key: 1, agent: null, text: "x", open: true }] });
    expect(button("Jump to latest")).toBeUndefined();
    agent.revision += 1;
    await nextTick();
    expect(scrollTo).toHaveBeenLastCalledWith({ top: expect.any(Number), behavior: "auto" });
    observer.report(false);
    observer.reportNothing();
    await nextTick();
    scrollTo.mockClear();
    agent.revision += 1;
    await nextTick();
    expect(scrollTo).not.toHaveBeenCalled();
    button("Jump to latest").click();
    expect(scrollTo).toHaveBeenLastCalledWith({ top: expect.any(Number), behavior: "smooth" });
    vi.stubGlobal("matchMedia", (query: string) => ({ matches: true, media: query }));
    button("Jump to latest").click();
    expect(scrollTo).toHaveBeenLastCalledWith({ top: expect.any(Number), behavior: "auto" });
    observer.report(true);
    await nextTick();
    expect(button("Jump to latest")).toBeUndefined();
  });
});

describe("the prompt box", () => {
  it("is a labelled text box bound to the draft, with a send hint", async () => {
    const { agent } = await pane();
    expect(document.querySelector(`label[for="${PROMPT_ID}"]`)?.textContent).toBe("Message the agent");
    expect(document.getElementById(promptBox().getAttribute("aria-describedby") ?? "")?.textContent).toBe("Ctrl+Enter sends");
    promptBox().value = "hello";
    promptBox().dispatchEvent(new Event("input"));
    expect(agent.draftText).toBe("hello");
  });

  it("names Cmd on macOS", async () => {
    vi.spyOn(navigator, "platform", "get").mockReturnValue("MacIntel");
    await pane();
    expect(paneText()).toContain("Cmd+Enter sends");
  });

  it("sends on submit, and is disabled while it cannot", async () => {
    const { agent } = await pane();
    const send = vi.spyOn(agent, "send").mockResolvedValue();
    expect(button("Send").disabled).toBe(true);
    agent.draftText = "hi";
    await nextTick();
    expect(button("Send").disabled).toBe(false);
    button("Send").click();
    expect(send).toHaveBeenCalled();
  });

  it("shows Stop while a turn runs, and the server's reason when a call is refused", async () => {
    const { agent } = await pane({ running: true, notice: "a turn is running" });
    const stop = vi.spyOn(agent, "stop").mockResolvedValue();
    expect(document.querySelector('[role="alert"]')?.textContent).toBe("a turn is running");
    button("Stop").click();
    expect(stop).toHaveBeenCalled();
    agent.running = false;
    await nextTick();
    expect(button("Stop")).toBeUndefined();
  });

  it("shows Stop while only a background subagent runs", async () => {
    const { agent } = await pane({ background: true });
    const stop = vi.spyOn(agent, "stop").mockResolvedValue();
    button("Stop").click();
    expect(stop).toHaveBeenCalled();
    agent.background = false;
    await nextTick();
    expect(button("Stop")).toBeUndefined();
  });
});
