import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { getPoints } from "@/api/skeleton";
import { bufferKey, buffers } from "@/editor/buffers";
import OutlineSplit from "@/outline/OutlineSplit.vue";
import { useConfirmStore } from "@/stores/confirm";
import { useHoldsStore } from "@/stores/holds";
import { useLandingStore } from "@/stores/landing";

import { answer } from "./corpus-data";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { settle } from "./landing-dom";
import { FIRST, outlinePayload, outlineServer, SECOND, SURVEY, targetsOf } from "./outline-data";
import { withToken } from "./agent-server";
import { points } from "./skeleton-data";
import { reasonOf } from "./reasons-dom";

vi.mock("@/api/skeleton", async (original) => ({ ...(await original<typeof import("@/api/skeleton")>()), getPoints: vi.fn() }));

const TEXT = "# Survey\n\n## 1. Introduction\n\n## 2. Keeping the twin honest\n";
const MISMATCH = { outline: SECOND, draft: "2. Keeping the twin honest", line: 5, reason: "position" as const };
const DONE = { payload: { verb: "x", command: "c", notes: [] }, snapshot: null, gate: null };
const differs = () => document.querySelector<HTMLElement>("[data-heading-differs]")!;
const press = async (selector: string) => {
  document.querySelector<HTMLElement>(selector)!.click();
  await settle();
};

function serve(draftText: () => Promise<unknown> = () => answer({ draft: SURVEY, text: TEXT, expect: "e".repeat(64) }), sections: object[] = []) {
  const fetcher = outlineServer({ outline: () => answer(outlinePayload()) });
  const before = fetcher.getMockImplementation()!;
  fetcher.mockImplementation((path, init) => {
    if (path.startsWith("/api/draft/text?")) return draftText() as never;
    if (path.startsWith("/api/draft/dossier/pick-targets") && sections.length) {
      const found = targetsOf(SURVEY, false);
      return answer({ ...found, targets: { ...found.targets, sections } }) as never;
    }
    return before(path, init);
  });
  return fetcher;
}

async function outline(fields: Parameters<typeof points>[0] = {}) {
  vi.mocked(getPoints).mockResolvedValue(points({ draft: SURVEY, stage: null, heading_mismatches: [MISMATCH], ...fields }));
  const changed = vi.fn();
  const mounted = await mountWithApp(OutlineSplit, { draft: SURVEY, entry: null, onChanged: changed });
  await vi.waitFor(() => expect(differs()).not.toBeNull());
  return { ...mounted, changed };
}

beforeEach(() => {
  stubResizeObserver();
  withToken();
  localStorage.clear();
});
afterEach(() => {
  unmountAll();
  buffers.clear();
});

describe("a heading that differs from the draft", () => {
  it("is said under its section, the words that differ in bold, with what is cut off", async () => {
    serve();
    await outline();
    expect(differs().closest("[data-outline-section]")!.textContent).toContain(SECOND);
    expect([...differs().querySelectorAll("[data-heading-of] strong")].map((one) => one.textContent)).toEqual(["true", "honest"]);
    expect(differs().querySelector('[data-heading-of="Outline"]')!.textContent).toBe(`Outline: ${SECOND}`);
    expect(differs().textContent).toContain("Its 1 pick is matched by heading, so it is cut off until the two agree.");
  });

  it("marks only the words between what the two begin and end with", async () => {
    const heading = "2. Keeping every twin true";
    serve();
    await outline({ heading_mismatches: [{ ...MISMATCH, outline: SECOND, draft: heading }] });
    expect([...differs().querySelectorAll("[data-heading-of]")].map((one) => [one.querySelector("strong")!.textContent, one.textContent])).toEqual([
      ["the", `Outline: ${SECOND}`],
      ["every", `Draft: ${heading}`],
    ]);
  });

  it("counts queries and picks, and says nothing is cut off where there are none", async () => {
    const [first] = outlinePayload().sections;
    serve();
    const bare = { ...first, heading: SECOND, picks: [], queries: ["one"] };
    outlineServer({ outline: () => answer(outlinePayload({ sections: [first, bare, { ...bare, heading: "Bare", queries: [] }] })) });
    await outline({ heading_mismatches: [{ ...MISMATCH, outline: FIRST }, MISMATCH, { ...MISMATCH, outline: "Bare", draft: "Bare text" }] });
    await vi.waitFor(() => expect(document.querySelectorAll("[data-heading-differs]")).toHaveLength(3));
    const said = [...document.querySelectorAll("[data-heading-differs]")].map((one) => /Its .*? agree\./.exec(one.textContent!)?.[0]);
    expect(said).toEqual(["Its 2 queries and 1 pick are matched by heading, so they are cut off until the two agree.", "Its 1 query is matched by heading, so it is cut off until the two agree.", undefined]);
  });

  it("takes the draft's heading through its confirmation, and reads everything again", async () => {
    const fetcher = serve();
    const { changed } = await outline();
    const asked = vi.spyOn(useConfirmStore(), "open").mockResolvedValue(null);
    await press("[data-use-drafts]");
    expect(asked).toHaveBeenCalledWith("/api/draft/dossier/rename-heading/apply", { draft: SURVEY, old: SECOND, new: MISMATCH.draft }, { action: "Use the draft's heading", open: false });
    expect(changed).not.toHaveBeenCalled();
    asked.mockResolvedValue(DONE);
    const reads = () => fetcher.mock.calls.filter(([path]) => path.startsWith("/api/draft/dossier/outline")).length;
    const before = reads();
    vi.mocked(getPoints).mockResolvedValue(points({ draft: SURVEY, heading_mismatches: [] }));
    await press("[data-use-drafts]");
    await vi.waitFor(() => expect(differs()).toBeNull());
    expect([reads(), changed.mock.calls.length]).toEqual([before + 1, 1]);
  });

  it("says why the rename was refused", async () => {
    serve();
    await outline();
    vi.spyOn(useConfirmStore(), "open").mockRejectedValue(new TypeError("network"));
    await press("[data-use-drafts]");
    await vi.waitFor(() => expect(differs().querySelector('[role="alert"]')?.textContent).toContain("network"));
  });

  it("puts the outline's heading into the draft's open text, unsaved, and opens it", async () => {
    serve();
    const { router } = await outline();
    await press("[data-use-outlines]");
    await vi.waitFor(() => expect(router.currentRoute.value.query).toMatchObject({ step: "content", mode: "edit" }));
    expect(buffers.get(bufferKey(SURVEY))).toEqual({ text: TEXT.replace("honest", "true"), expect: "e".repeat(64) });
  });

  it("leaves the draft's own text alone while the agent holds it, and still takes the draft's heading", async () => {
    serve();
    const { router } = await outline();
    useHoldsStore().elsewhere[SURVEY] = true;
    await settle();
    expect(differs().querySelector("[data-heading-waits]")!.textContent).toBe("The agent is writing this draft. Take it back to edit it.");
    expect(["[data-use-drafts]", "[data-use-outlines]"].map((one) => document.querySelector<HTMLButtonElement>(one)!.disabled)).toEqual([false, true]);
    await press("[data-use-outlines]");
    expect([router.currentRoute.value.query.mode, buffers.size]).toEqual([undefined, 0]);
  });

  it("changes the unsaved text it finds, and opens a skeleton in its own step", async () => {
    const fetcher = serve();
    buffers.set(bufferKey(SURVEY), { text: `New.\n${TEXT}`, expect: "mine" });
    const { router } = await outline({ stage: "skeleton" });
    await press("[data-use-outlines]");
    await vi.waitFor(() => expect(router.currentRoute.value.query.step).toBe("skeleton"));
    expect(buffers.get(bufferKey(SURVEY))).toEqual({ text: `New.\n${TEXT.replace("honest", "true")}`, expect: "mine" });
    expect(fetcher.mock.calls.some(([path]) => path.startsWith("/api/draft/text?"))).toBe(false);
  });

  it("changes nothing when the text no longer has the heading, or cannot be read", async () => {
    serve(() => answer({ draft: SURVEY, text: "# Survey\n", expect: "e".repeat(64) }));
    await outline();
    await press("[data-use-outlines]");
    await vi.waitFor(() => expect(differs().querySelector('[role="alert"]')?.textContent).toBe(`The draft's open text has no heading “${MISMATCH.draft}”.`));
    unmountAll();
    serve(() => Promise.reject(new TypeError("network")));
    await outline();
    await press("[data-use-outlines]");
    await vi.waitFor(() => expect(differs().querySelector('[role="alert"]')?.textContent).toContain("The server is not answering."));
    expect(buffers.size).toBe(0);
  });

  it("waits while the outline has unsaved edits", async () => {
    serve();
    buffers.set(bufferKey(SURVEY, "outline.md"), { text: "x", expect: "e" });
    await outline();
    expect(differs().textContent).toContain("Save or discard the outline first.");
    expect([...differs().querySelectorAll<HTMLButtonElement>("button:disabled")]).toHaveLength(2);
  });

  it("is folded once both are left, and can be opened again", async () => {
    serve();
    await outline();
    await press("[data-leave-both]");
    expect(differs()).toBeNull();
    await press("[data-heading-left]");
    expect(differs()).not.toBeNull();
  });
});

describe("a draft with no outline", () => {
  async function absent(sections: object[]) {
    const fetcher = serve(undefined, sections);
    const changed = vi.fn();
    await mountWithApp(OutlineSplit, { draft: SURVEY, entry: null, onChanged: changed });
    await vi.waitFor(() => expect(document.querySelector("[data-outline-absent]")).not.toBeNull());
    return { fetcher, changed };
  }
  const HEADINGS = [{ number: 1, heading: "One", picks: 0, in_outline: false, in_draft: true }, { number: 2, heading: "Two", picks: 0, in_outline: false, in_draft: true }];

  it("starts from the draft's headings, saying how many, and shows the outline it wrote", async () => {
    const { changed } = await absent(HEADINGS);
    expect(document.querySelector("[data-outline-absent]")!.textContent).toContain("Copies 2 headings from the draft into outline.md. The draft does not change.");
    const asked = vi.spyOn(useConfirmStore(), "open").mockResolvedValue(null);
    await press("[data-from-headings]");
    expect(asked).toHaveBeenCalledWith("/api/draft/dossier/skeleton", { draft: SURVEY }, { action: "Start from the draft's headings", open: false });
    expect(changed).not.toHaveBeenCalled();
    asked.mockResolvedValue(DONE);
    await press("[data-from-headings]");
    await vi.waitFor(() => expect(changed).toHaveBeenCalledTimes(1));
  });

  it("starts empty with the draft's genre, and says a refusal", async () => {
    await absent(HEADINGS);
    const asked = vi.spyOn(useConfirmStore(), "open").mockRejectedValue(new TypeError("network"));
    await press("[data-start-empty]");
    await vi.waitFor(() => expect(asked).toHaveBeenCalledWith("/api/draft/dossier/init/outline", { draft: SURVEY, genre: "survey" }, { action: "Start empty", open: false }));
    await vi.waitFor(() => expect(document.querySelector('[data-outline-absent] [role="alert"]')?.textContent).toContain("network"));
  });

  it("names no genre for a draft the list does not name", async () => {
    await absent(HEADINGS);
    const asked = vi.spyOn(useConfirmStore(), "open").mockResolvedValue(null);
    vi.spyOn(useLandingStore(), "lookup").mockImplementation(async (find) => find([]));
    await press("[data-start-empty]");
    await vi.waitFor(() => expect(asked.mock.calls[0]![1]).toEqual({ draft: SURVEY, genre: null }));
  });

  it("offers no headings where the draft has none", async () => {
    outlineServer({ exists: false });
    await mountWithApp(OutlineSplit, { draft: SURVEY, entry: null });
    await vi.waitFor(() => expect(document.querySelector("[data-outline-absent]")?.textContent).toContain("The draft has no headings to start from yet."));
    expect(document.querySelector<HTMLButtonElement>("[data-from-headings]")!.disabled).toBe(true);
    expect(reasonOf(document.querySelector("[data-from-headings]")!)).toBe("The draft has no headings to start from yet.");
  });
});
