import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { stubResizeObserver, unmountAll } from "./helpers";
import { settle, stubLanding } from "./landing-dom";
import { DRAFT, type StepsPlan } from "./steps-data";
import { calls, stepsAt } from "./steps-dom";
import { CHANGES, DIFF, FIRST, LIST, REPORT, REFUSED, alerts, body, find, heading } from "./versions-diff-dom";
import { versions } from "./versions-data";

const NEWEST = "006-plain";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
});

afterEach(unmountAll);

async function linked(plan: StepsPlan = {}, query = "?step=versions&diff=latest&pane=draft") {
  const found = await stepsAt(observer, 1440, { versions: versions(LIST), outputs: { [REPORT]: CHANGES }, ...plan }, query);
  await vi.waitFor(() => expect(find("[data-versions]").hasAttribute("aria-busy")).toBe(false));
  await vi.dynamicImportSettled();
  await settle();
  const asked = found.fetcher.mock.calls.filter(([path]) => path === DIFF).map((call) => JSON.parse(String((call as unknown as [string, RequestInit])[1].body)));
  return { ...found, asked };
}

describe("a link to the newest version's changes", () => {
  it("opens the page with that diff shown, and leaves the address without it", async () => {
    const { router, asked } = await linked();
    expect(asked).toEqual([{ draft: DRAFT, against: NEWEST }]);
    expect(heading().textContent).toBe("Changes since 006 · plain");
    expect(body()).toContain("changed: 2. Two");
    expect(router.currentRoute.value.query).toEqual({ step: "versions", pane: "draft" });
  });

  it("runs it when the link is followed while the page is open, once for each link", async () => {
    const { router, fetcher } = await linked({}, "?step=versions");
    expect(calls(fetcher, DIFF)).toBe(0);
    for (const times of [1, 2]) {
      await router.push({ query: { step: "versions", diff: "latest" } });
      await vi.waitFor(() => expect(calls(fetcher, DIFF)).toBe(times));
      await vi.waitFor(() => expect(router.currentRoute.value.query.diff).toBeUndefined());
      await settle();
    }
    find(`[data-version="${FIRST}"] [data-version-diff]`).click();
    await vi.waitFor(() => expect(heading().textContent).toContain("001"));
    expect(calls(fetcher, DIFF)).toBe(3);
  });

  it("shows the plain page where there is no version to compare with", async () => {
    const { router, asked } = await linked({ versions: versions([]) });
    expect([asked, router.currentRoute.value.query.diff]).toEqual([[], undefined]);
    expect(find("[data-versions-none]")).not.toBeNull();
  });

  it("says why the diff was refused, and does not ask again", async () => {
    const { asked, router } = await linked({ writes: { [DIFF]: REFUSED } });
    expect(asked).toHaveLength(1);
    expect(alerts()).toEqual(["latexdiff is not installed."]);
    expect(router.currentRoute.value.query.diff).toBeUndefined();
  });

  it("leaves any other value alone", async () => {
    const { asked, router } = await linked({}, "?step=versions&diff=001");
    expect([asked, router.currentRoute.value.query.diff]).toEqual([[], "001"]);
  });
});
