import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { StepsEntry, StepTask } from "@/api/generated/draft/dossier/status";
import { bufferKey, buffers } from "@/editor/buffers";
import { useAgentStore } from "@/stores/agent";
import { useConfirmStore } from "@/stores/confirm";
import { useConsoleStore } from "@/stores/console";
import { useLayoutStore } from "@/stores/layout";
import { useOutcomeStore } from "@/stores/outcome";
import DraftToolbar from "@/workspace/DraftToolbar.vue";

import { SESSION, settle } from "./agent-dom";
import { withToken } from "./agent-server";
import { answer } from "./corpus-data";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { stubLanding } from "./landing-dom";
import { CONFIRMED, DRAFT, GATE, KEY, stepsAnswer, stepsEntry, stepsServer } from "./steps-data";
import { calls, menu, stepsAt } from "./steps-dom";
import { sizeTools } from "./toolbar-dom";

const ROUTE = "/api/draft/references";
const SAID = "Wrote the section References. It lists the 2 papers the draft cites.";
const NEW = "f".repeat(64);

const RECT = { x: 0, y: 0, top: 0, left: 0, right: 0, bottom: 0, width: 0, height: 0, toJSON: () => ({}) };
Range.prototype.getClientRects = () => [] as unknown as DOMRectList;
Range.prototype.getBoundingClientRect = () => RECT as DOMRect;

let observer: ReturnType<typeof stubResizeObserver>;

afterEach(() => {
  useConfirmStore().cancel();
  buffers.clear();
  unmountAll();
  vi.restoreAllMocks();
});

const find = (selector: string) => document.querySelector<HTMLElement>(selector);
const more = () => find("[data-more]")!;
const item = () => find('[data-more-item="references"]') as HTMLButtonElement;
const items = () => [...document.querySelectorAll("[data-more-item]")].map((found) => found.getAttribute("data-more-item"));
const line = () => find('[data-result-line] [role="status"]')!.textContent!.trim();

function withReferences(state: StepTask["state"], fields: Partial<StepsEntry> = {}): StepsEntry {
  const entry = stepsEntry(fields);
  const task: StepTask = { id: "references", label: "References", state, commands: [], skill_steps: [], evidence: "" };
  return { ...entry, stages: entry.stages.map((stage) => (stage.id === "output" ? { ...stage, tasks: [task, ...stage.tasks] } : stage)) };
}

async function openMenu(): Promise<void> {
  await vi.waitFor(() => expect(more()).not.toBeNull());
  more().click();
  await settle();
}

async function press(): Promise<void> {
  await openMenu();
  item().click();
  await vi.waitFor(() => expect(useConfirmStore().confirmation).not.toBeNull(), { timeout: 5000 });
}

describe("References… in the draft's menu", () => {
  beforeEach(() => {
    observer = stubResizeObserver();
    withToken();
    stepsServer();
  });

  async function toolbar(props: Record<string, unknown> = {}, tools: number | null = null) {
    const size = sizeTools(tools);
    await mountWithApp(DraftToolbar, { draft: DRAFT, mode: "read", fits: true, entry: withReferences("pending"), expect: "", references: true, ...props });
    useAgentStore().$patch({ session: { ...SESSION, binding: null } });
    await settle();
    return async (next: number) => {
      size(next);
      observer.resize(find('[role="toolbar"]')!, 1);
      await settle();
    };
  }

  it("is the last item at every width, so the menu is always there", async () => {
    const resize = await toolbar({ carry: () => undefined });
    for (const [tools, before] of [[6, []], [2, ["stamp", "tint", "carry"]], [0, ["hand", "gate", "stamp", "tint", "carry"]]] as const) {
      await resize(tools);
      await openMenu();
      expect(items().slice(-1 - before.length)).toEqual([...before, "references"]);
      expect(find('[role="toolbar"]')!.textContent).not.toContain("References…");
      await openMenu();
    }
  });

  it("is parted from the tools before it, and not from nothing", async () => {
    const resize = await toolbar();
    await openMenu();
    expect(find('[data-slot="popover-content"] hr')).toBeNull();
    await openMenu();
    await resize(1);
    await openMenu();
    expect(item().previousElementSibling?.tagName).toBe("HR");
  });

  it("keeps every tool that fits beside the menu in the row", async () => {
    const resize = await toolbar({ carry: () => undefined });
    await resize(5);
    expect(document.querySelectorAll("[data-tool-id]")).toHaveLength(5);
    await openMenu();
    expect(items()).toEqual(["references"]);
  });

  it("is on no page but the draft's own", async () => {
    await toolbar({ references: false });
    expect(find("[data-more]")).toBeNull();
  });

  it.each([
    ["done", "References…✓, done", "More actions"],
    ["pending", "References…○, pending", "More actions, references pending"],
    ["not_used", "References…–, not used", "More actions"],
  ] as const)("shows its mark, and only a pending one on the menu itself: %s", async (state, words, name) => {
    await toolbar({ entry: withReferences(state) });
    expect(more().getAttribute("aria-label")).toBe(name);
    expect(find("[data-more-sign]") !== null).toBe(state === "pending");
    await openMenu();
    expect(item().textContent!.trim()).toBe(words);
  });

  it("has no mark while the steps say nothing of it", async () => {
    await toolbar({ entry: null });
    await openMenu();
    expect(item().textContent!.trim()).toBe("References…");
  });

  it.each([
    [{ draft: "content/drafts/x/y.tex", dirty: true }, "Markdown drafts only: the document that includes a LaTeX draft holds its references."],
    [{ dirty: true }, "Save first: the editor has unsaved changes."],
  ])("says in words why it is off: %o", async (props, why) => {
    await toolbar(props);
    await openMenu();
    expect(item().disabled).toBe(true);
    expect(document.getElementById(item().getAttribute("aria-describedby")!)!.textContent).toBe(why);
  });

  it.each([
    [null, "References"],
    ["6. References", "6. References"],
  ])("starts at the draft's own heading, or References: %s", async (own, start) => {
    await toolbar({ entry: withReferences("done", { references_heading: own }) });
    await press();
    expect(useConfirmStore().pending).toMatchObject({ route: ROUTE, action: "Write the references", field: { name: "heading", label: "Heading", required: false, start }, open: false });
    expect(useConfirmStore().body).toEqual({ draft: DRAFT, heading: start });
  });

  it("starts at References before the steps have come", async () => {
    await toolbar({ entry: null });
    await press();
    expect(useConfirmStore().body.heading).toBe("References");
    expect(useConfirmStore().pending!.field!.start).toBe("References");
  });

  it("does nothing on Cancel, and says a refusal on the line without opening the console", async () => {
    await toolbar({ expect: NEW });
    await press();
    useConfirmStore().cancel();
    await settle();
    expect(useOutcomeStore().last).toEqual({});
    const held = "The agent is still working on this draft. Wait for it to finish, or stop its turn if one is running.";
    stepsServer({ writes: { [ROUTE]: { status: 409, body: { refusal: { reason: "conflict", message: held, exit_code: 1 } } } } });
    await press();
    await useConfirmStore().go();
    await vi.waitFor(() => expect(useOutcomeStore().last[DRAFT]).toMatchObject({ state: "refused", text: held, expect: CONFIRMED.expect, entry: useConsoleStore().last!.id }));
    expect(useLayoutStore().consoleShown).toBe(false);
  });

  it("says a server that fails, about the text it was asked of", async () => {
    await toolbar({ expect: NEW });
    await press();
    stepsServer({ writes: { [ROUTE]: { status: 500, body: { detail: "boom" } } } });
    await useConfirmStore().go();
    await vi.waitFor(() => expect(useOutcomeStore().last[DRAFT]).toMatchObject({ state: "refused", expect: NEW }));
  });
});

describe("References… on Content", () => {
  beforeEach(() => {
    observer = stubLanding();
  });

  function rewritten(fetcher: Awaited<ReturnType<typeof stepsAt>>["fetcher"], text = "# Twins\n\n## References\n", gate: unknown = GATE) {
    const before = fetcher.getMockImplementation()!;
    let written = false;
    fetcher.mockImplementation(((path: string) => {
      if (path === ROUTE) written = true;
      if (written && path.startsWith("/api/draft/text?")) return answer({ draft: DRAFT, text, expect: NEW });
      if (path === ROUTE) return answer({ payload: { verb: "draft references", command: "c", version: "1", notes: [], path: DRAFT, citekeys: [KEY], said: SAID }, snapshot: null, gate });
      return before(path);
    }) as typeof before);
  }

  it("shows the new text and says the result on the line under the toolbar", async () => {
    const { fetcher } = await stepsAt(observer);
    rewritten(fetcher);
    await vi.waitFor(() => expect(find("[data-read-side] h1")).not.toBeNull());
    const before = calls(fetcher, "steps=true");
    await press();
    await useConfirmStore().go();
    await vi.waitFor(() => expect(find("[data-read-side] h2")?.textContent).toContain("References"));
    await vi.waitFor(() => expect(line()).toContain(SAID));
    expect(calls(fetcher, "steps=true")).toBe(before + 1);
    expect(useLayoutStore().consoleShown).toBe(false);
  });

  it("says too what the check after the write found, and is not green then", async () => {
    const missing = `1 of 4 citations is not a parsed paper in your corpus: ${KEY}`;
    const gate = { ...GATE, files: [{ ...GATE.files[0], ok: false, unknown: [{ line: 3, citekey: KEY, status: null }], said: missing }] };
    const { fetcher } = await stepsAt(observer);
    rewritten(fetcher, undefined, gate);
    await vi.waitFor(() => expect(find("[data-read-side] h1")).not.toBeNull());
    await press();
    await useConfirmStore().go();
    await vi.waitFor(() => expect(line()).toContain(`${missing} · ${SAID}`));
    expect(find("[data-result-line]")!.dataset.state).toBe("failed");
    expect(find("[data-show-unknown]")).not.toBeNull();
  });

  it("gives an open editor the new text, so its next save is not refused", async () => {
    const { fetcher } = await stepsAt(observer, 1440, {}, "?mode=edit");
    rewritten(fetcher);
    await vi.waitFor(() => expect(find(".cm-content")?.textContent).toContain("# Twins"), { timeout: 3000 });
    await press();
    await useConfirmStore().go();
    await vi.waitFor(() => expect(find(".cm-content")!.textContent).toContain("## References"));
    await vi.waitFor(() => expect(line()).toContain(SAID));
  });

  it.each([["Read", "", "[data-read-side] h1"], ["Edit", "?mode=edit", ".cm-content"]])("still says the result when the draft cannot be read again, in %s", async (_, query, shown) => {
    const { fetcher } = await stepsAt(observer, 1440, {}, query);
    const before = fetcher.getMockImplementation()!;
    await vi.waitFor(() => expect(find(shown)).not.toBeNull(), { timeout: 5000 });
    fetcher.mockImplementation(((path: string) => (path.startsWith("/api/draft/text?") ? Promise.reject(new TypeError("network")) : before(path))) as typeof before);
    await press();
    await useConfirmStore().go();
    await vi.waitFor(() => expect(line()).toContain(SAID));
  });

  it("waits for Save while the editor holds unsaved text", async () => {
    buffers.set(bufferKey(DRAFT), { text: "# Mine\n", expect: CONFIRMED.expect });
    await stepsAt(observer);
    await openMenu();
    expect(item().disabled).toBe(true);
  });

  it.each(["references", "tldr"])("opens from the old %s link, and is no step of its own", async (old) => {
    const { router } = await stepsAt(observer, 1440, { steps: stepsAnswer(withReferences("pending")) }, `?step=${old}`);
    expect(router.currentRoute.value.query.step).toBe("content");
    expect(find("[data-step-view]")!.dataset.step).toBe("content");
    expect(menu().join()).not.toMatch(/References|TL;DR/);
  });

  it("is not on Scope", async () => {
    await stepsAt(observer, 1440, {}, "?step=scope");
    expect(find("[data-more]")).toBeNull();
  });
});
