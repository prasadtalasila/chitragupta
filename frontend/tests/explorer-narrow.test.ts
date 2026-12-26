import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { explorerAt, popup, prepare } from "./explorer-dom";
import { unmountAll } from "./helpers";

beforeEach(prepare);

afterEach(() => {
  unmountAll();
  vi.useRealTimers();
});

describe("the explorer below 900px", () => {
  it("lists cards under the count, with no popup, no table and no way back of their own", async () => {
    await explorerAt(375);
    expect([...document.querySelectorAll('[aria-label="Papers"] button[data-citekey]')]).toHaveLength(5);
    expect(document.querySelector('[data-pane="view"] [role="status"]')?.textContent).toContain("5 · sorted by citekey");
    expect([popup(), document.querySelector("[data-results-grid]"), document.querySelector('[aria-label="Back to the results"]')]).toEqual([null, null, null]);
  });

  it.each([
    [{ fail: "never" }, "Finding papers…"],
    [{ fail: 500 }, "The list could not load (500: boom)."],
    [{ fail: "offline" }, "The corpus cannot load while the server is not answering."],
    [{ absent: true }, "No ledger at content/ledger.sqlite yet."],
    [{ rows: [] }, "No paper matches."],
  ] as const)("says %j as %s", async (plan, said) => {
    await explorerAt(375, "/corpus", plan as never);
    expect(document.querySelector('[data-pane="view"] [role="status"]')?.textContent).toContain(said);
  });
});
