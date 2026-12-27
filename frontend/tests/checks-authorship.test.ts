import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { tintOf, toggleTint } from "@/document/tint";
import { useShellStore } from "@/stores/shell";
import { stepOf } from "@/workspace/catalogue";

import { all, authorOf, authorshipCheck, type ChecksPlan, checksAt, checksOf, find, held, open, press, row, shown, unfold, words } from "./checks-dom";
import { stubResizeObserver, unmountAll } from "./helpers";
import { settle, stubLanding } from "./landing-dom";
import { DRAFT, stepsAnswer } from "./steps-data";
import { calls, stepsAt } from "./steps-dom";
import { agentRun, versionEntry } from "./versions-data";

const DECLARE = "/api/draft/dossier/declare-author";
const WRITE = "/api/review/authorship/write";
const BUTTON = "[data-declare-author]";
const AUTHORS = [authorOf("You", 734, "98%"), authorOf("ben", 10, "1%"), authorOf("agents", 6, "1%", { code: 1, kept: 7, note: "2 declared, not recorded" })];
const VERSIONS = { verb: "draft dossier versions", command: "c", version: "9", dossier_versions: [versionEntry(1, { label: "sent" }), agentRun(2, "end", "draft-reviser"), versionEntry(3, { label: "plain", has_dossier: false })], notes: [] };

vi.mock("@/api/commands", async (original) => ({ ...(await original<typeof import("@/api/commands")>()), validatorFor: async () => () => true }));

let observer: ReturnType<typeof stubResizeObserver>;

const box = (name: string) => find<HTMLInputElement>(`#command-field-${name}`);
const cells = () => all("[data-authors] tr").map((line) => [...line.children].map(words));
const go = () => find("[data-confirm-go]:not([disabled])");

function at(given: Partial<ChecksPlan> = {}, query = "&check=authorship") {
  return checksAt(observer, { checks: checksOf().map((each) => (each.aid === "authorship" ? authorshipCheck() : each)), authors: AUTHORS, steps: { versions: VERSIONS }, ...given }, query);
}

async function asked(): Promise<void> {
  await press("[data-declare-form] form button[type=submit]");
  await vi.waitFor(() => expect(go()).not.toBeNull(), { timeout: 2000 });
}

beforeEach(() => {
  observer = stubLanding();
});

afterEach(() => {
  tintOf(DRAFT).on = false;
  unmountAll();
  document.body.innerHTML = "";
});

describe("Authorship on the Checks page", () => {
  it("shows who wrote the words as a table, from the filed report", async () => {
    await at();
    expect(cells()).toEqual([
      ["Author", "Words", "Equations", "Code", "Figures", "Kept", "Share"],
      ["You", "734", "0", "0", "0", "734", "98%"],
      ["ben", "10", "0", "0", "0", "10", "1%"],
      ["agents 2 declared, not recorded", "6", "0", "1", "0", "7", "1%"],
    ]);
    expect(find("[data-findings]")).toBeNull();
    expect(words(find("[data-authors] caption"))).toBe("Who wrote the words");
    const table = find("[data-authors] table");
    expect(table.classList.contains("text-xs")).toBe(false);
    observer.resize(find("[data-authors]").parentElement!, 350);
    await settle();
    expect(table.classList.contains("text-xs")).toBe(true);
    expect(words(find("[data-check-detail]"))).toContain("Text that changed with no record of who changed it counts as a person's. If an agent or someone else wrote it, say so here.");
  });

  it("offers Declare author before the check has run, with no table", async () => {
    await at({ checks: checksOf(), authors: [] });
    expect([find("[data-authors]"), words(find(BUTTON))]).toEqual([null, "Declare author…"]);
  });

  it("is where both old steps' links lead, and both old names", async () => {
    expect(["authorship", "declare-author"].map((id) => stepOf(id)!.id)).toEqual(["checks", "checks"]);
    const { router } = await stepsAt(observer, 1440, {}, "?step=declare-author&at=003-plain");
    expect(router.currentRoute.value.query).toEqual({ step: "checks", check: "authorship", at: "003-plain" });
  });

  it("opens the form with the version an old link named", async () => {
    await at({}, "&check=authorship&at=003-plain");
    expect([box("author").value, box("at").value]).toEqual(["agents", "003-plain"]);
    await press(row("uncited"));
    await press(row("authorship"));
    expect(find("[data-declare-form]")).toBeNull();
  });
});

describe("Declare author", () => {
  it("declares an author from there, for the whole draft or up to a version", async () => {
    const { bodies } = await at();
    await press(BUTTON);
    expect([box("author").value, box("at").value, box("unrecorded").checked, box("draft")]).toEqual(["agents", "", false, null]);
    expect(words(find('label[for="command-field-at"]'))).toBe("Up to snapshot");
    expect(words(find('[data-field="unrecorded"]'))).toBe("Only the change that is not recorded yet");
    await vi.waitFor(() => expect(all("#command-field-at-suggest option").map((option) => option.getAttribute("value"))).toEqual(["003-plain", "002", "001-sent"]));
    box("author").value = "ben";
    box("author").dispatchEvent(new Event("input"));
    await asked();
    expect(bodies("/api/confirm")).toMatchObject([{ route: DECLARE, body: { draft: DRAFT, author: "ben" } }]);
    await press("[data-confirm-cancel]");
    expect(find("[data-declare-form]")).not.toBeNull();
    box("at").value = "001-sent";
    box("at").dispatchEvent(new Event("input"));
    await asked();
    expect(bodies("/api/confirm").at(-1)).toMatchObject({ body: { author: "ben", at: "001-sent" } });
    await press(BUTTON);
    expect(find("[data-declare-form]")).toBeNull();
  });

  it("files the report again after it, so the table is current, and puts the focus back on its button", async () => {
    const { fetcher, plan, bodies } = await at();
    await press(BUTTON);
    await asked();
    plan.authors = [authorOf("agents", 750, "100%")];
    const release = held(fetcher, WRITE);
    find("[data-confirm-go]").click();
    await vi.waitFor(() => expect(words(row("authorship"))).toBe("Authorship running"));
    expect(find<HTMLFieldSetElement>("[data-declare-form]").disabled).toBe(false);
    release();
    await vi.waitFor(() => expect(cells().slice(1)).toEqual([["agents", "750", "0", "0", "0", "750", "100%"]]));
    await shown();
    expect(bodies(WRITE)).toEqual([{ draft: DRAFT, formats: ["md"] }]);
    expect([find("[data-declare-form]"), find("[data-declare-behind]"), document.activeElement]).toEqual([null, null, find(BUTTON)]);
    expect(useShellStore().said).toBe("Authorship: The new authorship result.");
  });

  it("says so, with the core's reason, when the report could not be filed again", async () => {
    const { plan } = await at({ refused: { authorship: "The disk is full." } });
    await press(BUTTON);
    await asked();
    await press("[data-confirm-go]");
    await vi.waitFor(() => expect(all("[data-check-detail] [role=alert]").map(words)).toEqual(["The author is declared, but this report has not been filed again, so it is from before.", "The disk is full."]));
    plan.refused = {};
    plan.filed = "2026-12-21T10:00:00+00:00";
    await press("[data-check-run]");
    await vi.waitFor(() => expect(all("[data-check-detail] [role=alert]")).toEqual([]));
  });

  it("does not speak of an older report when none was ever filed", async () => {
    await at({ checks: checksOf(), authors: [], refused: { authorship: "The disk is full." } });
    await press(BUTTON);
    await asked();
    await press("[data-confirm-go]");
    await vi.waitFor(() => expect(words(find("[data-declare-behind]"))).toBe("The author is declared, but this report has not been filed."));
  });

  it("keeps the form and says why when the core refuses, and files nothing", async () => {
    const { asked: sent } = await at({ steps: { versions: VERSIONS, writes: { [DECLARE]: { status: 422, body: { refusal: { reason: "refused", message: "Nothing here is unrecorded.", exit_code: 1 } } } } } });
    await press(BUTTON);
    await asked();
    await press("[data-confirm-go]");
    await vi.waitFor(() => expect(words(find("[data-declare-form] [role=alert]"))).toBe("Nothing here is unrecorded."));
    expect(sent(WRITE)).toEqual([]);
  });

  it("shows the core's notes, and leaves the focus where the person moved it", async () => {
    const answered = { payload: { verb: "draft dossier declare-author", command: "c", version: "9", draft: DRAFT, author: "agents", snapshot: null, units: 3, steps: 1, notes: ["An agent run is open."] }, snapshot: null, gate: null };
    const { fetcher } = await at({ steps: { versions: VERSIONS, writes: { [DECLARE]: { status: 200, body: answered } } } });
    await press(BUTTON);
    await asked();
    const release = held(fetcher, WRITE);
    await press("[data-confirm-go]");
    await vi.waitFor(() => expect(words(find("[data-declare-note]"))).toBe("An agent run is open."));
    row("uncited").focus();
    release();
    await vi.waitFor(() => expect(find("[data-declare-form]")).toBeNull());
    await shown();
    expect(document.activeElement).toBe(row("uncited"));
  });

  it("waits while another check runs", async () => {
    const { fetcher } = await at();
    await press(BUTTON);
    const release = held(fetcher, "/api/review/quotation/write");
    await press("[data-checks-all]");
    expect(find<HTMLFieldSetElement>("[data-declare-form]").disabled).toBe(true);
    release();
    await vi.waitFor(() => expect(find<HTMLFieldSetElement>("[data-declare-form]").disabled).toBe(false));
  });

  it("shows a refusal under the check when More is open too", async () => {
    await at({ refused: { authorship: "The disk is full." } });
    await unfold();
    await press("[data-check-more] [data-run='POST /api/review/authorship/write']");
    await press("[data-check-more] form button[type=submit]");
    await press(BUTTON);
    await asked();
    await press("[data-confirm-go]");
    await vi.waitFor(() => expect(all("[data-check-detail] > [role=alert]").map(words)).toEqual(["The disk is full."]));
  });
});

describe("the Contributors tint", () => {
  it("goes off once the declaration is written, and not when it is cancelled", async () => {
    const { fetcher } = await at();
    tintOf(DRAFT).on = true;
    await press(BUTTON);
    await asked();
    await press("[data-confirm-cancel]");
    expect(tintOf(DRAFT).on).toBe(true);
    await asked();
    find("[data-confirm-go]").click();
    await vi.waitFor(() => expect(calls(fetcher, DECLARE)).toBe(1));
    await vi.waitFor(() => expect(tintOf(DRAFT).on).toBe(false));
  });

  it("goes off, and the report is filed again, when the person left before the write answered", async () => {
    const { fetcher, router, bodies } = await at();
    const release = held(fetcher, DECLARE);
    tintOf(DRAFT).on = true;
    await press(BUTTON);
    await asked();
    find("[data-confirm-go]").click();
    await vi.waitFor(() => expect(calls(fetcher, DECLARE)).toBe(1));
    await router.push({ query: { step: "versions" } });
    await shown();
    expect([open(), tintOf(DRAFT).on]).toEqual([null, true]);
    release();
    await vi.waitFor(() => expect(bodies(WRITE)).toHaveLength(1));
    expect(tintOf(DRAFT).on).toBe(false);
  });

  it("is asked for again when it was loading as the declaration was written", async () => {
    const report = (declared: boolean) => ({
      verb: "review authorship", command: "c", version: "9", notice: "n", aid: "authorship", draft: DRAFT, units: 1, counted: "c", written: {}, notes: [],
      rows: [{ author: "agents", words: 1, equations: 0, code: 0, figures: 0, written: 1, kept: 1, share: 100, declared: Number(declared) }],
      tint: [{ line: 1, start: 0, end: 5, kind: "word", skill: declared ? "" : "survey-writer", text: "Twins", author: "agents", declared }],
    });
    const steps = { versions: VERSIONS, authorship: report(false) };
    const { fetcher, asked: sent } = await at({ steps });
    const read = "/api/review/authorship?draft=content%2Fdrafts%2Fdt-overview%2Fsurvey.md";
    const release = held(fetcher, read);
    const loading = toggleTint(DRAFT);
    await vi.waitFor(() => expect(sent(read)).toHaveLength(1));
    await press(BUTTON);
    await asked();
    await press("[data-confirm-go]");
    await vi.waitFor(() => expect(find("[data-declare-form]")).toBeNull());
    steps.authorship = report(true);
    release();
    await loading;
    expect(tintOf(DRAFT).on).toBe(true);
    expect(tintOf(DRAFT).ranges.map((range) => range.title)).toEqual(["Written by an agent (declared)"]);
    expect(sent(read)).toHaveLength(2);
  });

  it("stays on after another step's write", async () => {
    const { fetcher } = await stepsAt(observer, 1440, { steps: stepsAnswer() }, "?step=scope");
    await vi.waitFor(() => expect(find("[data-change-language]:not([disabled])")).not.toBeNull());
    tintOf(DRAFT).on = true;
    const before = calls(fetcher, "steps=true");
    find("[data-change-language]").click();
    await vi.waitFor(() => expect(find("[data-suggest]")).not.toBeNull());
    find("[data-suggest]").click();
    await vi.waitFor(() => expect(go()).not.toBeNull(), { timeout: 2000 });
    go().click();
    await vi.waitFor(() => expect(calls(fetcher, "steps=true")).toBe(before + 1));
    await settle();
    expect(tintOf(DRAFT).on).toBe(true);
  });
});

describe("Versions", () => {
  it("has no Declare author on Versions", async () => {
    await stepsAt(observer, 1440, { versions: VERSIONS }, "?step=versions");
    expect(all("[data-version] button").map(words)).toEqual(["Diff", "Diff", "Roll back…", "Back up…", "Diff", "Roll back…", "Back up…"]);
    expect(words(find("[data-versions]"))).not.toContain("Declare author");
  });
});
