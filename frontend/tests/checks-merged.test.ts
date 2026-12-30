import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { CATALOGUE, CHECK_RUNS, MERGED, stepOf } from "@/workspace/catalogue";
import { FIGURE, QUESTIONS } from "@/checks/questions";
import { placeOf } from "@/document/focus";

import { checksServer, find, open, press, shown } from "./checks-dom";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { button, settle, stubLanding } from "./landing-dom";
import { DRAFT } from "./steps-data";
import { menu, stepButton, stepsAt } from "./steps-dom";
import AppShell from "@/shell/AppShell.vue";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
});

afterEach(unmountAll);

const OLD = { overlap: "verbatim", verbatim: "verbatim", coverage: "coverage", provenance: "provenance", quotation: "quotation", support: "support", synthesis: "synthesis", uncited: "uncited", union: "union", digest: "digest", authorship: "authorship", "declare-author": "authorship" };

async function linked(query: string) {
  checksServer();
  const mounted = await mountWithApp(AppShell, {}, `/drafts/dt-overview/survey${query}`);
  observer.resize(find("body [data-tier]"), 1440);
  await shown();
  await shown();
  return mounted;
}

describe("a link to a check's old step", () => {
  it.each(Object.entries(OLD))("opens Checks from %s, naming its check in the address", async (id, aid) => {
    const { router } = await linked(`?step=${id}&pane=draft`);
    expect(router.currentRoute.value.query).toEqual({ step: "checks", check: aid, pane: "draft" });
    expect(open()).toBe(aid === "union" || aid === "digest" ? "support" : aid);
  });

  it("opens the check when the link is followed from another check", async () => {
    const { router } = await linked("?step=checks&check=synthesis");
    expect(open()).toBe("synthesis");
    await router.push("/drafts/dt-overview/survey?step=uncited");
    await shown();
    expect([open(), router.currentRoute.value.query]).toEqual(["uncited", { step: "checks", check: "uncited" }]);
  });
});

describe("the Checks step", () => {
  it("comes first in Review, guided, and takes over twelve steps", () => {
    const review = CATALOGUE.filter((step) => step.group === "review").map((step) => step.id);
    expect(review).toEqual(["checks", "style", "report"]);
    expect(stepOf("checks")).toMatchObject({ label: "Checks", view: "checks", guided: true, runs: [], marks: [] });
    expect(Object.entries(MERGED).filter(([, found]) => found.opens.step === "checks").map(([id, found]) => [id, found.opens.check])).toEqual(expect.arrayContaining(Object.entries(OLD)));
  });

  it("asks a question of every check whose runs it holds, and runs each by one of them", () => {
    const asked = [...QUESTIONS.flatMap((group) => group.checks), FIGURE];
    expect(asked.map((each) => each.aid).sort()).toEqual(Object.keys(CHECK_RUNS).sort());
    for (const each of asked) if (each.run) expect(CHECK_RUNS[each.aid]).toContain(each.run);
    expect(asked.filter((each) => !each.run).map((each) => each.aid)).toEqual(["reader"]);
  });

  it("keeps a saved tick of an old check", async () => {
    localStorage.setItem(`chitragupta.steps.${DRAFT}`, '["content","overlap","uncited"]');
    await stepsAt(observer);
    expect(menu()).toEqual(["Draft: ○Content, pending", "Review: Checks"]);
  });

  it.each(["Text overlap", "verbatim locate", "Coverage", "review results", "uncited-cards"])("is found in the palette by %s", async (typed) => {
    await stepsAt(observer);
    button("Advanced").click();
    await settle();
    button("+ Add a step").click();
    await settle();
    const search = find<HTMLInputElement>("[data-palette-search]");
    search.value = typed;
    search.dispatchEvent(new Event("input"));
    await settle();
    const ids = [...document.querySelectorAll("[data-step-palette] [data-tick]")].map((box) => box.getAttribute("data-tick"));
    expect(ids).toEqual(["checks"]);
  });
});

describe("the line a finding is shown at", () => {
  it("is a focus with or without a citekey", () => {
    expect(placeOf({ line: "7" })).toEqual({ line: 7, key: null });
    expect(placeOf({ line: "7", key: "k" })).toEqual({ line: 7, key: "k" });
    expect(placeOf({ line: "x", key: "k" })).toEqual({ line: null, key: "k" });
    expect([placeOf({ line: "x" }), placeOf({})]).toEqual([null, null]);
  });

  it("marks no citation, and is forgotten once another step is chosen", async () => {
    const { router } = await stepsAt(observer, 1440, {}, "?step=content&line=1");
    expect(find("[data-read] [data-target]").dataset.line).toBe("1");
    expect([find("[data-citation-steps]"), find("[data-not-cited]")]).toEqual([null, null]);
    await press(stepButton("scope"));
    expect(router.currentRoute.value.query).toEqual({ step: "scope" });
  });

  it("keeps the line of a citation's link, which its steps go through", async () => {
    const { router } = await stepsAt(observer, 1440, {}, "?step=content&line=1&key=sample_dt_sync_2023");
    await press(stepButton("scope"));
    expect(router.currentRoute.value.query).toEqual({ step: "scope", line: "1", key: "sample_dt_sync_2023" });
  });
});
