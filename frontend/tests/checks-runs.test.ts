import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useConsoleStore } from "@/stores/console";
import { useShellStore } from "@/stores/shell";

import { aidOf, all, check, checksAt, checksOf, find, finding, held, isWrite, NOT_RUN, open, press, row, shown, unfold, words } from "./checks-dom";
import { expectFolded, stubResizeObserver, unmountAll } from "./helpers";
import { stubLanding } from "./landing-dom";
import { DRAFT } from "./steps-data";
import { calls } from "./steps-dom";

vi.mock("@/api/commands", async (original) => ({ ...(await original<typeof import("@/api/commands")>()), validatorFor: async () => () => true }));

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
});

afterEach(unmountAll);

const NEEDS = "No search is recorded for this draft.";
const needing = () => checksOf().map((each) => (each.aid === "coverage" ? check("coverage", { ...NOT_RUN, needs: NEEDS }) : each));
const alert = () => words(find("[data-check-detail] [role=alert]"));
const written = (asked: (part: string) => string[]) => asked("/api/review/").filter(isWrite).map(aidOf);
const all_but_slow = "[data-checks-all]";

describe("Run again", () => {
  it("runs a check again and reads its result", async () => {
    const { plan, asked, bodies, fetcher } = await checksAt(observer, { findings: { uncited: [finding("a")] } }, "&check=uncited");
    const steps = calls(fetcher, "steps=true");
    const release = held(fetcher, "/api/review/uncited/write");
    expect(words(find("[data-check-run]"))).toBe("Run again");
    plan.findings.uncited = [finding("b")];
    await press("[data-check-run]");
    expect([words(find("[data-check-run]")), words(row("uncited")), find("[data-check-run]").getAttribute("aria-disabled")]).toEqual(["Running…", "Uncited running", "true"]);
    await press("[data-check-run]");
    release();
    await vi.waitFor(() => expect(words(find("[data-check-said]"))).toBe("The new uncited result."));
    await shown();
    expect(bodies("/api/review/uncited/write")).toEqual([{ draft: DRAFT }]);
    expect(asked("/api/review/results?").at(-1)).toContain("aid=uncited");
    expect(find("[data-finding]").textContent).toContain("Sentence b");
    expect(useShellStore().said).toBe("Uncited: The new uncited result.");
    expect(calls(fetcher, "steps=true")).toBe(steps + 1);
    expect(useConsoleStore().last?.command).toBe("chitragupta review uncited x");
    expectFolded();
  });

  it("runs a check for the first time, and each through its own route", async () => {
    const { asked } = await checksAt(observer, { checks: [...checksOf(), check("digest"), check("union")] }, "&check=provenance");
    expect(words(find("[data-check-run]"))).toBe("Run");
    for (const aid of ["provenance", "support", "quotation", "coverage", "verbatim", "uncited", "synthesis", "authorship", "digest", "union"]) {
      await press(row(aid));
      await press("[data-check-run]");
      await vi.waitFor(() => expect(words(find("[data-check-said]"))).toBe(`The new ${aid} result.`));
    }
    expect(asked("/api/review/").filter(isWrite)).toEqual([
      "/api/review/provenance",
      "/api/review/support/write",
      "/api/review/quotation/write",
      "/api/review/coverage/write",
      "/api/review/verbatim/scan/write",
      "/api/review/uncited/write",
      "/api/review/synthesis/write",
      "/api/review/authorship/write",
      "/api/review/digest",
      "/api/review/union/write",
    ]);
  });

  it("keeps the last result under the reason a run failed, until it works", async () => {
    const { plan } = await checksAt(observer, { refused: { uncited: "Another command is writing." } }, "&check=uncited");
    await press("[data-check-run]");
    expect([alert(), words(find("[data-check-said]")), words(row("uncited"))]).toEqual(["Another command is writing.", "The uncited result.", "Uncited failed"]);
    await press(row("synthesis"));
    expect(alert()).toBeNull();
    plan.refused = {};
    await press(row("uncited"));
    await press("[data-check-run]");
    expect([alert(), words(find("[data-check-said]")), words(row("uncited"))]).toEqual([null, "The new uncited result.", "Uncited"]);
  });

  it("goes on when the person leaves, and shows the new result when they come back", async () => {
    const { router, fetcher, bodies } = await checksAt(observer, {}, "&check=uncited");
    const release = held(fetcher, "/api/review/uncited/write");
    await press("[data-check-run]");
    await router.push({ query: { step: "scope", check: "uncited" } });
    await shown();
    await router.push({ query: { step: "checks", check: "uncited" } });
    await shown();
    expect([words(find("[data-check-run]")), words(find("[data-check-said]"))]).toEqual(["Running…", "The uncited result."]);
    await router.push({ query: { step: "scope" } });
    await shown();
    release();
    await shown();
    await router.push({ query: { step: "checks", check: "uncited" } });
    await shown();
    expect([words(find("[data-check-run]")), words(find("[data-check-said]"))]).toEqual(["Run again", "The new uncited result."]);
    expect(bodies("/api/review/uncited/write")).toHaveLength(1);
  });
});

describe("Run all but slow", () => {
  it("runs all but the slow ones, one after another, and goes on past a failure", async () => {
    const { asked, fetcher } = await checksAt(observer, { checks: needing(), refused: { quotation: "No quote file." } }, "&check=uncited");
    const steps = calls(fetcher, "steps=true");
    const release = held(fetcher, "/api/review/quotation/write");
    expect(words(find(all_but_slow))).toBe("Run all but slow");
    await press(all_but_slow);
    expect(written(asked)).toEqual(["provenance", "quotation"]);
    expect([words(row("quotation")), words(row("provenance")), words(find(all_but_slow))]).toEqual(["Quotation running", "Provenance", "Stop"]);
    expect(useShellStore().said).toBe("Running Quotation");
    expect(words(find("[data-check-run]"))).toBe("Run again");
    expect(find("[data-check-run]").hasAttribute("disabled")).toBe(true);
    release();
    await vi.waitFor(() => expect(words(find(all_but_slow))).toBe("Run all but slow"));
    await shown();
    expect(written(asked)).toEqual(["provenance", "quotation", "uncited", "synthesis", "authorship"]);
    expect([words(row("quotation")), words(row("synthesis"))]).toEqual(["Quotation failed", "Synthesis"]);
    expect(words(find("[data-check-said]"))).toBe("The new uncited result.");
    expect(useShellStore().said).toBe("Done: Run all but slow");
    expect(calls(fetcher, "steps=true")).toBe(steps + 1);
    await press(row("quotation"));
    expect(alert()).toBe("No quote file.");
    expectFolded();
  });

  it("says beside Coverage why it was left out, once the others run", async () => {
    await checksAt(observer, { checks: needing() }, "&check=uncited");
    expect(find("[data-check-left]")).toBeNull();
    await press(all_but_slow);
    await vi.waitFor(() => expect(words(find(all_but_slow))).toBe("Run all but slow"));
    expect(all("[data-check-left]").map(words)).toEqual([NEEDS]);
    expect(find("[data-check-left]").closest("li")!.querySelector('[data-check="coverage"]')).not.toBeNull();
  });

  it("stops between checks", async () => {
    const { asked, fetcher } = await checksAt(observer, {}, "&check=uncited");
    const release = held(fetcher, "/api/review/quotation/write");
    await press(all_but_slow);
    await press(all_but_slow);
    expect([words(find(all_but_slow)), find(all_but_slow).getAttribute("aria-disabled")]).toEqual(["Stopping…", "true"]);
    await press(all_but_slow);
    release();
    await vi.waitFor(() => expect(words(find(all_but_slow))).toBe("Run all but slow"));
    expect(written(asked)).toEqual(["provenance", "quotation"]);
    expect(useShellStore().said).toBe("Stopped");
  });
});

describe("More", () => {
  it("is closed at first, and closes when another check opens", async () => {
    await checksAt(observer, {}, "&check=uncited");
    expect([find<HTMLDetailsElement>("[data-check-more]").open, find("[data-check-more] [data-run]")]).toEqual([false, null]);
    await unfold();
    expect(all("[data-run]").map(words)).toEqual(["Print to the console", "Run with options…", "Re-file the uncited report", "Uncited cards"]);
    await press(row("synthesis"));
    expect([find<HTMLDetailsElement>("[data-check-more]").open, find("[data-run]")]).toEqual([false, null]);
  });

  it("asks for a run's options before it runs, and reads the result it filed", async () => {
    const { asked, bodies, fetcher } = await checksAt(observer, {}, "&check=verbatim");
    const steps = calls(fetcher, "steps=true");
    await unfold();
    await press('[data-run="POST /api/review/verbatim/scan/write"]');
    expect(written(asked)).toEqual([]);
    expect(all("[data-run-form] [data-field]").map((field) => field.dataset.field)).toEqual(["min_run", "gap", "limit", "formats"]);
    const floor = find<HTMLInputElement>("#command-field-min_run");
    floor.value = "6";
    floor.dispatchEvent(new Event("input"));
    await press("[data-run-form] button[type=submit]");
    expect(bodies("/api/review/verbatim/scan/write")).toEqual([{ draft: DRAFT, min_run: "6" }]);
    await vi.waitFor(() => expect(words(find("[data-check-said]"))).toBe("The new verbatim result."));
    expect(calls(fetcher, "steps=true")).toBe(steps + 1);
  });

  it("forgets why a check's last run failed once a run from here files it", async () => {
    const { plan } = await checksAt(observer, { refused: { uncited: "Another command is writing." } }, "&check=uncited");
    await press("[data-check-run]");
    expect(alert()).toBe("Another command is writing.");
    plan.refused = {};
    await unfold();
    await press('[data-run="POST /api/review/uncited/write"]');
    await press("[data-run-form] button[type=submit]");
    expect([alert(), words(row("uncited"))]).toEqual([null, "Uncited"]);
  });

  it("offers Verbatim's locate, recheck, re-file and one-source overlap under More", async () => {
    await checksAt(observer, {}, "&check=verbatim");
    await unfold();
    expect(all("[data-run]").map(words)).toEqual(["Print to the console", "Run with options…", "Text overlap…", "Locate…", "Recheck", "Re-file the verbatim report", "Verbatim cards"]);
    await press('[data-run="GET /api/review/verbatim/recheck"]');
    expect(find<HTMLInputElement>("#command-field-baseline").value).toBe("content/review/dt-overview/survey.verbatim.json");
    await press('[data-run="GET /api/review/verbatim/overlap"]');
    expect(all("[data-run-form] [data-field]").map((field) => field.dataset.field)).toEqual(["citekey", "n"]);
  });

  it.each([
    ["coverage", "POST /api/review/coverage/write", ["queries", "k", "formats"]],
    ["synthesis", "POST /api/review/synthesis/write", ["unit", "formats"]],
    ["uncited", "POST /api/review/uncited/write", ["genre", "formats"]],
    ["provenance", "POST /api/review/provenance", ["formats"]],
    ["digest", "POST /api/review/digest/baseline", ["baseline", "formats"]],
    ["authorship", "POST /api/review/authorship/write", ["formats"]],
  ])("keeps every option of %s", async (aid, run, fields) => {
    await checksAt(observer, { checks: [...checksOf(), check("digest")] }, `&check=${aid}`);
    await unfold();
    await press(`[data-run="${run}"]`);
    expect(all("[data-run-form] [data-field]").map((field) => field.dataset.field)).toEqual(fields);
  });

  it("runs at once where there is nothing to ask", async () => {
    const { bodies } = await checksAt(observer, {}, "&check=uncited");
    await unfold();
    await press('[data-run="POST /api/review/uncited/refile"]');
    expect(bodies("/api/review/uncited/refile")).toEqual([{ draft: DRAFT }]);
  });

  it("waits while a check runs", async () => {
    const { fetcher } = await checksAt(observer, {}, "&check=uncited");
    await unfold();
    const release = held(fetcher, "/api/review/uncited/write");
    await press("[data-check-run]");
    expect(find<HTMLFieldSetElement>("[data-check-more] fieldset").disabled).toBe(true);
    release();
    await vi.waitFor(() => expect(find<HTMLFieldSetElement>("[data-check-more] fieldset").disabled).toBe(false));
  });
});

describe("Coverage with no search recorded", () => {
  it("asks coverage for a query when none is recorded", async () => {
    const { bodies } = await checksAt(observer, { checks: needing() }, "&check=coverage");
    expect([words(find("[data-check-needs]")), find("[data-check-run]"), find("[data-check-more]")]).toEqual([NEEDS, null, null]);
    expect(words(find("[data-check-said]"))).toBe("Not run yet.");
    const query = find<HTMLInputElement>("#command-field-queries");
    query.value = "twin staleness";
    query.dispatchEvent(new Event("input"));
    await press("[data-run-form] button[type=submit]");
    expect(bodies("/api/review/coverage/write")).toEqual([{ draft: DRAFT, queries: ["twin staleness"] }]);
    await vi.waitFor(() => expect(words(find("[data-check-said]"))).toBe("The new coverage result."));
    expect([open(), find("[data-check-needs]"), words(find("[data-check-run]"))]).toEqual(["coverage", null, "Run again"]);
  });
});
