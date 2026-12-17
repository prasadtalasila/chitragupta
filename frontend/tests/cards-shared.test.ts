import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { h, ref } from "vue";

import { acceptSources, getSources, recheckSources } from "@/api/sources";
import { cardsKey } from "@/cards/state";
import { getDraftText } from "@/api/draftText";
import { useLayoutStore } from "@/stores/layout";
import DraftEditor from "@/editor/DraftEditor.vue";
import DraftDocument from "@/workspace/DraftDocument.vue";
import type { Mode } from "@/workspace/modes";

import { SYNC } from "./corpus-data";
import { mountWithApp, stubResizeObserver } from "./helpers";
import { settle } from "./landing-dom";
import { by, DRAFT, SAVED, sources, spanOf, TEXT } from "./sources-data";
import { button, click, deferred, disk, setUp, tearDown, text } from "./sources-dom";

vi.mock("@/api/sources", () => ({
  getSources: vi.fn(),
  recheckSources: vi.fn(),
  runSupport: vi.fn(),
  acceptSources: vi.fn(async () => ({ verb: "review agenda" })),
  unacceptSources: vi.fn(async () => ({ verb: "review agenda" })),
}));

vi.mock("@/api/draftText", async (actual) => {
  const real = await actual<typeof import("@/api/draftText")>();
  return { ...real, getDraftText: vi.fn(real.getDraftText) };
});

const ELSEWHERE = "b".repeat(64);
const REWRITTEN = TEXT.replace("A twin keeps", "Added elsewhere here. A twin keeps");
const STEP = `A twin keeps its state in step with the asset [@${SYNC}].`;
const rewritten = () => sources({ fingerprint: ELSEWHERE, cards: by(SYNC, { span: spanOf(STEP, REWRITTEN) }) });
let observer: ReturnType<typeof stubResizeObserver>;

async function documentAt(start: Mode) {
  const mode = ref<Mode>(start);
  const mounted = await mountWithApp({ setup: () => () => h(DraftDocument, { draft: DRAFT, mode: mode.value, onMode: (next: Mode) => (mode.value = next) }) });
  useLayoutStore().setScreen("draft");
  useLayoutStore().setWidth(1440);
  observer.resize(document.querySelector("[data-document]")!.parentElement!, 1200);
  await settle();
  await vi.waitFor(() => expect(document.querySelector("[data-read] p")).not.toBeNull());
  if (start !== "read") await vi.waitFor(() => expect(document.querySelector("[data-edit-side] [data-source-card]")).not.toBeNull());
  await settle();
  return { ...mounted, mode };
}

const side = (name: "edit" | "read") => document.querySelector<HTMLElement>(`[data-${name}-side]`)!;
const panelShown = (name: "edit" | "read") => side(name).querySelector('[aria-label="Cards"]') !== null;
const readHidden = () => JSON.parse(localStorage.getItem(cardsKey("read")) ?? '{"hidden":true}').hidden;
const cardIn = (name: "edit" | "read", citekey: string) => [...side(name).querySelectorAll<HTMLElement>("[data-source-card]")].find((found) => found.textContent!.includes(citekey))!;

async function chord(target: Element = document.activeElement ?? document.body): Promise<void> {
  target.dispatchEvent(new KeyboardEvent("keydown", { code: "Digit7", key: "&", ctrlKey: true, shiftKey: true, bubbles: true, cancelable: true }));
  await settle();
}

async function openRow(found: HTMLElement): Promise<HTMLElement> {
  const toggle = found.querySelector<HTMLElement>("[data-row-toggle]")!;
  if (toggle.getAttribute("aria-expanded") !== "true") await click(toggle);
  return found;
}

const readCards = () => click(side("read").querySelector<HTMLElement>("[data-cards-hide]")!);

describe("one set of Source cards for a draft shown in Edit and Read", () => {
  beforeEach(() => {
    setUp();
    observer = stubResizeObserver();
  });
  afterEach(tearDown);

  it("hides only the cards shown in Edit view on the chord, leaving Read's as they were", async () => {
    await documentAt("edit");
    expect(panelShown("edit")).toBe(true);
    await chord(document.body);
    expect(panelShown("edit")).toBe(false);
    expect(readHidden()).toBe(true);
  });

  it("acts on the side holding focus side by side, and on Edit's when focus is in neither", async () => {
    await documentAt("split");
    side("read").querySelector<HTMLElement>("[data-read] [data-line]")!.focus();
    await chord();
    expect(panelShown("read")).toBe(true);
    expect(panelShown("edit")).toBe(true);
    (document.activeElement as HTMLElement).blur();
    await chord(document.body);
    expect(panelShown("edit")).toBe(false);
    expect(panelShown("read")).toBe(true);
  });

  it("moves Read's card to Accepted when Edit accepts it, asking for the cards once", async () => {
    await documentAt("split");
    await readCards();
    const asked = vi.mocked(getSources).mock.calls.length;
    vi.mocked(getSources).mockImplementation(async () => sources({ cards: by(SYNC, { state: "accepted", accepted_ids: ["u-sync", "s-sync"] }) }));
    await click(button(await openRow(cardIn("edit", SYNC)), "Accept"));
    expect(acceptSources).toHaveBeenCalledTimes(1);
    await click(side("read").querySelector<HTMLElement>("[data-cards-filters-toggle]")!);
    expect(text(document.querySelector('[data-cards-menu] [aria-label="Sources"] [data-chip="accepted"]'))).toBe("Done 2");
    expect(vi.mocked(getSources).mock.calls.length).toBe(asked + 1);
  });

  it("opens Read's own menu from its status dot side by side, and gives focus back to Read's Filters when Run's question closes", async () => {
    await documentAt("split");
    await readCards();
    await click(side("read").querySelector<HTMLElement>('[data-status-dot="Sources"]')!);
    expect(document.activeElement).toBe(document.querySelector('[data-cards-menu] [data-menu-section="Sources"] [data-type-chip]'));
    for (const [at, name] of [["[data-cards-menu] [data-sources-report]", "Run support…"], ["[data-run-support]", "Cancel"]]) await click(button(document.querySelector<HTMLElement>(at!)!, name!));
    expect(document.activeElement).toBe(side("read").querySelector("[data-cards-filters-toggle]"));
  });

  it("reloads Read's text when the cards were read from a newer file, and then places them on it", async () => {
    await documentAt("read");
    await readCards();
    Object.assign(disk, { modified: "2026-12-15T00:00:00Z", text: REWRITTEN, expect: ELSEWHERE });
    vi.mocked(getSources).mockImplementation(async () => rewritten());
    window.dispatchEvent(new Event("focus"));
    await vi.waitFor(() => expect(text(side("read").querySelector("[data-read]"))).toContain("Added elsewhere here."));
    await settle();
    expect(cardIn("read", SYNC).getAttribute("data-state")).toBe("weak");
  });

  it("says Read's text is out of date, and reloads it once for each newer file", async () => {
    await documentAt("read");
    await readCards();
    const reads = vi.mocked(getDraftText).mock.calls.length;
    Object.assign(disk, { modified: "2026-12-15T00:00:00Z" });
    vi.mocked(getSources).mockImplementation(async () => rewritten());
    window.dispatchEvent(new Event("focus"));
    await vi.waitFor(() => expect(vi.mocked(getDraftText).mock.calls.length).toBe(reads + 1));
    await settle();
    const detail = await openRow(cardIn("read", SYNC));
    expect(text(detail)).toContain("the shown text is out of date · reloading…");
    Object.assign(disk, { modified: "2026-12-16T00:00:00Z" });
    window.dispatchEvent(new Event("focus"));
    await settle();
    expect(vi.mocked(getDraftText).mock.calls.length).toBe(reads + 1);
  });

  it("follows the editor when it drops its text for the file on disk", async () => {
    const { wrapper } = await documentAt("split");
    Object.assign(disk, { text: REWRITTEN, expect: ELSEWHERE });
    vi.mocked(getSources).mockImplementation(async () => rewritten());
    await (wrapper.findComponent(DraftDocument).vm as unknown as { drop(): Promise<void> }).drop();
    await settle();
    expect(text(side("read").querySelector("[data-read]"))).toContain("Added elsewhere here.");
  });

  it("keeps See source's overlay open through the chord, and does not bring it back once closed", async () => {
    await documentAt("edit");
    await click(button(await openRow(cardIn("edit", SYNC)), "See source"));
    await vi.waitFor(() => expect(document.querySelector("[data-source-overlay]")).not.toBeNull());
    await chord();
    expect(document.querySelector("[data-source-overlay]")).not.toBeNull();
    expect(panelShown("edit")).toBe(true);
    document.activeElement!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    await settle();
    expect(document.querySelector("[data-source-overlay]")).toBeNull();
    await chord(document.body);
    await chord(document.body);
    expect(panelShown("edit")).toBe(true);
    expect(document.querySelector("[data-source-overlay]")).toBeNull();
  });

  it("draws Carry's heading button beside the text, not beside the cards", async () => {
    Object.assign(disk, { text: `${TEXT}\n## Later\n\nMore words.\n` });
    await documentAt("read");
    await readCards();
    const heading = [...side("read").querySelectorAll<HTMLElement>("[data-read] h2")].find((found) => found.textContent === "Later")!;
    heading.dispatchEvent(new MouseEvent("mouseover", { bubbles: true }));
    await settle();
    const carry = document.querySelector<HTMLElement>("[data-heading-carry]")!;
    expect(carry.parentElement).toBe(side("read").querySelector("[data-read]")!.parentElement);
    expect(carry.parentElement!.classList.contains("relative")).toBe(true);
  });

  it("starts a provenance re-check from Read view only once its cards are shown", async () => {
    vi.mocked(getSources).mockImplementation(async () => sources({ provenance_report: "stale" }));
    await documentAt("read");
    expect(recheckSources).not.toHaveBeenCalled();
    await readCards();
    await vi.waitFor(() => expect(recheckSources).toHaveBeenCalledTimes(1));
  });

  it("keeps Read's text when reloading it fails, and reloads it on the next answer", async () => {
    await documentAt("read");
    vi.mocked(getDraftText).mockRejectedValueOnce(new Error("offline"));
    Object.assign(disk, { modified: "2026-12-15T00:00:00Z", text: REWRITTEN, expect: ELSEWHERE });
    vi.mocked(getSources).mockImplementation(async () => rewritten());
    window.dispatchEvent(new Event("focus"));
    await settle();
    await settle();
    expect(text(side("read").querySelector("[data-read]"))).toContain("A twin keeps");
    expect(side("read").querySelector('[role="status"]')).toBeNull();
    Object.assign(disk, { modified: "2026-12-16T00:00:00Z" });
    window.dispatchEvent(new Event("focus"));
    await vi.waitFor(() => expect(text(side("read").querySelector("[data-read]"))).toContain("Added elsewhere here."));
  });

  it("asks for no text after a save side by side", async () => {
    await documentAt("split");
    const reads = vi.mocked(getDraftText).mock.calls.length;
    vi.mocked(getSources).mockImplementation(async () => sources({ fingerprint: SAVED }));
    await click(document.querySelector<HTMLElement>("[data-editor-save]")!);
    await settle();
    await settle();
    expect(vi.mocked(getSources).mock.calls.length).toBeGreaterThan(1);
    expect(vi.mocked(getDraftText).mock.calls.length).toBe(reads);
  });

  it("never lets a slow answer to an older text request replace newer text", async () => {
    await documentAt("read");
    const held = deferred();
    vi.mocked(getDraftText).mockImplementationOnce(async () => {
      await held.promise;
      return { draft: DRAFT, text: "# Old\n\nStale words.\n", expect: "c".repeat(64) };
    });
    Object.assign(disk, { modified: "2026-12-15T00:00:00Z" });
    vi.mocked(getSources).mockImplementation(async () => sources({ fingerprint: "c".repeat(64) }));
    window.dispatchEvent(new Event("focus"));
    await settle();
    Object.assign(disk, { modified: "2026-12-16T00:00:00Z", text: REWRITTEN, expect: ELSEWHERE });
    vi.mocked(getSources).mockImplementation(async () => rewritten());
    window.dispatchEvent(new Event("focus"));
    await vi.waitFor(() => expect(text(side("read").querySelector("[data-read]"))).toContain("Added elsewhere here."));
    held.done();
    await settle();
    expect(text(side("read").querySelector("[data-read]"))).toContain("Added elsewhere here.");
  });

  it("never lets a late failure of an older text request take newer text away", async () => {
    await documentAt("read");
    const held = deferred();
    vi.mocked(getDraftText).mockImplementationOnce(async () => {
      await held.promise;
      throw new Error("offline");
    });
    Object.assign(disk, { modified: "2026-12-15T00:00:00Z" });
    vi.mocked(getSources).mockImplementation(async () => sources({ fingerprint: "c".repeat(64) }));
    window.dispatchEvent(new Event("focus"));
    await settle();
    Object.assign(disk, { modified: "2026-12-16T00:00:00Z", text: REWRITTEN, expect: ELSEWHERE });
    vi.mocked(getSources).mockImplementation(async () => rewritten());
    window.dispatchEvent(new Event("focus"));
    await vi.waitFor(() => expect(text(side("read").querySelector("[data-read]"))).toContain("Added elsewhere here."));
    held.done();
    await settle();
    expect(text(side("read").querySelector("[data-read]"))).toContain("Added elsewhere here.");
  });

  it("starts no re-check from Edit once Read is shown in its place with its cards hidden", async () => {
    const { mode } = await documentAt("edit");
    mode.value = "read";
    await settle();
    vi.mocked(recheckSources).mockClear();
    Object.assign(disk, { modified: "2026-12-15T00:00:00Z" });
    vi.mocked(getSources).mockImplementation(async () => sources({ provenance_report: "stale" }));
    window.dispatchEvent(new Event("focus"));
    await settle();
    await settle();
    expect(vi.mocked(getSources).mock.calls.length).toBeGreaterThan(1);
    expect(recheckSources).not.toHaveBeenCalled();
  });

  it("leaves no state behind for a dossier file's cards once its editor is gone", async () => {
    const { wrapper, pinia } = await mountWithApp(DraftEditor, { draft: DRAFT, name: "scope.md" });
    await settle();
    expect(Object.keys(pinia.state.value).filter((id) => id.startsWith("source-cards:"))).toHaveLength(1);
    wrapper.unmount();
    expect(Object.keys(pinia.state.value).filter((id) => id.startsWith("source-cards:"))).toEqual([]);
  });
});
