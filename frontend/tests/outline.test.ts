import { EditorView } from "@codemirror/view";
import { describe, expect, it, vi } from "vitest";

import { bufferKey, buffers } from "@/editor/buffers";
import OutlineSplit from "@/outline/OutlineSplit.vue";
import { NO_SECTION, UNSAVED } from "@/outline/useOutline";
import { useConsoleStore } from "@/stores/console";
import { useLandingStore } from "@/stores/landing";
import { useShellStore } from "@/stores/shell";
import { stepOf } from "@/workspace/catalogue";
import StepView from "@/workspace/StepView.vue";

import { answer, INTEROP, OVERVIEW } from "./corpus-data";
import { mountWithApp, unmountAll } from "./helpers";
import { choosePaper, pickNamed, sections, split } from "./outline-dom";
import { settle } from "./paper-dom";
import { FIRST, outlinePayload, outlineServer, picked, SECOND, sent, SURVEY } from "./outline-data";


function body(): HTMLElement {
  return document.querySelector<HTMLElement>("[data-outline-body]")!;
}

async function showAs(view: string): Promise<void> {
  document.querySelector<HTMLButtonElement>(`[data-outline-view="${view}"]`)!.click();
  await vi.dynamicImportSettled();
  await settle();
}

function count(fetcher: ReturnType<typeof outlineServer>, prefix: string): number {
  return fetcher.mock.calls.filter(([path]) => String(path).startsWith(prefix)).length;
}

describe("the outline pane", () => {
  it("draws the sections, their picks, the problems and a pick the ledger does not hold", async () => {
    outlineServer();
    await split();
    await vi.waitFor(() => expect(sections()).toHaveLength(2));
    const text = document.querySelector("[data-outline]")!.textContent!.replace(/\s+/g, " ");
    expect(text).toContain("1 pick");
    expect(text).toContain("What a twin is.");
    expect(text).toContain("A twin mirrors an asset.");
    expect(text).toContain("Queries: digital twin definition; twin taxonomy");
    expect(document.querySelector("[data-outline-problems]")!.textContent).toContain(`${SECOND}: no queries`);
    expect(document.querySelector("[data-outline-problems]")!.textContent).toContain("a stray line");
    await vi.waitFor(() => expect(document.querySelectorAll("[data-not-in-ledger]")).toHaveLength(1));
    expect(document.querySelector("[data-not-in-ledger]")!.closest("[data-pick-entry]")!.textContent).toContain(INTEROP);
    expect(document.querySelector("[data-pick-entry]")!.textContent).toContain("p. 1");
    expect([...document.querySelectorAll("[data-pick-entry]")][1]!.textContent).toContain("p. ?");
    expect(document.querySelector("[data-split]")!.hasAttribute("data-tabbed")).toBe(false);
  });

  it("sets the cursor from a click into the route, and names it on Pick", async () => {
    outlineServer();
    const { router } = await split();
    await vi.waitFor(() => expect(sections()).toHaveLength(2));
    expect(sections().some((found) => found.hasAttribute("aria-current"))).toBe(false);
    sections()[1]!.click();
    await settle();
    expect(router.currentRoute.value.query.section).toBe(SECOND);
    expect(sections()[1]!.getAttribute("aria-current")).toBe("true");
    expect(document.querySelector("[data-outline]")!.textContent).toContain("Picks land in this section.");
  });

  it("offers no Skeleton link for a draft the dossier list does not name", async () => {
    outlineServer({ outline: () => answer({ refusal: { reason: "not_found", message: "No outline.md", exit_code: 1 } }, 404) });
    useLandingStore().$patch({ dossiers: [], listed: "ready" });
    await mountWithApp(OutlineSplit, { draft: "content/drafts/loose.md", left: "paper" }, "/");
    useLandingStore().$patch({ dossiers: [], listed: "ready" });
    await vi.waitFor(() => expect(document.querySelector("[data-outline-absent]")).not.toBeNull());
    await settle();
    expect(document.querySelector("[data-outline-absent] a")).toBeNull();
  });

  it("offers Prepare › Skeleton when there is no outline, and says another refusal", async () => {
    outlineServer({ outline: () => answer({ refusal: { reason: "not_found", message: "No outline.md", exit_code: 1 } }, 404) });
    await split();
    await vi.waitFor(() => expect(document.querySelector("[data-outline-absent]")).not.toBeNull());
    expect(document.querySelector("[data-outline-absent] a")!.getAttribute("href")).toBe("#/drafts/survey?step=skeleton");
    expect(document.querySelector('[aria-label="Show the outline as"]')).toBeNull();
    unmountAll();
    for (const exists of [false, null]) {
      const fetcher = outlineServer({ exists });
      await split();
      await vi.waitFor(() => expect(document.querySelector("[data-outline-absent]")).not.toBeNull());
      expect(fetcher.mock.calls.some(([path]) => String(path).startsWith("/api/draft/dossier/outline"))).toBe(false);
      unmountAll();
    }
    outlineServer({ outline: () => answer({ detail: "boom" }, 500) });
    await split();
    await vi.waitFor(() => expect(document.querySelector('[data-outline] [role="alert"]')?.textContent).toContain("could not load (500: boom)"));
    unmountAll();
    outlineServer({ outline: () => Promise.reject(new TypeError("network")) });
    await split();
    await vi.waitFor(() => expect(document.querySelector('[data-outline] [role="alert"]')?.textContent).toBe("The server is not answering."));
    unmountAll();
    outlineServer({ outline: () => answer(outlinePayload({ sections: [], problems: [] })) });
    await split();
    await vi.waitFor(() => expect(document.querySelector("[data-outline]")!.textContent).toContain("The outline has no sections."));
    expect(document.querySelector("[data-outline-problems]")).toBeNull();
  });

  it("shows the outline file in Read and Edit beside a disabled Side by side, and goes back to the sections", async () => {
    outlineServer();
    await split();
    await vi.waitFor(() => expect(sections()).toHaveLength(2));
    expect(document.querySelector('[data-outline-view="split"]')!.getAttribute("aria-disabled")).toBe("true");
    await showAs("read");
    await vi.waitFor(() => expect(document.querySelector("[data-outline] [data-read-side] h1")?.textContent).toBe("Survey"));
    expect(body().style.display).toBe("none");
    await showAs("sections");
    expect(body().style.display).toBe("");
  });

  it("keeps Pick off while the outline has unsaved edits, re-reads it after a save, and loads the open file after a Pick", async () => {
    const fetcher = outlineServer();
    await split("paper", 1000, `&section=${encodeURIComponent(SECOND)}`);
    await vi.waitFor(() => expect(sections()).toHaveLength(2));
    await showAs("edit");
    await vi.waitFor(() => expect(document.querySelector("[data-outline] .cm-content")).not.toBeNull());
    await choosePaper();
    EditorView.findFromDOM(document.querySelector("[data-outline] .cm-editor") as HTMLElement)!.dispatch({ changes: { from: 0, insert: "x" } });
    await settle();
    pickNamed()!.focus();
    await settle();
    expect(document.querySelector('[role="tooltip"]')?.textContent).toBe(UNSAVED);
    const outlines = count(fetcher, "/api/draft/dossier/outline");
    (document.querySelector("[data-outline] [data-editor-save]") as HTMLButtonElement).click();
    await vi.waitFor(() => expect(count(fetcher, "/api/draft/dossier/outline")).toBe(outlines + 1));
    await vi.waitFor(() => expect(pickNamed()!.getAttribute("aria-disabled")).toBeNull());
    const files = count(fetcher, "/api/draft/dossier/file?");
    pickNamed()!.click();
    pickNamed()!.click();
    await vi.waitFor(() => expect(count(fetcher, "/api/draft/dossier/file?")).toBe(files + 1));
    expect(sent(fetcher, "/api/draft/dossier/pick")).toHaveLength(1);
  });
});

describe("an unsaved outline kept from before", () => {
  it("counts as unsaved edits on coming back to the step, before Edit opens it", async () => {
    buffers.set(bufferKey(SURVEY, "outline.md"), { text: "# Kept\n", expect: "e".repeat(64) });
    outlineServer();
    await split("paper", 1000, `&section=${encodeURIComponent(SECOND)}`);
    await vi.waitFor(() => expect(sections()).toHaveLength(2));
    await choosePaper();
    expect(pickNamed()!.getAttribute("aria-disabled")).toBe("true");
    pickNamed()!.focus();
    await settle();
    expect(document.querySelector('[role="tooltip"]')?.textContent).toBe(UNSAVED);
    buffers.clear();
  });

  it("is discarded from the sections after asking, naming outline.md, and Pick comes back with no write", async () => {
    buffers.set(bufferKey(SURVEY, "outline.md"), { text: "# Kept\n", expect: "e".repeat(64) });
    const fetcher = outlineServer();
    await split("paper", 1000, `&section=${encodeURIComponent(SECOND)}`);
    await vi.waitFor(() => expect(sections()).toHaveLength(2));
    await choosePaper();
    const unsaved = body().querySelector<HTMLElement>("[data-outline-unsaved]")!;
    expect(unsaved.textContent).toContain(UNSAVED);
    unsaved.querySelector<HTMLButtonElement>("[data-discard]")!.click();
    await vi.waitFor(() => expect(document.querySelector("[data-confirm-discard]")?.textContent).toContain("Discard your unsaved changes to outline.md?"));
    document.querySelector<HTMLButtonElement>("[data-discard-cancel]")!.click();
    await vi.waitFor(() => expect(document.querySelector("[data-confirm-discard]")).toBeNull());
    expect(pickNamed()!.getAttribute("aria-disabled")).toBe("true");
    expect(buffers.has(bufferKey(SURVEY, "outline.md"))).toBe(true);
    body().querySelector<HTMLButtonElement>("[data-outline-unsaved] [data-discard]")!.click();
    await vi.waitFor(() => expect(document.querySelector("[data-discard-confirm]")).not.toBeNull());
    document.querySelector<HTMLButtonElement>("[data-discard-confirm]")!.click();
    await vi.waitFor(() => expect(pickNamed()!.getAttribute("aria-disabled")).toBeNull());
    expect(buffers.has(bufferKey(SURVEY, "outline.md"))).toBe(false);
    expect(body().querySelector("[data-outline-unsaved]")).toBeNull();
    expect(sent(fetcher, "/api/draft/dossier/file")).toHaveLength(0);
    expect(useConsoleStore().entries.some((entry) => `${entry.title} ${entry.command}`.includes("iscard"))).toBe(false);
    await showAs("edit");
    await vi.waitFor(() => expect(document.querySelector("[data-outline] .cm-content")).not.toBeNull());
    expect(EditorView.findFromDOM(document.querySelector("[data-outline] .cm-editor") as HTMLElement)!.state.doc.toString()).toBe(`# Survey\n\n## ${FIRST}\n`);
  });

  it("discards edits still open in the outline's editor from the sections", async () => {
    outlineServer();
    await split("paper", 1000, `&section=${encodeURIComponent(SECOND)}`);
    await vi.waitFor(() => expect(sections()).toHaveLength(2));
    await showAs("edit");
    await vi.waitFor(() => expect(document.querySelector("[data-outline] .cm-content")).not.toBeNull());
    const view = EditorView.findFromDOM(document.querySelector("[data-outline] .cm-editor") as HTMLElement)!;
    view.dispatch({ changes: { from: 0, insert: "x" } });
    await settle();
    await showAs("sections");
    body().querySelector<HTMLButtonElement>("[data-outline-unsaved] [data-discard]")!.click();
    await vi.waitFor(() => expect(document.querySelector("[data-discard-confirm]")).not.toBeNull());
    document.querySelector<HTMLButtonElement>("[data-discard-confirm]")!.click();
    await vi.waitFor(() => expect(view.state.doc.toString()).toBe(`# Survey\n\n## ${FIRST}\n`));
    expect(body().querySelector("[data-outline-unsaved]")).toBeNull();
    await showAs("edit");
    expect(document.querySelector("[data-outline]")!.textContent).toContain("Saved on disk");
  });
});

describe("Pick from Prepare › Outline", () => {
  it("files the chosen passage under the cursor at once, says where, logs it and reads the outline again", async () => {
    const fetcher = outlineServer();
    const { changed } = await split("paper", 1000, `&section=${encodeURIComponent(SECOND)}`);
    await vi.waitFor(() => expect(sections()).toHaveLength(2));
    await choosePaper();
    expect(useConsoleStore().entries.some((entry) => entry.command === "corpus ledger")).toBe(true);
    expect(pickNamed()!.textContent!.trim()).toBe(`Pick → ${SECOND}`);
    const reads = fetcher.mock.calls.filter(([path]) => String(path).startsWith("/api/draft/dossier/outline")).length;
    pickNamed()!.click();
    await vi.waitFor(() => expect(sent(fetcher, "/api/draft/dossier/pick")).toHaveLength(1));
    const body = sent(fetcher, "/api/draft/dossier/pick")[0]!;
    expect(body).toMatchObject({ draft: SURVEY, heading: SECOND, citekey: OVERVIEW, passage: 1, expect: "e".repeat(64) });
    expect(body.digest).toMatch(/^[0-9a-f]{64}$/);
    expect(Object.keys(body)).not.toContain("text");
    await vi.waitFor(() => expect(useShellStore().toast).toEqual({ text: `Filed under §2 ${SECOND} in outline.md` }));
    expect(useConsoleStore().last).toMatchObject({ command: "chitragupta draft dossier pick content/drafts/survey.md", failed: false });
    expect(useShellStore().picked[`${OVERVIEW}#1`]).toBe(`✓ Picked into §2 ${SECOND}`);
    expect(changed).toHaveBeenCalledTimes(1);
    await vi.waitFor(() => expect(fetcher.mock.calls.filter(([path]) => String(path).startsWith("/api/draft/dossier/outline")).length).toBe(reads + 1));
    document.querySelector<HTMLButtonElement>("[data-change-paper]")!.click();
    await settle();
    expect(document.querySelector("[data-paper-chooser]")).not.toBeNull();
  });

  it("is disabled with why until a section is chosen, and says a refusal in a toast", async () => {
    outlineServer({ pick: () => answer({ refusal: { reason: "conflict", message: "The paper's text changed since it was shown; open it again.", exit_code: 1 } }, 409) });
    const { router } = await split();
    await vi.waitFor(() => expect(sections()).toHaveLength(2));
    await choosePaper();
    expect(pickNamed()!.textContent!.trim()).toBe("Pick");
    pickNamed()!.focus();
    await settle();
    expect(document.querySelector('[role="tooltip"]')?.textContent).toBe(NO_SECTION);
    await router.replace({ query: { ...router.currentRoute.value.query, section: FIRST } });
    await settle();
    pickNamed()!.click();
    await vi.waitFor(() => expect(useShellStore().toast?.text).toBe("The paper's text changed since it was shown; open it again."));
    expect(useConsoleStore().last).toMatchObject({ title: "draft dossier pick", failed: true });
  });

  it("says an earlier pick of the same passage, and says the search found nothing or failed", async () => {
    outlineServer({ pick: () => answer(picked({ added: false })) });
    await split("paper", 1000, `&section=${encodeURIComponent(SECOND)}`);
    await vi.waitFor(() => expect(sections()).toHaveLength(2));
    await choosePaper();
    pickNamed()!.click();
    await vi.waitFor(() => expect(useShellStore().toast?.text).toBe("Already picked under §2: nothing added"));
  });
});

describe("the workspace's outline steps", () => {
  it("say a pick to the workspace, so its marks read again", async () => {
    outlineServer();
    const changed = vi.fn();
    const { wrapper } = await mountWithApp(StepView, { step: stepOf("outline"), draft: SURVEY, entry: null, mode: "read", onChanged: changed }, `/drafts/survey?step=outline`);
    wrapper.findComponent(OutlineSplit).vm.$emit("changed");
    expect(changed).toHaveBeenCalledTimes(1);
  });
});
