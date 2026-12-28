import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { bufferKey, buffers } from "@/editor/buffers";
import { useConsoleStore } from "@/stores/console";
import { useShellStore } from "@/stores/shell";

import { expectFolded, stubResizeObserver, unmountAll } from "./helpers";
import { settle, stubLanding } from "./landing-dom";
import { DIFFED, DRAFT } from "./steps-data";
import { calls } from "./steps-dom";
import { DIFF, REDLINE, REPORT, MADE, SAME, CHANGES, NONE, FIRST, REFUSED, find, diff, card, heading, pdf, download, alerts, body, at, press } from "./versions-diff-dom";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
});

afterEach(() => {
  buffers.clear();
  unmountAll();
});

describe("Diff on the Versions step", () => {
  it("shows the change report above the list, headed by the version", async () => {
    const { router, bodies } = await at(observer);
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
    await at(observer);
    await press(diff("002"));
    expect(heading().textContent).toBe("Changes since 002 · end · draft-reviser");
    await press(diff("003-webapp-bind-20261214-095800-a3f1"));
    expect(heading().textContent).toBe("Changes since 003");
  });

  it("makes the PDF only when asked, then opens and downloads it", async () => {
    const { fetcher, bodies } = await at(observer);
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

  it("keeps the report when the PDF is refused", async () => {
    const { plan } = await at(observer, { writes: { [REDLINE]: REFUSED } });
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
    await at(observer, { writes: { [DIFF]: { status: 200, body: SAME } }, outputs: { [REPORT]: NONE } });
    await press(diff());
    expect(body()).toContain("No changes.");
    expect([pdf(), download()]).toEqual([null, null]);
  });

  it("shows one diff at a time, and none after Close", async () => {
    await at(observer);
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

  it("shows the server's words when a diff is refused, with no earlier report under them", async () => {
    const { plan } = await at(observer);
    await press(diff());
    plan.writes = { [DIFF]: REFUSED };
    await press(diff("002"));
    expect(alerts()).toEqual(["latexdiff is not installed."]);
    expect(card()).toBeNull();
    expect(document.activeElement).toBe(diff("002"));
  });

  it("says the editor has unsaved changes, which no diff reads", async () => {
    await at(observer);
    await press(diff());
    expect(card().textContent).not.toContain("unsaved");
    buffers.set(bufferKey(DRAFT), {} as never);
    await press(diff("002"));
    expect(find("[data-change-unsaved]").textContent).toBe("Save first: the editor has unsaved changes.");
  });

  it("does not repeat the report's own title, and sets its headings below the box's", async () => {
    await at(observer, { outputs: { [REPORT]: CHANGES.replaceAll("\n", "\r\n") } });
    await press(diff());
    expect(body()).not.toContain("review copy");
    expect(body()).toContain("4 words changed");
    const titles = [...document.querySelectorAll("[data-change-report] [data-read] :is(h1, h2, h3)")];
    expect(titles.map((found) => [found.textContent, found.getAttribute("aria-level")])).toEqual([["Sections", "4"]]);
  });

  it("shows a report whole when it does not start with a title", async () => {
    await at(observer, { outputs: { [REPORT]: "## Sections\n\n# Late\n" } });
    await press(diff());
    expect(body()).toMatch(/Sections\s*Late/);
  });

  it("says a file could not load when the report or the PDF cannot be read", async () => {
    const { fetcher } = await at(observer);
    await press(diff());
    const answered = fetcher.getMockImplementation()!;
    const lost = (part: string) => fetcher.mockImplementation((path) => (path.startsWith("/api/output?") && path.endsWith(part) ? Promise.resolve(new Response("{}", { status: 500 })) : answered(path)));
    lost(".pdf");
    await press(pdf());
    expect(alerts()).toEqual(["The file could not load (500)."]);
    expect([pdf().textContent, body()]).toEqual(["Make the PDF", expect.stringContaining("changed: 2. Two")]);
    lost(".md");
    await press(diff("002"));
    expect([alerts(), card()]).toEqual([["The file could not load (500)."], null]);
  });
});
