import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useConsoleStore } from "@/stores/console";

import { stubResizeObserver, unmountAll } from "./helpers";
import { button, expectNoNumberedReference, stubLanding } from "./landing-dom";
import { DRAFT, stepsAnswer, stepsEntry } from "./steps-data";
import { calls, stepsAt } from "./steps-dom";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
});

afterEach(unmountAll);

function sheet(): Element {
  return [...document.querySelectorAll('[role="dialog"]')].at(-1)!;
}

// The leaf's validator loads on first use, so a write answers after more than one tick.
async function shows(selector: string): Promise<void> {
  await vi.waitFor(() => expect(sheet()?.querySelector(selector)).toBeTruthy());
}

describe("the output step's writes", () => {
  it("renders, redlines and writes the evidence with no confirmation, listing what each wrote", async () => {
    const { fetcher } = await stepsAt(observer, 1440, {}, "?step=output");
    const before = calls(fetcher, "steps=true");
    button("Render").click();
    await shows('[aria-label="Download survey.pdf"]');
    expect(sheet().textContent).toContain("[pandoc] one warning");
    expect(sheet().querySelector('[aria-label="Open survey.pdf"]')).not.toBeNull();
    const [, init] = fetcher.mock.calls.find(([path]) => path === "/api/draft/render")! as unknown as [string, RequestInit];
    expect(JSON.parse(String(init.body))).toEqual({ input_path: DRAFT, output_format: "pdf" });
    expect(calls(fetcher, "steps=true")).toBe(before + 1);
    expect(useConsoleStore().last!.text).toContain("Format: pdf");
    button("Redline").click();
    await shows('[aria-label="Download survey.diff.pdf"]');
    button("Evidence").click();
    await shows('[aria-label="Download survey.evidence.md"]');
    expect(sheet().querySelector('[aria-label="Open survey.evidence.md"]')).toBeNull();
    expectNoNumberedReference();
  });

  it("says a write's refusal in the sheet, with no file", async () => {
    const refused = { refusal: { reason: "tool_missing", message: "'pandoc' is not on PATH.", exit_code: 1 } };
    await stepsAt(observer, 1440, { writes: { "/api/draft/render": { status: 503, body: refused } } }, "?step=output");
    button("Render").click();
    await shows('[role="alert"]');
    expect(sheet().textContent).toContain("'pandoc' is not on PATH.");
    expect(sheet().querySelector('[aria-label="Files written"]')).toBeNull();
  });

  it("reruns the agenda, and rechecks it against the filed agenda the payload names", async () => {
    const { fetcher } = await stepsAt(observer, 1440, {}, "?step=check");
    button("Rerun agenda").click();
    await shows('[aria-label="Download survey.agenda.md"]');
    button("Recheck agenda").click();
    await vi.waitFor(() => expect(calls(fetcher, "/api/review/agenda/baseline")).toBe(1));
    const [, init] = fetcher.mock.calls.find(([path]) => path === "/api/review/agenda/baseline")! as unknown as [string, RequestInit];
    expect(JSON.parse(String(init.body))).toEqual({ draft: DRAFT, baseline: "content/review/dt-overview/survey.agenda.json" });
  });

  it("draws no Recheck agenda before an agenda is filed", async () => {
    await stepsAt(observer, 1440, { steps: stepsAnswer(stepsEntry({ agenda: null })) }, "?step=check");
    expect(document.querySelector('[data-action="recheck-agenda"]')).toBeNull();
    expect(document.querySelector('[data-action="rerun-agenda"]')).not.toBeNull();
  });
});
