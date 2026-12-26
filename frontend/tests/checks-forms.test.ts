import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useShellStore } from "@/stores/shell";

import { aidOf, all, check, checksAt, checksOf, find, finding, held, isWrite, NOT_RUN, press, row, shown, unfold, words } from "./checks-dom";
import { stubResizeObserver, unmountAll } from "./helpers";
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
const needing = (fields: Partial<ReturnType<typeof check>> = NOT_RUN) => checksOf().map((each) => (each.aid === "coverage" ? check("coverage", { ...fields, needs: NEEDS }) : each));
const alert = () => words(find("[data-check-detail] [role=alert]"));
const written = (asked: (part: string) => string[]) => asked("/api/review/").filter(isWrite).map(aidOf);
const all_but_slow = "[data-checks-all]";

describe("Coverage with no search recorded", () => {
  const field = () => find<HTMLInputElement>("#command-field-queries");
  async function ask(query: string): Promise<void> {
    field().value = query;
    field().dispatchEvent(new Event("input"));
    await press("[data-run-form] button[type=submit]");
  }

  it("asks coverage for a query when none is recorded", async () => {
    const { bodies } = await checksAt(observer, { checks: needing() }, "&check=coverage");
    expect([words(find("[data-check-needs]")), find("[data-check-run]"), find("[data-check-more]")]).toEqual([NEEDS, null, null]);
    expect(words(find("[data-check-said]"))).toBe("Not run yet.");
    await ask("twin staleness");
    expect(bodies("/api/review/coverage/write")).toEqual([{ draft: DRAFT, queries: ["twin staleness"] }]);
    await vi.waitFor(() => expect(words(find("[data-check-said]"))).toBe("The new coverage result."));
    expect(find("[data-run-file]")).toBeNull();
  });

  it("keeps a filed report's result beside the form, and offers no run that would fail", async () => {
    const { asked } = await checksAt(observer, { checks: needing({}), findings: { coverage: [finding("a")] } }, "&check=coverage");
    expect([words(find("[data-check-said]")), words(find("[data-check-needs]")), find("[data-check-run]")]).toEqual(["The coverage result.", NEEDS, null]);
    expect([field() !== null, find("[data-check-age]") !== null, all("[data-finding]").length]).toEqual([true, true, 1]);
    await press("[data-check-download]");
    expect(all("[data-download]").map(words)).toEqual(["Markdown", "JSON"]);
    await unfold();
    expect(find("[data-check-more] [data-run-form]").dataset.for).toBe("GET /api/review/candidates");
    await press(all_but_slow);
    await vi.waitFor(() => expect(words(find(all_but_slow))).toBe("Run all but slow"));
    expect(written(asked)).not.toContain("coverage");
  });

  it("keeps a run of the form going when the person leaves, and a failure beside its check", async () => {
    const { fetcher, router, plan } = await checksAt(observer, { checks: needing() }, "&check=coverage");
    const release = held(fetcher, "/api/review/coverage/write");
    plan.refused = { coverage: "Another command is writing." };
    await ask("twins");
    const submit = find("[data-run-form] button[type=submit]");
    expect([words(row("coverage")), find<HTMLFieldSetElement>("[data-check-query]").disabled]).toEqual(["Coverage running", false]);
    expect([submit.hasAttribute("disabled"), submit.getAttribute("aria-disabled"), document.activeElement]).toEqual([false, "true", submit]);
    await router.push({ query: { step: "scope" } });
    await shown();
    await router.push({ query: { step: "checks", check: "coverage" } });
    await shown();
    expect([words(row("coverage")), find<HTMLFieldSetElement>("[data-check-query]").disabled]).toEqual(["Coverage running", true]);
    release();
    await vi.waitFor(() => expect(words(row("coverage"))).toBe("Coverage failed"));
    expect(alert()).toBe("Another command is writing.");
    await ask("twins");
    expect(all("[data-check-detail] [role=alert]").map(words)).toEqual(["Another command is writing."]);
  });

  it("waits while other checks run", async () => {
    const { fetcher } = await checksAt(observer, { checks: needing() }, "&check=coverage");
    const release = held(fetcher, "/api/review/quotation/write");
    await press(all_but_slow);
    expect(find<HTMLFieldSetElement>("[data-check-query]").disabled).toBe(true);
    release();
    await vi.waitFor(() => expect(find<HTMLFieldSetElement>("[data-check-query]").disabled).toBe(false));
  });
});

describe("a run from More", () => {
  const scan = '[data-run="POST /api/review/verbatim/scan/write"]';

  it("goes on when the person leaves, and is there when they come back", async () => {
    const { fetcher, router, bodies } = await checksAt(observer, {}, "&check=verbatim");
    const steps = calls(fetcher, "steps=true");
    const release = held(fetcher, "/api/review/verbatim/scan/write");
    await unfold();
    await press(scan);
    await press("[data-run-form] button[type=submit]");
    expect(find<HTMLFieldSetElement>("[data-check-more] fieldset").disabled).toBe(false);
    expect([words(row("verbatim")), words(find("[data-check-run]")), find(all_but_slow).hasAttribute("disabled")]).toEqual(["Verbatim slow running", "Running…", true]);
    await router.push({ query: { step: "scope" } });
    await shown();
    await router.push({ query: { step: "checks", check: "verbatim" } });
    await shown();
    expect([words(row("verbatim")), words(find("[data-check-run]"))]).toEqual(["Verbatim slow running", "Running…"]);
    release();
    await vi.waitFor(() => expect(words(find("[data-check-said]"))).toBe("The new verbatim result."));
    await shown();
    expect(words(find("[data-check-run]"))).toBe("Run again");
    expect(bodies("/api/review/verbatim/scan/write")).toHaveLength(1);
    expect(calls(fetcher, "steps=true")).toBe(steps + 1);
  });

  it("keeps a failure beside its check when the person has left, and under the form when not", async () => {
    const { fetcher, router } = await checksAt(observer, { refused: { verbatim: "The ledger is locked." } }, "&check=verbatim");
    await unfold();
    await press(scan);
    await press("[data-run-form] button[type=submit]");
    expect(all("[data-check-detail] [role=alert]").map(words)).toEqual(["The ledger is locked."]);
    expect(words(row("verbatim"))).toBe("Verbatim slow failed");
    await unfold(false);
    expect(all("[data-check-detail] [role=alert]").map(words)).toEqual(["The ledger is locked."]);
    await unfold();
    await press(scan);
    const release = held(fetcher, "/api/review/verbatim/scan/write");
    await press("[data-run-form] button[type=submit]");
    await router.push({ query: { step: "scope" } });
    await shown();
    release();
    await shown();
    await router.push({ query: { step: "checks", check: "verbatim" } });
    await shown();
    expect([alert(), words(row("verbatim"))]).toEqual(["The ledger is locked.", "Verbatim slow failed"]);
  });

  it("names the field the core refuses, beside it", async () => {
    const { fetcher } = await checksAt(observer, {}, "&check=verbatim");
    const answered = fetcher.getMockImplementation()! as (path: string, init?: RequestInit) => Promise<Response>;
    fetcher.mockImplementation((path: string, init?: RequestInit) => (path.endsWith("scan/write") ? Promise.resolve(new Response(JSON.stringify({ detail: "min_run: must be 8 or more" }), { status: 422 })) : answered(path, init)));
    await unfold();
    await press(scan);
    await press("[data-run-form] button[type=submit]");
    expect(all("[data-check-detail] [role=alert]").map(words)).toEqual(["min_run: must be 8 or more"]);
    expect(find('[data-field="min_run"] [role=alert]')).not.toBeNull();
  });
});

describe("Make the PDF", () => {
  it("is first where the report has no PDF of its own, and runs the check again with every format", async () => {
    const { fetcher, bodies } = await checksAt(observer, {}, "&check=uncited");
    await press("[data-check-download]");
    expect(all("[data-download]").map(words)).toEqual(["Make the PDF", "Markdown", "JSON"]);
    const release = held(fetcher, "/api/review/uncited/write");
    await press('[data-download="make"]');
    expect([words(find("[data-check-download]")), find("[data-check-download]").getAttribute("aria-disabled"), words(row("uncited"))]).toEqual(["Making the PDF…", "true", "Uncited running"]);
    await press("[data-check-download]");
    expect(all("[data-download]")).toEqual([]);
    release();
    await vi.waitFor(() => expect(words(find("[data-check-download]"))).toBe("Download ▾"));
    await shown();
    expect(bodies("/api/review/uncited/write")).toEqual([{ draft: DRAFT }]);
    expect(useShellStore().said).toBe("Done: Make the PDF");
    await press("[data-check-download]");
    expect(all("[data-download]").map(words)).toEqual(["PDF", "Markdown", "JSON"]);
  });

  it("gives the core's reason when no PDF could be made", async () => {
    await checksAt(observer, { skipped: "  WARNING: skipped pdf -- LuaLaTeX is not installed." }, "&check=uncited");
    await press("[data-check-download]");
    await press('[data-download="make"]');
    await vi.waitFor(() => expect(alert()).toBe("WARNING: skipped pdf -- LuaLaTeX is not installed."));
    expect(words(find("[data-check-said]"))).toBe("The new uncited result.");
    expect(words(row("uncited"))).toBe("Uncited");
    expect(useShellStore().said).not.toContain("Done");
    await press("[data-check-run]");
    await vi.waitFor(() => expect(alert()).toBeNull());
  });

  it("waits for another run, and is not offered where a run needs a query", async () => {
    const { fetcher } = await checksAt(observer, { checks: needing({}) }, "&check=uncited");
    const release = held(fetcher, "/api/review/quotation/write");
    await press(all_but_slow);
    await press("[data-check-download]");
    expect(find("[data-download=make]").hasAttribute("disabled")).toBe(true);
    release();
    await vi.waitFor(() => expect(words(find(all_but_slow))).toBe("Run all but slow"));
    await press(row("coverage"));
    await press("[data-check-download]");
    expect(find("[data-download=make]")).toBeNull();
  });
});

describe("a report filed with options of its own", () => {
  it("says beside Run again that it uses the defaults", async () => {
    const CHOSEN = "Filed with a chosen genre.";
    const checks = checksOf().map((each) => (each.aid === "uncited" ? { ...each, chosen: CHOSEN } : each));
    await checksAt(observer, { checks }, "&check=uncited");
    expect(words(find("[data-check-chosen]"))).toBe(CHOSEN);
    await press("[data-check-run]");
    await vi.waitFor(() => expect(find("[data-check-chosen]")).toBeNull());
    await press(row("synthesis"));
    expect(find("[data-check-chosen]")).toBeNull();
  });
});
