import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { nextTick } from "vue";

import type { ApprovalEvent } from "@/api/generated/webapp/agent-event";

import { button, pane, paneText, promptBox, settle } from "./agent-dom";
import { stubResizeObserver, unmountAll } from "./helpers";

function approval(request: string, fields: Partial<ApprovalEvent> = {}): ApprovalEvent {
  return {
    kind: "approval",
    seq: 10,
    agent: null,
    request,
    call: null,
    tool: "Bash",
    subject: "ls -la content/drafts",
    reason: "other_program",
    why: "It runs a program other than `python -m chitragupta.<layer>`.",
    card: "It runs a program other than `python -m chitragupta.<layer>`.",
    answers: ["once", "conversation", "deny"],
    draft: null,
    bind: null,
    last_lines: ["Let me list the drafts.", "Running ls."],
    ...fields,
  };
}

const SIGN_OFF = approval("s1", {
  subject: 'python -m chitragupta.draft spec sign content/drafts/x --by "A Person"',
  reason: "sign_off",
  why: "It records a sign-off in your name.",
  card: "This records that YOU approved outline x at digest abc, signed as A Person. Approve only if you have read it.",
  answers: ["once", "deny"],
});

function card(): HTMLElement {
  return document.querySelector('[role="alertdialog"]') as HTMLElement;
}

function answers(): string[] {
  return [...card().querySelectorAll("button")].map((found) => found.textContent?.trim() ?? "");
}

function key(target: HTMLElement, init: KeyboardEventInit): KeyboardEvent {
  const event = new KeyboardEvent("keydown", { bubbles: true, cancelable: true, ...init });
  target.dispatchEvent(event);
  return event;
}

beforeEach(() => {
  stubResizeObserver();
  sessionStorage.clear();
  HTMLElement.prototype.scrollTo = vi.fn() as never;
});

afterEach(() => {
  unmountAll();
  vi.useRealTimers();
});

describe("what the approval card shows", () => {
  it("shows the exact command, no draft, why it asks and the agent's last lines", async () => {
    await pane({ pending: [approval("r1")] });
    expect(card().querySelector("h3")?.textContent).toBe("Allow this command?");
    expect(card().querySelector("pre")?.textContent).toBe("ls -la content/drafts");
    expect(card().textContent).toContain("none: reading only");
    expect(document.getElementById("approval-why")?.textContent).toBe("It runs a program other than `python -m chitragupta.<layer>`.");
    expect(card().textContent).toContain("Let me list the drafts.\nRunning ls.");
    expect(card().getAttribute("aria-labelledby")).toBe("approval-title");
    expect(card().getAttribute("aria-describedby")).toBe("approval-subject approval-why");
    expect(card().textContent?.split("It runs a program").length).toBe(2);
  });

  it("names the draft the conversation may write, and leaves out empty last lines", async () => {
    await pane({ pending: [approval("r1", { draft: "content/drafts/x.md", last_lines: [] })] });
    expect(card().textContent).toContain("x.md");
    expect(card().querySelector('[title="content/drafts/x.md"]')).not.toBeNull();
    expect(card().textContent).not.toContain("last lines");
  });

  it.each([
    [["deny", "conversation", "once"], ["Once", "For this conversation", "Deny"]],
    [["deny", "once"], ["Once", "Deny"]],
  ] as const)("offers the answers %j lists, in a fixed order, and no more", async (offered, shown) => {
    await pane({ pending: [approval("r1", { answers: [...offered] })] });
    expect(answers()).toEqual(shown);
  });

  it("shows a sign-off's own text under its own heading, with only Once and Deny", async () => {
    await pane({ pending: [SIGN_OFF] });
    expect(card().querySelector("h3")?.textContent).toBe("Sign-off");
    expect(document.getElementById("approval-card")?.textContent).toContain("This records that YOU approved outline x");
    expect(card().getAttribute("aria-describedby")).toBe("approval-card approval-subject approval-why");
    expect(answers()).toEqual(["Once", "Deny"]);
  });

  it("says 1 of 2 while two wait, showing the oldest, and nothing of the kind for one", async () => {
    const { agent } = await pane({ pending: [approval("r1"), approval("r2", { subject: "pwd" })] });
    expect(card().textContent).toContain("1 of 2");
    expect(card().querySelector("pre")?.textContent).toBe("ls -la content/drafts");
    agent.pending.splice(0, 1);
    await settle();
    expect(card().textContent).not.toContain("of 2");
    expect(card().querySelector("pre")?.textContent).toBe("pwd");
  });

  it("stays with no timeout", async () => {
    vi.useFakeTimers();
    await pane({ pending: [approval("r1")] });
    vi.advanceTimersByTime(24 * 60 * 60 * 1000);
    await nextTick();
    expect(card()).not.toBeNull();
  });
});

describe("how the approval card blocks the pane", () => {
  it("makes the conversation and the prompt box inert, but not Stop or New conversation", async () => {
    await pane({ running: true, pending: [approval("r1")], items: [{ kind: "text", key: 2, agent: null, text: "so far", open: true }] });
    expect(document.querySelector('[aria-label="Conversation"]')?.closest("[inert]")).not.toBeNull();
    expect(promptBox().closest("[inert]")).not.toBeNull();
    expect(button("Send").closest("[inert]")).not.toBeNull();
    expect(button("Stop").closest("[inert]")).toBeNull();
    expect(button("New conversation").closest("[inert]")).toBeNull();
    expect(card().closest("[inert]")).toBeNull();
  });

  it("lets go of the pane once no card waits", async () => {
    const { agent } = await pane({ pending: [approval("r1")], items: [{ kind: "text", key: 2, agent: null, text: "so far", open: true }] });
    agent.pending = [];
    await settle();
    expect(document.querySelector('[data-pane="agent"] [inert]')).toBeNull();
    expect(document.querySelector('[data-pane="agent"] [data-pane-focus]')).toBe(promptBox());
  });

  it("is where the pane's shortcut lands while it waits", async () => {
    await pane({ pending: [approval("r1")] });
    expect([...document.querySelectorAll('[data-pane="agent"] [data-pane-focus]')]).toEqual([card()]);
  });

  it("says the agent is waiting in the header", async () => {
    const { agent } = await pane();
    expect(paneText()).not.toContain("waiting for you");
    agent.pending = [approval("r1")];
    await settle();
    expect(document.querySelector("[data-waiting]")?.textContent).toBe("waiting for you");
  });
});

describe("answering the approval card", () => {
  it("sends the chosen answer, and nothing while an answer is in flight", async () => {
    const { agent } = await pane({ pending: [approval("r1")] });
    const answer = vi.spyOn(agent, "answer").mockResolvedValue();
    button("For this conversation").click();
    expect(answer).toHaveBeenCalledWith("r1", "conversation");
    agent.answering = { r1: "conversation" };
    await settle();
    expect(answers().map((name) => button(name).getAttribute("aria-disabled"))).toEqual(["true", "true", "true"]);
    button("Deny").click();
    expect(answer).toHaveBeenCalledTimes(1);
  });

  it("says in the conversation how the person answered", async () => {
    await pane({ items: [{ kind: "answered", key: 3, agent: null, text: "You allowed this once." }] });
    expect(document.querySelector('[data-item="answered"]')?.textContent?.trim()).toBe("You allowed this once.");
  });

  it("answers nothing on Esc, Enter or Ctrl+Enter on the card", async () => {
    const { agent } = await pane({ pending: [approval("r1")] });
    const answer = vi.spyOn(agent, "answer").mockResolvedValue();
    for (const init of [{ key: "Escape" }, { key: "Enter" }, { key: "Enter", ctrlKey: true }]) key(card(), init);
    await settle();
    expect(answer).not.toHaveBeenCalled();
    expect(card()).not.toBeNull();
  });

  it("shows a refused answer beside the buttons of that card only", async () => {
    const { agent } = await pane({ pending: [approval("r1")], cardNotice: { request: "r1", text: "that answer is not offered for this request" } });
    expect(card().querySelector('[role="alert"]')?.textContent).toBe("that answer is not offered for this request");
    agent.cardNotice = { request: "gone", text: "old" };
    await settle();
    expect(card().querySelector('[role="alert"]')).toBeNull();
  });

  it("cycles Tab and Shift+Tab within the card", async () => {
    await pane({ pending: [approval("r1")] });
    const [once, middle, deny] = [...card().querySelectorAll("button")] as HTMLElement[];
    deny?.focus();
    expect(key(deny as HTMLElement, { key: "Tab" }).defaultPrevented).toBe(true);
    expect(document.activeElement).toBe(once);
    expect(key(once as HTMLElement, { key: "Tab", shiftKey: true }).defaultPrevented).toBe(true);
    expect(document.activeElement).toBe(deny);
    card().focus();
    expect(key(card(), { key: "Tab", shiftKey: true }).defaultPrevented).toBe(true);
    expect(document.activeElement).toBe(deny);
    middle?.focus();
    expect(key(middle as HTMLElement, { key: "Tab" }).defaultPrevented).toBe(false);
    expect(key(middle as HTMLElement, { key: "Tab", shiftKey: true }).defaultPrevented).toBe(false);
    expect(key(middle as HTMLElement, { key: "a" }).defaultPrevented).toBe(false);
  });
});

describe("where focus goes", () => {
  it("takes focus to the card itself, never to an answer, when nothing else had it", async () => {
    const { agent } = await pane();
    (document.activeElement as HTMLElement | null)?.blur();
    agent.pending = [approval("r1")];
    await settle();
    expect(document.activeElement).toBe(card());
  });

  it("takes focus to the card when focus was in the Agent pane", async () => {
    const { agent } = await pane({ running: true });
    button("Stop").focus();
    agent.pending = [approval("r1")];
    await settle();
    expect(document.activeElement).toBe(card());
    expect(document.querySelector('[aria-live="assertive"]')?.textContent).toBe("");
  });

  it("leaves focus in another pane, and announces the card there", async () => {
    const { agent } = await pane();
    const elsewhere = document.createElement("button");
    document.body.append(elsewhere);
    elsewhere.focus();
    agent.pending = [SIGN_OFF];
    await settle();
    expect(document.activeElement).toBe(elsewhere);
    expect(document.querySelector('[aria-live="assertive"]')?.textContent).toBe(
      "The agent is waiting for your answer: Sign-off. Press Ctrl+Shift+3 to answer.",
    );
    agent.pending = [approval("r2", { seq: 11 })];
    await settle();
    expect(document.querySelector('[aria-live="assertive"]')?.textContent).toBe(
      "The agent is waiting for your answer: Allow this command? Press Ctrl+Shift+3 to answer.",
    );
    agent.pending = [];
    await settle();
    expect(document.activeElement).toBe(elsewhere);
    expect(document.querySelector('[aria-live="assertive"]')?.textContent).toBe("");
  });

  it("moves to the next card after an answer, then back to the prompt box", async () => {
    const { agent } = await pane({ pending: [approval("r1", { seq: 10 }), approval("r2", { seq: 11, subject: "pwd" })] });
    button("Once").focus();
    agent.pending.splice(0, 1);
    await settle();
    expect(document.activeElement).toBe(card());
    expect(card().querySelector("pre")?.textContent).toBe("pwd");
    agent.pending.splice(0, 1);
    await settle();
    expect(document.activeElement).toBe(promptBox());
  });

  it("shows a fresh card for the same request as a new card, with focus on the card", async () => {
    const { agent } = await pane({ pending: [SIGN_OFF] });
    button("Once").focus();
    agent.pending = [{ ...SIGN_OFF, seq: 12, card: "This records that YOU approved outline x at digest def." }];
    await settle();
    expect(document.activeElement).toBe(card());
    expect(card().textContent).toContain("digest def");
  });
});
