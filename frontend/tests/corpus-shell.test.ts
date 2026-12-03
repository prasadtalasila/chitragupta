import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import AppShell from "@/shell/AppShell.vue";
import { useShellStore } from "@/stores/shell";

import { ledgerAnswer, OVERVIEW, SYNC, answer } from "./corpus-data";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { key, served, settle, stubPage } from "./paper-dom";

async function frame() {
  await settle();
  await new Promise((done) => requestAnimationFrame(done));
  await settle();
}

function listbox(): HTMLElement {
  return document.querySelector('[data-pane="corpus"] [role="listbox"]') as HTMLElement;
}

function focusedPane(): string | null {
  return document.activeElement?.closest("[data-pane]")?.getAttribute("data-pane") ?? null;
}

async function shellAt(width: number, start = "/workspace") {
  const observer = stubResizeObserver();
  vi.spyOn(client, "getStatus").mockResolvedValue({ project: "demo", version: "7.7.9", min_passage_chars: 0 });
  vi.stubGlobal(
    "fetch",
    vi.fn((path: string) => {
      if (path.startsWith("/api/corpus/")) return answer(ledgerAnswer(path));
      return path.startsWith("/api/paper") ? served(path) : new Promise(() => undefined);
    }),
  );
  const { router } = await mountWithApp(AppShell);
  observer.resize(document.querySelector("body [data-tier]") as HTMLElement, width);
  await router.push(start);
  await frame();
  return { router };
}

beforeEach(() => {
  localStorage.clear();
  stubPage();
});

afterEach(unmountAll);

describe("opening a paper from the Corpus list", () => {
  it("keeps focus in the list on a wide screen", async () => {
    const { router } = await shellAt(1440);
    listbox().focus();
    key(listbox(), { key: "Enter" });
    await frame();
    expect(router.currentRoute.value.path).toBe(`/workspace/${OVERVIEW}`);
    expect(document.activeElement).toBe(listbox());
  });

  it("closes the drawer and focuses the reader on a medium screen", async () => {
    const { router } = await shellAt(1024);
    useShellStore().corpusDrawerOpen = true;
    await frame();
    listbox().focus();
    key(listbox(), { key: "ArrowDown" });
    key(listbox(), { key: "Enter" });
    await frame();
    expect(router.currentRoute.value.path).toBe(`/workspace/${SYNC}`);
    expect(useShellStore().corpusDrawerOpen).toBe(false);
    expect(focusedPane()).toBe("paper");
  });

  it("shows the Paper tab and focuses the reader on a narrow screen", async () => {
    const { router } = await shellAt(375, "/workspace?pane=corpus");
    listbox().focus();
    key(listbox(), { key: "Enter" });
    await frame();
    expect(router.currentRoute.value.fullPath).toBe(`/workspace/${OVERVIEW}?pane=paper`);
    expect(focusedPane()).toBe("paper");
  });
});
