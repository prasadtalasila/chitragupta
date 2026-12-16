import { flushPromises } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { h, type Ref, ref } from "vue";

import { getSources } from "@/api/sources";
import ReadCards, { type ReadText } from "@/cards/ReadCards.vue";
import MarkdownRead from "@/document/MarkdownRead.vue";
import TexRead from "@/document/TexRead.vue";

import { withToken } from "./agent-server";
import { answer, ledgerAnswer } from "./corpus-data";
import { mountWithApp, unmountAll } from "./helpers";
import { settle } from "./landing-dom";
import { DRAFT, OPENED, sources } from "./sources-data";

vi.mock("@/api/sources", () => ({ getSources: vi.fn(), recheckSources: vi.fn(), runSupport: vi.fn(), acceptSources: vi.fn(), unacceptSources: vi.fn() }));

const RECT = { x: 0, y: 0, left: 0, right: 0, bottom: 0, width: 0, height: 0, toJSON: () => ({}) };
const MARKDOWN = ["", "", "Opening words.", "", "- one", "- two", "  goes on", "", "Closing words."].join("\n");
const TEX = ["\\section{Twins}", "", "A twin \\citep{sample_dt_sync_2023}.", "", "More."].join("\n");

beforeEach(() => {
  withToken();
  vi.stubGlobal("fetch", vi.fn((path: string) => (path.startsWith("/api/corpus/") ? answer(ledgerAnswer(path)) : new Promise(() => undefined))));
  vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockImplementation(function (this: HTMLElement) {
    return { ...RECT, top: Number(this.dataset.line ?? 0) * 10 } as DOMRect;
  });
});
afterEach(() => {
  unmountAll();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("where Read view places a line", () => {
  it("is the top of the deepest rendered block starting at or before it, and the text's top before any block", async () => {
    const exposed = ref<InstanceType<typeof MarkdownRead> | null>(null);
    await mountWithApp({ setup: () => () => h(MarkdownRead, { draft: DRAFT, text: MARKDOWN, unknown: [], ref: exposed }) });
    await settle();
    const reader = exposed.value!;
    expect(reader.topAt(1)).toBe(0);
    expect(reader.topAt(3)).toBe(30);
    expect(reader.topAt(4)).toBe(30);
    expect(reader.topAt(7)).toBe(60);
    expect(reader.topAt(9)).toBe(90);
    expect(reader.scroller()).toBe(document.querySelector("[data-read]"));
  });

  it("is the source line's own top in a TeX draft, clamped to the text", async () => {
    const exposed = ref<InstanceType<typeof TexRead> | null>(null);
    await mountWithApp({ setup: () => () => h(TexRead, { text: TEX, unknown: [], ref: exposed }) });
    await settle();
    const reader = exposed.value!;
    expect(reader.topAt(0)).toBe(reader.topAt(1));
    expect(reader.topAt(3)).toBeGreaterThan(reader.topAt(1));
    expect(reader.topAt(99)).toBe(reader.topAt(5));
    expect(reader.scroller()).toBe(document.querySelector(".cm-scroller"));
  });
});

async function mounted(reader: Ref<ReadText | null>, shown = ref(true)) {
  vi.mocked(getSources).mockImplementation(async () => sources());
  await mountWithApp({ setup: () => () => (shown.value ? h(ReadCards, { draft: DRAFT, expect: OPENED, reader: reader.value, enabled: true }) : null) });
  await settle();
  return shown;
}

async function grown(host: HTMLElement): Promise<void> {
  host.append(document.createElement("p"));
  await flushPromises();
  host.dispatchEvent(new Event("load"));
}

describe("Read view's cards as the text moves", () => {
  it("places the cards again after the text redraws or a figure loads", async () => {
    const frames = vi.spyOn(window, "requestAnimationFrame");
    const host = document.createElement("div");
    const topAt = vi.fn(() => 0);
    const reader = ref<ReadText | null>(null);
    await mounted(reader);
    reader.value = { topAt, scroller: () => host };
    await settle();
    topAt.mockClear();
    frames.mockClear();
    await grown(host);
    expect(frames).toHaveBeenCalledTimes(2);
    await settle();
    expect(topAt).toHaveBeenCalled();
  });

  it("stops watching the text once it is gone, and the cards with it", async () => {
    const frames = vi.spyOn(window, "requestAnimationFrame");
    const host = document.createElement("div");
    const reader = ref<ReadText | null>({ topAt: () => 0, scroller: () => host });
    const shown = await mounted(reader);
    reader.value = null;
    await settle();
    frames.mockClear();
    await grown(host);
    expect(frames).not.toHaveBeenCalled();
    shown.value = false;
    await settle();
    expect(document.querySelector("[data-read]")).toBeNull();
  });
});
