import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { all, authorOf, authorshipCheck, type ChecksPlan, checksAt, checksOf, find, held, press, row, shown, unfold, words } from "./checks-dom";
import { stubResizeObserver, unmountAll } from "./helpers";
import { stubLanding } from "./landing-dom";
import { DRAFT } from "./steps-data";
import { calls } from "./steps-dom";

const DECLARE = "/api/draft/dossier/declare-author";
const WRITE = "/api/review/authorship/write";
const BUTTON = "[data-declare-author]";
const AUTHORS = [authorOf("You", 734, "98%"), authorOf("agents", 16, "2%")];

vi.mock("@/api/commands", async (original) => ({ ...(await original<typeof import("@/api/commands")>()), validatorFor: async () => () => true }));

let observer: ReturnType<typeof stubResizeObserver>;

const cells = () => all("[data-authors] tr").map((line) => [...line.children].map(words));
const go = () => find("[data-confirm-go]:not([disabled])");

function at(given: Partial<ChecksPlan> = {}, query = "&check=authorship") {
  return checksAt(observer, { checks: checksOf().map((each) => (each.aid === "authorship" ? authorshipCheck() : each)), authors: AUTHORS, ...given }, query);
}

async function asked(): Promise<void> {
  await press("[data-declare-form] form button[type=submit]");
  await vi.waitFor(() => expect(go()).not.toBeNull(), { timeout: 2000 });
}

beforeEach(() => {
  observer = stubLanding();
});

afterEach(() => {
  unmountAll();
  document.body.innerHTML = "";
});

describe("a declaration that ends after the person left it for another check", () => {
  async function leftWhileDeclaring(given: Partial<ChecksPlan> = {}, other = "[data-check-run]", check = "quotation") {
    const found = await at(given);
    const declared = held(found.fetcher, DECLARE);
    await press(BUTTON);
    await asked();
    find("[data-confirm-go]").click();
    await vi.waitFor(() => expect(calls(found.fetcher, DECLARE)).toBe(1));
    await press(row(check));
    const ended = held(found.fetcher, `/api/review/${check}/write`);
    await press(other);
    declared();
    await shown();
    return { ...found, ended };
  }

  it("files the report again after the check started meanwhile", async () => {
    const { bodies, plan, ended } = await leftWhileDeclaring();
    expect([bodies(WRITE), words(row("quotation"))]).toEqual([[], "Quotation running"]);
    await press(row("authorship"));
    expect(words(find("[data-declare-behind]"))).toBe("The author is declared, but this report has not been filed again, so it is from before.");
    plan.authors = [authorOf("agents", 750, "100%")];
    ended();
    await vi.waitFor(() => expect(cells().slice(1)).toEqual([["agents", "750", "0", "0", "0", "750", "100%"]]));
    expect([bodies(WRITE), find("[data-declare-behind]")]).toEqual([[{ draft: DRAFT, formats: ["md"] }], null]);
    await vi.waitFor(() => expect(words(find("[data-check-run]"))).toBe("Run again"));
  });

  it("files it between two checks of a batch, not after the last", async () => {
    const { ended, bodies, fetcher } = await leftWhileDeclaring({}, "[data-checks-all]");
    ended();
    await vi.waitFor(() => expect(words(find("[data-checks-all]"))).toBe("Run all but slow"));
    expect(bodies(WRITE)).toHaveLength(2);
    const order = fetcher.mock.calls.map(([path]) => path).filter((path) => path.endsWith("/write"));
    expect(order.indexOf(WRITE)).toBe(order.indexOf("/api/review/quotation/write") + 1);
  });

  it("files it after a run from a form, whose own refusal still shows", async () => {
    const { fetcher, bodies } = await at({ refused: { quotation: "The ledger is locked." } });
    const declared = held(fetcher, DECLARE);
    await press(BUTTON);
    await asked();
    find("[data-confirm-go]").click();
    await vi.waitFor(() => expect(calls(fetcher, DECLARE)).toBe(1));
    await press(row("quotation"));
    await unfold();
    await press('[data-run="POST /api/review/quotation/write"]');
    const ended = held(fetcher, "/api/review/quotation/write");
    await press("[data-run-form] button[type=submit]");
    declared();
    await shown();
    ended();
    await vi.waitFor(() => expect(bodies(WRITE)).toHaveLength(1));
    await vi.waitFor(() => expect(all("[data-check-detail] [role=alert]").map(words)).toEqual(["The ledger is locked."]));
  });

  it("keeps saying that it was not filed again until it is, wherever the person has been", async () => {
    const { plan, router, ended } = await leftWhileDeclaring({ refused: { authorship: "The disk is full." } });
    ended();
    await vi.waitFor(() => expect(words(row("authorship"))).toBe("Authorship failed"));
    await router.push({ query: { step: "versions" } });
    await shown();
    await router.push({ query: { step: "checks", check: "authorship" } });
    await shown();
    expect(all("[data-check-detail] [role=alert]").map(words)).toEqual(["The author is declared, but this report has not been filed again, so it is from before.", "The disk is full."]);
    plan.refused = {};
    await press("[data-check-run]");
    await vi.waitFor(() => expect(all("[data-check-detail] [role=alert]")).toEqual([]));
  });
});
