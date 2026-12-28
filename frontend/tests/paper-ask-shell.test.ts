import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import type { ApprovalEvent } from "@/api/generated/webapp/agent-event";
import type { PaperPayload } from "@/api/generated/api/paper";
import { askBlock } from "@/paper/ask";
import { ASK_EVENT } from "@/paper/keys";
import AppShell from "@/shell/AppShell.vue";
import { useAgentStore } from "@/stores/agent";
import { useConnectionStore } from "@/stores/connection";
import { useLayoutStore } from "@/stores/layout";
import { usePaperStore } from "@/stores/paper";

import { promptBox, SESSION } from "./agent-dom";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { articles, FACTORY, key, OVERVIEW, paperRead, PAPERS, reader, served, settle, stubPage } from "./paper-dom";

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

const SECOND = askBlock(PAPERS[OVERVIEW] as PaperPayload, 1);
const THIRD = askBlock(PAPERS[OVERVIEW] as PaperPayload, 2);

function askButtons(): HTMLButtonElement[] {
  return [...document.querySelectorAll<HTMLButtonElement>("button")].filter((b) => b.textContent?.trim() === "Ask agent");
}

function headerAsk(): HTMLButtonElement {
  return [...document.querySelectorAll<HTMLButtonElement>("header button")].find((found) => found.textContent?.trim() === "Ask agent")!;
}

function said(): string {
  return document.querySelector("[data-ask-said]")?.textContent ?? "";
}

async function frame() {
  await settle();
  await new Promise((done) => requestAnimationFrame(done));
  await settle();
}

function holdFrames(): () => Promise<void> {
  const held: FrameRequestCallback[] = [];
  vi.stubGlobal("requestAnimationFrame", (callback: FrameRequestCallback) => held.push(callback));
  return async () => {
    for (const callback of held.splice(0)) callback(performance.now());
    await settle();
  };
}

async function shellAt(width: number, citekey = OVERVIEW) {
  const observer = stubResizeObserver();
  vi.spyOn(client, "getStatus").mockResolvedValue({ project: "demo", version: "7.7.9", min_passage_chars: 0 });
  vi.stubGlobal("fetch", vi.fn((path: string) => (paperRead(path) ? served(path) : new Promise(() => undefined))));
  const { router } = await mountWithApp(AppShell);
  const agent = useAgentStore();
  agent.$patch({ session: { ...SESSION } });
  useConnectionStore().link = "connected";
  observer.resize(document.querySelector("body [data-tier]") as HTMLElement, width);
  await router.push(`/paper/${citekey}`);
  await frame();
  return { agent, router };
}

beforeEach(() => {
  localStorage.clear();
  stubPage();
});

afterEach(unmountAll);

describe("Ask agent in the reader", () => {
  it("is shown in the header, disabled with a reason, until a passage is selected", async () => {
    const { pinia } = await reader();
    expect(headerAsk().textContent?.trim()).toBe("Ask agent");
    expect(headerAsk().getAttribute("aria-disabled")).toBe("true");
    headerAsk().focus();
    await settle();
    expect(document.querySelector('[role="tooltip"]')?.textContent).toBe("Select a passage first");
    headerAsk().click();
    expect(useAgentStore(pinia).draftText).toBe("");
    articles()[1]?.click();
    await settle();
    expect(headerAsk().hasAttribute("aria-disabled")).toBe(false);
    headerAsk().click();
    expect(useAgentStore(pinia).draftText).toBe(SECOND);
  });

  it("is on the selected passage beside Pick, and puts that passage in the prompt", async () => {
    const { pinia } = await reader();
    articles()[2]?.click();
    await settle();
    const onPassage = askButtons().filter((button) => articles()[2]?.contains(button));
    expect(onPassage).toHaveLength(1);
    onPassage[0]?.click();
    expect(useAgentStore(pinia).draftText).toBe(THIRD);
  });

  it("waits for a new selection when a paper loaded again has fewer passages than the one selected", async () => {
    const { pinia } = await reader();
    usePaperStore(pinia).select(OVERVIEW, 7);
    await settle();
    expect(headerAsk().getAttribute("aria-disabled")).toBe("true");
    headerAsk().click();
    expect(useAgentStore(pinia).draftText).toBe("");
  });

  it("asks about the passage it names when a short passage before it is hidden", async () => {
    const { pinia } = await reader();
    useConnectionStore(pinia).minPassageChars = 42;
    await settle();
    articles()[1]?.click();
    await settle();
    askButtons().find((button) => articles()[1]?.contains(button))?.click();
    expect(useAgentStore(pinia).draftText).toBe(THIRD);
    headerAsk().click();
    expect(useAgentStore(pinia).draftText).toBe(THIRD + THIRD);
  });

  it("is not shown before a paper is ready", async () => {
    vi.stubGlobal("fetch", vi.fn(() => new Promise(() => undefined)));
    await reader();
    expect(askButtons()).toHaveLength(0);
  });

  it("selects a passage and asks when the shortcut lands on it", async () => {
    const { pinia } = await reader();
    articles()[2]?.dispatchEvent(new CustomEvent(ASK_EVENT, { bubbles: true }));
    await settle();
    expect(usePaperStore(pinia).selected[OVERVIEW]).toBe(2);
    expect(useAgentStore(pinia).draftText).toBe(THIRD);
  });
});

describe("Ask agent in the shell", () => {
  it("adds the passage after what the box holds, and lands in the prompt box with the caret at its end", async () => {
    const { agent } = await shellAt(1440);
    agent.draftText = "Compare these:";
    articles()[1]?.click();
    await settle();
    askButtons().find((button) => articles()[1]?.contains(button))?.click();
    await frame();
    expect(promptBox().value).toBe(`Compare these:\n\n${SECOND}`);
    expect(document.activeElement).toBe(promptBox());
    expect(promptBox().selectionStart).toBe(promptBox().value.length);
    expect(said()).toBe("Passage added to the prompt");
  });

  it.each([
    ["Ctrl+Enter", "Win32", { ctrlKey: true }],
    ["Cmd+Enter on macOS", "MacIntel", { metaKey: true }],
  ])("asks about the focused passage with %s", async (_, platform, modifier) => {
    vi.spyOn(navigator, "platform", "get").mockReturnValue(platform);
    const { agent } = await shellAt(1440);
    (articles()[2] as HTMLElement).focus();
    expect(key(articles()[2] as Element, { key: "Enter", ...modifier }).defaultPrevented).toBe(true);
    await frame();
    expect(usePaperStore().selected[OVERVIEW]).toBe(2);
    expect(agent.draftText).toBe(THIRD);
    expect(document.activeElement).toBe(promptBox());
  });

  it("still sends with Ctrl+Enter from the prompt box", async () => {
    const { agent } = await shellAt(1440);
    const send = vi.spyOn(agent, "send").mockResolvedValue();
    (articles()[0] as HTMLElement).focus();
    key(articles()[0] as Element, { key: "Enter", ctrlKey: true });
    await frame();
    expect(send).not.toHaveBeenCalled();
    expect(key(promptBox(), { key: "Enter", ctrlKey: true }).defaultPrevented).toBe(true);
    expect(send).toHaveBeenCalledTimes(1);
  });

  it("makes the Agent tab active on a narrow screen", async () => {
    const { router } = await shellAt(375);
    articles()[0]?.click();
    await settle();
    askButtons().find((button) => articles()[0]?.contains(button))?.click();
    await frame();
    expect(router.currentRoute.value.query.pane).toBe("agent");
    expect(router.currentRoute.value.path).toBe(`/paper/${OVERVIEW}`);
    expect(document.activeElement).toBe(promptBox());
  });

  it("goes to a waiting card instead, and says to answer the agent first", async () => {
    const { agent } = await shellAt(1440, FACTORY);
    agent.pending = [CARD];
    await settle();
    (articles()[0] as HTMLElement).focus();
    key(articles()[0] as Element, { key: "Enter", ctrlKey: true });
    await frame();
    expect(agent.draftText).toBe(askBlock(PAPERS[FACTORY] as PaperPayload, 0));
    expect(document.activeElement).toBe(document.querySelector('[role="alertdialog"]'));
    expect(said()).toBe("Passage added to the prompt; answer the agent first");
  });

  it("restores a collapsed Agent strip", async () => {
    localStorage.setItem("chitragupta.layout.reader.agent.collapsed", "true");
    await shellAt(1440);
    expect(useLayoutStore().collapsed.agent).toBe(true);
    (articles()[0] as HTMLElement).focus();
    key(articles()[0] as Element, { key: "Enter", ctrlKey: true });
    await frame();
    expect(useLayoutStore().collapsed.agent).toBe(false);
  });

  it("says it again when the same passage is asked about twice", async () => {
    await shellAt(1440);
    const nextFrame = holdFrames();
    const ask = async () => {
      (articles()[0] as HTMLElement).focus();
      key(articles()[0] as Element, { key: "Enter", ctrlKey: true });
      await settle();
    };
    await ask();
    expect(said()).toBe("");
    await nextFrame();
    expect(said()).toBe("Passage added to the prompt");
    await ask();
    expect(said()).toBe("");
    await nextFrame();
    expect(said()).toBe("Passage added to the prompt");
  });
});
