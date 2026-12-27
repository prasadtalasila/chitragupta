import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import RunsView from "@/runs/RunsView.vue";
import { useConsoleStore } from "@/stores/console";

import { stubResizeObserver, unmountAll } from "./helpers";
import { expectNoNumberedReference, stubLanding } from "./landing-dom";
import { DRAFT, renderedAnswer } from "./steps-data";
import { calls, stepsAt } from "./steps-dom";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
});

afterEach(unmountAll);

async function press(selector: string): Promise<void> {
  await vi.waitFor(() => expect(document.querySelector(selector)).not.toBeNull());
  (document.querySelector(selector) as HTMLButtonElement).click();
}

describe("the output steps' writes", () => {
  it("opens Render on its files and status, and Re-render renders every format, logging each and reading the steps again", async () => {
    const { fetcher } = await stepsAt(observer, 1440, { rendered: renderedAnswer(true) }, "?step=render");
    expect(document.querySelector("[data-step-view]")?.getAttribute("data-step-view")).toBe("render");
    await vi.waitFor(() => expect(document.querySelector("[data-render-status]")?.textContent).toContain("Draft changed since last render."));
    expect(document.querySelector('nav[aria-label="Draft steps"] [data-step-id="render"]')?.textContent).toContain("out of date");
    expect(document.querySelector('[aria-label="Download survey.pdf"]')).not.toBeNull();
    expect(document.querySelector('[data-card="tex"]')?.textContent).toContain("not rendered yet");
    const before = calls(fetcher, "steps=true");
    await press("[data-rerender]");
    await press('[data-choice="defaults"]');
    await vi.waitFor(() => expect(calls(fetcher, "/api/draft/render") - calls(fetcher, "/api/draft/rendered")).toBe(4));
    const bodies = fetcher.mock.calls.filter(([path]) => path === "/api/draft/render").map((call) => JSON.parse(String((call as unknown as [string, RequestInit])[1].body)));
    expect(bodies.map((body) => body.output_format)).toEqual(["md", "tex", "pdf", "docx"]);
    expect(bodies[0]).toEqual({ input_path: DRAFT, output_format: "md" });
    await vi.waitFor(() => expect(calls(fetcher, "steps=true")).toBe(before + 1));
    expect(useConsoleStore().last!.text).toContain("Format: pdf");
    expectNoNumberedReference();
  });

  it("opens Render from the evidence step's old link, where the file is made", async () => {
    await stepsAt(observer, 1440, { rendered: renderedAnswer() }, "?step=evidence-sidecar");
    expect(document.querySelector("[data-step-view]")?.getAttribute("data-step")).toBe("render");
    await press("[data-evidence-make]");
    await press('[data-choice="md"]');
    await vi.waitFor(() => expect(useConsoleStore().last?.text).toContain("survey.evidence.md"));
    expect(useConsoleStore().last!.failed).toBe(false);
  });

  it("reads the steps again after a write of a step that is a row of commands", async () => {
    const { wrapper, fetcher } = await stepsAt(observer, 1440, {}, "?step=figures");
    const before = calls(fetcher, "steps=true");
    wrapper.findComponent(RunsView).vm.$emit("wrote");
    await vi.waitFor(() => expect(calls(fetcher, "steps=true")).toBe(before + 1));
  });

  it("says each format's refusal on the page", async () => {
    const refused = { refusal: { reason: "tool_missing", message: "'pandoc' is not on PATH.", exit_code: 1 } };
    await stepsAt(observer, 1440, { writes: { "/api/draft/render": { status: 503, body: refused } } }, "?step=render");
    await vi.waitFor(() => expect(document.querySelector("[data-rerender]")).not.toBeNull());
    await press("[data-rerender]");
    await press('[data-choice="defaults"]');
    await vi.waitFor(() => expect(document.querySelectorAll('[data-failed-format]')).toHaveLength(4));
    expect(document.querySelector('[data-failed-format="pdf"]')?.textContent).toContain("'pandoc' is not on PATH.");
    expect(useConsoleStore().last!.failed).toBe(true);
  });
});
