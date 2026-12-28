import { EditorView } from "@codemirror/view";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { h, ref } from "vue";

import type { SectionEntry } from "@/api/generated/draft/dossier/sections";
import { READING } from "@/carry/useCarry";
import { buffers } from "@/editor/buffers";
import { useLayoutStore } from "@/stores/layout";
import DraftDocument from "@/workspace/DraftDocument.vue";

import { settle } from "./agent-dom";
import { withToken } from "./agent-server";
import { plan, respond, SURVEY, targets } from "./carry-data";
import { answer, ledgerAnswer } from "./corpus-data";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { GATE } from "./steps-data";

const TEXT = "# Twins\n\n## One\n\nPara one.\n\n## Two\n\nPara two.\n";
const SAVED = `x${TEXT}`;
const RECT = { x: 0, y: 0, top: 0, left: 0, right: 0, bottom: 0, width: 0, height: 0, toJSON: () => ({}) };
Range.prototype.getClientRects = () => [] as unknown as DOMRectList;
Range.prototype.getBoundingClientRect = () => RECT as DOMRect;

function section(title: string, level: number, start: number, end: number): SectionEntry {
  return { title, level, start, end, lines: end - start + 1 };
}

const SECTIONS_OF: Record<string, SectionEntry[]> = {
  [TEXT]: [section("Twins", 1, 1, 2), section("One", 2, 3, 6), section("Two", 2, 7, 9)],
  [SAVED]: [section("One", 2, 3, 6), section("Two", 2, 7, 9)],
};

let disk = TEXT;
let held: (() => void)[] | null = null;
let failing = false;

function sections() {
  const body = { verb: "draft dossier sections", command: "c", version: "1", draft: SURVEY, citekeys: false, sections: SECTIONS_OF[disk]!, table: null, written: null, unattributed: [], recorded: [], notes: [] };
  if (failing) return Promise.reject(new TypeError("network"));
  if (!held) return answer(body);
  return new Promise((done) => held!.push(() => void answer(body).then(done)));
}

function serve() {
  vi.stubGlobal(
    "fetch",
    vi.fn((path: string) => {
      if (path.startsWith("/api/corpus/")) return answer(ledgerAnswer(path));
      if (path.startsWith("/api/draft/text?")) return answer({ draft: SURVEY, text: disk, expect: "e".repeat(64) });
      if (path === "/api/draft/text") return answer({ draft: SURVEY, expect: "f".repeat(64), snapshot: null, gate: GATE, agent_bound: false });
      if (path.startsWith("/api/draft/dossier/sections?")) return sections();
      if (path.startsWith("/api/draft/carry/targets")) return respond({ body: targets() });
      if (path.startsWith("/api/draft/carry/plan")) return respond({ body: plan() });
      return new Promise(() => undefined);
    }),
  );
}

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  withToken();
  observer = stubResizeObserver();
  [disk, held, failing] = [TEXT, null, false];
  buffers.clear();
});
afterEach(unmountAll);

async function opened() {
  serve();
  const slot = ref<{ carry: (() => void) | null }>({ carry: null });
  await mountWithApp({ setup: () => () => h(DraftDocument, { draft: SURVEY, mode: "edit" }, { toolbar: (found: { carry: (() => void) | null }) => ((slot.value = found), h("p")) }) }, {}, "/drafts/dt-overview/survey");
  useLayoutStore().setScreen("draft");
  useLayoutStore().setWidth(1440);
  observer.resize(document.querySelector("[data-document]")!.parentElement!, 1200);
  await settle();
  await vi.waitFor(() => expect(document.querySelector(".cm-content")).not.toBeNull());
  const editor = EditorView.findFromDOM(document.querySelector(".cm-editor") as HTMLElement)!;
  return { slot, editor };
}

function status(): string | null | undefined {
  return document.querySelector('[data-carry-note]')?.textContent;
}

describe("the sections a carry picks from", () => {
  it("are never a list read for other text: after a save, a pick waits for the core's list of the text saved", async () => {
    const { slot, editor } = await opened();
    editor.dispatch({ changes: { from: 0, insert: "x" }, selection: { anchor: editor.state.doc.line(9).from + 1 } });
    [held, disk] = [[], SAVED];
    document.querySelector<HTMLButtonElement>("[data-editor-save]")!.click();
    await vi.waitFor(() => expect(held).toHaveLength(1));
    slot.value.carry!();
    await settle();
    expect(status()).toBe(READING);
    expect(document.querySelector("[data-carry-dialog]")).toBeNull();
    held![0]!();
    await settle();
    slot.value.carry!();
    await vi.waitFor(() => expect(document.querySelector("[data-carry-dialog] [data-target-row]")).not.toBeNull());
    expect(document.querySelector("[data-carry-dialog]")!.textContent).toContain("From survey.md: the section “Two”.");
  });

  it("are none while the core's list could not be read, so no section is picked", async () => {
    failing = true;
    const { slot, editor } = await opened();
    editor.dispatch({ selection: { anchor: editor.state.doc.line(9).from } });
    slot.value.carry!();
    await settle();
    expect(status()).toBe(READING);
  });
});
