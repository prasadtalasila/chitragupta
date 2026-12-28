import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import { parseQuery, readerQuery } from "@/explorer/query";
import { NO_DRAFT } from "@/outline/useOutline";
import AppShell from "@/shell/AppShell.vue";
import { useShellStore } from "@/stores/shell";
import { LAST_DRAFT_KEY } from "@/workspace/modes";

import { answer, OVERVIEW } from "./corpus-data";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { NOTES, outlineServer, type OutlinePlan, SECOND, sent, SURVEY } from "./outline-data";
import { articles, settle } from "./paper-dom";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  localStorage.clear();
  sessionStorage.setItem("chitragupta.token", "t");
  client.adoptToken(window);
  observer = stubResizeObserver();
  vi.spyOn(client, "getStatus").mockResolvedValue({ project: "demo", version: "7.7.9", min_passage_chars: 0 });
  vi.spyOn(HTMLElement.prototype, "clientHeight", "get").mockReturnValue(600);
  HTMLElement.prototype.scrollIntoView = vi.fn();
});

afterEach(() => {
  unmountAll();
  vi.restoreAllMocks();
});

async function readerAt(plan: OutlinePlan = {}, width = 1440) {
  const fetcher = outlineServer(plan);
  const mounted = await mountWithApp(AppShell, {}, `/paper/${OVERVIEW}`);
  observer.resize(document.querySelector("body [data-tier]") as HTMLElement, width);
  await vi.dynamicImportSettled();
  await settle();
  observer.resize(document.querySelector('[data-pane="paper"]') as HTMLElement, 900);
  await vi.dynamicImportSettled();
  await settle();
  return { ...mounted, fetcher };
}

function chooser(): HTMLSelectElement {
  return document.querySelector<HTMLSelectElement>("[data-draft-chooser]")!;
}

function choose(draft: string): void {
  chooser().value = draft;
  chooser().dispatchEvent(new Event("change"));
}

describe("the reader beside an outline", () => {
  it("names no draft until one is chosen, then picks into it and offers its outline", async () => {
    const { fetcher, router } = await readerAt();
    await vi.waitFor(() => expect(chooser().options).toHaveLength(3));
    expect([...chooser().options].map((found) => found.textContent)).toEqual(["Choose a draft", "survey.md", "notes.md"]);
    expect(chooser().value).toBe("");
    expect(document.querySelector("[data-split]")!.hasAttribute("data-tabbed")).toBe(false);
    await vi.waitFor(() => expect(articles()).toHaveLength(3));
    articles()[1]!.click();
    await settle();
    const pick = () => document.querySelector<HTMLButtonElement>("[data-pick]")!;
    pick().focus();
    await settle();
    expect(document.querySelector('[role="tooltip"]')?.textContent).toBe(NO_DRAFT);
    choose(SURVEY);
    await vi.waitFor(() => expect(document.querySelectorAll("[data-section]")).toHaveLength(2));
    expect(localStorage.getItem(LAST_DRAFT_KEY)).toBe(SURVEY);
    document.querySelectorAll<HTMLButtonElement>("[data-section]")[1]!.click();
    await settle();
    expect(router.currentRoute.value.query.section).toBe(SECOND);
    pick().click();
    await vi.waitFor(() => expect(sent(fetcher, "/api/draft/dossier/pick")).toHaveLength(1));
    expect(sent(fetcher, "/api/draft/dossier/pick")[0]).toMatchObject({ draft: SURVEY, heading: SECOND, citekey: OVERVIEW, passage: 1 });
    await vi.waitFor(() => expect(useShellStore().toast).toEqual({ text: `Filed under §2 ${SECOND} in outline.md`, action: "Open outline", to: "/drafts/survey?step=outline" }));
  });

  it("keeps the outline's own header beside the paper, Sections first and Side by side off, with no Retrieval", async () => {
    localStorage.setItem(LAST_DRAFT_KEY, SURVEY);
    await readerAt();
    await vi.waitFor(() => expect(document.querySelectorAll("[data-outline] [data-outline-view]")).toHaveLength(4));
    const views = [...document.querySelectorAll<HTMLButtonElement>("[data-outline] [data-outline-view]")];
    expect(views.map((found) => found.textContent!.trim())).toEqual(["Sections", "⫼ Side by side", "Read", "Edit"]);
    expect(views[1]!.getAttribute("aria-disabled")).toBe("true");
    expect(document.querySelector("#outline-title")!.textContent).toBe("Outline");
    expect(document.querySelector("[data-retrieval-toggle]")).toBeNull();
    views[2]!.click();
    await vi.dynamicImportSettled();
    await settle();
    expect(views[2]!.getAttribute("aria-pressed")).toBe("true");
    expect(document.querySelector("[data-outline] [data-document]")!.getAttribute("data-mode")).toBe("read");
  });

  it("shows no outline again when the draft is unchosen", async () => {
    localStorage.setItem(LAST_DRAFT_KEY, SURVEY);
    await readerAt();
    await vi.waitFor(() => expect(document.querySelectorAll("[data-section]")).toHaveLength(2));
    choose("");
    await settle();
    expect(document.querySelector("[data-outline]")!.textContent).toContain("Choose a draft to see its outline.");
  });

  it("starts on the last draft opened, or on none when that draft is gone", async () => {
    localStorage.setItem(LAST_DRAFT_KEY, NOTES);
    await readerAt();
    await vi.waitFor(() => expect(chooser().options).toHaveLength(3));
    expect(chooser().value).toBe(NOTES);
    unmountAll();
    localStorage.setItem(LAST_DRAFT_KEY, "content/drafts/gone.md");
    await readerAt();
    await vi.waitFor(() => expect(chooser().options).toHaveLength(3));
    expect(chooser().value).toBe("");
  });

  it("says when the drafts could not be listed, and is tabs on a narrow screen", async () => {
    await readerAt({ list: () => answer({ detail: "no" }, 500) }, 375);
    await vi.waitFor(() => expect(document.querySelector('[role="alert"]')?.textContent).toBe("The drafts could not be listed."));
    expect(document.querySelector("[data-split]")!.getAttribute("data-tabbed")).toBe("true");
  });
});

describe("the reader's query", () => {
  it("carries the outline's cursor section along with the list's own query", () => {
    const state = { ...parseQuery({ q: "twin" }), sel: OVERVIEW };
    expect(readerQuery(state, { section: SECOND })).toEqual({ q: "twin", sel: OVERVIEW, section: SECOND });
    expect(readerQuery(state, {})).toEqual({ q: "twin", sel: OVERVIEW });
  });
});
