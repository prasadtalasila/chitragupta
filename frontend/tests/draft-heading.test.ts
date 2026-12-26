import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useStepsStore } from "@/stores/steps";

import { type stubResizeObserver, unmountAll } from "./helpers";
import { settle, stubLanding } from "./landing-dom";
import { DRAFT, stepsEntry } from "./steps-data";
import { stepsAt } from "./steps-dom";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
});

afterEach(unmountAll);

function heading(): HTMLElement {
  return document.querySelector('[data-pane="step"] [data-screen-heading]') as HTMLElement;
}

describe("the heading above a draft", () => {
  it.each([
    ["a titled draft", {}, "", true, "Twins at a glance"],
    ["a draft named by its file", { title: "survey" }, "", false, "survey"],
    ["a skeleton", { stage: "skeleton" }, "", false, "Twins at a glance"],
    ["another step", {}, "?step=scope", false, "Scope · Twins at a glance"],
  ] as const)("on %s", async (_name, fields, query, hidden, words) => {
    await stepsAt(observer, 1440, {}, query);
    useStepsStore().drafts[DRAFT] = { state: "ready", entry: stepsEntry(fields), problem: null };
    await settle();
    expect(heading().textContent).toBe(words);
    expect(heading().classList.contains("sr-only")).toBe(hidden);
  });

  it("stays hidden while the steps load", async () => {
    await stepsAt(observer);
    delete useStepsStore().drafts[DRAFT];
    await settle();
    expect(heading().classList.contains("sr-only")).toBe(true);
  });

  it("still takes focus when the draft is opened from Home", async () => {
    const { router } = await stepsAt(observer);
    const at = router.currentRoute.value.fullPath;
    await router.push("/");
    await settle();
    await router.push(at);
    await vi.waitFor(() => expect(document.activeElement).toBe(heading()));
  });
});
