import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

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

async function submit(): Promise<void> {
  await vi.waitFor(() => expect(document.querySelector("[data-run-form] form button[type=submit]")).not.toBeNull());
  (document.querySelector("[data-run-form] form button[type=submit]") as HTMLButtonElement).click();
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
    (document.querySelector("[data-rerender]") as HTMLButtonElement).click();
    await vi.waitFor(() => expect(document.querySelector("[data-render-form] form button[type=submit]")).not.toBeNull());
    (document.querySelector("[data-render-form] form button[type=submit]") as HTMLButtonElement).click();
    await vi.waitFor(() => expect(document.querySelectorAll('[data-pill][data-state="done"]')).toHaveLength(4));
    const bodies = fetcher.mock.calls.filter(([path]) => path === "/api/draft/render").map((call) => JSON.parse(String((call as unknown as [string, RequestInit])[1].body)));
    expect(bodies.map((body) => body.output_format)).toEqual(["md", "tex", "pdf", "docx"]);
    expect(bodies[0]).toEqual({ input_path: DRAFT, output_format: "md" });
    await vi.waitFor(() => expect(calls(fetcher, "steps=true")).toBe(before + 1));
    expect(useConsoleStore().last!.text).toContain("Format: pdf");
    expectNoNumberedReference();
  });

  it("writes the reviewer copy and the evidence sidecar, listing what each wrote", async () => {
    await stepsAt(observer, 1440, {}, "?step=reviewer-copy");
    await submit();
    await vi.waitFor(() => expect(document.querySelector('[aria-label="Download survey.diff.pdf"]')).not.toBeNull());
    unmountAll();
    observer = stubLanding();
    await stepsAt(observer, 1440, {}, "?step=evidence-sidecar");
    await submit();
    await vi.waitFor(() => expect(document.querySelector('[aria-label="Download survey.evidence.md"]')).not.toBeNull());
    expect(document.querySelector('[aria-label="Open survey.evidence.md"]')).toBeNull();
    await vi.waitFor(() => expect(document.querySelector("[data-run-file]")?.getAttribute("aria-label")).toBe("survey.evidence.md"));
  });

  it("says each format's refusal on its pill", async () => {
    const refused = { refusal: { reason: "tool_missing", message: "'pandoc' is not on PATH.", exit_code: 1 } };
    await stepsAt(observer, 1440, { writes: { "/api/draft/render": { status: 503, body: refused } } }, "?step=render");
    await vi.waitFor(() => expect(document.querySelector("[data-rerender]")).not.toBeNull());
    (document.querySelector("[data-rerender]") as HTMLButtonElement).click();
    await vi.waitFor(() => expect(document.querySelector("[data-render-form] form button[type=submit]")).not.toBeNull());
    (document.querySelector("[data-render-form] form button[type=submit]") as HTMLButtonElement).click();
    await vi.waitFor(() => expect(document.querySelectorAll('[data-pill][data-state="failed"]')).toHaveLength(4));
    expect(document.querySelector('[data-pill="pdf"]')?.textContent).toContain("'pandoc' is not on PATH.");
    expect(useConsoleStore().last!.failed).toBe(true);
  });
});
