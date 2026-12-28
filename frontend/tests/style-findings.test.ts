import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { bufferKey, buffers } from "@/editor/buffers";
import { useConsoleStore } from "@/stores/console";
import { useShellStore } from "@/stores/shell";

import { expectFolded, stubResizeObserver, unmountAll } from "./helpers";
import { settle, stubLanding } from "./landing-dom";
import { reasonOf } from "./reasons-dom";
import { style } from "./style-cards-data";
import { DRAFT } from "./steps-data";
import { all, button, checked, confirm, find, finding, press, shown, styleAt, type, words } from "./style-page-dom";

const FIX = "/api/draft/style/fix";
const DIALECT = { language: "en-GB", findings_by_language: { "en-GB": 1, "en-US": 4 } };

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
  Element.prototype.scrollIntoView = vi.fn();
});

afterEach(() => {
  unmountAll();
  buffers.clear();
});

const report = (fields: Record<string, unknown>, findings?: object[]) => {
  const found = style(findings);
  Object.assign(found.drafts[0]!, fields);
  return found;
};
const live = () => all("[data-style-findings] [data-style-finding]").map((row) => row.dataset.styleFinding);
const listed = () => find("[data-style-page]").textContent!;

describe("Check this draft", () => {
  it("runs nothing by itself, and offers the check", async () => {
    const { asked } = await styleAt(observer);
    expect(asked("/api/draft/style?")).toEqual([]);
    expect(words(find("[data-style-check]"))).toBe("Check");
    expect(words(find("[data-style-ran]"))).toBe("Not checked yet.");
    expect(find("[data-style-findings]")).toBeNull();
  });

  it("checks this draft on the first tab, with each finding's Fix and Dismiss", async () => {
    const { asked } = await styleAt(observer);
    await checked();
    expect(asked("/api/draft/style?")).toEqual([`/api/draft/style?drafts=${encodeURIComponent(DRAFT)}`]);
    expect(live()).toEqual(["d.0001", "c.0001", "s.0001", "w.0001"]);
    const row = finding("w.0001");
    expect(words(row)).toContain("Wordiness says.");
    expect(words(row)).toContain("We utilize it.");
    expect(words(row.querySelector("mark"))).toBe("utilize");
    expect(words(row)).toContain("line 3");
    expect([...row.querySelectorAll("button")].map((each) => words(each))).toEqual(["Replace with “use”", "Replace with “employ”", "Dismiss…"]);
    expect([...finding("s.0001").querySelectorAll("button")].map((each) => words(each))).toEqual(["Dismiss…"]);
    expect(row.querySelector("a")!.getAttribute("href")).toContain("step=content&line=3");
    expect(words(find("[data-style-ran]"))).toBe("Checked just now as en-GB.");
    expect(useShellStore().said).toBe("Done: Check this draft");
    expectFolded();
    expect(useConsoleStore().entries).toHaveLength(1);
  });

  it("keeps its result for a person who leaves and comes back, and says once the draft has changed", async () => {
    const { router, plan, asked } = await styleAt(observer);
    await checked();
    await router.push("/drafts/dt-overview/survey?step=scope");
    await shown();
    await router.push("/drafts/dt-overview/survey?step=style");
    await shown();
    expect([live().length, find("[data-style-old]")]).toEqual([4, null]);
    await router.push("/drafts/dt-overview/survey?step=scope");
    await shown();
    plan.expect = "f".repeat(64);
    await router.push("/drafts/dt-overview/survey?step=style");
    await shown();
    expect(words(find("[data-style-old]"))).toBe("older than the draft");
    expect(asked("/api/draft/style?")).toHaveLength(1);
    await checked();
    expect(find("[data-style-old]")).toBeNull();
  });

  it("goes on when the person leaves, and they find it running", async () => {
    const { router, fetcher, asked } = await styleAt(observer);
    const answered = fetcher.getMockImplementation()! as (path: string, init?: RequestInit) => Promise<unknown>;
    let release: () => void = () => undefined;
    const gate = new Promise<void>((free) => (release = free));
    fetcher.mockImplementation(((path: string, init?: RequestInit) => (path.startsWith("/api/draft/style?") ? gate.then(() => answered(path, init)) : answered(path, init))) as never);
    await press("[data-style-check]");
    expect([words(find("[data-style-check]")), find("[data-style-check]").getAttribute("aria-disabled")]).toEqual(["Checking…", "true"]);
    await press("[data-style-check]");
    await router.push("/drafts/dt-overview/survey?step=scope");
    await shown();
    await router.push("/drafts/dt-overview/survey?step=style");
    await shown();
    expect(words(find("[data-style-check]"))).toBe("Checking…");
    release();
    await vi.waitFor(() => expect(live()).toHaveLength(4));
    expect(asked("/api/draft/style?")).toHaveLength(1);
  });

  it("asks before it fixes, then checks the draft again", async () => {
    const { bodies, plan, asked } = await styleAt(observer);
    await checked();
    await press(button("Replace with “employ”"));
    plan.style = style([]);
    await confirm();
    expect(bodies(FIX)[0]).toMatchObject({ draft: DRAFT, id: "w.0001", with_: "employ" });
    await vi.waitFor(() => expect(words(find("[data-style-none]"))).toBe("No findings."));
    expect(asked("/api/draft/style?")).toHaveLength(2);
    expect(useShellStore().said).toBe("Done: Fix");
    expect(document.activeElement).toBe(find("[data-style-check]"));
    expectFolded();
  });

  it("sends no choice for a finding with one fix, and nothing when the person cancels", async () => {
    const { bodies } = await styleAt(observer);
    await checked();
    await press(button("Delete “Obviously”"));
    await vi.waitFor(() => expect(find("[data-confirm-cancel]")).not.toBeNull());
    await press("[data-confirm-cancel]");
    expect(bodies(FIX)).toEqual([]);
    await press(button("Delete “Obviously”"));
    await confirm();
    expect(bodies(FIX)[0]).not.toHaveProperty("with_");
  });

  it("fixes every place of a finding at once where the core allows it", async () => {
    const twice = structuredClone(style().drafts[0]!.findings.slice(0, 1)) as { id: string; repair?: string; occurrences: object[] }[];
    twice[0]!.id = "d";
    twice[0]!.repair = "edit";
    twice[0]!.occurrences.push({ ...twice[0]!.occurrences[0]!, id: "d.0002" });
    const { bodies } = await styleAt(observer, { style: style(twice) });
    await checked();
    await press(button("Fix all 2 places"));
    await confirm();
    expect(bodies(FIX)[0]).toMatchObject({ id: "d" });
  });

  it("fixes nothing once the draft on disk is another than the one listed, and says to check again", async () => {
    const { bodies, plan } = await styleAt(observer);
    await checked();
    plan.expect = "f".repeat(64);
    await press(button("Delete “Obviously”"));
    expect([find("[data-confirm-write]"), bodies("/api/confirm")]).toEqual([null, []]);
    const off = all("[data-fix]") as HTMLButtonElement[];
    expect([off.length > 2, off.every((each) => each.disabled), new Set(off.map(reasonOf))]).toEqual([true, true, new Set(["Check again first: the draft has changed since."])]);
    expect([useShellStore().said, document.activeElement]).toEqual(["Check again first: the draft has changed since.", find("[data-style-check]")]);
    await checked();
    expect(all("[data-fix]:disabled")).toEqual([]);
  });

  it("keeps the language of its result for a person who comes back, and dismisses in it", async () => {
    const { router, bodies, asked } = await styleAt(observer);
    await type(find<HTMLInputElement>("[data-style-language]"), "en-US");
    await checked();
    await router.push("/drafts/dt-overview/survey?step=scope");
    await shown();
    await router.push("/drafts/dt-overview/survey?step=style");
    await shown();
    expect(find<HTMLInputElement>("[data-style-language]").value).toBe("en-US");
    await type(find<HTMLInputElement>("[data-style-language]"), "en-IN");
    await press(button("Delete “Obviously”"));
    await confirm();
    await vi.waitFor(() => expect(asked("/api/draft/style?").map((path) => new URLSearchParams(path.split("?")[1]).get("language"))).toEqual(["en-US", "en-US"]));
    await press(button("Dismiss…", finding("s.0001")));
    await press(button("Dismiss", finding("s.0001")));
    expect(bodies("/api/draft/style/dismiss")[0]).toMatchObject({ id: "s.0001", language: "en-US" });
  });

  it("says the result is old once the agent's turn ends, which may end with no gate", async () => {
    const { plan, agent } = await styleAt(observer);
    await checked();
    agent.running = true;
    await shown();
    plan.expect = "f".repeat(64);
    agent.running = false;
    await shown();
    expect(words(find("[data-style-old]"))).toBe("older than the draft");
  });

  it("tells what the core adds to a fix: what it left, its notes and a gate that fails", async () => {
    const { fetcher } = await styleAt(observer);
    await checked();
    const answered = fetcher.getMockImplementation()! as (path: string, init?: RequestInit) => Promise<{ json(): Promise<Record<string, never>> }>;
    const gate = { verb: "draft gate", command: "c", version: "1", notes: [], problem: null, files: [{ path: DRAFT, ok: false, citations: 1, unknown: [], outside: null, said: "1 citation is not found." }] };
    fetcher.mockImplementation((async (path: string, init?: RequestInit) => {
      const response = await answered(path, init);
      if (path !== FIX) return response;
      const body = (await response.json()) as unknown as { payload: object };
      return { ok: true, status: 200, json: async () => ({ ...body, payload: { ...body.payload, notes: ["A note."], skipped: [{ id: "d.2", reason: "it has no fix; edit it by hand" }], gate } }) };
    }) as never);
    await press(button("Delete “Obviously”"));
    await confirm();
    expect(all("[data-style-page] [data-versions-done] p").map(words)).toEqual(["Done: Fix", "A note.", "it has no fix; edit it by hand", "1 citation is not found."]);
  });

  it("shows a refused fix in the core's words, and keeps the list", async () => {
    await styleAt(observer, { refused: { [FIX]: { status: 409, reason: "conflict", message: "The draft changed on disk." } } });
    await checked();
    await press(button("Delete “Obviously”"));
    await confirm();
    expect(words(find("[data-style-page] [role=alert]"))).toBe("The draft changed on disk.");
    expect(live()).toHaveLength(4);
  });

  it("does not fix a draft with unsaved edits, and says to save first", async () => {
    buffers.set(bufferKey(DRAFT), { text: "x", expect: "e" });
    await styleAt(observer);
    await checked();
    const fix = button("Delete “Obviously”");
    expect([fix.disabled, reasonOf(fix)]).toEqual([true, "Save first: the editor has unsaved changes."]);
    expect(button("Dismiss…").disabled).toBe(false);
  });

  it("says what was not checked, and what the preferences hide", async () => {
    await styleAt(observer, { style: { ...report({ language: null, language_source: "nothing", proposed_language: DIALECT, profile_warnings: ["heading-case: low is not a case."], silenced: 1 }, []), warnings: ["vale is not on PATH, so no prose check ran."] } });
    await checked();
    expect(words(find("[data-style-ran]"))).toBe("Checked just now. No language is set, so its own spelling rules were not checked. It reads as en-GB.");
    expect(all("[data-style-page] [data-style-warning]").map(words)).toEqual(["vale is not on PATH, so no prose check ran.", "heading-case: low is not a case."]);
    expect(listed()).toContain("1 style finding not shown: your preferences hide it.");
    expect(find("[data-style-dismissed]")).toBeNull();
  });

  it("counts several that the preferences hide, and copes with a draft it could not read", async () => {
    const { plan } = await styleAt(observer, { style: report({ silenced: 2 }) });
    await checked();
    expect(listed()).toContain("2 style findings not shown: your preferences hide them.");
    plan.style = { ...style(), drafts: [], warnings: ["content/drafts/x.md: gone"] };
    await checked();
    expect(all("[data-style-warning]").map(words)).toEqual(["content/drafts/x.md: gone"]);
    expect(find("[data-style-none]")).toBeNull();
  });

  it("keeps the language to check in under More", async () => {
    const { asked } = await styleAt(observer);
    expect(find<HTMLDetailsElement>("[data-style-more]").open).toBe(false);
    await type(find<HTMLInputElement>("[data-style-language]"), " en-US ");
    await checked();
    expect(asked("/api/draft/style?")[0]).toContain("language=en-US");
  });

  it("says why a check failed and can be tried again", async () => {
    const { plan } = await styleAt(observer, { refused: { "/api/draft/style?": { status: 400, reason: "usage", message: "preferences.json is broken." } } });
    await press("[data-style-check]");
    expect(words(find("[data-style-page] [role=alert]"))).toBe("preferences.json is broken.");
    expect(words(find("[data-style-check]"))).toBe("Check");
    plan.refused = {};
    await checked();
    expect(find("[data-style-page] [role=alert]")).toBeNull();
  });

  it("says the result is old once the agent has written the draft", async () => {
    const { plan, agent } = await styleAt(observer);
    await checked();
    plan.expect = "f".repeat(64);
    agent.items.push({ kind: "gate", key: 1, agent: null, gate: { kind: "gate", seq: 3, agent: null, draft: DRAFT, trigger: "call", call: null, verdict: 0, ok: true, files: [], problem: null, notes: [] } } as never);
    await settle();
    await shown();
    expect(words(find("[data-style-old]"))).toBe("older than the draft");
  });

  it("keeps the old result when the draft cannot be read again", async () => {
    const { plan, router } = await styleAt(observer);
    await checked();
    await router.push("/drafts/dt-overview/survey?step=scope");
    await shown();
    plan.refused = { "/api/draft/text?": { status: 500, reason: "refused", message: "no" } };
    await router.push("/drafts/dt-overview/survey?step=style");
    await shown();
    expect([live().length, find("[data-style-old]")]).toEqual([4, null]);
  });
});
