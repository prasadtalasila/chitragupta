import { EditorView } from "@codemirror/view";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { buffers } from "@/editor/buffers";
import { useConfirmStore } from "@/stores/confirm";
import { useOutcomeStore } from "@/stores/outcome";

import { answer } from "./corpus-data";
import { stubResizeObserver, unmountAll } from "./helpers";
import { settle, stubLanding } from "./landing-dom";
import { change } from "./reader-dom";
import { DRAFT, GATE, stepsAnswer, stepsEntry } from "./steps-data";
import { stepsAt } from "./steps-dom";

const RECT = { x: 0, y: 0, top: 0, left: 0, right: 0, bottom: 0, width: 0, height: 0, toJSON: () => ({}) };
Range.prototype.getClientRects = () => [] as unknown as DOMRectList;
Range.prototype.getBoundingClientRect = () => RECT as DOMRect;

const NEW = "f".repeat(64);
const SAID = "Wrote the section References. It lists the one paper the draft cites.";
const CHANGED = "This changed after you confirmed it. Look again before you go on.";
const KEPT = "This file changed on disk while you were typing. Your text is kept here, unsaved.";
const ENVELOPE = { command: "c", version: "1", notes: [] };

const WRITES = {
  references: {
    query: "?mode=edit",
    route: "/api/draft/references",
    read: "/api/draft/text?",
    press: '[data-more-item="references"]',
    result: { payload: { ...ENVELOPE, verb: "draft references", path: DRAFT, citekeys: [], said: SAID }, snapshot: null, gate: GATE },
  },
  language: {
    query: "?step=scope&mode=edit",
    route: "/api/draft/dossier/set-language",
    read: "/api/draft/dossier/file?",
    press: "[data-scope-language-pick]",
    result: { payload: { ...ENVELOPE, verb: "draft dossier set-language", language: "en-US", scope: "s" }, snapshot: null, gate: null },
  },
} as const;

let observer: ReturnType<typeof stubResizeObserver>;
let release: { post: () => void; read: () => void };
let sent: { path: string; body: Record<string, unknown> }[];

beforeEach(() => {
  observer = stubLanding();
  sent = [];
});
afterEach(() => {
  useConfirmStore().cancel();
  unmountAll();
  buffers.clear();
});

const find = (selector: string) => document.querySelector<HTMLElement>(selector);
const view = () => EditorView.findFromDOM(find(".cm-editor")!)!;
const text = () => view().state.doc.toString();
const named = (name: string) => [...document.querySelectorAll("button")].find((found) => found.textContent!.trim() === name)!;
const type = (words: string) => view().dispatch({ changes: { from: view().state.doc.length, insert: words } });

// The write, and the first read after it, each wait for their release.
async function opened(what: keyof typeof WRITES, refused = false): Promise<void> {
  const { query, route, read } = WRITES[what];
  const { fetcher } = await stepsAt(observer, 1440, { steps: stepsAnswer(stepsEntry({ language: "en-GB" })) }, query);
  const before = fetcher.getMockImplementation()!;
  const gate = () => {
    let open = () => undefined as void;
    const shut = new Promise<void>((done) => (open = done));
    return { open, shut };
  };
  const [post, reads] = [gate(), gate()];
  release = { post: post.open, read: reads.open };
  let written = false;
  fetcher.mockImplementation((async (path: string, init?: RequestInit) => {
    if (init?.body) sent.push({ path, body: JSON.parse(String(init.body)) as Record<string, unknown> });
    if (path === route) {
      await post.shut;
      written = true;
      return refused ? answer({ refusal: { reason: "conflict", message: CHANGED, exit_code: 1 } }, 409) : answer(WRITES[what].result);
    }
    if (written && path.startsWith(read)) {
      await reads.shut;
      return answer({ draft: DRAFT, text: "# Written\n", expect: NEW, ...(what === "language" ? { name: "scope.md", editable: true } : {}) });
    }
    return before(path);
  }) as unknown as typeof before);
  await vi.waitFor(() => expect(find(".cm-content")).not.toBeNull(), { timeout: 5000 });
  await vi.waitFor(() => expect(text()).not.toBe(""));
  if (what === "references") {
    find("[data-more]")!.click();
    await settle();
    find(WRITES[what].press)!.click();
  } else await change(find(WRITES[what].press) as HTMLSelectElement, "en-US");
  await vi.waitFor(() => expect(useConfirmStore().confirmation).not.toBeNull(), { timeout: 5000 });
  await vi.waitFor(() => expect(find("[data-confirm-go]:not([disabled])")).not.toBeNull());
  find("[data-confirm-go]")!.click();
  await settle();
}

describe.each(["references", "language"] as const)("text typed while the %s write runs", (what) => {
  it.each(["before the write answers", "while the file is read again"])("is kept, with the choice for a changed file: typed %s", async (when) => {
    await opened(what);
    if (when.startsWith("before")) type("Mine. ");
    release.post();
    await settle();
    await settle();
    if (when.startsWith("while")) type("Mine. ");
    release.read();
    await vi.waitFor(() => expect(find("[data-moved]")).not.toBeNull());
    expect(text()).toContain("Mine. ");
    expect(find('[data-edit-side] [role="alert"]')!.textContent).toBe(KEPT);
    named("Compare").click();
    await settle();
    expect([find('[aria-label="Yours"]')!.textContent, find('[aria-label="On disk"]')!.textContent]).toEqual([text(), "# Written\n"]);
    named("Discard mine").click();
    await settle();
    expect(text()).toBe("# Written\n");
    expect(find("[data-moved]")).toBeNull();
  });

  it("goes over the text on disk only after Keep mine asks", async () => {
    await opened(what);
    type("Mine. ");
    release.post();
    release.read();
    await vi.waitFor(() => expect(find("[data-moved]")).not.toBeNull());
    named("Keep mine").click();
    await settle();
    find("[data-replace]")!.click();
    await settle();
    const save = sent.find(({ body }) => "text" in body)!;
    expect(save.body).toMatchObject({ text: text(), expect: NEW });
  });

  it("takes the new text where nothing was typed", async () => {
    await opened(what);
    release.post();
    release.read();
    await vi.waitFor(() => expect(text()).toBe("# Written\n"));
    expect(find("[data-moved]")).toBeNull();
    expect(find("[data-edit-side]")!.textContent).toContain("Saved on disk");
  });

  it("is kept too when the write says the file changed, and the text is read again", async () => {
    await opened(what, true);
    type("Mine. ");
    release.post();
    release.read();
    await vi.waitFor(() => expect(find("[data-moved]")).not.toBeNull());
    expect(text()).toContain("Mine. ");
    await vi.waitFor(() => expect(document.body.textContent).toContain(CHANGED));
  });
});

describe("a write refused for a change on disk", () => {
  it("shows the text as it is now, with the refusal still on the line", async () => {
    await opened("references", true);
    release.post();
    release.read();
    await vi.waitFor(() => expect(text()).toBe("# Written\n"));
    await vi.waitFor(() => expect(find('[data-result-line] [role="status"]')!.textContent).toContain(CHANGED));
    expect(useOutcomeStore().last[DRAFT]!.expect).toBe(NEW);
  });

  it("leaves the text of an editor that was taken down meanwhile alone", async () => {
    await opened("references");
    release.post();
    await settle();
    unmountAll();
    release.read();
    await settle();
    expect(buffers.size).toBe(0);
  });
});

