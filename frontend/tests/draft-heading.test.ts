import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useStepsStore } from "@/stores/steps";

import { type stubResizeObserver, unmountAll } from "./helpers";
import { answer } from "./corpus-data";
import { settle, stubLanding } from "./landing-dom";
import { pageAt } from "./pages-dom";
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

// `null`: the text cannot be read.
async function opened(text: object | Promise<unknown> | null): Promise<void> {
  await pageAt(observer, "step=content", { "/api/draft/text?": () => (text instanceof Promise ? text : text ? answer(text) : answer({ detail: "boom" }, 500)) });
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

  it("stays hidden until the draft's text or its steps name it", async () => {
    await opened(new Promise(() => undefined));
    delete useStepsStore().drafts[DRAFT];
    await settle();
    expect(heading().classList.contains("sr-only")).toBe(true);
  });

  it.each([
    ["its own title", { title: "Twins at a glance" }, true, "Twins at a glance"],
    ["none, so its file's name", {}, false, "survey"],
  ] as const)("is settled by the text while the steps load: %s", async (_name, title, hidden, words) => {
    await opened({ draft: DRAFT, text: "Twins.\n", expect: "e".repeat(64), ...title });
    delete useStepsStore().drafts[DRAFT];
    await settle();
    expect([heading().textContent, heading().classList.contains("sr-only")]).toEqual([words, hidden]);
  });

  it.each(["error", "offline"] as const)("names the draft's file when neither its text nor its steps could load: %s", async (state) => {
    await opened(null);
    useStepsStore().drafts[DRAFT] = { state, entry: null, problem: null };
    await settle();
    expect(heading().classList.contains("sr-only")).toBe(false);
    expect(heading().textContent).toBe(DRAFT);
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
