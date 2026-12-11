import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { unmountAll } from "./helpers";
import { click, prepare, rows, settled, topicsAt } from "./topics-dom";
import { topicsServer, TWIN, USE } from "./topics-fixture";

beforeEach(prepare);
afterEach(() => unmountAll());

describe("the Drafts column", () => {
  const cells = () => [...document.querySelectorAll("[data-topic-row]")].map((row) => [row.getAttribute("data-label"), row.querySelector("[data-drafts]")?.textContent]);
  const withUse = (at = "/corpus/topics/table") => topicsAt(at, 1440, () => topicsServer(undefined, USE));

  it("shows used, rejected and unused per topic, and a dash when the summary lacks a topic", async () => {
    await withUse();
    expect(cells()).toEqual([["topic-0", "1 · 1 · 0"], ["topic-1", "—"], [TWIN, "3 · 1 · 1"], ["anomaly detection", "0 · 0 · 1"], ["interoperability standards", "2 · 0 · 2"]]);
    expect(document.querySelector('[data-sort="drafts"]')?.textContent).toBe("Drafts");
    expect(document.querySelector('[data-sort="drafts"]')?.getAttribute("title")).toBe("Papers in this topic that drafts used, rejected, or left unused");
  });

  it("leaves the table as it was when the summary request fails", async () => {
    await topicsAt();
    expect(document.querySelector('[data-sort="drafts"]')).toBeNull();
    expect(document.querySelectorAll("[data-drafts]")).toHaveLength(0);
    expect(rows()).toHaveLength(5);
  });

  it("sorts by used, dashes last whichever way", async () => {
    await withUse("/corpus/topics/table?groups=1");
    await click(document.querySelector('[data-sort="drafts"]') as HTMLElement);
    expect(rows()).toEqual(["anomaly detection", "topic-0", "interoperability standards", TWIN, "topic-1"]);
    await click(document.querySelector('[data-sort="drafts"]') as HTMLElement);
    expect(rows()).toEqual([TWIN, "interoperability standards", "topic-0", "anomaly detection", "topic-1"]);
  });

  it("ignores the edge family", async () => {
    const { topics } = await withUse();
    const before = cells();
    topics.setFamily("overlap", false);
    await settled();
    expect(cells()).toEqual(before);
    topics.setFamily("overlap", true);
    topics.setFamily("semantic", false);
    await settled();
    expect(cells()).toEqual(before);
  });
});
