import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { nextTick } from "vue";

import { useConfirmStore } from "@/stores/confirm";

import { asked, at, EXPORT, find, idle, inRow, press, WHOLE } from "./backups-dom";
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
    void useConfirmStore().open("/api/another", {}, { action: "Go" });
    await settle();
    expect(new Set(reasons())).toEqual(new Set([WAIT]));
    useConfirmStore().cancel();
    expect([reasonOf(find("[data-versions-snapshot]")), reasonOf(inRow(WHOLE.archive, "restore")), reasonOf(find("[data-version-diff]"))]).toEqual([WAIT, WAIT, null]);
    release();
    await idle();
    expect([reasons(), find("[data-versions]").textContent!.includes(WAIT)]).toEqual([[], false]);
  });

  it("is said at the PDF of a report while another action runs", async () => {
    const { fetcher } = await at(observer);
    find("[data-version-diff]").click();
    await vi.waitFor(() => expect(find("[data-change-pdf]")).not.toBeNull());
    await idle();
    expect(reasonOf(find("[data-change-pdf]"))).toBeNull();
    held(fetcher, EXPORT);
    press(find("[data-version-backup]"));
    await settle();
    expect(reasonOf(find("[data-change-pdf]"))).toBe(WAIT);
  });

  it.each([
    ["a snapshot", () => find("[data-versions-snapshot]")],
    ["a rollback", () => find("[data-version-rollback]")],
    ["a restore", () => inRow(WHOLE.archive, "restore")],
  ])("is not said while the dialog of %s waits for the person, and is once it runs", async (_, button) => {
    const { fetcher } = await at(observer);
    find("[data-version-diff]").click();
    await vi.waitFor(() => expect(find("[data-change-pdf]")).not.toBeNull());
    await idle();
    press(button());
    await vi.waitFor(() => expect(find("[data-confirm-write]")).not.toBeNull());
    const page = find("[data-versions]");
    expect([page.textContent!.includes(WAIT), page.hasAttribute("aria-busy")]).toEqual([false, false]);
    expect(document.querySelectorAll(LATER).length).toBeGreaterThan(5);
    const named = [...page.querySelectorAll("[aria-describedby]")].map((found) => found.getAttribute("aria-describedby")!);
    expect(named.filter((id) => !document.getElementById(id))).toEqual([]);
    const label = document.querySelector<HTMLInputElement>('[data-confirm-write] input[name="label"]');
    if (label) {
      label.value = "one";
      label.dispatchEvent(new Event("input"));
      await nextTick();
    }
    await asked();
    const answered = fetcher.getMockImplementation()!;
    let release: () => void = () => undefined;
    fetcher.mockImplementation((path) => (path.startsWith("/api/draft/dossier/") ? new Promise<void>((free) => (release = free)).then(() => answered(path)) : answered(path)));
    find("[data-confirm-go]").click();
    await settle();
    expect([page.textContent!.split(WAIT).length - 1, page.hasAttribute("aria-busy")]).toEqual([2, true]);
    release();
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
