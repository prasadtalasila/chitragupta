import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useConsoleStore } from "@/stores/console";

import { stubResizeObserver, unmountAll } from "./helpers";
import { expectNoNumberedReference, stubLanding } from "./landing-dom";
import { DRAFT } from "./steps-data";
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
  it("renders with no confirmation, offering the PDF to open or download and reading the steps again", async () => {
    const { fetcher } = await stepsAt(observer, 1440, {}, "?step=render");
    expect(document.querySelector("[data-step-view]")?.getAttribute("data-step-view")).toBe("outputs");
    const before = calls(fetcher, "steps=true");
    await submit();
    await vi.waitFor(() => expect(document.querySelector('[aria-label="Download survey.pdf"]')).not.toBeNull());
    expect(document.querySelector('[aria-label="Open survey.pdf"]')).not.toBeNull();
    expect(document.querySelector("[data-run-file]")).toBeNull();
    const [, init] = fetcher.mock.calls.find(([path]) => path === "/api/draft/render")! as unknown as [string, RequestInit];
    expect(JSON.parse(String(init.body))).toEqual({ input_path: DRAFT, output_format: "pdf" });
    expect(calls(fetcher, "steps=true")).toBe(before + 1);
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

  it("says a write's refusal in the pane, with no file", async () => {
    const refused = { refusal: { reason: "tool_missing", message: "'pandoc' is not on PATH.", exit_code: 1 } };
    await stepsAt(observer, 1440, { writes: { "/api/draft/render": { status: 503, body: refused } } }, "?step=render");
    await submit();
    await vi.waitFor(() => expect(document.querySelector('[data-step-view] [role="alert"]')?.textContent).toContain("'pandoc' is not on PATH."));
    expect(document.querySelector('[aria-label="Files written"]')).toBeNull();
    expect(useConsoleStore().last!.failed).toBe(true);
  });
});
