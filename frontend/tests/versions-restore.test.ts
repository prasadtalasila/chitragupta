import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useShellStore } from "@/stores/shell";

import { alerts, asked, at, backup, backups, choose, confirmed, dialog, find, fresh, idle, inRow, LISTED, ONE, press, refusal, RESTORE, SENT, sending, UPLOAD, WHOLE } from "./backups-dom";
import { expectFolded, stubResizeObserver, unmountAll } from "./helpers";
import { settle, stubLanding } from "./landing-dom";
import { CONFIRMED, DRAFT, GATE, RESTORED } from "./steps-data";
import { calls } from "./steps-dom";
import { HISTORY, versionEntry, versions } from "./versions-data";
import { diff } from "./versions-diff-dom";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
  Element.prototype.scrollIntoView = vi.fn();
});

afterEach(unmountAll);

const SAVED = versionEntry(7, { label: RESTORED.snapshot, taken_by: "webapp-restore" });
const KEPT = backup("drafts-my-backup.tar.gz");
const fromFile = () => find("[data-backup-restore-file]");
const shaded = () => [...document.querySelectorAll<HTMLElement>("[data-version][data-new]")].map((row) => row.dataset.version);

describe("restoring from the Versions step", () => {
  it("restores from a row after the confirmation, then reads the versions, the steps and the backups again", async () => {
    const { plan, fetcher, sent, bodies } = await at(observer);
    const steps = calls(fetcher, "steps=true");
    press(inRow(ONE.archive, "restore"));
    await asked();
    expect(sent(RESTORE)).toHaveLength(0);
    plan.versions = versions([...HISTORY, SAVED]);
    await confirmed();
    await idle();
    expect(bodies("/api/confirm")).toEqual([{ route: RESTORE, body: { archive: ONE.archive } }]);
    expect(bodies(RESTORE)).toEqual([{ archive: ONE.archive, expect: CONFIRMED.expect }]);
    expect(shaded()).toEqual([`007-${RESTORED.snapshot}`]);
    expect(calls(fetcher, "steps=true")).toBe(steps + 1);
    expect(sent(LISTED)).toHaveLength(2);
    expect(useShellStore().said).toBe("Done: Restore");
    expect(document.activeElement).toBe(inRow(ONE.archive, "restore"));
    expectFolded();
  });

  it("closes an open report, which is then out of date", async () => {
    await at(observer);
    press(diff("001"));
    await idle();
    await vi.waitFor(() => expect(find("[data-change-report]")).not.toBeNull());
    press(inRow(ONE.archive, "restore"));
    await confirmed();
    await idle();
    expect(find("[data-change-report]")).toBeNull();
  });

  it("names each draft that fails its check when a backup held several", async () => {
    const file = GATE.files[0]!;
    const files = [file, { ...file, path: "content/drafts/b.md", ok: false, said: "1 citation is not in your corpus." }];
    await at(observer, { writes: { [RESTORE]: { status: 200, body: { ...RESTORED, gate: { ...RESTORED.gate, files } } } } });
    press(inRow(WHOLE.archive, "restore"));
    await confirmed();
    await idle();
    expect(find("[data-backups]").contains(find("[data-versions-done]"))).toBe(true);
    expect([...document.querySelectorAll("[data-versions-done] p")].map((found) => found.textContent)).toEqual(["Done: Restore", "content/drafts/b.md: 1 citation is not in your corpus."]);
  });

  it("reads the lists again when a restore is refused, and shows the server's words", async () => {
    const plan = { writes: { [RESTORE]: refusal("This changed after you confirmed it.", 409, "conflict") } };
    const { sent, plan: whole } = await at(observer, plan);
    press(inRow(ONE.archive, "restore"));
    await asked();
    whole.backups = backups([WHOLE]);
    await confirmed();
    await idle();
    expect(alerts()).toEqual(["This changed after you confirmed it."]);
    await vi.waitFor(() => expect(document.querySelectorAll("[data-backup]")).toHaveLength(1));
    expect(sent(LISTED)).toHaveLength(2);
    expect(document.activeElement).toBe(fromFile());
  });

  it.each([[3, null], [40, "0"]])("keeps the buttons in reach of a list of %i files, which the keyboard can scroll", async (count, tabindex) => {
    const details = Array.from({ length: count }, (_, at) => `It overwrites content/drafts/${at}.md.`);
    await at(observer, { writes: { "/api/confirm": { status: 200, body: { ...CONFIRMED, details } } } });
    press(inRow(WHOLE.archive, "restore"));
    await asked();
    const list = find<HTMLElement>("[data-confirm-write] ul");
    Object.defineProperties(list, { scrollHeight: { value: count * 20 }, clientHeight: { value: 200 } });
    observer.resize(list, 400, 200);
    await settle();
    expect(list.getAttribute("aria-label")).toBe("What this writes");
    expect(document.activeElement).toBe(find("[data-confirm-cancel]"));
    expect(list.children).toHaveLength(count);
    expect(list.classList.contains("overflow-y-auto")).toBe(true);
    expect(list.getAttribute("tabindex")).toBe(tabindex);
  });

  it("changes nothing when the person cancels", async () => {
    const { sent } = await at(observer);
    press(inRow(ONE.archive, "restore"));
    await asked();
    find("[data-confirm-cancel]").click();
    await settle();
    expect([sent(RESTORE).length, sent(LISTED).length]).toEqual([0, 1]);
    expect(document.activeElement).toBe(inRow(ONE.archive, "restore"));
  });

  it("asks before restoring a file from the author's computer, and shades it in the list when the person cancels", async () => {
    const { plan, sent, bodies } = await at(observer, { upload: { archive: KEPT.archive, said: "Kept." } });
    await dialog(fromFile());
    await choose(SENT);
    plan.backups = backups([KEPT, WHOLE, ONE]);
    press(sending());
    await asked();
    expect(find("[data-restore-file]")).toBeNull();
    expect(sent(UPLOAD).map(([path]) => new URLSearchParams(path.split("?")[1]).get("draft"))).toEqual([DRAFT]);
    expect(bodies("/api/confirm")).toEqual([{ route: RESTORE, body: { archive: KEPT.archive } }]);
    find("[data-confirm-cancel]").click();
    await idle();
    await vi.waitFor(() => expect(fresh()).toEqual([KEPT.archive]));
    expect(sent(RESTORE)).toHaveLength(0);
    expect(document.activeElement).toBe(fromFile());
  });

  it("reads the list again when an upload is stopped, since the file may have been kept", async () => {
    const { plan, sent } = await at(observer, { upload: "never" });
    await dialog(fromFile());
    await choose(SENT);
    press(sending());
    await settle();
    plan.backups = backups([KEPT, WHOLE, ONE]);
    find("[data-restore-cancel]").click();
    await vi.waitFor(() => expect(document.querySelectorAll("[data-backup]")).toHaveLength(3));
    expect(sent(LISTED)).toHaveLength(2);
    await dialog(fromFile());
    find("[data-restore-cancel]").click();
    await settle();
    expect(sent(LISTED)).toHaveLength(2);
  });

  it("has every other write wait while the confirmation is open", async () => {
    await at(observer);
    press(inRow(ONE.archive, "restore"));
    await asked();
    const off = (selector: string) => [...document.querySelectorAll<HTMLButtonElement>(selector)].map((found) => found.disabled);
    expect(off("[data-backup-restore]")).toEqual([true, false]);
    expect(off("[data-backup-download], [data-backup-everything], [data-backup-restore-file], [data-versions-snapshot]")).toEqual([true, true, true, true, true]);
    expect(new Set(off("[data-version-backup], [data-version-diff]"))).toEqual(new Set([true]));
  });
});

