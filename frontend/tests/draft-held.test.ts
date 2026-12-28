import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import ReadCards from "@/cards/ReadCards.vue";
import { buffers } from "@/editor/buffers";
import { useAgentStore } from "@/stores/agent";
import { useOutcomeStore } from "@/stores/outcome";

import { answer } from "./corpus-data";
import { disk, draftAt, editing, editor, HELD, hold, inactive, later, mode, NOTHING, open, pressed, readText, REPLIES, reason, reset, ticks, timed, toast, toggle } from "./held-dom";
import { stubResizeObserver, unmountAll } from "./helpers";
import { stubLanding } from "./landing-dom";
import { all, button, find, press, refused, shown, words } from "./pages-dom";
import { DRAFT } from "./steps-data";

const FILES = [
  ["step=scope", "scope.md"],
  ["step=working-notes", "sections.md"],
  ["step=working-notes&tab=steering", "steering.md"],
] as const;
const fileReason = (name: string) => `The agent may change ${name} while it writes this draft. Take the draft back to edit it.`;

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
  reset();
});

afterEach(() => {
  unmountAll();
  buffers.clear();
  ticks.clear();
  vi.restoreAllMocks();
});

describe("a draft the agent holds", () => {
  it("goes to Read when the draft is handed over, from Edit and from Side by side", async () => {
    const { router } = await draftAt(observer, "step=content");
    for (const from of ["edit", "split"] as const) {
      await open(from);
      await editor();
      expect(pressed()).toEqual([from]);
      await hold();
      expect(pressed()).toEqual(["read"]);
      expect(editing()).toBeNull();
      expect(readText()).toContain("Two.");
      expect(router.currentRoute.value.query.mode).toBeUndefined();
      await hold(null);
    }
  });

  it("turns Edit and Side by side off while the agent holds the draft, with the reason in text", async () => {
    await draftAt(observer, "step=content");
    expect([inactive("split"), inactive("edit"), reason()]).toEqual([false, false, null]);
    await hold();
    expect([inactive("split"), inactive("read"), inactive("edit")]).toEqual([true, false, true]);
    expect(reason()).toBe(HELD);
    for (const name of ["split", "edit"] as const) {
      expect(words(document.getElementById(mode(name).getAttribute("aria-describedby")!))).toBe(HELD);
      await open(name);
      expect(pressed()).toEqual(["read"]);
    }
    useAgentStore().$patch({ running: true });
    await shown();
    expect(inactive("edit")).toBe(true);
  });

  it("turns them on again when the draft is taken back, and stays in Read", async () => {
    await draftAt(observer, "step=content&mode=split");
    await editor();
    await hold();
    await hold(null);
    expect([inactive("split"), inactive("edit"), reason()]).toEqual([false, false, null]);
    expect(pressed()).toEqual(["read"]);
    disk.files[NOTHING] = "# Twins\n\nThe agent's.\n";
    await open("edit");
    expect((await editor()).state.doc.toString()).toBe("# Twins\n\nThe agent's.\n");
  });

  it("keeps every other way into Edit shut meanwhile", async () => {
    const { router } = await draftAt(observer, "step=content");
    await hold();
    await toggle();
    expect([pressed(), toast()]).toEqual([["read"], HELD]);
    find("[data-read] [data-line='3']").dispatchEvent(new MouseEvent("click", { bubbles: true, detail: 1 }));
    await shown();
    const here = find("[data-edit-chosen]");
    expect([here.getAttribute("aria-disabled"), words(document.getElementById(here.getAttribute("aria-describedby")!))]).toEqual(["true", HELD]);
    await press("[data-edit-chosen]");
    expect(editing()).toBeNull();
    find("[data-read] [data-line='3']").dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true }));
    await shown();
    expect([pressed(), editing()]).toEqual([["read"], null]);
    for (const query of [{ step: "content", mode: "edit" }, { step: "content", mode: "split" }]) {
      await router.push({ path: router.currentRoute.value.path, query });
      await shown();
      expect([pressed(), editing(), reason()]).toEqual([["read"], null, HELD]);
    }
  });

  it("answers a card's Rephrase that comes after the hand-over with the reason", async () => {
    const { wrapper } = await draftAt(observer, "step=content");
    await hold();
    wrapper.findComponent(ReadCards).vm.$emit("rephrase", { type: "Sources", id: "x" });
    await shown();
    expect([toast(), pressed(), editing()]).toEqual([HELD, ["read"], null]);
    await hold(null);
    expect(editing()).toBeNull();
  });

  it.each(["step=content", "step=scope", "step=working-notes", "step=working-notes&tab=steering"])("takes the draft back from the line that says why Edit is off, also while a turn runs: %s", async (query) => {
    const { bodies } = await draftAt(observer, query);
    await hold();
    useAgentStore().$patch({ running: true });
    await shown();
    const back = find("[data-take-back-here]");
    expect([words(back), back.parentElement!.contains(find("[data-held]"))]).toEqual(["Take back", true]);
    back.focus();
    await press("[data-take-back-here]");
    expect(bodies("/api/agent/scope").at(-1)).toMatchObject({ draft: null });
    await hold(null);
    expect(find("[data-take-back-here]")).toBeNull();
    expect(document.activeElement).toBe(find("[data-tool][data-mode=read]"));
  });

  it("says beside the line why the draft was not taken back", async () => {
    const said = "A turn is running. Stop it first.";
    await draftAt(observer, "step=content", { "/api/agent/scope": () => answer({ detail: said }, 409) });
    await hold();
    await press("[data-take-back-here]");
    await vi.waitFor(() => expect(words(find("[data-take-back-refused]"))).toContain(said));
    expect(find("[data-take-back-refused]").parentElement!.contains(find("[data-held]"))).toBe(true);
    await hold(null);
    expect(find("[data-take-back-refused]")).toBeNull();
  });

  it("shows a finding's line in Read, where its citation cannot be put right", async () => {
    await draftAt(observer, "step=content&mode=edit");
    await editor();
    await hold();
    const gate = { problem: null, files: [{ path: DRAFT, ok: false, citations: 1, unknown: [{ line: 3, citekey: "sample_dt_sync_2023", status: null }], outside: null, said: "1 of 1 citations is not a parsed paper." }] };
    useOutcomeStore().check(DRAFT, gate as never, await currentExpect(), 1);
    await shown();
    await press(button("Show it"));
    expect([pressed(), editing()]).toEqual([["read"], null]);
  });

  it("opens the skeleton in Read, and takes it back there", async () => {
    const { router } = await draftAt(observer, "step=skeleton", {}, "skeleton");
    await editor();
    expect(pressed()).toEqual(["edit"]);
    await hold();
    expect([pressed(), reason(), editing()]).toEqual([["read"], HELD, null]);
    await hold(null);
    expect(pressed()).toEqual(["read"]);
    await hold();
    await router.push({ path: router.currentRoute.value.path, query: { step: "content" } });
    await shown();
    await router.push({ path: router.currentRoute.value.path, query: { step: "skeleton" } });
    await shown();
    await shown();
    expect([pressed(), editing()]).toEqual([["read"], null]);
  });

  it("shows each change the agent saves in Read, keeping the reader's place", async () => {
    timed();
    await draftAt(observer, "step=content");
    await hold();
    const pane = find("[data-read]");
    vi.spyOn(Element.prototype, "getBoundingClientRect").mockImplementation(function (this: HTMLElement) {
      const lines = all("[data-read] > [data-line]");
      const top = this === pane || !this.dataset.line ? 0 : lines.indexOf(this) * 40 - pane.scrollTop;
      return { top, bottom: top + 40, left: 0, right: 0, width: 0, height: 40, x: 0, y: top, toJSON: () => ({}) } as DOMRect;
    });
    pane.scrollTop = 90;
    disk.files[NOTHING] = "# Twins\n\nNew.\n\nOne.\n\nTwo.\n\nLast.\n";
    await later();
    expect(readText()).toContain("Last.");
    expect(pane.scrollTop).toBe(130);
    vi.spyOn(document, "visibilityState", "get").mockReturnValue("hidden");
    disk.files[NOTHING] = "# Twins\n";
    await later();
    expect(readText()).toContain("Last.");
    vi.spyOn(document, "visibilityState", "get").mockReturnValue("visible");
    await hold(null);
    await shown();
    expect(readText()).not.toContain("Last.");
    disk.files[NOTHING] = "# Twins\n\nNobody's.\n";
    await later();
    expect(readText()).not.toContain("Nobody's.");
  });

  it("asks once at a time, and keeps what is shown when a read fails", async () => {
    timed();
    let waiting: ((value: unknown) => void) | null = null;
    let fails = false;
    const { asked } = await draftAt(observer, "step=scope", {
      "/api/draft/dossier/file?": () => {
        if (fails) return new Promise((done) => (waiting = done));
        return Promise.resolve(new Response(JSON.stringify({ draft: DRAFT, name: "scope.md", text: disk.files["scope.md"], expect: "e".repeat(64), editable: true }), { headers: { "content-type": "application/json" } }));
      },
    });
    await hold();
    await later();
    const before = asked("name=scope.md").length;
    fails = true;
    await later();
    await later();
    expect(asked("name=scope.md").length).toBe(before + 1);
    waiting!(new Response("{}", { status: 500 }));
    await shown();
    expect(readText()).toContain("Broad.");
    fails = false;
    disk.files["scope.md"] = "# Scope\n\nNarrow.\n";
    await later();
    expect(readText()).toContain("Narrow.");
  });

  it("shows a file the agent makes, asking the dossier's list for it until it is there", async () => {
    timed();
    const names = ["scope.md"];
    let listed = true;
    const listing = () => (listed ? Promise.resolve(new Response(JSON.stringify({ draft: DRAFT, dossier: "d", files: names.map((name) => ({ name, editable: true, modified: "2026-12-27T00:00:00Z" })) }))) : Promise.reject(new TypeError("network")));
    const absent = () => refused("`steering.md` does not exist yet.", 404, "not_found");
    const { asked } = await draftAt(observer, "step=working-notes&tab=steering", {
      "/api/draft/dossier/files?": listing,
      "/api/draft/dossier/file?": (path, body) => (names.includes("steering.md") ? REPLIES["/api/draft/dossier/file?"]!(path, body) : absent()),
    });
    await hold();
    const before = asked("name=steering.md").length;
    await later();
    listed = false;
    await later();
    expect([asked("name=steering.md").length, readText()]).toEqual([before, "`steering.md` does not exist yet."]);
    listed = true;
    names.push("steering.md");
    await later();
    expect(readText()).toContain("Steering");
  });

  it("leaves another draft's Edit alone", async () => {
    await draftAt(observer, "step=content&mode=edit");
    await editor();
    await hold("content/drafts/dt-overview/other.md");
    expect([pressed(), inactive("edit"), inactive("split"), reason()]).toEqual([["edit"], false, false, null]);
    expect(editing()).not.toBeNull();
  });

  it.each(FILES)("holds Scope, Outline, Sections and Steering to Read too, and gives them back: %s", async (query, name) => {
    timed();
    const { router } = await draftAt(observer, `${query}&mode=edit`);
    await editor();
    await hold();
    expect([pressed(), inactive("split"), inactive("edit"), editing()]).toEqual([["read"], true, true, null]);
    expect(reason()).toBe(fileReason(name));
    disk.files[name] = `# Changed\n\nBy the agent.\n`;
    await later();
    expect(readText()).toContain("By the agent.");
    await hold(null);
    expect([pressed(), inactive("split"), inactive("edit"), reason()]).toEqual([["read"], false, false, null]);
    expect(router.currentRoute.value.query.mode).toBeUndefined();
    await open("edit");
    expect((await editor()).state.doc.toString()).toContain("By the agent.");
  });
});

async function currentExpect(): Promise<string> {
  const { getDraftText } = await import("@/api/draftText");
  return (await getDraftText(DRAFT)).expect;
}
