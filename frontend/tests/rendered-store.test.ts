import { mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import { getRenderedMarkdown } from "@/api/rendered";
import { STALE_MARK } from "@/steps/marks";
import { useRenderedStore } from "@/stores/rendered";
import { markOf, stepOf } from "@/workspace/catalogue";
import StepMenu from "@/workspace/StepMenu.vue";

import { answer } from "./corpus-data";
import { rendered } from "./rendered-data";
import { DRAFT, stepsEntry } from "./steps-data";

beforeEach(() => {
  setActivePinia(createPinia());
  sessionStorage.setItem("chitragupta.token", "t");
  client.adoptToken(window);
});

describe("the render step's mark", () => {
  it("says out of date while an output is older than the draft", () => {
    expect(markOf(stepOf("render")!, stepsEntry(), true)).toEqual(STALE_MARK);
    expect(STALE_MARK).toEqual({ icon: "!", words: "out of date" });
  });

  it("is the steps view's mark otherwise, and no other step takes it", () => {
    expect(markOf(stepOf("render")!, stepsEntry(), false)).toEqual(markOf(stepOf("render")!, stepsEntry()));
    expect(markOf(stepOf("content")!, stepsEntry(), true)).not.toEqual(STALE_MARK);
  });

  it("shows in the step menu only when the outputs are stale", () => {
    const props = { advanced: false, ticked: ["render"], current: "content", entry: stepsEntry() };
    const stale = mount(StepMenu, { props: { ...props, staleRender: true } });
    expect(stale.get('[data-step-id="render"]').text()).toContain("out of date");
    const fresh = mount(StepMenu, { props });
    expect(fresh.get('[data-step-id="render"]').text()).not.toContain("out of date");
  });
});

describe("the rendered store", () => {
  it("asks once per draft at a time, then once more for every ask made while it was asking, and keeps the last answer", async () => {
    const answers: (() => void)[] = [];
    const fetcher = vi.fn(() => new Promise((done) => answers.push(() => void answer(rendered({ stale: answers.length > 1 })).then(done))));
    vi.stubGlobal("fetch", fetcher);
    const store = useRenderedStore();
    const first = store.refresh(DRAFT);
    expect(store.drafts[DRAFT]?.state).toBe("loading");
    await vi.waitFor(() => expect(fetcher).toHaveBeenCalledTimes(1));
    const later = [store.refresh(DRAFT), store.refresh(DRAFT)];
    answers[0]!();
    await first;
    await vi.waitFor(() => expect(fetcher).toHaveBeenCalledTimes(2));
    answers[1]!();
    await Promise.all(later);
    expect(fetcher).toHaveBeenCalledTimes(2);
    expect((fetcher.mock.calls[0] as unknown[])[0]).toBe(`/api/draft/rendered?draft=${encodeURIComponent(DRAFT)}`);
    expect(store.drafts[DRAFT]).toEqual({ state: "ready", files: rendered({ stale: true }), problem: null });
  });

  it("keeps the earlier files when a reload is refused, and says why", async () => {
    vi.stubGlobal("fetch", vi.fn(() => answer(rendered())));
    const store = useRenderedStore();
    await store.refresh(DRAFT);
    const refusal = { refusal: { reason: "usage", message: "No such draft.", exit_code: 2 } };
    vi.stubGlobal("fetch", vi.fn(() => answer(refusal, 404)));
    await store.refresh(DRAFT);
    expect(store.drafts[DRAFT]).toEqual({ state: "error", files: rendered(), problem: "No such draft." });
    vi.stubGlobal("fetch", vi.fn(() => Promise.reject(new TypeError("network"))));
    await store.refresh(DRAFT);
    expect(store.drafts[DRAFT]).toMatchObject({ state: "offline", problem: null });
  });
});

describe("the rendered Markdown", () => {
  it("is asked of its own route", async () => {
    const fetcher = vi.fn(() => answer({ path: "content/rendered/dt-overview/survey.md", text: "# T\n" }));
    vi.stubGlobal("fetch", fetcher);
    expect(await getRenderedMarkdown(DRAFT)).toEqual({ path: "content/rendered/dt-overview/survey.md", text: "# T\n" });
    expect((fetcher.mock.calls[0] as unknown[])[0]).toBe(`/api/draft/rendered/markdown?draft=${encodeURIComponent(DRAFT)}`);
  });
});
