import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { h, ref } from "vue";

import * as client from "@/api/client";
import { getUncitedCards, refileUncited } from "@/api/uncited";
import { POLL } from "@/cards/runs";
import { useLayoutStore } from "@/stores/layout";
import DraftDocument from "@/workspace/DraftDocument.vue";
import type { Mode } from "@/workspace/modes";

import { mountWithApp, stubResizeObserver } from "./helpers";
import { settle } from "./landing-dom";
import { DRAFT, SAVED } from "./sources-data";
import { button, click, deferred, opened, tearDown, text } from "./sources-dom";
import { BARE, uncited } from "./uncited-data";
import { alert, card, openCard, setUpUncited } from "./uncited-dom";

vi.mock("@/api/sources", () => ({ getSources: vi.fn(), recheckSources: vi.fn(), runSupport: vi.fn(), acceptSources: vi.fn(), unacceptSources: vi.fn() }));
vi.mock("@/api/uncited", () => ({ getUncitedCards: vi.fn(), refileUncited: vi.fn(), searchPassages: vi.fn() }));

const save = () => click(document.querySelector<HTMLElement>("[data-editor-save]")!);
const stale = () => uncited({ report: "stale", fingerprint: SAVED });

async function polls(count: number): Promise<void> {
  await vi.advanceTimersByTimeAsync(POLL * count);
  await settle();
}

describe("a save while the page waits out a re-file an earlier page started", () => {
  beforeEach(async () => {
    setUpUncited();
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    vi.mocked(getUncitedCards).mockImplementation(async () => uncited({ report: "stale", refile_running: true }));
    await opened();
    await openCard(BARE);
    await save();
    await save();
    await polls(2);
  });
  afterEach(tearDown);

  it("re-files once that one has ended, never beside it, so Accept is offered again", async () => {
    expect(refileUncited).not.toHaveBeenCalled();
    const pending = deferred();
    vi.mocked(refileUncited).mockReturnValueOnce(pending.promise);
    vi.mocked(getUncitedCards).mockImplementation(async () => stale());
    await polls(1);
    expect(refileUncited).toHaveBeenCalledTimes(1);
    expect(text(button(card(BARE), "re-checking…"))).toBe("re-checking…");
    await polls(3);
    expect(refileUncited).toHaveBeenCalledTimes(1);
    vi.mocked(getUncitedCards).mockImplementation(async () => uncited({ fingerprint: SAVED }));
    pending.done();
    await settle();
    expect(button(card(BARE), "Accept").disabled).toBe(false);
    expect(refileUncited).toHaveBeenCalledTimes(1);
  });

  it("sends that re-file once when it fails, and offers Retry", async () => {
    vi.mocked(refileUncited).mockRejectedValue(new client.Refusal("no answer"));
    vi.mocked(getUncitedCards).mockImplementation(async () => stale());
    await polls(5);
    expect(refileUncited).toHaveBeenCalledTimes(1);
    expect(text(alert())).toBe("The server is not answering.");
    expect(button(card(BARE), "Retry")).toBeDefined();
  });
});

describe("another page's re-file that ends with the report still stale", () => {
  const running = () => uncited({ report: "stale", refile_running: true });

  beforeEach(() => {
    setUpUncited();
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    vi.mocked(getUncitedCards).mockImplementation(async () => running());
  });
  afterEach(tearDown);

  async function endsStale(): Promise<void> {
    await opened();
    await openCard(BARE);
    await polls(2);
    expect(refileUncited).not.toHaveBeenCalled();
    vi.mocked(getUncitedCards).mockImplementation(async () => uncited({ report: "stale" }));
    await polls(1);
  }

  it("is followed by one of this page's own, never beside another, so Accept is offered", async () => {
    const pending = deferred();
    vi.mocked(refileUncited).mockReturnValueOnce(pending.promise);
    await endsStale();
    expect(text(button(card(BARE), "re-checking…"))).toBe("re-checking…");
    expect(refileUncited).toHaveBeenCalledTimes(1);
    await polls(3);
    expect(refileUncited).toHaveBeenCalledTimes(1);
    vi.mocked(getUncitedCards).mockImplementation(async () => uncited());
    pending.done();
    await settle();
    expect(button(card(BARE), "Accept").disabled).toBe(false);
    expect(refileUncited).toHaveBeenCalledTimes(1);
  });

  it("is re-filed once alone, though the report stays stale", async () => {
    await endsStale();
    await polls(10);
    expect(refileUncited).toHaveBeenCalledTimes(1);
  });

  it("is re-filed once alone when that fails, and offers Retry", async () => {
    vi.mocked(refileUncited).mockRejectedValue(new client.Refusal("no answer"));
    await endsStale();
    await polls(10);
    expect(refileUncited).toHaveBeenCalledTimes(1);
    expect(button(card(BARE), "Retry")).toBeDefined();
  });

  it("is re-filed by no page that shows its cards nowhere", async () => {
    const { wrapper } = await opened();
    await polls(1);
    wrapper.unmount();
    vi.mocked(getUncitedCards).mockImplementation(async () => uncited({ report: "stale" }));
    await polls(3);
    expect(refileUncited).not.toHaveBeenCalled();
  });
});

describe("a stale report first read by Read view with its cards hidden", () => {
  async function editAfterRead() {
    const observer = stubResizeObserver();
    const mode = ref<Mode>("read");
    await mountWithApp({ setup: () => () => h(DraftDocument, { draft: DRAFT, mode: mode.value, onMode: (next: Mode) => (mode.value = next) }) });
    useLayoutStore().setScreen("draft");
    useLayoutStore().setWidth(1440);
    observer.resize(document.querySelector("[data-document]")!.parentElement!, 1200);
    await settle();
    await vi.waitFor(() => expect(document.querySelector("[data-read] p")).not.toBeNull());
    expect(refileUncited).not.toHaveBeenCalled();
    const show = async (next: Mode) => {
      mode.value = next;
      await settle();
      await settle();
    };
    await show("edit");
    await vi.waitFor(() => expect(card(BARE)).not.toBeNull());
    await openCard(BARE);
    return show;
  }

  beforeEach(() => {
    setUpUncited();
    vi.mocked(getUncitedCards).mockImplementation(async () => uncited({ report: "stale" }));
  });
  afterEach(tearDown);

  it("is re-filed once Edit view is shown, and once only while that runs, so Accept is offered", async () => {
    const pending = deferred();
    vi.mocked(refileUncited).mockReturnValueOnce(pending.promise);
    const show = await editAfterRead();
    await show("split");
    await show("edit");
    expect(refileUncited).toHaveBeenCalledTimes(1);
    vi.mocked(getUncitedCards).mockImplementation(async () => uncited());
    pending.done();
    await settle();
    expect(button(card(BARE), "Accept").disabled).toBe(false);
    expect(refileUncited).toHaveBeenCalledTimes(1);
  });

  it("is not re-filed again by itself when that fails, and offers Retry", async () => {
    vi.mocked(refileUncited).mockRejectedValue(new client.Refusal("no answer"));
    await editAfterRead();
    for (let looks = 0; looks < 5; looks++) await settle();
    expect(refileUncited).toHaveBeenCalledTimes(1);
    expect(button(card(BARE), "Retry")).toBeDefined();
  });
});
