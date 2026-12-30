import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as activityApi from "@/api/activity";
import * as draftsApi from "@/api/drafts";
import { askOf, dayLabel, dayOf, queryOf } from "@/activity/ask";
import type { ReviewActivityPayload } from "@/api/generated/review/activity";
import ActivityScreen from "@/screens/ActivityScreen.vue";
import { useLayoutStore } from "@/stores/layout";

import { FAILING, payload, row } from "./activity-data";
import { dossierEntry, mountWithApp, unmountAll } from "./helpers";
import { settle } from "./paper-dom";
import { hrefOf, texts } from "./usage-data";

function serve(...answers: (ReviewActivityPayload | Error)[]) {
  const spy = vi.spyOn(activityApi, "getActivity");
  for (const next of answers) spy.mockImplementationOnce(() => (next instanceof Error ? Promise.reject(next) : Promise.resolve(next)));
  return spy;
}

async function at(path: string, width = 1440) {
  const mounted = await mountWithApp(ActivityScreen, {}, path);
  useLayoutStore().setWidth(width);
  await settle();
  await settle();
  return mounted;
}

beforeEach(() => {
  localStorage.clear();
  vi.spyOn(draftsApi, "listDrafts").mockResolvedValue({ dossiers: [dossierEntry("dt/survey")] } as never);
});

afterEach(() => {
  unmountAll();
  vi.restoreAllMocks();
});

describe("the activity ask", () => {
  it("reads and writes the route query, dropping defaults and bad dates", () => {
    expect(askOf({ since: "2026-11-01", draft: "dt", stale: "true", limit: "5" })).toEqual({ since: "2026-11-01", draft: "dt", stale: true, limit: 5 });
    expect(askOf({ since: "11/01/2026", limit: "0" })).toEqual({ stale: false, limit: 50 });
    expect(askOf({ draft: ["dt", "x"] })).toEqual({ draft: "dt", stale: false, limit: 50 });
    expect(queryOf({ stale: false, limit: 50 })).toEqual({});
    expect(queryOf({ since: "2026-11-01", draft: "dt", stale: true, limit: 5 })).toEqual({ since: "2026-11-01", draft: "dt", stale: "true", limit: "5" });
  });

  it("labels days without the browser's clock", () => {
    expect(dayLabel("2026-12-03")).toBe("3 Dec");
    expect(dayLabel(null)).toBe("no date");
    expect(dayOf("2026-11-28T10:00:00Z")).toBe("28 Nov");
    expect(dayOf(new Date(2026, 0, 1, 0, 30).toISOString())).toBe("1 Jan");
    expect(dayOf(null)).toBe("no date");
  });
});

describe("the Activity screen", () => {
  it("asks with the route's filters and shows one table row per draft", async () => {
    const spy = serve(payload([row(), FAILING]));
    await at("/activity?since=2026-11-01&stale=true");
    expect(spy).toHaveBeenCalledWith({ since: "2026-11-01", stale: true, limit: 50 });
    expect(texts("[data-chip]")).toEqual(["since 2026-11-01 ✕", "stale only ✕"]);
    expect(texts("[data-activity-summary]")).toEqual(["2 of 23 drafts · 4 with stale reviews · 1 failing the citation check"]);
    expect(texts("[data-activity-row]:nth-child(1) td")).toEqual(["dt/surveysurvey", "3 Dec revisions.md", "Check", "citations pass", "agenda 3 open · stale", "supportverbatim · 28 Nov"]);
    expect(texts("[data-activity-row]:nth-child(2) td")).toEqual(["sim/digestno genre", "26 Nov file date", "no steps", "citations fail · 8", "none filed", "none filed"]);
  });

  it("links each draft to its steps and each report to its review", async () => {
    serve(payload([row()]));
    await at("/activity");
    const links = [...document.querySelectorAll("[data-activity-row] a")].map(hrefOf);
    expect(links).toEqual(["/drafts/dt/survey", "/drafts/dt/survey?step=checks&check=support", "/drafts/dt/survey?step=checks&check=verbatim"]);
    expect(document.querySelector("[data-report-chip][data-stale]")?.getAttribute("title")).toBe("Older than the draft: filed 28 Nov");
  });

  it("says of a reader report when it was read, and why it may be out of date in words that hold for every cause", async () => {
    const filed = { kind: "reader", md: null, json: null, modified: "2026-12-04T10:00:00Z" };
    const rows = [{ read: "2026-11-28T10:00:00Z", stale: true }, { read: "2026-11-28T10:00:00Z", stale: false }, { read: null, stale: true }, { read: null, stale: false }].map((each, index) => row({ dossier: `dt/${index}`, reports: [{ ...filed, answers: null, ...each }] }));
    serve(payload(rows));
    await at("/activity");
    const chips = [...document.querySelectorAll("[data-report-chip]")];
    expect(chips.map((chip) => chip.textContent!.trim())).toEqual(["reader · 28 Nov", "reader", "reader · 4 Dec", "reader"]);
    expect(chips.map((chip) => chip.getAttribute("title"))).toEqual([
      "The draft, a card or an earlier chapter changed since: read 28 Nov",
      "Read 28 Nov, and nothing it was read against changed since",
      "The draft, a card or an earlier chapter changed since: filed 4 Dec",
      "Filed 4 Dec, and nothing it was read against changed since",
    ]);
  });

  it("says what stale means for every kind of report", async () => {
    serve(payload([row()]));
    await at("/activity");
    expect(document.body.textContent).toContain("Stale means the draft changed since, or for a reader report its card or an earlier chapter.");
  });

  it("shows a gate problem and an undated row", async () => {
    serve(payload([row({ gate: null, gate_problem: "No ledger yet.", last_change: { date: null, source: null } }), row({ dossier: "b/b", gate: null, gate_problem: null })]));
    await at("/activity");
    expect(texts("[data-activity-row]:nth-child(1) td").slice(1, 4)).toEqual(["no date", "Check", "No ledger yet."]);
    expect(texts("[data-activity-row]:nth-child(2) td")[3]).toBe("citations not checked");
  });

  it("removes a chip's filter and asks again", async () => {
    const spy = serve(payload([row()]), payload([row()]));
    const { router } = await at("/activity?draft=dt&stale=true");
    document.querySelector<HTMLButtonElement>('[aria-label="Remove the draft filter"]')!.click();
    await settle();
    await settle();
    expect(router.currentRoute.value.query).toEqual({ stale: "true" });
    expect(spy).toHaveBeenLastCalledWith({ stale: true, limit: 50 });
    document.querySelector<HTMLButtonElement>('[aria-label="Remove the stale filter"]')!.click();
    await settle();
    expect(router.currentRoute.value.query).toEqual({});
  });

  it("puts the form's values in the route on Show", async () => {
    serve(payload([row()]), payload([]));
    const { router } = await at("/activity");
    const form = document.querySelector<HTMLFormElement>("[data-activity-filters]")!;
    const since = form.querySelector<HTMLInputElement>('[name="since"]')!;
    since.value = "2026-11-05";
    since.dispatchEvent(new Event("input"));
    const draft = form.querySelector<HTMLInputElement>('[name="draft"]')!;
    draft.value = "  dt  ";
    draft.dispatchEvent(new Event("input"));
    form.querySelector<HTMLInputElement>('[name="stale"]')!.click();
    const limit = form.querySelector<HTMLInputElement>('[name="limit"]')!;
    limit.value = "0";
    limit.dispatchEvent(new Event("input"));
    form.dispatchEvent(new Event("submit"));
    await settle();
    await settle();
    expect(router.currentRoute.value.query).toEqual({ since: "2026-11-05", draft: "dt", stale: "true" });
    expect(document.body.textContent).toContain("No draft matches these filters.");
  });

  it("asks again when Show is pressed with the same filters", async () => {
    const spy = serve(payload([row()]), payload([FAILING]));
    const { router } = await at("/activity?stale=true");
    document.querySelector<HTMLFormElement>("[data-activity-filters]")!.dispatchEvent(new Event("submit"));
    await settle();
    await settle();
    expect(router.currentRoute.value.query).toEqual({ stale: "true" });
    expect(spy).toHaveBeenCalledTimes(2);
    expect(texts("[data-activity-row]:nth-child(1) td")[0]).toBe("sim/digestno genre");
  });

  it("shows the core's note instead of an empty-filter message", async () => {
    serve(payload([], ["No drafts found, so there is no activity to show."]));
    await at("/activity");
    expect(document.body.textContent).toContain("No drafts found");
    expect(document.body.textContent).not.toContain("No draft matches");
  });

  it("says why when the read fails", async () => {
    serve(new Error("boom"));
    await at("/activity");
    expect(document.querySelector('[role="alert"]')).not.toBeNull();
  });

  it("drops a late answer to an earlier ask", async () => {
    let first!: (value: ReviewActivityPayload) => void;
    const spy = vi.spyOn(activityApi, "getActivity");
    spy.mockImplementationOnce(() => new Promise((done) => (first = done)));
    spy.mockImplementationOnce(() => Promise.reject(new Error("late")));
    spy.mockImplementationOnce(() => Promise.resolve(payload([row()])));
    const { router } = await at("/activity");
    await router.push("/activity?stale=true");
    await settle();
    first(payload([FAILING]));
    await router.push("/activity?draft=dt");
    await settle();
    await settle();
    expect(texts("[data-activity-row]")).toHaveLength(1);
    expect(texts("[data-activity-row]")[0]).toContain("dt/survey");
  });

  it("closes the Filters sheet on Escape without asking", async () => {
    const spy = serve(payload([row()]));
    await at("/activity", 375);
    document.querySelector<HTMLButtonElement>("[data-filters-button]")!.click();
    await settle();
    document.activeElement?.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    await settle();
    expect(document.querySelector("[data-activity-filters]")).toBeNull();
    expect(spy).toHaveBeenCalledTimes(1);
  });

  it("suggests the dossier names for Draft", async () => {
    serve(payload([row()]));
    await at("/activity");
    expect([...document.querySelectorAll("#activity-drafts option")].map((o) => o.getAttribute("value"))).toEqual(["dt/survey"]);
  });

  it("drops a late failure of an earlier ask", async () => {
    let fail!: (error: Error) => void;
    const spy = vi.spyOn(activityApi, "getActivity");
    spy.mockImplementationOnce(() => new Promise((_, refuse) => (fail = refuse)));
    spy.mockImplementationOnce(() => Promise.resolve(payload([row()])));
    const { router } = await at("/activity");
    await router.push("/activity?stale=true");
    await settle();
    fail(new Error("late"));
    await settle();
    expect(document.querySelector('[role="alert"]')).toBeNull();
    expect(texts("[data-activity-row]")).toHaveLength(1);
  });

  it("shows cards and a Filters sheet on a phone, and asks from the sheet", async () => {
    serve(payload([row(), FAILING, row({ dossier: "c/calm", open_items: 0, agenda_stale: false })]), payload([]));
    await at("/activity?stale=true", 375);
    expect(document.querySelector("[data-activity-table]")).toBeNull();
    expect(texts("[data-activity-cards] [data-activity-row]:nth-child(2) > *")).toEqual([
      "sim/digest",
      "no genre · changed 26 Nov (file date)",
      "scope.md records no genre",
      "no stepscitations fail · 8",
      "No reviews filed",
    ]);
    expect(texts("[data-activity-cards] [data-activity-row]:nth-child(1) > *")).toEqual(["dt/survey", "survey · changed 3 Dec (revisions.md)", "Checkcitations passagenda 3 open · stale", "supportverbatim · 28 Nov"]);
    expect(texts("[data-filters-button]")).toEqual(["Filters (1)"]);
    expect(texts("[data-activity-cards] [data-activity-row]:nth-child(3) > *")[2]).toBe("Checkcitations passagenda 0 open");
    document.querySelector<HTMLButtonElement>("[data-filters-button]")!.click();
    await settle();
    document.querySelector<HTMLFormElement>("[data-activity-filters]")!.dispatchEvent(new Event("submit"));
    await settle();
    await settle();
    expect(document.querySelector("[data-activity-filters]")).toBeNull();
  });
});
