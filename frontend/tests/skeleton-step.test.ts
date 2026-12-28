import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { getPoints, keepSkeleton } from "@/api/skeleton";
import { bufferKey, buffers } from "@/editor/buffers";
import { useAgentStore } from "@/stores/agent";
import { useConfirmStore } from "@/stores/confirm";

import { SESSION } from "./agent-dom";
import { binding } from "./draft-dom";
import { unmountAll } from "./helpers";
import { settle, text } from "./landing-dom";
import { DRAFT, NOTHING_LEFT, point, points } from "./skeleton-data";
import { at, expand, REQUEST, setUp } from "./skeleton-step-dom";
import { calls, menu } from "./steps-dom";

vi.mock("@/api/skeleton", async (original) => ({ ...(await original<typeof import("@/api/skeleton")>()), getPoints: vi.fn(), keepSkeleton: vi.fn() }));

const strip = () => document.querySelector("[data-skeleton-strip]")!;
beforeEach(() => {
  setUp();
  vi.mocked(getPoints).mockReset().mockResolvedValue(points({ new: [point("One more.", 30, { section: "" })] }));
  vi.mocked(keepSkeleton).mockReset().mockResolvedValue({ draft: DRAFT, snapshot: "002-skeleton-edited" });
});
afterEach(() => {
  unmountAll();
  buffers.clear();
});

describe("the Skeleton step of a skeleton", () => {
  it("opens in Edit with the counts, what is left to settle, and the same count in the menu", async () => {
    await at({ stage: "skeleton" });
    await vi.waitFor(() => expect(strip().textContent!.replace(/\s+/g, " ")).toContain("3 points·1 cut·1 moved·1 new7 to settle"));
    expect(document.querySelector("[data-document]")!.getAttribute("data-mode")).toBe("edit");
    expect(menu()[1]).toBe("Draft: ◐Skeleton, 7 to settle: ○Content, not written: Render");
    expect(document.querySelector('[data-pane="step"] [data-stage-chip]')!.closest("[data-skeleton-strip]")).not.toBeNull();
    document.querySelector<HTMLElement>('[data-mode="read"][data-tool]')!.click();
    await settle();
    expect(document.querySelector("[data-document]")!.getAttribute("data-mode")).toBe("read");
  });

  it("goes back to Read on Escape, and reads the steps again after the toolbar's gate", async () => {
    const { fetcher } = await at({ stage: "skeleton" });
    await vi.waitFor(() => expect(document.querySelector(".cm-content")).not.toBeNull());
    const before = calls(fetcher, "steps=true");
    document.querySelector<HTMLElement>("[data-gate]")!.click();
    await vi.waitFor(() => expect(calls(fetcher, "steps=true")).toBe(before + 1));
    document.querySelector("[data-edit-side]")!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    await vi.waitFor(() => expect(document.querySelector("[data-document]")!.getAttribute("data-mode")).toBe("read"));
  });

  it("lists the points behind a count, and closes the list again", async () => {
    await at({ stage: "skeleton" });
    await vi.waitFor(() => expect(document.querySelector('[data-count="cut"]')).not.toBeNull());
    const press = async (name: string) => {
      document.querySelector<HTMLElement>(`[data-count="${name}"]`)!.click();
      await settle();
      return document.querySelector("[data-changed-points]")?.textContent;
    };
    expect(await press("cut")).toBe("Dashboards show the delay. · How old");
    expect(await press("new")).toBe("One more.");
    expect(await press("new")).toBeUndefined();
  });

  it("says one point, and that nothing is left once nothing is", async () => {
    vi.mocked(getPoints).mockResolvedValue(points(NOTHING_LEFT));
    await at({ stage: "skeleton" });
    await vi.waitFor(() => expect(strip().textContent!.replace(/\s+/g, " ")).toContain("1 pointMoreExpand"));
    expect(document.querySelector("[data-to-settle]")).toBeNull();
    expect(menu()[1]).toContain("◐Skeleton, ready to expand");
  });

  it("keeps the author's version first, then fills in the request, once however often it is asked", async () => {
    await at({ stage: "skeleton" });
    await vi.waitFor(() => expect(expand().disabled).toBe(false));
    const send = vi.spyOn(useAgentStore(), "send");
    let kept!: () => void;
    vi.mocked(keepSkeleton).mockReturnValueOnce(new Promise((done) => (kept = () => done({ draft: DRAFT, snapshot: "s" }))));
    expand().click();
    expand().dispatchEvent(new MouseEvent("click"));
    await settle();
    expect(useAgentStore().draftText).toBe("");
    kept();
    await vi.waitFor(() => expect(useAgentStore().draftText).toBe(REQUEST));
    expect(vi.mocked(keepSkeleton).mock.calls).toEqual([[DRAFT, "e".repeat(64)]]);
    await vi.waitFor(() => expect(expand().disabled).toBe(false));
    expand().click();
    await vi.waitFor(() => expect(keepSkeleton).toHaveBeenCalledTimes(2));
    await settle();
    expect(useAgentStore().draftText).toBe(REQUEST);
    expect(send).not.toHaveBeenCalled();
  });

  it("asks for nothing when the author's version could not be kept, and says why", async () => {
    await at({ stage: "skeleton" });
    await vi.waitFor(() => expect(expand().disabled).toBe(false));
    vi.mocked(keepSkeleton).mockRejectedValue(new TypeError("network"));
    expand().click();
    await vi.waitFor(() => expect(document.querySelector("[data-expand-problem]")?.textContent).toContain("Your version was not kept, so no request was added."));
    expect(useAgentStore().draftText).toBe("");
  });

  it("waits for a save while the open text has unsaved edits", async () => {
    buffers.set(bufferKey(DRAFT), { text: "# Twins\n\nMore.\n", expect: "e".repeat(64) });
    await at({ stage: "skeleton" });
    await vi.waitFor(() => expect(strip().textContent).toContain("Save first: the agent reads the saved file"));
    expect(expand().disabled).toBe(true);
    await vi.waitFor(() => expect(document.querySelector("[data-editor-save]")).not.toBeNull());
    await vi.waitFor(() => expect(document.querySelector(".cm-content")).not.toBeNull());
    document.querySelector<HTMLElement>("[data-editor-save]")!.click();
    await vi.waitFor(() => expect(expand().disabled).toBe(false));
  });

  it("names OpenCode's own copy of the skill", async () => {
    await at({ stage: "skeleton" });
    useAgentStore().session = { ...SESSION, harness: "opencode" };
    await vi.waitFor(() => expect(expand().disabled).toBe(false));
    expand().click();
    await vi.waitFor(() => expect(useAgentStore().draftText).toContain("the skeleton-expander-opencode skill"));
  });

  it("says why the points could not be read", async () => {
    vi.mocked(getPoints).mockRejectedValue(new TypeError("network"));
    await at({ stage: "skeleton" });
    await vi.waitFor(() => expect(strip().querySelector('[role="alert"]')?.textContent).toContain("network"));
  });

  it("reads the text again after a rollback of this draft, and not of another", async () => {
    const { fetcher } = await at({ stage: "skeleton" });
    const before = calls(fetcher, "/api/draft/text?");
    const rolled = (draft: string, key: number) => useAgentStore().items.push({ kind: "rollback", key, agent: null, rollback: { kind: "rollback", seq: key, agent: null, draft, restored_from: "001", saved_as: "002", restored: [], left: [] } } as never);
    rolled("content/drafts/other.md", 3);
    await settle();
    expect(calls(fetcher, "/api/draft/text?")).toBe(before);
    rolled(DRAFT, 4);
    await vi.waitFor(() => expect(calls(fetcher, "/api/draft/text?")).toBe(before + 2));
  });

  it("reads the text again after a gate the agent ran", async () => {
    const { fetcher } = await at({ stage: "skeleton" });
    const before = calls(fetcher, "/api/draft/text?");
    useAgentStore().items.push({ kind: "gate", key: 3, agent: null, gate: { kind: "gate", seq: 3, agent: null, draft: DRAFT, trigger: "call", call: null, verdict: 0, ok: true, files: [], problem: null, notes: [] } } as never);
    await vi.waitFor(() => expect(calls(fetcher, "/api/draft/text?")).toBe(before + 2));
  });
});

describe("the Skeleton step of any other draft", () => {
  const RECORD = { read_from: "002-skeleton-edited", approved: "2026-12-24T09:00:00", stage: "draft" as const };

  it("shows the approved points and the cut ones, read only, once the prose is written", async () => {
    vi.mocked(getPoints).mockResolvedValue(points(RECORD));
    await at({ stage: "draft", skeleton: true });
    await vi.waitFor(() => expect(document.querySelector("[data-record-points]")).not.toBeNull());
    const record = document.querySelector("[data-skeleton-record]")!;
    expect(record.textContent!.replace(/\s+/g, " ")).toContain("As you approved it on 24 Dec 2026. Read only.");
    expect(record.querySelector("[data-cut-point]")!.textContent).toBe("Cut: “Dashboards show the delay.”");
    expect(record.textContent).not.toContain("Unused pick");
    expect(document.querySelector("[data-editor]")).toBeNull();
    expect(menu()[1]).toContain("✓Skeleton, expanded");
    document.querySelector<HTMLElement>("[data-beside]")!.click();
    await settle();
    expect(record.querySelector("[data-document]")!.getAttribute("data-mode")).toBe("read");
    expect(record.querySelector("[data-held]")).toBeNull();
    useAgentStore().$patch({ session: { ...SESSION, binding: binding(DRAFT) } });
    await settle();
    expect(record.querySelector("#draft-held")!.textContent).toBe("The agent is writing this draft. Take it back to edit it.");
  });

  it("says a point is uncited, and shows an entry above the first heading", async () => {
    const entries = [point("Bare.", 1, { section: "", uncited: true }), point("The levels.", 2, { section: "", kind: "figure" })];
    vi.mocked(getPoints).mockResolvedValue(points({ ...NOTHING_LEFT, ...RECORD, approved: null, entries, cut: [point("Gone.", 9, { section: "Old" })] }));
    await at({ stage: "revised", skeleton: true });
    await vi.waitFor(() => expect(document.querySelectorAll("[data-record-points] section")).toHaveLength(2));
    expect([...document.querySelectorAll("[data-record-points] li")].map((one) => one.textContent)).toEqual(["Bare.uncited", "Figure idea: The levels."]);
    expect(text()).toContain("As you approved it.");
  });

  it("rolls back to it through the confirmation, and says a refusal", async () => {
    vi.mocked(getPoints).mockResolvedValue(points(RECORD));
    const { fetcher } = await at({ stage: "draft", skeleton: true });
    await vi.waitFor(() => expect(document.querySelector("[data-record-rollback]:not([disabled])")).not.toBeNull());
    const roll = document.querySelector<HTMLElement>("[data-record-rollback]")!;
    const asked = vi.spyOn(useConfirmStore(), "open").mockResolvedValue(null);
    const before = calls(fetcher, "steps=true");
    roll.click();
    await settle();
    expect(asked).toHaveBeenCalledWith("/api/draft/dossier/rollback/force", { draft: DRAFT, version: "002-skeleton-edited" }, { action: "Roll back" });
    expect(calls(fetcher, "steps=true")).toBe(before);
    asked.mockResolvedValue({ payload: { verb: "x", command: "c", notes: [] }, snapshot: null, gate: null });
    roll.click();
    await vi.waitFor(() => expect(calls(fetcher, "steps=true")).toBe(before + 1));
    asked.mockRejectedValue(new TypeError("network"));
    roll.click();
    await vi.waitFor(() => expect(document.querySelector('[data-skeleton-record] [role="alert"]')?.textContent).toContain("network"));
  });

  it("keeps the record while the prose is being written, and can ask again", async () => {
    vi.mocked(getPoints).mockResolvedValue(points({ ...RECORD, stage: "expanding" }));
    await at({ stage: "expanding", skeleton: true });
    await vi.waitFor(() => expect(text()).toContain("The full draft is being written from it."));
    expect(document.querySelector("[data-beside]")).toBeNull();
    expect(menu()[1]).toContain("✓Skeleton, expanding: ○Content, not written");
    document.querySelector<HTMLElement>("[data-ask-again]")!.click();
    await vi.waitFor(() => expect(useAgentStore().draftText).toBe(REQUEST));
    expect(keepSkeleton).toHaveBeenCalledWith(DRAFT, "e".repeat(64));
  });

  it("says the points of the record could not be read", async () => {
    vi.mocked(getPoints).mockRejectedValue(new TypeError("network"));
    await at({ stage: "draft", skeleton: true });
    await vi.waitFor(() => expect(document.querySelector('[data-skeleton-record] [role="alert"]')).not.toBeNull());
  });

  it("waits for the steps, then says the skeleton is not used", async () => {
    await at({}, "skeleton", { steps: "never" });
    await vi.waitFor(() => expect(document.querySelector('[data-step="skeleton"]')?.textContent).toContain("Loading the draft's steps…"));
    unmountAll();
    setUp();
    await at({}, "skeleton", { text: { draft: DRAFT, text: "# Twins\n\nProse.\n", expect: "e".repeat(64) } });
    await vi.waitFor(() => expect(text()).toContain("This draft has no skeleton"));
    expect(document.querySelector("[data-plan-skeleton]")).toBeNull();
    expect(menu()[1]).toContain("–Skeleton, not used");
    expect(getPoints).not.toHaveBeenCalled();
  });

  it("asks for a skeleton first on a draft that holds a title alone, and says a refusal", async () => {
    const { fetcher } = await at({});
    await vi.waitFor(() => expect(document.querySelector("[data-plan-skeleton]")).not.toBeNull());
    const plan = document.querySelector<HTMLElement>("[data-plan-skeleton]")!;
    const asked = vi.spyOn(useConfirmStore(), "open").mockResolvedValue(null);
    const before = calls(fetcher, "steps=true");
    plan.click();
    await settle();
    expect(asked).toHaveBeenCalledWith("/api/draft/dossier/init/skeleton", { draft: DRAFT, genre: "survey" }, { action: "Ask for a skeleton first" });
    asked.mockResolvedValue({ payload: { verb: "x", command: "c", notes: [] }, snapshot: null, gate: null });
    plan.click();
    await vi.waitFor(() => expect(calls(fetcher, "steps=true")).toBe(before + 1));
    asked.mockRejectedValue(new TypeError("network"));
    plan.click();
    await vi.waitFor(() => expect(document.querySelector('[data-no-skeleton] [role="alert"]')?.textContent).toContain("network"));
  });

  it("offers no skeleton to a genre that has none", async () => {
    await at({ genre: "tutorial" });
    await vi.waitFor(() => expect(text()).toContain("This draft has no skeleton"));
    expect(document.querySelector("[data-plan-skeleton]")).toBeNull();
  });

  it("says a planned skeleton is not written, under the strip that hands it over", async () => {
    await at({ stage: "skeleton-planned" }, "skeleton", { text: { draft: DRAFT, text: "# Twins\n\n## One\n", expect: "e".repeat(64), stage: "skeleton-planned" } });
    await vi.waitFor(() => expect(text()).toContain("The skeleton is not written yet"));
    expect(document.querySelector("[data-prep-strip] [data-prep-hand]")).not.toBeNull();
    expect(menu()[1]).toContain("○Skeleton, not written: ○Content, not written");
  });
});
