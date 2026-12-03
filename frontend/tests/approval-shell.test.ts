import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import type { ApprovalEvent } from "@/api/generated/webapp/agent-event";
import AppShell from "@/shell/AppShell.vue";
import { useAgentStore } from "@/stores/agent";
import { useConnectionStore } from "@/stores/connection";

import { SESSION, settle } from "./agent-dom";
import { withToken } from "./agent-server";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";

const CARD: ApprovalEvent = {
  kind: "approval",
  seq: 5,
  agent: null,
  request: "r1",
  call: null,
  tool: "Bash",
  subject: "ls",
  reason: "other_program",
  why: "It runs a program other than `python -m chitragupta.<layer>`.",
  card: "",
  answers: ["once", "conversation", "deny"],
  draft: null,
  bind: null,
  last_lines: [],
};

async function shellAt(width: number) {
  const observer = stubResizeObserver();
  vi.spyOn(client, "getStatus").mockResolvedValue({ project: "demo", version: "7.7.9", min_passage_chars: 0 });
  withToken();
  vi.stubGlobal("fetch", () => new Promise(() => undefined));
  await mountWithApp(AppShell);
  const agent = useAgentStore();
  agent.$patch({ session: { ...SESSION } });
  useConnectionStore().link = "connected";
  observer.resize(document.querySelector("body [data-tier]") as HTMLElement, width);
  await settle();
  await new Promise((done) => requestAnimationFrame(done));
  return agent;
}

function agentTab(): HTMLElement {
  return [...document.querySelectorAll('[role="tab"]')].find((tab) => tab.textContent?.startsWith("Agent")) as HTMLElement;
}

function polite(): string {
  return document.querySelector('[data-tier] > [aria-live="polite"]')?.textContent ?? "";
}

beforeEach(() => {
  localStorage.clear();
  sessionStorage.clear();
  HTMLElement.prototype.scrollTo = vi.fn() as never;
});

afterEach(unmountAll);

describe("a waiting card in the shell", () => {
  it("lands Ctrl+Shift+3 on the card while one waits", async () => {
    const agent = await shellAt(1440);
    agent.pending = [CARD];
    await settle();
    document.body.focus();
    const event = new KeyboardEvent("keydown", { code: "Digit3", key: "#", ctrlKey: true, shiftKey: true, bubbles: true, cancelable: true });
    document.body.dispatchEvent(event);
    await settle();
    await new Promise((done) => requestAnimationFrame(done));
    expect(document.activeElement).toBe(document.querySelector('[role="alertdialog"]'));
  });

  it("says so politely outside the panes, and on the narrow Agent tab with a dot", async () => {
    const agent = await shellAt(375);
    expect(polite()).toBe("");
    expect(agentTab().textContent?.trim()).toBe("Agent");
    agent.pending = [CARD];
    await settle();
    expect(polite()).toBe("The agent is waiting for you.");
    expect(agentTab().textContent?.replace(/\s+/g, " ").trim()).toBe("Agent (waiting for you)");
    expect(agentTab().querySelector("[data-waiting-dot]")?.getAttribute("aria-hidden")).toBe("true");
  });
});
