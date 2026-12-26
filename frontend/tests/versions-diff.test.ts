import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { nextTick } from "vue";

import { bufferKey, buffers } from "@/editor/buffers";
import { useAgentStore } from "@/stores/agent";
import { useConsoleStore } from "@/stores/console";
import { useShellStore } from "@/stores/shell";

import { expectFolded, stubResizeObserver, unmountAll } from "./helpers";
import { settle, stubLanding } from "./landing-dom";
import { CONFIRMED, DIFFED, DRAFT, REDLINED, type StepsPlan } from "./steps-data";
import { calls, stepsAt } from "./steps-dom";
import { HISTORY, versionEntry, versions } from "./versions-data";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
});

afterEach(() => {
  buffers.clear();
  unmountAll();
});

const DIFF = "/api/draft/diff";
const REDLINE = "/api/draft/diff/redline";
const REPORT = DIFFED.report_file;
const PDF = REDLINED.redline;
const MADE = { ...REDLINED, report_file: REPORT };
const SAME = { ...DIFFED, has_changes: false };
const CHANGES = "# Changes since 1 — review copy\n\n4 words changed in 1 of 2 sections\n\n## Sections\n\n- changed: 2. Two\n";
const NONE = "# Changes since 1 — review copy\n\nNo changes.\n";
const FIRST = "001-before-the-review";
const LIST = [versionEntry(1, { label: "before the review" }), ...HISTORY.slice(1)];
const REFUSED = { status: 422, body: { refusal: { reason: "refused", message: "latexdiff is not installed.", exit_code: 1 } } };

const find = <T extends HTMLElement = HTMLButtonElement>(selector: string) => document.querySelector<T>(selector)!;
const diff = (name = FIRST) => find(`[data-version="${name}"] [data-version-diff]`);
const card = () => find<HTMLElement>("[data-change-report]");
const heading = () => find<HTMLElement>("[data-change-report] h3");
const pdf = () => find("[data-change-pdf]");
const download = () => find("[data-change-download]");
const alerts = (within = "[data-versions]") => [...document.querySelectorAll(`${within} [role="alert"]`)].map((found) => found.textContent);
const body = () => find<HTMLElement>("[data-change-report] [data-read]").textContent;

describe("Diff on the Versions step", () => {
  async function at(plan: StepsPlan = {}) {
    const whole: StepsPlan = Object.assign(plan, { versions: plan.versions ?? versions(LIST), outputs: { [REPORT]: CHANGES, [PDF]: "%PDF", ...plan.outputs }, writes: { [REDLINE]: { status: 200, body: MADE }, ...plan.writes } });
    const found = await stepsAt(observer, 1440, whole, "?step=versions");
    const bodies = (path: string) => found.fetcher.mock.calls.filter(([asked]) => asked === path).map((call) => JSON.parse(String((call as unknown as [string, RequestInit])[1].body)));
    return { ...found, plan: whole, bodies };
  }

  async function press(button: HTMLButtonElement): Promise<void> {
    button.focus();
    button.click();
    await vi.waitFor(() => expect(find("[data-versions]").hasAttribute("aria-busy")).toBe(false));
    await vi.dynamicImportSettled();
    await settle();
  }

  function held(fetcher: Awaited<ReturnType<typeof at>>["fetcher"], route: string): () => void {
    const answered = fetcher.getMockImplementation()!;
    let release: () => void = () => undefined;
    fetcher.mockImplementation((path) => (path === route ? new Promise<void>((free) => (release = free)).then(() => answered(path)) : answered(path)));
    return () => release();
  }

  it("shows the change report above the list, headed by the version", async () => {
    const { router, bodies } = await at();
    await press(diff());
    expect(bodies(DIFF)).toEqual([{ draft: DRAFT, against: FIRST }]);
    expect(heading().textContent).toBe("Changes since 001 · before the review");
    expect(document.activeElement).toBe(heading());
    expect(body()).toContain("changed: 2. Two");
    expect(card().compareDocumentPosition(find("[data-versions] table")) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(router.currentRoute.value.query.step).toBe("versions");
    expect(useConsoleStore().last?.command).toBe(DIFFED.command);
    expectFolded();
  });

  it("heads the report with what the row says about the version, and only its number when it says nothing", async () => {
    await at();
    await press(diff("002"));
    expect(heading().textContent).toBe("Changes since 002 · end · draft-reviser");
    await press(diff("003-webapp-bind-20261214-095800-a3f1"));
    expect(heading().textContent).toBe("Changes since 003");
  });

  it("makes the PDF only when asked, then opens and downloads it", async () => {
    const { fetcher, bodies } = await at();
    const opened = vi.fn(() => null);
    vi.stubGlobal("open", opened);
    const clicked = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
    await press(diff());
    expect([pdf().textContent, download()]).toEqual(["Make the PDF", null]);
    expect(calls(fetcher, REDLINE)).toBe(0);
    await press(pdf());
    expect(bodies(REDLINE)).toEqual([{ draft: DRAFT, against: FIRST }]);
    expect(pdf().textContent).toBe("Open the PDF");
    expect(document.activeElement).toBe(pdf());
    expect(useShellStore().said).toBe("Done: Make the PDF");
    pdf().click();
    expect(opened).toHaveBeenCalledTimes(1);
    download().click();
    expect((clicked.mock.contexts[0] as HTMLAnchorElement).download).toBe("survey.diff.pdf");
    expect(calls(fetcher, REDLINE)).toBe(1);
    expectFolded();
  });

  it("shows that the PDF is being made, with the report readable and the other writes waiting", async () => {
    const { fetcher } = await at();
    await press(diff());
    const release = held(fetcher, REDLINE);
    pdf().click();
    await nextTick();
    expect([pdf().textContent, pdf().getAttribute("aria-busy"), pdf().disabled]).toEqual(["Making the PDF…", "true", false]);
    expect(body()).toContain("changed: 2. Two");
    expect([diff("002").disabled, find("[data-versions-snapshot]").disabled, find("[data-change-close]").disabled]).toEqual([true, true, false]);
    pdf().click();
    diff().click();
    await vi.waitFor(() => expect(calls(fetcher, REDLINE)).toBe(1));
    expect(calls(fetcher, DIFF)).toBe(2);
    find("[data-change-close]").click();
    await settle();
    expect([card(), document.activeElement]).toEqual([null, diff()]);
    release();
    await settle();
    expect([card(), diff("002").disabled, useShellStore().said]).toEqual([null, false, ""]);
  });

  it("keeps the report when the PDF is refused", async () => {
    const { plan } = await at({ writes: { [REDLINE]: REFUSED } });
    await press(diff());
    await press(pdf());
    expect(alerts("[data-change-report]")).toEqual(["latexdiff is not installed."]);
    expect(alerts()).toHaveLength(1);
    expect([pdf().textContent, download()]).toEqual(["Make the PDF", null]);
    expect(body()).toContain("changed: 2. Two");
    expect(useConsoleStore().last?.failed).toBe(true);
    expectFolded();
    plan.writes = { [REDLINE]: { status: 200, body: MADE } };
    await press(pdf());
    expect(alerts()).toEqual([]);
    expect(pdf().textContent).toBe("Open the PDF");
  });

  it("says there are no changes, with no PDF to make", async () => {
    await at({ writes: { [DIFF]: { status: 200, body: SAME } }, outputs: { [REPORT]: NONE } });
    await press(diff());
    expect(body()).toContain("No changes.");
    expect([pdf(), download()]).toEqual([null, null]);
  });

  it("shows the report the PDF was made with, when the draft changed after the first", async () => {
    const { plan } = await at();
    await press(diff());
    plan.outputs![REPORT] = CHANGES.replace("2. Two", "3. Three");
    await press(pdf());
    expect(body()).toContain("changed: 3. Three");
  });

  it("offers no PDF when nothing is left to redline by the time it is asked for", async () => {
    const { plan } = await at();
    await press(diff());
    plan.outputs![REPORT] = NONE;
    plan.writes = { [REDLINE]: { status: 200, body: { ...MADE, has_changes: false, redline: null } } };
    await press(pdf());
    expect(body()).toContain("No changes.");
    expect([pdf(), download()]).toEqual([null, null]);
    expect(document.activeElement).toBe(heading());
  });

  it("shows one diff at a time, and none after Close", async () => {
    await at();
    await press(diff());
    await press(pdf());
    await press(diff("002"));
    expect(document.querySelectorAll("[data-change-report]")).toHaveLength(1);
    expect(heading().textContent).toContain("002");
    expect(document.activeElement).toBe(heading());
    expect([pdf().textContent, download()]).toEqual(["Make the PDF", null]);
    find("[data-change-close]").click();
    await settle();
    expect(card()).toBeNull();
    expect(document.activeElement).toBe(diff("002"));
  });

  it("reads the changes afresh when the same version is compared again", async () => {
    const { plan } = await at();
    await press(diff());
    await press(pdf());
    plan.outputs![REPORT] = CHANGES.replace("2. Two", "3. Three");
    await press(diff());
    expect(body()).toContain("changed: 3. Three");
    expect([pdf().textContent, document.activeElement]).toEqual(["Make the PDF", heading()]);
  });

  it("shows the server's words when a diff is refused, with no earlier report under them", async () => {
    const { plan } = await at();
    await press(diff());
    plan.writes = { [DIFF]: REFUSED };
    await press(diff("002"));
    expect(alerts()).toEqual(["latexdiff is not installed."]);
    expect(card()).toBeNull();
    expect(document.activeElement).toBe(diff("002"));
  });

  it("closes the report when a write may have changed the draft or the versions", async () => {
    await at({ writes: { "/api/confirm": { status: 200, body: CONFIRMED } } });
    await press(diff());
    const back = find(`[data-version="${FIRST}"] [data-version-rollback]`);
    back.focus();
    back.click();
    await vi.waitFor(() => expect(find("[data-confirm-go]:not([disabled])")).not.toBeNull(), { timeout: 2000 });
    expect(card()).not.toBeNull();
    find("[data-confirm-go]").click();
    await vi.waitFor(() => expect(find("[data-versions]").hasAttribute("aria-busy")).toBe(false));
    await settle();
    expect(card()).toBeNull();
    expect(document.activeElement).toBe(back);
  });

  const rollback = { draft: DRAFT, version: "001", saved_as: "002", restored: [] };

  it("closes the report and reads the list again when the agent changes the draft", async () => {
    const { plan } = await at();
    await press(diff());
    plan.versions = versions([...LIST, versionEntry(7)]);
    useAgentStore().items.push({ kind: "rollback", id: 1, rollback } as never);
    await settle();
    expect(card()).toBeNull();
    expect(document.activeElement).toBe(diff());
    expect(find('[data-version="007"]')).not.toBeNull();
  });

  it("leaves focus alone when the report closed was not being read", async () => {
    await at();
    await press(diff());
    find("[data-versions-declare]").focus();
    useAgentStore().items.push({ kind: "rollback", id: 1, rollback } as never);
    await settle();
    expect([card(), document.activeElement]).toEqual([null, find("[data-versions-declare]")]);
  });

  it("compares again when the draft changed while a diff ran", async () => {
    const { fetcher } = await at();
    const release = held(fetcher, DIFF);
    diff().click();
    await vi.waitFor(() => expect(calls(fetcher, DIFF)).toBe(1));
    useAgentStore().items.push({ kind: "rollback", id: 1, rollback } as never);
    await settle();
    release();
    await vi.waitFor(() => expect(calls(fetcher, DIFF)).toBe(2));
    expect(card()).toBeNull();
    release();
    await vi.waitFor(() => expect(card()).not.toBeNull());
  });

  it("says the editor has unsaved changes, which no diff reads", async () => {
    await at();
    await press(diff());
    expect(card().textContent).not.toContain("unsaved");
    buffers.set(bufferKey(DRAFT), {} as never);
    await press(diff("002"));
    expect(find("[data-change-unsaved]").textContent).toBe("Save first: the editor has unsaved changes.");
  });
});
