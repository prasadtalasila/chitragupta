import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";

import { describe, expect, it, vi } from "vitest";
import { computed, h, provide, reactive, ref } from "vue";

import type { SummaryEvent } from "@/api/generated/webapp/agent-event";
import { REWRITE } from "@/cards/rewrite/context";
import type { HeldThread } from "@/cards/rewrite/held";
import RewriteDetail from "@/cards/rewrite/RewriteDetail.vue";
import OutlinePane from "@/outline/OutlinePane.vue";
import PickButton from "@/outline/PickButton.vue";
import RetrievalList from "@/outline/RetrievalList.vue";
import { NO_SECTION, UNSAVED } from "@/outline/useOutline";
import SummaryBox from "@/query/SummaryBox.vue";
import UnavailableButton from "@/shell/UnavailableButton.vue";
import { useAgentStore } from "@/stores/agent";
import { useHoldsStore } from "@/stores/holds";
import { NEEDS_WIDTH } from "@/workspace/modes";
import DraftToolbar from "@/workspace/DraftToolbar.vue";

import { SESSION, settle as agentSettle } from "./agent-dom";
import { withToken } from "./agent-server";
import { mountWithApp } from "./helpers";
import { articles, outlineStub, reader, settle } from "./paper-dom";
import { hits, searched, split, typeQuery } from "./outline-dom";
import { outlineServer } from "./outline-data";
import { DRAFT, stepsEntry } from "./steps-data";

const SRC = join(__dirname, "../src");
const SAVE_FIRST = "Save first: the agent reads the saved file";
const BUSY = "The agent is busy. Wait for it, or stop it.";

function describedBy(button: Element): HTMLElement {
  const line = document.getElementById(button.getAttribute("aria-describedby")!)!;
  expect(line.closest("[hidden], .hidden, .sr-only, .invisible")).toBeNull();
  return line;
}

function dimmed(button: Element): void {
  expect(button.getAttribute("aria-disabled")).toBe("true");
  expect(button.classList.contains("opacity-50")).toBe(true);
}

function pageText(): string {
  return document.body.textContent!.replace(/\s+/g, " ");
}

function says(button: Element, why: string): void {
  expect(describedBy(button).textContent).toBe(why);
  expect(pageText()).toContain(why);
}

describe("an unavailable button", () => {
  it("is dimmed and described by visible text", async () => {
    await mountWithApp(UnavailableButton, { why: "Because." }, "/");
    const button = document.querySelector("button")!;
    dimmed(button);
    expect(describedBy(button).textContent).toBe("Because.");
    expect([...describedBy(button).classList]).toEqual(expect.arrayContaining(["text-muted-foreground", "text-xs"]));
    button.focus();
    await vi.waitFor(() => expect(document.querySelector('[role="tooltip"]')?.textContent).toBe("Because."));
    expect(describedBy(button).textContent).toBe("Because.");
  });

  it("points at a line that already says it, and draws none of its own", async () => {
    const line = Object.assign(document.createElement("p"), { id: "elsewhere", textContent: "Said above." });
    document.body.append(line);
    await mountWithApp(UnavailableButton, { why: "Said above.", said: "elsewhere" }, "/");
    expect(document.querySelector("button")!.getAttribute("aria-describedby")).toBe("elsewhere");
    expect(pageText().split("Said above.")).toHaveLength(2);
    const click = new MouseEvent("click", { bubbles: true, cancelable: true });
    document.querySelector("button")!.dispatchEvent(click);
    expect(click.defaultPrevented).toBe(true);
    line.remove();
  });
});

describe("Pick", () => {
  it("says its reason beside it and is described by it", async () => {
    await mountWithApp(PickButton, { outline: outlineStub({ why: computed(() => NO_SECTION) }) });
    const button = document.querySelector("[data-pick]")!;
    dimmed(button);
    says(button, NO_SECTION);
  });
});

describe("Add to queries", () => {
  it("says it must wait for a save, beside it", async () => {
    await mountWithApp(RetrievalList, { outline: outlineStub({ dirty: ref(true) }) });
    typeQuery("asset models");
    await settle();
    const button = document.querySelector("[data-add-query]")!;
    dimmed(button);
    says(button, UNSAVED);
  });
});

describe("Retrieval", () => {
  it("says a shared reason once above the list", async () => {
    outlineServer();
    await split("search");
    await vi.waitFor(() => expect(document.querySelector("[data-retrieval]")).not.toBeNull());
    typeQuery("asset models");
    document.querySelector<HTMLFormElement>("[data-retrieval-form]")!.dispatchEvent(new Event("submit"));
    await vi.waitFor(() => expect(hits()).toHaveLength(3));
    const line = document.querySelector<HTMLElement>("[data-pick-blocked]")!;
    expect(line.textContent).toBe("Pick is unavailable: choose a section in the outline first.");
    expect(document.querySelector("[data-retrieval]")!.textContent!.toLowerCase().split("choose a section")).toHaveLength(2);
    for (const hit of hits().slice(0, 2)) {
      const pick = hit.querySelector("[data-pick]")!;
      dimmed(pick);
      expect(pick.getAttribute("aria-describedby")).toBe(line.id);
    }
    expect(line.compareDocumentPosition(hits()[0]!) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it("says a hit's own reason beside that hit", async () => {
    outlineServer();
    await searched();
    expect(document.querySelector("[data-pick-blocked]")).toBeNull();
    const pick = hits()[2]!.querySelector("[data-pick]")!;
    dimmed(pick);
    expect(describedBy(pick).textContent).toBe("This hit names no paragraph: read the paper to pick there");
    expect(hits()[2]!.contains(describedBy(pick))).toBe(true);
    expect(hits()[0]!.querySelector("[data-pick]")!.getAttribute("aria-disabled")).toBeNull();
  });
});

describe("the outline's Side by side", () => {
  it("says it needs more width, beside it", async () => {
    await mountWithApp(OutlinePane, { outline: outlineStub(), half: true });
    const button = document.querySelector('[data-outline-view="split"]')!;
    dimmed(button);
    says(button, NEEDS_WIDTH);
  });
});

describe("the reader's Ask agent", () => {
  it("says to select a passage first, beside it, until one is selected", async () => {
    await reader();
    const ask = [...document.querySelectorAll("header button")].find((found) => found.textContent!.trim() === "Ask agent")!;
    dimmed(ask);
    says(ask, "Select a passage first");
    articles()[1]!.click();
    await settle();
    const now = [...document.querySelectorAll("header button")].find((found) => found.textContent!.trim() === "Ask agent")!;
    expect(now.hasAttribute("aria-disabled")).toBe(false);
    expect(now.getAttribute("aria-describedby")).toBeNull();
  });
});

describe("Revise…", () => {
  const EDITOR_UNSAVED = "Save first: the editor has unsaved changes.";

  async function toolbar(props: Record<string, unknown>) {
    withToken();
    await mountWithApp(DraftToolbar, { draft: DRAFT, mode: "read", fits: true, entry: stepsEntry({ stage: "draft" }), expect: "", ...props });
    useHoldsStore().elsewhere[DRAFT] = false;
    useAgentStore().$patch({ session: { ...SESSION } });
    await agentSettle();
    return document.querySelector<HTMLButtonElement>("[data-revise]")!;
  }

  it("says to save first beside it, in the row that holds Carry's reason, and does nothing", async () => {
    const button = await toolbar({ dirty: true, carry: vi.fn(), carryBlocked: EDITOR_UNSAVED });
    expect(button.disabled).toBe(true);
    expect(describedBy(button).textContent).toBe(SAVE_FIRST);
    expect(button.classList.contains("disabled:pointer-events-auto")).toBe(true);
    expect(button.closest("[data-tool-id]")!.contains(describedBy(button))).toBe(true);
    const carry = describedBy(document.querySelector("[data-carry]")!);
    expect(carry.textContent).toBe(EDITOR_UNSAVED);
    const place = (line: Element) => [line.closest('[role="toolbar"]'), line.className];
    expect(place(describedBy(button))).toEqual(place(carry));
    expect(pageText().split(SAVE_FIRST)).toHaveLength(2);
    button.click();
    await agentSettle();
    expect(document.querySelector("[data-revise-words]")).toBeNull();
  });

  it("says nothing when the text is saved", async () => {
    const button = await toolbar({ dirty: false });
    expect(button.getAttribute("aria-describedby")).toBeNull();
    expect(pageText()).not.toContain(SAVE_FIRST);
  });
});

function rewriteStub(why: string | null) {
  return reactive({ blocked: () => why, typed: {}, writing: () => false, canFind: () => true, accept: vi.fn(), again: vi.fn(), send: vi.fn(), reject: vi.fn(), find: vi.fn(), stop: vi.fn(), refused: {}, missed: null, finder: {} });
}

function held(): HeldThread {
  const round = (asked: string, words: string) => ({ asked, reply: { comment: { id: asked, kind: "rewrite", line: 1, span: { from_line: 1, to_line: 1, from_col: 0, to_col: 1 }, quote: "q", text: words, warnings: [] }, words, lead: "", trail: "", counts: [1, 1], support: [] }, why: null, kept: null });
  return { id: "0123456789abcdef", draft: DRAFT, action: "tighten", label: "Tighten", selected: "words", rounds: [round("a", "one"), round("b", "two")], state: "ready", run: null, since: 1, ended: false, quote: "q" } as unknown as HeldThread;
}

describe("a rewrite card", () => {
  async function card(why: string | null) {
    const stub = rewriteStub(why);
    await mountWithApp({
      setup: () => {
        provide(REWRITE, stub as never);
        return () => h(RewriteDetail, { row: { thread: held(), accepted: false, edited: false } as never });
      },
    });
    return {
      again: [...document.querySelectorAll("button")].find((found) => found.textContent!.trim() === "Again")!,
      send: [...document.querySelectorAll("button")].find((found) => found.textContent!.trim() === "Send")!,
    };
  }

  it.each([SAVE_FIRST, BUSY])("says %s once, for Again and Send, and they do nothing", async (why) => {
    const { again, send } = await card(why);
    for (const button of [again, send]) {
      expect(button.hasAttribute("disabled")).toBe(true);
      expect(describedBy(button).textContent).toBe(why);
    }
    expect(describedBy(again)).toBe(describedBy(send));
    expect(pageText().split(why)).toHaveLength(2);
  });

  it("says nothing for a Send that is off only because the box is empty", async () => {
    const { again, send } = await card(null);
    expect(send.hasAttribute("disabled")).toBe(true);
    expect([again, send].map((found) => found.getAttribute("aria-describedby"))).toEqual([null, null]);
  });
});

describe("Summarise again", () => {
  const again = () => [...document.querySelectorAll("button")].find((found) => found.textContent!.trim() === "Summarise again")!;

  async function summary(cannotAsk: string, said?: string) {
    const done: SummaryEvent = { kind: "summary", seq: 1, agent: null, id: "x", state: "done", text: "Words.", given: ["a"], check: null, why: null } as unknown as SummaryEvent;
    await mountWithApp(SummaryBox, { summary: done, keys: [], saved: false, waiting: false, cannotAsk, said });
  }

  it("says why it is off, beside it", async () => {
    await summary(BUSY);
    expect(again().disabled).toBe(true);
    expect(again().classList.contains("disabled:pointer-events-auto")).toBe(true);
    says(again(), BUSY);
    expect(pageText().split(BUSY)).toHaveLength(2);
  });

  it("points at the line that already says it, and says nothing itself", async () => {
    await summary(BUSY, "elsewhere");
    expect(again().getAttribute("aria-describedby")).toBe("elsewhere");
    expect(pageText()).not.toContain(BUSY);
  });
});

const NOT_HIDDEN: readonly (readonly [file: string, marker: string, why: string])[] = [
  ["workspace/DraftToolbar.vue", "data-gate", "the title is the command"],
  ["workspace/DraftToolbar.vue", "data-stamp", "the title is the command"],
  ["agent/PromptBox.vue", "agent.canSend", "the title is the key that sends"],
];

function hiding(source: string): string[] {
  const tags = source.match(/<[A-Za-z][\w-]*\b(?:[^>"']|"[^"]*"|'[^']*')*>/g) ?? [];
  return tags.filter((tag) => /\s:?(?:aria-)?disabled[\s=>]/.test(tag) && /\s:title=/.test(tag) && !/\s:?aria-describedby=/.test(tag)).map((tag) => tag.replace(/\s+/g, " "));
}

describe("the webapp's unavailable controls", () => {
  it("no disabled control hides its reason in a title", () => {
    const files = (readdirSync(SRC, { recursive: true }) as string[]).map((file) => file.replaceAll("\\", "/")).filter((file) => file.endsWith(".vue"));
    const found = files.flatMap((file) => hiding(readFileSync(join(SRC, file), "utf-8")).map((tag) => ({ file, tag })));
    const matches = (each: { file: string; tag: string }, [file, marker]: readonly [string, string, string]) => each.file === file && each.tag.includes(marker);
    expect(found.filter((each) => !NOT_HIDDEN.some((known) => matches(each, known)))).toEqual([]);
    expect(NOT_HIDDEN.filter((known) => !found.some((each) => matches(each, known)))).toEqual([]);
  });

  it.each([
    ['<Button :disabled="off" :title="why">Go</Button>', 1],
    ['<Button\n  :aria-disabled="a > b || undefined"\n  :title="why"\n  @click="go">Go</Button>', 1],
    ['<Button aria-disabled="true" :title="why" />', 1],
    ['<Button :disabled="off" :title="why" :aria-describedby="line">Go</Button>', 0],
    ['<Button :title="why">Go</Button>', 0],
    ['<Button class="disabled:opacity-50" :title="why">Go</Button>', 0],
  ])("the scan reads %s", (source, count) => {
    expect(hiding(source)).toHaveLength(count);
  });
});
