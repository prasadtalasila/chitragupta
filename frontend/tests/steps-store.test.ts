import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";

import ResultSheet from "@/actions/ResultSheet.vue";
import { useReads } from "@/actions/useReads";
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
  it("asks the steps view once per draft at a time, and keeps what it said", async () => {
    const fetcher = vi.fn((path: string) => answer(stepsAnswer(), path ? 200 : 500));
    vi.stubGlobal("fetch", fetcher);
    const steps = useStepsStore();
    const both = [steps.refresh(DRAFT), steps.refresh(DRAFT)];
    expect(steps.drafts[DRAFT]?.state).toBe("loading");
    await Promise.all(both);
    expect(fetcher).toHaveBeenCalledTimes(1);
    expect(fetcher.mock.calls[0]![0]).toBe(`/api/draft/dossier/status?draft=${encodeURIComponent(DRAFT)}&steps=true`);
    expect(steps.drafts[DRAFT]).toEqual({ state: "ready", entry: stepsEntry(), problem: null });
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

describe("useReads", () => {
  it("runs one read per action at a time and opens its result", async () => {
    const reads = useReads();
    let finish: (lines: string[]) => void = () => undefined;
    const fetch = vi.fn(() => new Promise<string[]>((done) => (finish = done)));
    const first = reads.read("gate", "Gate", fetch);
    expect(reads.read("gate", "Gate", fetch)).toBe(first);
    expect(reads.busy.gate).toBe(true);
    finish(["OK"]);
    await first;
    expect(fetch).toHaveBeenCalledTimes(1);
    expect([reads.busy.gate, reads.open.value, reads.result.value]).toEqual([false, true, { title: "Gate", lines: ["OK"], problem: null }]);
  });

  it("shows a refusal's words, or that the server is not answering", async () => {
    const reads = useReads();
    const refusal = new client.Refusal("not_found", "", { reason: "not_found", message: "No outline.md.", exit_code: 1 });
    await reads.read("spec-status", "Spec status", () => Promise.reject(refusal));
    expect(reads.result.value?.problem).toBe("No outline.md.");
    await reads.read("gate", "Gate", () => Promise.reject(new client.Refusal("no answer")));
    expect(reads.result.value?.problem).toBe("The server is not answering.");
  });
});

describe("the result sheet", () => {
  it("says a refusal, or the lines, and nothing before a result", async () => {
    const wrapper = mount(ResultSheet, { props: { open: true, result: null }, attachTo: document.body });
    await flushPromises();
    expect(document.querySelector('[role="dialog"] li')).toBeNull();
    await wrapper.setProps({ result: { title: "Gate", lines: [], problem: "No ledger." } });
    expect(document.querySelector('[role="dialog"] [role="alert"]')?.textContent).toBe("No ledger.");
    await wrapper.setProps({ result: { title: "Gate", lines: ["OK"], problem: null } });
    expect(document.querySelector('[role="dialog"] li')?.textContent).toBe("OK");
    wrapper.unmount();
  });
});
