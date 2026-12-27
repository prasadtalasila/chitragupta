import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { check, checksAt, checksOf, find, held, NOT_RUN, press, row, shown, unfold, words } from "./checks-dom";
import { stubResizeObserver, unmountAll } from "./helpers";
import { stubLanding } from "./landing-dom";
import { reasonOf } from "./reasons-dom";

vi.mock("@/api/commands", async (original) => ({ ...(await original<typeof import("@/api/commands")>()), validatorFor: async () => () => true }));

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
});

afterEach(unmountAll);

const ALL = "[data-checks-all]";
const RUN = "[data-check-run]";
const ONE = "Wait for Uncited to finish.";
const SEVERAL = "Wait for the checks to finish, or stop them.";
const idle = () => vi.waitFor(() => expect(words(find(ALL))).toBe("Run all but slow"));

describe("why a run is not offered on the Checks page", () => {
  it("is that one check runs, said beside Run, under Run all but slow and in the other check's forms", async () => {
    const { fetcher } = await checksAt(observer, {}, "&check=uncited");
    const release = held(fetcher, "/api/review/uncited/write");
    await press(RUN);
    expect([reasonOf(find(RUN)), find("[data-check-waits]"), reasonOf(find(ALL))]).toEqual([null, null, ONE]);
    await unfold();
    expect(reasonOf(find("[data-check-more] fieldset"))).toBe(ONE);
    await press(row("synthesis"));
    expect([reasonOf(find(RUN)), find<HTMLButtonElement>(RUN).disabled]).toEqual([ONE, true]);
    await press("[data-check-download]");
    expect(reasonOf(find("[data-download=make]"))).toBe(ONE);
    await press(row("authorship"));
    await press("[data-declare-author]");
    expect(reasonOf(find("[data-declare-form]"))).toBe(ONE);
    release();
    await vi.waitFor(() => expect(find<HTMLButtonElement>(RUN).disabled).toBe(false));
    await shown();
    expect([RUN, ALL, "[data-declare-form]"].map((each) => reasonOf(find(each)))).toEqual([null, null, null]);
    expect(find("[data-checks]").textContent).not.toContain("Wait for");
  });

  it("is that its own PDF is being made", async () => {
    const { fetcher } = await checksAt(observer, {}, "&check=uncited");
    const release = held(fetcher, "/api/review/uncited/write");
    await press("[data-check-download]");
    await press("[data-download=make]");
    expect([find<HTMLButtonElement>(RUN).disabled, reasonOf(find(RUN))]).toEqual([true, ONE]);
    release();
    await vi.waitFor(() => expect(find<HTMLButtonElement>(RUN).disabled).toBe(false));
    await shown();
    expect([reasonOf(find(RUN)), find("[data-check-waits]")]).toEqual([null, null]);
  });

  it("is that several run, which can be stopped, also where only a query form shows", async () => {
    const checks = checksOf().map((each) => (each.aid === "coverage" ? check("coverage", { ...NOT_RUN, needs: "No search is recorded for this draft." }) : each));
    const { fetcher } = await checksAt(observer, { checks }, "&check=coverage");
    const release = held(fetcher, "/api/review/quotation/write");
    await press(ALL);
    expect([reasonOf(find("[data-check-query]")), reasonOf(find(ALL))]).toEqual([SEVERAL, null]);
    release();
    await idle();
    await shown();
    expect(reasonOf(find("[data-check-query]"))).toBeNull();
  });
});
