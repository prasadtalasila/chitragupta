import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import { DELAY } from "@/search/schedule";
import AppShell from "@/shell/AppShell.vue";
import { useMarksStore } from "@/stores/marks";
import { useQuickStore } from "@/stores/quick";
import { useShellStore } from "@/stores/shell";

import { HITS, ledgerAnswer, answer } from "./corpus-data";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { settle, stubPage } from "./paper-dom";

function box(): HTMLInputElement | null {
  return document.querySelector("[data-search-box]");
}

function pane(name: string): HTMLElement {
  return document.querySelector(`[data-pane="${name}"]`) as HTMLElement;
}

function key(init: KeyboardEventInit, target: EventTarget = document.activeElement ?? document.body): KeyboardEvent {
  const event = new KeyboardEvent("keydown", { bubbles: true, cancelable: true, ...init });
  target.dispatchEvent(event);
  return event;
}

async function frame() {
  await settle();
  await new Promise((done) => requestAnimationFrame(done));
  await settle();
}

async function shellAt(width: number) {
  const observer = stubResizeObserver();
  vi.spyOn(client, "getStatus").mockResolvedValue({ project: "demo", version: "7.7.9", min_passage_chars: 0 });
  vi.stubGlobal(
    "fetch",
    vi.fn((path: string) => (path.startsWith("/api/corpus/") || path.startsWith("/api/draft/") ? answer(ledgerAnswer(path, { hits: { synchronisation: HITS } })) : new Promise(() => undefined))),
  );
  const mounted = await mountWithApp(AppShell);
  observer.resize(document.querySelector("body [data-tier]") as HTMLElement, width);
  await frame();
  return mounted;
}

function textBoxIn(name: string): HTMLTextAreaElement {
  const found = document.createElement("textarea");
  pane(name).append(found);
  found.focus();
  return found;
}

async function searchFor(text: string) {
  const input = box() as HTMLInputElement;
  input.value = text;
  input.dispatchEvent(new Event("input", { bubbles: true }));
  await vi.advanceTimersByTimeAsync(DELAY);
  await settle();
}

beforeEach(() => {
  vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
  localStorage.clear();
  stubPage();
});

afterEach(() => {
  unmountAll();
  vi.useRealTimers();
});

describe("Ctrl+K", () => {
  it("focuses the search box from inside a text box", async () => {
    await shellAt(1440);
    textBoxIn("agent");
    expect(key({ key: "k", code: "KeyK", ctrlKey: true }).defaultPrevented).toBe(true);
    await frame();
    expect(document.activeElement).toBe(box());
  });

  it("is Cmd+K on macOS", async () => {
    vi.spyOn(navigator, "platform", "get").mockReturnValue("MacIntel");
    await shellAt(1440);
    expect(key({ key: "k", code: "KeyK", metaKey: true }).defaultPrevented).toBe(true);
    await frame();
    expect(document.activeElement).toBe(box());
  });

  it("opens the search bar first on a narrow screen", async () => {
    await shellAt(375);
    expect(box()).toBeNull();
    key({ key: "k", code: "KeyK", ctrlKey: true });
    await frame();
    expect(document.activeElement).toBe(box());
  });

  it("closes the Corpus drawer first on a medium screen", async () => {
    await shellAt(1024);
    useShellStore().corpusDrawerOpen = true;
    await frame();
    key({ key: "k", code: "KeyK", ctrlKey: true });
    await frame();
    expect(useShellStore().corpusDrawerOpen).toBe(false);
    expect(document.activeElement).toBe(box());
  });

  it.each(["shortcutsOpen", "menuOpen", "newConversationOpen"] as const)("does nothing while %s", async (open) => {
    await shellAt(1440);
    const prompt = textBoxIn("agent");
    useShellStore()[open] = true;
    await frame();
    prompt.focus();
    expect(key({ key: "k", code: "KeyK", ctrlKey: true }, prompt).defaultPrevented).toBe(false);
    await frame();
    expect(document.activeElement).not.toBe(box());
  });

  it("does nothing while Help is open", async () => {
    const { router } = await shellAt(1440);
    await router.replace({ query: { help: "" } });
    await frame();
    expect(key({ key: "k", code: "KeyK", ctrlKey: true }, document.body).defaultPrevented).toBe(false);
  });
});

describe("Esc", () => {
  it("clears a search from the box, keeping focus there, then leaves the box for where focus was", async () => {
    await shellAt(1440);
    const prompt = textBoxIn("agent");
    key({ key: "k", code: "KeyK", ctrlKey: true });
    await frame();
    await searchFor("synchronisation");
    expect(key({ key: "Escape" }).defaultPrevented).toBe(true);
    await settle();
    expect([useQuickStore().text, box()?.value, document.activeElement]).toEqual(["", "", box()]);
    expect(key({ key: "Escape" }).defaultPrevented).toBe(true);
    expect(document.activeElement).toBe(prompt);
  });

  it("leaves an empty box for the Paper pane when focus came from nowhere", async () => {
    const { router } = await shellAt(1440);
    await router.push("/paper/sample_dt_overview_2024");
    await frame();
    box()?.focus();
    key({ key: "Escape" });
    expect(document.activeElement?.closest('[data-pane="paper"]')).toBe(pane("paper"));
  });

  it("leaves another text box without clearing the marks, and a second Esc clears them", async () => {
    await shellAt(1440);
    useMarksStore().show(["asset"]);
    const prompt = textBoxIn("agent");
    expect(key({ key: "Escape" }, prompt).defaultPrevented).toBe(true);
    expect([document.activeElement, useMarksStore().active]).toEqual([pane("agent"), true]);
    expect(key({ key: "Escape" }).defaultPrevented).toBe(true);
    expect(useMarksStore().active).toBe(false);
    expect(key({ key: "Escape" }).defaultPrevented).toBe(false);
  });

  it("leaves Esc to a dialog that holds the focus, even in one of its form fields", async () => {
    await shellAt(1440);
    const dialog = document.createElement("div");
    dialog.setAttribute("role", "dialog");
    dialog.innerHTML = '<input type="checkbox">';
    document.body.append(dialog);
    const field = dialog.querySelector("input")!;
    field.focus();
    expect(key({ key: "Escape" }, field).defaultPrevented).toBe(false);
    expect(document.activeElement).toBe(field);
  });

  it("leaves Esc to an open sheet, even with text in the box", async () => {
    await shellAt(1024);
    box()?.focus();
    await searchFor("synchronisation");
    useShellStore().corpusDrawerOpen = true;
    await frame();
    expect(key({ key: "Escape" }, document.body).defaultPrevented).toBe(false);
    expect(useQuickStore().text).toBe("synchronisation");
  });
});
