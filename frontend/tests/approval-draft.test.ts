import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApprovalEvent } from "@/api/generated/webapp/agent-event";

import { pane, settle } from "./agent-dom";
import { withToken } from "./agent-server";
import { stubResizeObserver, unmountAll } from "./helpers";

function approval(request: string, fields: Partial<ApprovalEvent> = {}): ApprovalEvent {
  return {
    kind: "approval",
    seq: 10,
    agent: null,
    request,
    call: "toolu_1",
    tool: "Edit",
    subject: "content/drafts/twin-basics/ch-staleness.md",
    reason: "first_write",
    why: "First write to `content/drafts/twin-basics/ch-staleness.md`.",
    card: "",
    answers: ["once", "deny"],
    draft: null,
    bind: null,
    last_lines: [],
    ...fields,
  };
}

function card(): HTMLElement {
  return document.querySelector('[role="alertdialog"]') as HTMLElement;
}

function answers(): string[] {
  return [...card().querySelectorAll("button")].map((found) => found.textContent?.trim() ?? "");
}

beforeEach(() => {
  stubResizeObserver();
  sessionStorage.clear();
  HTMLElement.prototype.scrollTo = vi.fn() as never;
});

afterEach(unmountAll);

describe("For this draft on the approval card", () => {
  it("offers For this draft only when listed, naming the path it binds, with no answer styled primary", async () => {
    const bind = "content/drafts/twin-basics/ch-staleness.md";
    await pane({ pending: [approval("r1", { tool: "Edit", subject: bind, reason: "first_write", answers: ["once", "draft", "deny"], bind })] });
    expect(answers()).toEqual(["Once", "For this draft", "Deny"]);
    const names = [...card().querySelectorAll("button")].map((found) => found.getAttribute("aria-label"));
    expect(names).toEqual([null, `For this draft: ${bind}`, null]);
    expect(card().querySelector(".bg-primary")).toBeNull();
  });

  it("posts For this draft once, and keeps the card and focus on it with the server's 409 text", async () => {
    const bind = "content/drafts/twin-basics/ch-staleness.md";
    const fetcher = vi.fn(async () => ({ ok: false, status: 409, json: () => Promise.resolve({ detail: "This draft is open for writing in another tab" }) }));
    vi.stubGlobal("fetch", fetcher);
    withToken();
    await pane({ pending: [approval("r1", { answers: ["once", "draft", "conversation", "deny"], bind })] });
    const draft = card().querySelector(`[aria-label="For this draft: ${bind}"]`) as HTMLButtonElement;
    draft.focus();
    draft.click();
    draft.click();
    await settle();
    expect(fetcher).toHaveBeenCalledTimes(1);
    expect(JSON.parse(String((fetcher.mock.calls[0] as unknown as [string, RequestInit])[1].body)).answer).toBe("draft");
    expect(card().querySelector('[role="alert"]')?.textContent).toBe("This draft is open for writing in another tab");
    expect(card().contains(document.activeElement)).toBe(true);
  });
});
