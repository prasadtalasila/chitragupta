import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { at, find, idle, inRow, press, WHOLE } from "./backups-dom";
import { stubResizeObserver, unmountAll } from "./helpers";
import { settle, stubLanding } from "./landing-dom";
import { reasonOf } from "./reasons-dom";
import { DIFF, held } from "./versions-diff-dom";

const WAIT = "Wait for the running action to finish.";
const UNREAD = "Back up… needs the list of backup files, which could not be read.";
const READING = "Back up… waits for the list of backup files, which is being read.";
const LATER = "[data-versions] button:disabled";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
  Element.prototype.scrollIntoView = vi.fn();
});

afterEach(unmountAll);

const reasons = () => [...document.querySelectorAll(LATER)].map(reasonOf);

describe("why a button of the Versions step is off", () => {
  it("is said in text at each button that waits for another action, and goes with it", async () => {
    const { fetcher } = await at(observer);
    expect(reasons()).toEqual([]);
    const release = held(fetcher, DIFF);
    find("[data-version-diff]").click();
    await settle();
    expect(reasons().length).toBeGreaterThan(8);
    expect(new Set(reasons())).toEqual(new Set([WAIT]));
    expect([reasonOf(find("[data-versions-snapshot]")), reasonOf(inRow(WHOLE.archive, "restore")), reasonOf(find("[data-version-diff]"))]).toEqual([WAIT, WAIT, null]);
    release();
    await idle();
    expect([reasons(), find("[data-versions]").textContent!.includes(WAIT)]).toEqual([[], false]);
  });

  it("is said at the PDF of a report while another action runs", async () => {
    await at(observer);
    find("[data-version-diff]").click();
    await vi.waitFor(() => expect(find("[data-change-pdf]")).not.toBeNull());
    await idle();
    expect(reasonOf(find("[data-change-pdf]"))).toBeNull();
    press(find("[data-versions-snapshot]"));
    await settle();
    expect(reasonOf(find("[data-change-pdf]"))).toBe(WAIT);
  });

  it("is that the backup files are being read, or could not be", async () => {
    await at(observer, { backups: "never" });
    expect(reasonOf(find("[data-version-backup]"))).toBe(READING);
    expect(find("[data-versions-snapshot]").parentElement!.textContent).toContain(READING);
    expect(reasonOf(find("[data-backup-everything]"))).toBe("Reading the backup files…");
    expect(reasons()).not.toContain(null);
    unmountAll();
    await at(observer, { backups: 500 });
    expect(reasonOf(find("[data-version-backup]"))).toBe(UNREAD);
    expect(reasonOf(find("[data-backup-everything]"))).toBe(find("[data-backups] [role=alert]").textContent);
  });
});
