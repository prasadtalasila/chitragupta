import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { getSources, recheckSources } from "@/api/sources";

import { SYNC } from "./corpus-data";
import { settle } from "./landing-dom";
import { by, SAVED, sources, spanOf, TEXT } from "./sources-data";
import { button, click, deferred, disk, open, opened, reopened, row, setUp, shown, tearDown, view } from "./sources-dom";

vi.mock("@/api/sources", () => ({
  getSources: vi.fn(),
  recheckSources: vi.fn(),
  runSupport: vi.fn(),
  acceptSources: vi.fn(async () => ({ verb: "review agenda" })),
  unacceptSources: vi.fn(async () => ({ verb: "review agenda" })),
}));

const ELSEWHERE = "b".repeat(64);
const REWRITTEN = TEXT.replace("A twin keeps", "Added elsewhere here. A twin keeps");
const STEP = `A twin keeps its state in step with the asset [@${SYNC}].`;
const rewritten = () => sources({ fingerprint: ELSEWHERE, cards: by(SYNC, { span: spanOf(STEP, REWRITTEN) }) });
const states = () => new Set(shown().map((one) => row(one.split(" ")[0]!).getAttribute("data-state")));
const selection = () => view().state.sliceDoc(view().state.selection.main.from, view().state.selection.main.to);

describe("Source cards for a draft rewritten elsewhere", () => {
  beforeEach(setUp);
  afterEach(tearDown);

  it("reads every card as edited while the editor holds other text than the cards were read from", async () => {
    await opened();
    vi.mocked(getSources).mockImplementation(async () => rewritten());
    Object.assign(disk, { stale: true, text: REWRITTEN, expect: ELSEWHERE });
    window.dispatchEvent(new Event("focus"));
    await settle();
    expect(states()).toEqual(new Set(["edited"]));
  });

  it("places the cards on the new text once the editor holds it", async () => {
    vi.mocked(getSources).mockImplementation(async () => rewritten());
    Object.assign(disk, { text: REWRITTEN, expect: ELSEWHERE });
    const { wrapper, pinia, router } = await opened();
    wrapper.unmount();
    const again = await reopened(pinia, router);
    expect(row(SYNC).getAttribute("data-state")).toBe("weak");
    await click(button(await open(SYNC), "Rephrase"));
    expect(selection()).toBe(STEP);
    again.unmount();
  });

  it("does not place cards read after a save before the save's own answer arrives", async () => {
    const saving = deferred();
    const fetcher = vi.mocked(fetch);
    const answered = fetcher.getMockImplementation()!;
    fetcher.mockImplementation((async (path: string, init?: RequestInit) => {
      if (path === "/api/draft/text" && init?.method === "POST") await saving.promise;
      return answered(path, init);
    }) as typeof fetch);
    await opened();
    vi.mocked(recheckSources).mockReturnValue(new Promise(() => undefined));
    vi.mocked(getSources).mockImplementation(async () => sources({ fingerprint: SAVED }));
    document.querySelector<HTMLElement>("[data-editor-save]")!.click();
    Object.assign(disk, { stale: true });
    window.dispatchEvent(new Event("focus"));
    await settle();
    expect(states()).toEqual(new Set(["edited"]));
  });
});
