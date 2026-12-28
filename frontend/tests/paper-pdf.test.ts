import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { computed, defineComponent, h, provide, ref } from "vue";

import type { PaperPayload } from "@/api/generated/api/paper";
import type { PaperDocument } from "@/api/generated/draft/paper";
import * as api from "@/api/paperPdf";
import { NO_SECTION, OUTLINE, type Outline } from "@/outline/useOutline";
import PaperPdf from "@/paper/PaperPdf.vue";
import * as asking from "@/composables/useAskAgent";
import { usePaperStore } from "@/stores/paper";
import { useShellStore } from "@/stores/shell";

import { mountWithApp, unmountAll } from "./helpers";
import { FACTORY, outlineStub, OVERVIEW, PAPERS, pickButtons, SECTION, settle, stubPage } from "./paper-dom";

const viewer = vi.hoisted(() => ({ props: {} as Record<string, unknown>, emit: (() => undefined) as (name: string, value: unknown) => void }));

vi.mock("@/outputs/PdfView.vue", () => ({
  default: defineComponent({
    props: { blob: Blob, start: Number, fitted: Boolean, outline: Object },
    emits: ["chosen", "page"],
    setup: (props, { emit }) => {
      viewer.props = props;
      viewer.emit = emit as never;
      return () => h("div", { "data-pdf-view": "" });
    },
  }),
}));
vi.mock("@/api/paperPdf", () => ({ getAt: vi.fn(), getCited: vi.fn(), getPdf: vi.fn(), getPdfInfo: vi.fn() }));

const CHOSEN = { page: 1, points: [[60, 570]] as [number, number][], words: "mirrors a physical" };
const paper = PAPERS[OVERVIEW]!;

function found(index: number, payload: PaperPayload = paper): PaperDocument {
  return { ...payload, verb: "draft paper", command: "c", version: "1", notes: [], passages: [payload.passages[index]!], selection: "one", focus: index, first: index, box: [1, 4, 3, 2] } as PaperDocument;
}
const missed = (selection: "several" | "none") => ({ ...found(0), selection, passages: [] }) as PaperDocument;

const ask = vi.fn();
const askButton = () => [...document.querySelectorAll<HTMLButtonElement>("button")].find((each) => each.textContent?.trim() === "Ask agent")!;
const greyed = () => [...pickButtons(), askButton()].map((each) => each.getAttribute("aria-disabled"));
const line = () => document.querySelector("[data-pdf-choice]")!.textContent!.trim();

async function pdf(props: Record<string, unknown> = {}, outline: Outline | null = outlineStub()) {
  const payload = ref((props.payload as PaperPayload | undefined) ?? paper);
  await mountWithApp({
    setup: () => {
      if (outline) provide(OUTLINE, outline);
      return () => h(PaperPdf, { citekey: payload.value.citekey, blob: new Blob(), changed: false, start: 1, cited: null, ...props, payload: payload.value });
    },
  });
  await settle();
  return { payload, outline };
}

async function choose(chosen: typeof CHOSEN | null = CHOSEN): Promise<void> {
  viewer.emit("chosen", chosen);
  await settle();
}

beforeEach(() => {
  stubPage();
  vi.spyOn(asking, "useAskAgent").mockReturnValue(ask);
  vi.mocked(api.getAt).mockResolvedValue(found(1));
});
afterEach(() => {
  unmountAll();
  vi.clearAllMocks();
});

describe("Pick and Ask agent over the PDF", () => {
  it("are greyed out until text is chosen, and say so", async () => {
    await pdf();
    expect(greyed()).toEqual(["true", "true"]);
    expect(line()).toBe("Select text in the PDF first");
    askButton().click();
    pickButtons()[0]!.click();
    expect(ask).not.toHaveBeenCalled();
    expect(viewer.props).toMatchObject({ start: 1, fitted: true, outline: null });
  });

  it("act on the whole passage the selection is in", async () => {
    const { outline } = await pdf();
    await choose();
    expect(api.getAt).toHaveBeenCalledWith(OVERVIEW, CHOSEN);
    expect(greyed()).toEqual([null, null]);
    expect(line()).toBe("Matches passage 2 of 3, page 1");
    expect(pickButtons()[0]!.textContent!.trim()).toBe(`Pick → ${SECTION}`);
    pickButtons()[0]!.click();
    expect(outline!.pick).toHaveBeenCalledWith(OVERVIEW, 1, paper.passages[1]!.text);
    askButton().click();
    expect(ask).toHaveBeenCalledWith(paper, 1);
  });

  it.each([
    ["several", "Select text inside one paragraph"],
    ["none", "This text is not in the parsed paper: copy only"],
  ] as const)("stay greyed out when the place holds %s", async (selection, words) => {
    vi.mocked(api.getAt).mockResolvedValue(missed(selection));
    await pdf();
    await choose();
    expect(greyed()).toEqual(["true", "true"]);
    expect(line()).toBe(words);
  });

  it("are greyed out again once the selection is let go", async () => {
    await pdf();
    await choose();
    await choose(null);
    expect(greyed()).toEqual(["true", "true"]);
    expect(line()).toBe("Select text in the PDF first");
  });

  it("say when a page has no text", async () => {
    await pdf();
    viewer.emit("page", { page: 1, text: false });
    await settle();
    expect(line()).toBe("This page has no selectable text");
    viewer.emit("page", { page: 2, text: true });
    await settle();
    expect(line()).toBe("Select text in the PDF first");
  });

  it("look nothing up once the PDF changed", async () => {
    await pdf({ changed: true, cited: 1 });
    await choose();
    expect(api.getAt).not.toHaveBeenCalled();
    expect(api.getCited).not.toHaveBeenCalled();
    expect(line()).toBe("The PDF changed since the last sync: copy only");
  });

  it("say when the look-up failed", async () => {
    vi.mocked(api.getAt).mockRejectedValue(new TypeError("down"));
    await pdf();
    await choose();
    expect(line()).toBe("The passage could not be looked up. Select the text again.");
  });

  it("ignore an answer, or a failure, that a newer selection overtook", async () => {
    const answers: { done: (answer: PaperDocument) => void; fail: (error: Error) => void }[] = [];
    vi.mocked(api.getAt).mockImplementation(() => new Promise((done, fail) => answers.push({ done, fail })));
    await pdf();
    await choose();
    await choose();
    await choose();
    expect(line()).toBe("Finding the passage…");
    answers[2]!.done(found(1));
    await settle();
    answers[0]!.done(found(0));
    answers[1]!.fail(new Error("late"));
    await settle();
    expect(line()).toBe("Matches passage 2 of 3, page 1");
  });

  it("read the paper again, and pick nothing, when the match's text is not this payload's", async () => {
    const answer = found(1);
    vi.mocked(api.getAt).mockResolvedValue({ ...answer, passages: [{ ...answer.passages[0]!, text: "Re-parsed." }] });
    await pdf();
    const retry = vi.spyOn(usePaperStore(), "retry").mockResolvedValue();
    await choose();
    expect(retry).toHaveBeenCalledWith(OVERVIEW);
    expect(greyed()).toEqual(["true", "true"]);
  });

  it("say so when the PDF is found changed while it is open", async () => {
    const changed = ref(false);
    await mountWithApp({ setup: () => () => h(PaperPdf, { citekey: OVERVIEW, payload: paper, blob: new Blob(), start: 1, cited: null, changed: changed.value }) });
    await settle();
    await choose();
    changed.value = true;
    await settle();
    expect(line()).toBe("The PDF changed since the last sync: copy only");
  });

  it("drop the match when the paper is read again", async () => {
    const { payload } = await pdf();
    await choose();
    payload.value = { ...paper };
    await settle();
    expect(greyed()).toEqual(["true", "true"]);
  });
});

describe("Pick over the PDF", () => {
  it("says where the passage went", async () => {
    await pdf();
    await choose();
    useShellStore().picked[`${OVERVIEW}#1`] = "✓ Picked into §2";
    await settle();
    expect(document.querySelector("[data-picked]")!.textContent).toContain("✓ Picked into §2");
  });

  it("is not shown without an outline", async () => {
    await pdf({}, null);
    await choose();
    expect(pickButtons()).toEqual([]);
    expect(askButton().getAttribute("aria-disabled")).toBeNull();
  });

  it("stays greyed out while the outline has a reason of its own", async () => {
    await pdf({}, outlineStub({ why: computed(() => NO_SECTION), section: computed(() => null) }));
    expect(pickButtons()[0]!.textContent!.trim()).toBe("Pick");
    await choose();
    expect(pickButtons()[0]!.getAttribute("aria-disabled")).toBe("true");
    expect(document.body.textContent).toContain(NO_SECTION);
    expect(askButton().getAttribute("aria-disabled")).toBeNull();
  });

  it("refuses a whole page, which Ask agent still takes", async () => {
    vi.mocked(api.getAt).mockResolvedValue(found(1, PAPERS[FACTORY]!));
    await pdf({ payload: PAPERS[FACTORY] });
    await choose();
    expect(pickButtons()[0]!.getAttribute("aria-disabled")).toBe("true");
    expect(document.body.textContent).toContain("A whole page is not quotable");
    expect(askButton().getAttribute("aria-disabled")).toBeNull();
  });
});

describe("the cited passage over the PDF", () => {
  it("is outlined at the place its digest has", async () => {
    vi.mocked(api.getCited).mockResolvedValue(found(1));
    await pdf({ cited: 1 });
    await vi.waitFor(() => expect(viewer.props.outline).toEqual({ page: 1, box: [1, 4, 3, 2] }));
    expect(vi.mocked(api.getCited).mock.calls[0]![1]).toMatch(/^[0-9a-f]{64}$/);
  });

  it.each([
    ["has no box", () => Promise.resolve({ ...found(1), box: null } as PaperDocument)],
    ["is gone", () => Promise.reject(new Error("gone"))],
  ])("is not outlined when it %s", async (_, answer) => {
    vi.mocked(api.getCited).mockImplementation(answer);
    await pdf({ cited: 1 });
    await vi.waitFor(() => expect(api.getCited).toHaveBeenCalled());
    await settle();
    expect(viewer.props.outline).toBeNull();
  });
});
