import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import { useLayoutStore } from "@/stores/layout";
import { useStepsStore } from "@/stores/steps";

import { answer } from "./corpus-data";
import { DRAFT, stepsAnswer, stepsEntry } from "./steps-data";

beforeEach(() => {
  setActivePinia(createPinia());
  sessionStorage.setItem("chitragupta.token", "t");
  client.adoptToken(window);
});

describe("the steps store", () => {
  it("asks the steps view once per draft at a time, then once more for every ask made while it was asking, and keeps the last answer", async () => {
    const answers: (() => void)[] = [];
    const fetcher = vi.fn(() => new Promise((done) => answers.push(() => void answer(stepsAnswer(stepsEntry({ current: answers.length > 1 ? "review" : "content" }))).then(done))));
    vi.stubGlobal("fetch", fetcher);
    const steps = useStepsStore();
    const first = steps.refresh(DRAFT);
    expect(steps.drafts[DRAFT]?.state).toBe("loading");
    await vi.waitFor(() => expect(fetcher).toHaveBeenCalledTimes(1));
    const later = [steps.refresh(DRAFT), steps.refresh(DRAFT)];
    answers[0]!();
    await first;
    await vi.waitFor(() => expect(fetcher).toHaveBeenCalledTimes(2));
    answers[1]!();
    await Promise.all(later);
    expect(fetcher).toHaveBeenCalledTimes(2);
    expect((fetcher.mock.calls[0] as unknown[])[0]).toBe(`/api/draft/dossier/status?draft=${encodeURIComponent(DRAFT)}&steps=true`);
    expect(steps.drafts[DRAFT]).toEqual({ state: "ready", entry: stepsEntry({ current: "review" }), problem: null });
  });

  it("keeps the earlier steps while it reloads, and says why a load failed", async () => {
    vi.stubGlobal("fetch", vi.fn(() => answer(stepsAnswer())));
    const steps = useStepsStore();
    await steps.refresh(DRAFT);
    vi.stubGlobal("fetch", vi.fn(() => Promise.reject(new TypeError("network"))));
    await steps.refresh(DRAFT);
    expect(steps.drafts[DRAFT]).toMatchObject({ state: "offline", entry: stepsEntry(), problem: null });
    const refusal = { refusal: { reason: "usage", message: "Give a draft path.", exit_code: 2 } };
    vi.stubGlobal("fetch", vi.fn(() => answer(refusal, 400)));
    await steps.refresh("other.md");
    expect(steps.drafts["other.md"]).toEqual({ state: "error", entry: null, problem: "Give a draft path." });
  });
});

describe("the layout's extra room", () => {
  it("yields the rail on the draft screen when the Agent leaves the step too little room", () => {
    const layout = useLayoutStore();
    layout.setScreen("draft");
    layout.setWidth(1280);
    expect(layout.yielded).toBe(false);
    layout.resize("agent", 700);
    expect([layout.tier, layout.yielded]).toEqual(["wide", true]);
  });

  it("folds the rail to its icon form below half its minimum", () => {
    const layout = useLayoutStore();
    layout.setScreen("draft");
    layout.resize("rail", 100);
    expect(layout.collapsed.rail).toBe(true);
    expect(layout.px.rail).toBe(56);
  });
});
