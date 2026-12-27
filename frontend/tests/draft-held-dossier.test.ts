import { EditorView } from "@codemirror/view";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { bufferKey, buffers } from "@/editor/buffers";

import { answer } from "./corpus-data";
import { disk, REPLIES, reset } from "./held-dom";
import { stubResizeObserver, unmountAll } from "./helpers";
import { button, settle, stubLanding, text } from "./landing-dom";
import { pageAt } from "./pages-dom";
import { DRAFT } from "./steps-data";

const AT = "/drafts/dt-overview/survey/-/dossier";
let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
  reset();
  disk.files["evidence.md"] = "# Kept\n";
});

afterEach(() => {
  unmountAll();
  buffers.clear();
});

const FILES = ["scope.md", "steering.md", "evidence.md"].map((name) => ({ name, editable: name !== "evidence.md", modified: "2026-12-01T00:00:00Z" }));

async function dossierAt(at: string) {
  const page = await pageAt(observer, "step=tokens", { "/api/draft/dossier/files?": () => answer({ draft: DRAFT, dossier: "content/dossiers/dt-overview/survey", files: FILES }), ...REPLIES });
  await page.router.push(at);
  await vi.dynamicImportSettled();
  await settle();
  await settle();
  return page;
}

describe("the dossier page of a draft the agent holds", () => {
  const edit = () => document.querySelector<HTMLElement>("[data-mode=edit]")!;
  const reason = () => document.querySelector("[data-held]")?.textContent;

  it("reads an editable file, says why, and gives Edit back", async () => {
    disk.elsewhere = true;
    const { router } = await dossierAt(`${AT}/scope.md?mode=edit`);
    expect(reason()).toBe("The agent may change scope.md while it writes this draft. Take the draft back to edit it.");
    expect([edit().getAttribute("aria-disabled"), edit().getAttribute("aria-describedby"), router.currentRoute.value.query.mode]).toEqual(["true", "draft-held", undefined]);
    edit().click();
    await settle();
    expect(document.querySelector("[data-edit-side]")).toBeNull();
    disk.elsewhere = false;
    window.dispatchEvent(new Event("focus"));
    await settle();
    expect([reason(), edit().getAttribute("aria-disabled")]).toEqual([undefined, null]);
    edit().click();
    await vi.waitFor(() => expect(document.querySelector("[data-edit-side] .cm-content")).not.toBeNull());
  });

  async function typed() {
    const page = await dossierAt(`${AT}/scope.md?mode=edit`);
    await vi.waitFor(() => expect(document.querySelector("[data-edit-side] .cm-content")).not.toBeNull());
    EditorView.findFromDOM(document.querySelector(".cm-editor") as HTMLElement)!.dispatch({ changes: { from: 0, insert: "Mine. " } });
    await settle();
    return page;
  }
  async function hands() {
    disk.elsewhere = true;
    window.dispatchEvent(new Event("focus"));
    await settle();
  }
  const pick = (name: string) => [...document.querySelectorAll<HTMLElement>('[data-pane="files"] button, [data-pane="files"] a')].find((found) => found.textContent!.includes(name))!.click();
  const kept = () => buffers.get(bufferKey(DRAFT, "scope.md"));

  it("opens another file unasked, the unsaved text being kept", async () => {
    const { router } = await typed();
    await hands();
    pick("steering.md");
    await settle();
    expect([document.querySelector("[role=dialog]"), router.currentRoute.value.path]).toEqual([null, `${AT}/steering.md`]);
    expect(kept()!.text).toContain("Mine.");
  });

  it("discards the kept text when the draft was handed over while the question was open", async () => {
    await typed();
    pick("steering.md");
    await settle();
    await hands();
    button("Discard and open steering.md")!.click();
    await settle();
    expect(kept()).toBeUndefined();
  });

  it("gives no reason beside a file nobody edits here", async () => {
    disk.elsewhere = true;
    await dossierAt(`${AT}/evidence.md`);
    expect(reason()).toBeUndefined();
    expect(text()).toContain("Read only: the pipeline writes this file");
  });
});
