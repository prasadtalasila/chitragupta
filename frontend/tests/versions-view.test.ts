import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { stubResizeObserver, unmountAll } from "./helpers";
import { settle, stubLanding } from "./landing-dom";
import { stepsAt } from "./steps-dom";
import { agentRun, versionEntry } from "./versions-data";

let observer: ReturnType<typeof stubResizeObserver>;

const HISTORY = [
  versionEntry(1, { trigger: "mark-revision", taken_by: "mark-revision", revision_label: "re-ground", taken_at: "2026-12-10T12:38:26" }),
  agentRun(2, "end", "draft-reviser"),
  versionEntry(3, { label: "webapp-bind-20261214-095800-a3f1", taken_by: "webapp-bind", taken_at: "2026-12-14T09:58:00" }),
  agentRun(4, "end", null),
  versionEntry(5, { label: "sent to supervisor", taken_at: "2026-12-14T11:02:09" }),
  versionEntry(6, { label: "plain", has_dossier: false }),
];

function versions(entries = HISTORY) {
  return { verb: "draft dossier versions", command: "c", version: "9", dossier_versions: entries, notes: [] };
}

function rows(): string[][] {
  return [...document.querySelectorAll("[data-version]")].map((row) => [...row.querySelectorAll("td")].map((cell) => cell.textContent!.replace(/\s+/g, " ").trim()));
}

beforeEach(() => {
  observer = stubLanding();
});

afterEach(() => {
  unmountAll();
});

describe("the Versions step", () => {
  it("lists every version newest first with the year and minute, and offers to hide none", async () => {
    await stepsAt(observer, 1440, { versions: versions() }, "?step=versions");
    expect(document.querySelector('[data-step-view="versions"]')).not.toBeNull();
    expect(document.querySelector("[data-versions] input")).toBeNull();
    expect(rows()).toEqual([
      ["006", "14 Dec 2026 10:05", "manual", "plain (no dossier)", "DiffDeclare author…"],
      ["005", "14 Dec 2026 11:02", "manual", "sent to supervisor", "DiffRoll back…Declare author…"],
      ["004", "14 Dec 2026 10:05", "agent-run", "end · webapp turn (claude-code)", "DiffRoll back…Declare author…"],
      ["003", "14 Dec 2026 09:58", "webapp-bind", "", "DiffRoll back…Declare author…"],
      ["002", "14 Dec 2026 10:05", "agent-run", "end · draft-reviser", "DiffRoll back…Declare author…"],
      ["001", "10 Dec 2026 12:38", "mark-revision", "“re-ground”", "DiffRoll back…Declare author…"],
    ]);
  });

  it("opens the reviewer copy with the version as against, and the rollback with it as version", async () => {
    const { router } = await stepsAt(observer, 1440, { versions: versions() }, "?step=versions");
    document.querySelector<HTMLButtonElement>("[data-version-diff]")!.click();
    await settle();
    expect(router.currentRoute.value.query).toMatchObject({ step: "reviewer-copy", against: "006-plain" });
    await router.push({ query: { step: "versions" } });
    await settle();
    document.querySelector<HTMLButtonElement>("[data-version-rollback]")!.click();
    await settle();
    expect(router.currentRoute.value.query).toMatchObject({ step: "rollback", version: "005-sent-to-supervisor" });
  });

  it("says how to take a first snapshot when there is none", async () => {
    await stepsAt(observer, 1440, { versions: versions([]) }, "?step=versions");
    expect(document.querySelector("[data-versions-none]")?.textContent).toContain("No snapshots yet");
  });

  it("names the problem when the list cannot be read", async () => {
    await stepsAt(observer, 1440, { versions: 500 }, "?step=versions");
    expect(document.querySelector('[data-versions] [role="alert"]')).not.toBeNull();
  });

  it("says the server is not answering when it is offline", async () => {
    await stepsAt(observer, 1440, { versions: "offline" }, "?step=versions");
    expect(document.querySelector('[data-versions] [role="alert"]')?.textContent).toBe("The server is not answering.");
  });
});

describe("a version chosen in the table", () => {
  it("is filled in on the step it opened", async () => {
    await stepsAt(observer, 1440, { versions: versions() }, "?step=reviewer-copy&against=006-plain");
    document.querySelector<HTMLButtonElement>('[data-step-view] button')?.click();
    await settle();
    expect(document.querySelector<HTMLInputElement>("#command-field-against")?.value).toBe("006-plain");
  });
});
