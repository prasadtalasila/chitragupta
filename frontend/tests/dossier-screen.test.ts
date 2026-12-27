import { EditorView } from "@codemirror/view";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import AppShell from "@/shell/AppShell.vue";
import { useLandingStore } from "@/stores/landing";
import { useShellStore } from "@/stores/shell";

import { withToken } from "./agent-server";
import { answer } from "./corpus-data";
import { dossierEntry, mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { settle, text } from "./landing-dom";
import { dossierList } from "./runs-data";

const DRAFT = "content/drafts/dt-overview/survey.md";
const KEY = "dt-overview/survey";
const AT = `/drafts/${KEY}/-/dossier`;
const NAMES = ["scope.md", "sections.md", "outline.md", "evidence.md", "rejected.md", "retrieval.md", "steering.md", "revisions.md", "README.md"];
const EDITABLE = new Set(["scope.md", "sections.md", "outline.md", "steering.md"]);
const RECT = { x: 0, y: 0, top: 0, left: 0, right: 0, bottom: 0, width: 0, height: 0, toJSON: () => ({}) };
Range.prototype.getClientRects = () => [] as unknown as DOMRectList;
Range.prototype.getBoundingClientRect = () => RECT as DOMRect;

const held = { elsewhere: false };

type Plan = { files?: () => Promise<unknown>; list?: () => Promise<unknown> };

function listing() {
  return { ...dossierList([KEY]), dossiers: [dossierEntry(KEY, { title: "A survey of twins", genre: "survey" }), dossierEntry("dt-overview/other")] };
}

function serve(plan: Plan = {}) {
  const fetcher = vi.fn((path: string) => {
    if (path.startsWith("/api/draft/dossier/list")) return plan.list ? plan.list() : answer(listing());
    if (path.startsWith("/api/draft/dossier/files?")) {
      if (plan.files) return plan.files();
      return answer({ draft: DRAFT, dossier: "content/dossiers/dt-overview/survey", files: NAMES.map((name) => ({ name, editable: EDITABLE.has(name), modified: "2026-12-01T00:00:00Z" })) });
    }
    if (path.startsWith("/api/draft/text?")) return answer({ draft: DRAFT, text: "# Twins\n", expect: "e".repeat(64), ...(held.elsewhere ? { agent_bound: true } : {}) });
    if (path.startsWith("/api/draft/dossier/file?")) {
      const name = new URL(path, "http://x").searchParams.get("name")!;
      return answer({ draft: DRAFT, name, text: `# ${name}\n`, expect: "e".repeat(64), editable: EDITABLE.has(name) });
    }
    return new Promise(() => undefined);
  });
  vi.stubGlobal("fetch", fetcher);
  return fetcher;
}

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  localStorage.clear();
  withToken();
  observer = stubResizeObserver();
});

afterEach(() => {
  unmountAll();
  held.elsewhere = false;
  vi.restoreAllMocks();
});

async function dossierAt(width = 1440, at = AT, plan: Plan = {}) {
  const fetcher = serve(plan);
  const mounted = await mountWithApp(AppShell, {}, at);
  if (!at.includes("nope") && !plan.list) await useLandingStore().list();
  observer.resize(document.querySelector("body [data-tier]") as HTMLElement, width);
  await vi.dynamicImportSettled();
  await settle();
  await vi.dynamicImportSettled();
  await settle();
  return { ...mounted, fetcher };
}

function fileButton(name: string): HTMLElement {
  return [...document.querySelectorAll<HTMLElement>("[data-dossier-file]")].find((found) => found.dataset.dossierFile === name)!;
}

function button(name: string): HTMLButtonElement | undefined {
  return [...document.querySelectorAll("button")].find((found) => found.textContent?.trim() === name || found.getAttribute("aria-label") === name);
}

async function choose(name: string) {
  fileButton(name).click();
  await vi.dynamicImportSettled();
  await settle();
  await vi.dynamicImportSettled();
  await settle();
}

describe("the dossier page of a draft the agent holds", () => {
  const edit = () => document.querySelector<HTMLElement>("[data-mode=edit]")!;
  const reason = () => document.querySelector("[data-held]")?.textContent;

  it("reads an editable file, says why, and gives Edit back", async () => {
    held.elsewhere = true;
    const { router } = await dossierAt(1440, `${AT}/scope.md?mode=edit`);
    expect(reason()).toBe("The agent may change scope.md while it writes this draft. Take the draft back to edit it.");
    expect([edit().getAttribute("aria-disabled"), edit().getAttribute("aria-describedby"), router.currentRoute.value.query.mode]).toEqual(["true", "draft-held", undefined]);
    edit().click();
    await settle();
    expect(document.querySelector("[data-edit-side]")).toBeNull();
    held.elsewhere = false;
    window.dispatchEvent(new Event("focus"));
    await settle();
    expect([reason(), edit().getAttribute("aria-disabled")]).toEqual([undefined, null]);
    edit().click();
    await vi.waitFor(() => expect(document.querySelector("[data-edit-side] .cm-content")).not.toBeNull());
  });

  it("gives no reason beside a file nobody edits here", async () => {
    held.elsewhere = true;
    await dossierAt(1440, `${AT}/evidence.md`);
    expect(reason()).toBeUndefined();
    expect(text()).toContain("Read only: the pipeline writes this file");
  });
});

describe("the dossier page at 1440px", () => {
  it("lists the dossier's files with what each holds and opens scope.md first", async () => {
    await dossierAt();
    expect([...document.querySelectorAll<HTMLElement>("[data-dossier-file]")].map((found) => found.dataset.dossierFile)).toEqual(NAMES);
    expect(fileButton("scope.md").textContent).toContain("Scope, reader, glossary");
    expect(fileButton("evidence.md").textContent).toContain("Kept evidence");
    expect(fileButton("scope.md").getAttribute("aria-current")).toBe("true");
    expect(document.querySelector('[data-pane="file"] [data-screen-heading]')?.textContent).toBe("scope.md");
    await vi.waitFor(() => expect(document.querySelector("[data-read-side]")?.textContent).toContain("scope.md"));
  });

  it("names the files pane, offers to hide it and to open the draft", async () => {
    await dossierAt();
    expect(document.querySelector('[data-pane="files"] h2')?.textContent).toBe("Dossier");
    expect(button("Hide the file list")).toBeDefined();
    expect(document.querySelector<HTMLAnchorElement>('[data-pane="files"] a[data-open-draft]')?.getAttribute("href")).toBe(`#/drafts/${KEY}`);
  });

  it("shows a pipeline file read only, with no Edit", async () => {
    const { router } = await dossierAt();
    await choose("evidence.md");
    expect(router.currentRoute.value.path).toBe(`${AT}/evidence.md`);
    expect(text()).toContain("Read only: the pipeline writes this file");
    expect(button("Edit")).toBeUndefined();
    await vi.waitFor(() => expect(document.querySelector("[data-read-side] [data-line]")).not.toBeNull());
    document.querySelector("[data-read-side] [data-line]")!.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    await settle();
    expect(document.querySelector("[data-edit-chosen], [data-chosen]")).toBeNull();
    expect(document.querySelector("[data-edit-side]")).toBeNull();
  });

  it("offers Read and Edit on a file the human writes, and saves from Edit", async () => {
    const { router } = await dossierAt(1440, `${AT}/outline.md`);
    expect(text()).not.toContain("Read only");
    button("Edit")!.click();
    await vi.dynamicImportSettled();
    await settle();
    expect(router.currentRoute.value.query.mode).toBe("edit");
    await vi.waitFor(() => expect(document.querySelector("[data-editor-save]")).not.toBeNull());
    button("Read")!.click();
    await settle();
    expect(router.currentRoute.value.query.mode).toBeUndefined();
  });

  it("asks before leaving unsaved edits for another file, and stays on Keep editing", async () => {
    const { router } = await dossierAt(1440, `${AT}/scope.md?mode=edit`);
    await vi.waitFor(() => expect(document.querySelector(".cm-content")).not.toBeNull());
    EditorView.findFromDOM(document.querySelector(".cm-editor") as HTMLElement)!.dispatch({ changes: { from: 0, insert: "Mine. " } });
    await settle();
    await choose("evidence.md");
    const dialog = document.querySelector('[role="alertdialog"], [role="dialog"]') as HTMLElement;
    expect(dialog.textContent).toContain("unsaved changes to scope.md");
    button("Keep editing")!.click();
    await settle();
    expect(router.currentRoute.value.path).toBe(`${AT}/scope.md`);
    await choose("evidence.md");
    button("Discard and open evidence.md")!.click();
    await vi.dynamicImportSettled();
    await settle();
    expect(router.currentRoute.value.path).toBe(`${AT}/evidence.md`);
  });

  it("reads genre ▸ title ▸ Dossier, the title linking to the draft", async () => {
    await dossierAt();
    const items = [...document.querySelectorAll('nav[aria-label="Breadcrumb"] li')];
    expect(items.map((item) => item.textContent?.replace("▸", "").trim())).toEqual(["Survey", "A survey of twins", "Dossier"]);
    expect(items.map((item) => item.querySelector("a")?.getAttribute("href") ?? null)).toEqual(["#/?genre=survey", `#/drafts/${KEY}`, null]);
  });

  it("says why the files would not list", async () => {
    await dossierAt(1440, AT, { files: () => answer({ refusal: { reason: "not_found", message: "This draft has no dossier.", exit_code: 1 } }, 404) });
    expect(text()).toContain("This draft has no dossier.");
  });

  it("sends a key no dossier lists home with the notice", async () => {
    const { router } = await dossierAt(1440, "/drafts/dt-overview/nope/-/dossier");
    expect(router.currentRoute.value.path).toBe("/");
    expect(text()).toContain("nope is not a draft");
  });
});

describe("the dossier page's other states", () => {
  it("says a dossier with no files yet, and a server that is not answering", async () => {
    await dossierAt(1440, AT, { files: () => answer({ draft: DRAFT, dossier: "content/dossiers/dt-overview/survey", files: [] }) });
    expect(text()).toContain("This dossier has no files yet.");
    unmountAll();
    await dossierAt(1440, AT, { files: () => Promise.reject(new TypeError("network")) });
    expect(text()).toContain("The server is not answering.");
  });

  it("reopens a hidden file list from its strip", async () => {
    await dossierAt();
    button("Hide the file list")!.click();
    await settle();
    button("Show the file list")!.click();
    await settle();
    expect(document.querySelector('[data-pane="files"]')?.closest("[hidden]")).toBeNull();
    expect(useShellStore().corpusDrawerOpen).toBe(false);
  });

  it("closes the unsaved-edits question with Esc, and reopens the file shown without asking", async () => {
    const { router } = await dossierAt(1440, `${AT}/scope.md?mode=edit`);
    await vi.waitFor(() => expect(document.querySelector(".cm-content")).not.toBeNull());
    EditorView.findFromDOM(document.querySelector(".cm-editor") as HTMLElement)!.dispatch({ changes: { from: 0, insert: "Mine. " } });
    await settle();
    await choose("scope.md");
    expect(document.querySelector('[role="dialog"]')).toBeNull();
    await choose("evidence.md");
    document.querySelector('[role="dialog"]')!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    await settle();
    expect(document.querySelector('[role="dialog"]')).toBeNull();
    expect(router.currentRoute.value.path).toBe(`${AT}/scope.md`);
  });

  it("drops the last draft's files and problem on moving to another draft", async () => {
    let calls = 0;
    const files = () => (calls++ ? answer({ draft: "content/drafts/dt-overview/other.md", dossier: "content/dossiers/dt-overview/other", files: [{ name: "scope.md", editable: true, modified: "2026-12-01T00:00:00Z" }] }) : Promise.reject(new TypeError("network")));
    const { router } = await dossierAt(1440, AT, { files });
    expect(text()).toContain("The server is not answering.");
    await router.replace("/drafts/dt-overview/other/-/dossier");
    await vi.dynamicImportSettled();
    await settle();
    expect(text()).not.toContain("The server is not answering.");
    expect(document.querySelectorAll("[data-dossier-file]")).toHaveLength(1);
  });

  it("goes home with no notice when the list cannot load", async () => {
    const { router } = await dossierAt(1440, "/drafts/dt-overview/gone/-/dossier", { list: () => answer({ detail: "boom" }, 500) });
    expect(router.currentRoute.value.path).toBe("/");
    expect(text()).not.toContain("is not a draft");
  });

  it("keeps the key it moved to when the list answers for the key before", async () => {
    let release!: () => void;
    const held = new Promise<void>((done) => (release = done));
    const { router } = await dossierAt(1440, "/drafts/dt-overview/gone/-/dossier", { list: async () => (await held, answer(listing())) });
    await router.replace(AT);
    release();
    await settle();
    await settle();
    expect(router.currentRoute.value.path).toBe(AT);
  });
});

describe("the dossier page on narrower screens", () => {
  it("is Files · File · Agent below 900px, and choosing a file opens the File tab", async () => {
    const { router } = await dossierAt(375);
    expect([...document.querySelectorAll('[aria-label="Screens"] [role="tab"]')].map((tab) => tab.textContent?.trim())).toEqual(["Files", "File", "Agent"]);
    await choose("rejected.md");
    expect(router.currentRoute.value.query.pane).toBe("file");
    expect(router.currentRoute.value.path).toBe(`${AT}/rejected.md`);
  });

  it("draws the files pane as a strip at 1024px whose drawer covers it, closed by choosing a file", async () => {
    await dossierAt(1024);
    expect(document.querySelector('[data-pane="files"]')).toBeNull();
    button("Show the file list")!.click();
    await settle();
    expect(useShellStore().corpusDrawerOpen).toBe(true);
    await choose("retrieval.md");
    expect(useShellStore().corpusDrawerOpen).toBe(false);
  });
});
