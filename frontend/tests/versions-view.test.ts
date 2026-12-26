import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useConsoleStore } from "@/stores/console";
import { useShellStore } from "@/stores/shell";

import { expectFolded, stubResizeObserver, unmountAll } from "./helpers";
import { settle, stubLanding } from "./landing-dom";
import { CONFIRMED, DRAFT, ROLLED, SNAPPED, type StepsPlan } from "./steps-data";
import { calls, stepsAt } from "./steps-dom";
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

  it("opens the reviewer copy with the version as against", async () => {
    const { router } = await stepsAt(observer, 1440, { versions: versions() }, "?step=versions");
    document.querySelector<HTMLButtonElement>("[data-version-diff]")!.click();
    await settle();
    expect(router.currentRoute.value.query).toMatchObject({ step: "reviewer-copy", against: "006-plain" });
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

const SNAPSHOT = "/api/draft/dossier/snapshot";
const ROLLBACK = "/api/draft/dossier/rollback/force";
const TAKEN = versionEntry(5, { label: "before" });
const SAVED = versionEntry(7, { label: "before-rollback", taken_by: "before-rollback" });

describe("a write from the Versions step", () => {
  const find = <T extends HTMLElement = HTMLButtonElement>(selector: string) => document.querySelector<T>(selector)!;
  const top = () => find("[data-versions-snapshot]");
  const rollback = (name = "005-sent-to-supervisor") => find(`[data-version="${name}"] [data-version-rollback]`);
  const alerts = () => [...document.querySelectorAll('[data-versions] [role="alert"]')].map((found) => found.textContent);
  const fresh = () => [...document.querySelectorAll<HTMLElement>("[data-version][data-new]")].map((row) => row.dataset.version);

  async function at(plan: StepsPlan, query = "?step=versions") {
    const { router, fetcher } = await stepsAt(observer, 1440, plan, query);
    const bodies = (path: string) => fetcher.mock.calls.filter(([found]) => found === path).map((call) => JSON.parse(String((call as unknown as [string, RequestInit])[1].body)));
    return { router, fetcher, bodies };
  }

  function press(button: HTMLButtonElement): void {
    button.focus();
    button.click();
  }

  async function ready(): Promise<void> {
    await vi.waitFor(() => expect(find("[data-confirm-go]:not([disabled])")).not.toBeNull(), { timeout: 2000 });
  }

  async function label(words: string): Promise<void> {
    await settle();
    const box = find<HTMLInputElement>('[data-confirm-write] input[name="label"]');
    box.value = words;
    box.dispatchEvent(new Event("input"));
  }

  async function confirmed(): Promise<void> {
    await ready();
    find("[data-confirm-go]").click();
    await vi.waitFor(() => expect(find("[data-versions]").hasAttribute("aria-busy")).toBe(false));
    await settle();
  }

  it("takes a snapshot from the top button and shades the new row", async () => {
    const plan: StepsPlan = { versions: versions(HISTORY.slice(0, 4)) };
    const { router, bodies } = await at(plan);
    expect(find("[data-versions] h3").textContent).toBe("Versions in this project");
    press(top());
    await settle();
    expect(find("[data-confirm-write] h2").textContent).toBe("Take a snapshot");
    expect(find("[data-confirm-write]").textContent).toContain("Give the label first.");
    await label("before");
    find('[data-confirm-write] input[name="new_revision"]').click();
    plan.versions = versions([...HISTORY.slice(0, 4), TAKEN]);
    await confirmed();
    expect(bodies(SNAPSHOT)).toEqual([{ draft: DRAFT, label: "before", new_revision: true, expect: CONFIRMED.expect }]);
    expect(fresh()).toEqual(["005-before"]);
    expect(find("[data-new] td").textContent).toBe("005, new");
    expect(router.currentRoute.value.query.step).toBe("versions");
    expect(document.activeElement).toBe(top());
    expect(useShellStore().said).toBe("Done: Take a snapshot, 005-before.");
    expect(find("[data-versions-done]")).toBeNull();
    expect(useConsoleStore().last?.command).toBe(SNAPPED.payload.command);
    expectFolded();
  });

  it("rolls back from a row without leaving the step", async () => {
    const plan: StepsPlan = { versions: versions() };
    const { router, fetcher, bodies } = await at(plan);
    const steps = calls(fetcher, "steps=true");
    press(rollback());
    plan.versions = versions([...HISTORY, SAVED]);
    await confirmed();
    expect(bodies(ROLLBACK)).toEqual([{ draft: DRAFT, version: "005-sent-to-supervisor", expect: CONFIRMED.expect }]);
    expect(router.currentRoute.value.query.step).toBe("versions");
    expect(calls(fetcher, "steps=true")).toBe(steps + 1);
    expect(fresh()).toEqual(["007-before-rollback"]);
    expect(document.activeElement).toBe(rollback());
    expect(useShellStore().said).toBe("Done: Roll back, 005-sent-to-supervisor.");
    expectFolded();
  });

  it("puts focus on the new row's Roll back when the row it came from is gone", async () => {
    const plan: StepsPlan = { versions: versions() };
    await at(plan);
    press(rollback());
    plan.versions = versions([...HISTORY.filter((entry) => entry.number !== 5), SAVED]);
    await confirmed();
    expect(document.activeElement).toBe(rollback("007-before-rollback"));
  });

  it("leaves focus where the person moved it while the write ran", async () => {
    const plan: StepsPlan = { versions: versions() };
    await at(plan);
    press(rollback());
    await ready();
    find("[data-confirm-go]").click();
    await vi.waitFor(() => expect(find("[data-confirm-write]")).toBeNull());
    find("[data-versions-declare]").focus();
    await settle();
    expect(document.activeElement).toBe(find("[data-versions-declare]"));
  });

  it("changes nothing when the person cancels", async () => {
    const { fetcher } = await at({ versions: versions() });
    const [lists, before] = [calls(fetcher, "/dossier/versions"), rows()];
    press(rollback());
    await ready();
    find("[data-confirm-cancel]").click();
    await settle();
    expect([calls(fetcher, ROLLBACK), calls(fetcher, "/dossier/versions")]).toEqual([0, lists]);
    expect(rows()).toEqual(before);
    expect([fresh(), alerts(), top().disabled]).toEqual([[], [], false]);
    expect(document.activeElement).toBe(rollback());
  });

  it("shows the server's words when a write is refused, and lets the person try again", async () => {
    const refused = { refusal: { reason: "conflict", message: "This changed after you confirmed it.", exit_code: 1 } };
    const plan: StepsPlan = { versions: versions(), writes: { [ROLLBACK]: { status: 409, body: refused } } };
    await at(plan);
    press(rollback());
    await confirmed();
    expect(alerts()).toEqual(["This changed after you confirmed it."]);
    expect(fresh()).toEqual([]);
    expect(useShellStore().said).toBe("");
    plan.writes = {};
    plan.versions = versions([...HISTORY, SAVED]);
    press(rollback());
    await confirmed();
    expect(alerts()).toEqual([]);
    expect(fresh()).toEqual(["007-before-rollback"]);
  });

  it("shows a label's refusal in the dialog, which stays open for another", async () => {
    const plan: StepsPlan = { versions: versions(), writes: { "/api/confirm": { status: 400, body: { refusal: { reason: "refused", message: "Give it a word.", exit_code: 1 } } } } };
    await at(plan);
    press(top());
    await label("12");
    await vi.waitFor(() => expect(find('[data-confirm-write] [role="alert"]')?.textContent).toBe("Give it a word."), { timeout: 2000 });
    expect(find("[data-confirm-go]").disabled).toBe(true);
    plan.writes = {};
    await label("before");
    await ready();
    expect(find('[data-confirm-write] [role="alert"]')).toBeNull();
  });

  it("has the other write buttons wait while one runs", async () => {
    await at({ versions: versions() });
    const writes = () => [...document.querySelectorAll<HTMLButtonElement>("[data-versions-snapshot], [data-version-rollback]")];
    press(top());
    await settle();
    expect(writes().map((found) => found.disabled)).toEqual([false, true, true, true, true, true]);
    expect(find("[data-versions]").getAttribute("aria-busy")).toBe("true");
    find("[data-confirm-cancel]").click();
    await settle();
    expect(writes().some((found) => found.disabled)).toBe(false);
    press(rollback());
    await settle();
    expect(writes().map((found) => found.disabled)).toEqual([true, false, true, true, true, true]);
  });

  it("starts nothing when the button is pressed again while its own write runs", async () => {
    const { fetcher } = await at({ versions: versions() });
    press(rollback());
    rollback().click();
    await ready();
    expect(calls(fetcher, "/api/confirm")).toBe(1);
  });

  it("says the write worked when the list cannot be read again, and keeps the old one", async () => {
    const plan: StepsPlan = { versions: versions() };
    await at(plan);
    press(top());
    await label("before");
    plan.versions = "offline";
    await confirmed();
    expect(find("[data-versions-done]").textContent).toBe("Done: Take a snapshot, 005-before.");
    expect(alerts()).toEqual(["The server is not answering."]);
    expect(rows()).toHaveLength(6);
    plan.versions = versions([...HISTORY, SAVED]);
    press(rollback());
    await confirmed();
    expect(alerts()).toEqual([]);
    expect(find("[data-versions-done]")).toBeNull();
  });

  it("shows and says the core's notes, and what the check of the draft rolled back to found", async () => {
    const note = "[warning] Rolled back, but 1 file is still to be placed: content/drafts/dt-overview/survey.md.";
    const failed = { ...ROLLED.gate, problem: "No ledger.", files: [{ ...ROLLED.gate.files[0]!, ok: false, said: "1 of 4 citations is not in your corpus." }] };
    const body = { ...ROLLED, payload: { ...ROLLED.payload, notes: [note] }, gate: failed };
    await at({ versions: versions(), writes: { [ROLLBACK]: { status: 200, body } } });
    press(rollback());
    await confirmed();
    const words = ["Done: Roll back, 005-sent-to-supervisor.", note, "No ledger.", failed.files[0]!.said];
    expect([...document.querySelectorAll("[data-versions-done] p")].map((found) => found.textContent)).toEqual(words);
    expect(useShellStore().said).toBe(words.join(" "));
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
