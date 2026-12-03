import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import AppShell from "@/shell/AppShell.vue";
import { useShellStore } from "@/stores/shell";

import { ledgerAnswer, OVERVIEW, SYNC, answer } from "./corpus-data";
import { mountWithApp, OUTLINE, stubResizeObserver, unmountAll } from "./helpers";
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

async function shellAt(width: number, start = OUTLINE) {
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

describe("opening a paper from the Outline step's Corpus list", () => {
  it("keeps focus in the list on a wide screen", async () => {
    const { router } = await shellAt(1440);
    listbox().focus();
    key(listbox(), { key: "Enter" });
    await frame();
    expect(router.currentRoute.value.query.paper).toBe(OVERVIEW);
    expect(document.activeElement).toBe(listbox());
  });

  it("closes the drawer and focuses the reader on a medium screen", async () => {
    const { router } = await shellAt(1024);
    useShellStore().outlineCorpusOpen = true;
    await frame();
    listbox().focus();
    key(listbox(), { key: "ArrowDown" });
    key(listbox(), { key: "Enter" });
    await frame();
    expect(router.currentRoute.value.query.paper).toBe(SYNC);
    expect(useShellStore().outlineCorpusOpen).toBe(false);
    expect(focusedPane()).toBe("paper");
  });

  it("shows the reader full screen and focuses it on a narrow screen", async () => {
    const { router } = await shellAt(375);
    listbox().focus();
    key(listbox(), { key: "Enter" });
    await frame();
    expect(router.currentRoute.value.query.paper).toBe(OVERVIEW);
    expect(focusedPane()).toBe("paper");
  });
});
