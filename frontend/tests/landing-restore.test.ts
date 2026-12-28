import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useLandingStore } from "@/stores/landing";
import { useShellStore } from "@/stores/shell";

import { alerts, asked, choose, confirmed, dialog, find, refusal, RESTORE, SENT, sending, UPLOAD } from "./backups-dom";
import { PASSING, PASSING_TITLE } from "./draft-dom";
import { expectFolded, stubResizeObserver, unmountAll } from "./helpers";
import { BOOKS, LIST, type Plan } from "./landing-data";
import { button, landingAt, settle, stubLanding, treeItem, treeLabels } from "./landing-dom";
import { reasonOf } from "./reasons-dom";
import { RESTORED } from "./steps-data";
import { held } from "./versions-diff-dom";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
});

afterEach(unmountAll);

const KEPT = "The file is kept in the project folder: drafts-my-backup.tar.gz.";
const EMPTY = { ...LIST, dossiers: [] };
const restore = () => find("[data-home-restore]");
const told = () => [...document.querySelectorAll("[data-home-restored] p")].map((found) => found.textContent);

async function home(width = 1440, plan: Plan = {}) {
  const found = await landingAt(observer, width, Object.assign(plan, { upload: plan.upload ?? { archive: "drafts-my-backup.tar.gz", said: KEPT } }));
  const sent = (part: string) => (found.fetcher.mock.calls as unknown as [string, RequestInit][]).filter(([path]) => path.startsWith(part));
  return { ...found, sent, plan };
}

async function upload(): Promise<void> {
  await dialog(restore());
  await choose(SENT);
  press();
  await asked();
}

function press(): void {
  sending().focus();
  sending().click();
}

describe("restoring from Home", () => {
  it.each([1440, 1200, 390])("has Restore from a file at the top of Continue at %ipx", async (width) => {
    await home(width);
    const top = find<HTMLElement>("#continue-title").parentElement!;
    expect(top.contains(restore())).toBe(true);
    expect(restore().textContent!.trim()).toBe("Restore from a file…");
    expect(Boolean(button("New draft"))).toBe(width !== 1440);
    if (width !== 1440) expect(top.contains(button("New draft"))).toBe(true);
  });

  it("restores any backup, then reads the drafts again", async () => {
    const { plan, sent } = await home(1440, { list: EMPTY });
    expect(treeLabels()).not.toContain("No genre recorded");
    await upload();
    expect(sent(UPLOAD).map(([path]) => path)).toEqual([`${UPLOAD}name=My+backup.tar.gz`]);
    const reads = [sent("/api/draft/dossier/list").length, sent("/api/review/index").length, sent("/api/draft/dossier/status").length];
    plan.list = LIST;
    await confirmed();
    await vi.waitFor(() => expect(treeLabels()).toContain("No genre recorded"));
    await vi.waitFor(() => expect([sent("/api/draft/dossier/list").length, sent("/api/review/index").length, sent("/api/draft/dossier/status").length]).toEqual(reads.map((count) => count + 1)));
    expect(JSON.parse(String(sent(RESTORE)[0]![1].body))).toMatchObject({ archive: "drafts-my-backup.tar.gz" });
    expect(told()).toEqual(["Done: Restore"]);
    expect(useShellStore().said).toBe("Done: Restore");
    expect(document.activeElement).toBe(restore());
    expectFolded();
  });

  const WRITTEN = { ...RESTORED, payload: { ...RESTORED.payload, new: [PASSING], overwrite: ["content/review/x.md"] } };

  it.each([[1440], [390]])("opens the groups that hold the restored drafts at %ipx, and no other the person closed", async (width) => {
    const [passing, ...others] = LIST.dossiers;
    const { plan } = await home(width, { list: { ...LIST, dossiers: others }, restore: { status: 200, body: WRITTEN } });
    if (treeItem("No genre recorded").getAttribute("aria-expanded") === "true") treeItem("No genre recorded").click();
    await settle();
    await upload();
    plan.list = { ...LIST, dossiers: [passing, ...others] };
    await confirmed();
    await vi.waitFor(() => expect(treeLabels()).toContain(PASSING_TITLE));
    expect(["Tutorial", "No genre recorded"].map((label) => treeItem(label).getAttribute("aria-expanded"))).toEqual(["true", "false"]);
    treeItem("Tutorial").click();
    await settle();
    await useLandingStore().load();
    await settle();
    expect(treeItem("Tutorial").getAttribute("aria-expanded")).toBe("false");
  });

  it("says beside the button that it waits for its own restore", async () => {
    const { fetcher } = await home();
    expect(reasonOf(restore())).toBeNull();
    const release = held(fetcher, RESTORE);
    await upload();
    find("[data-confirm-go]").click();
    await settle();
    expect([(restore() as HTMLButtonElement).disabled, reasonOf(restore())]).toEqual([true, "Wait for the restore to finish."]);
    release();
    await vi.waitFor(() => expect((restore() as HTMLButtonElement).disabled).toBe(false));
    expect(reasonOf(restore())).toBeNull();
  });

  it("opens them in a project that had no draft", async () => {
    const { plan } = await home(390, { list: EMPTY, books: { ...BOOKS, books: [] }, restore: { status: 200, body: WRITTEN } });
    await upload();
    plan.list = LIST;
    await confirmed();
    await vi.waitFor(() => expect(treeLabels()).toContain(PASSING_TITLE));
  });

  it("says where the file is kept when the person cancels, and drops it at the next restore", async () => {
    const { sent } = await home();
    await upload();
    const lists = sent("/api/draft/dossier/list").length;
    find("[data-confirm-cancel]").click();
    await settle();
    expect(told()).toEqual(["Nothing was restored.", KEPT]);
    expect(sent("/api/draft/dossier/list")).toHaveLength(lists);
    expect(document.activeElement).toBe(restore());
    await dialog(restore());
    expect(told()).toEqual([]);
  });

  it("shows why a restore was refused, and reads the drafts again, since some may be there", async () => {
    const { sent } = await home(1440, { restore: refusal("Permission denied.") });
    await upload();
    const lists = sent("/api/draft/dossier/list").length;
    await confirmed();
    expect(alerts()).toEqual(["Permission denied."]);
    expect(sent("/api/draft/dossier/list")).toHaveLength(lists + 1);
    expect(told()).toEqual([]);
  });

  it("shows what the core added", async () => {
    const note = "[warning] a was not joined.";
    await home(1440, { restore: { status: 200, body: { ...RESTORED, payload: { ...RESTORED.payload, notes: [note] }, gate: null } } });
    await upload();
    await confirmed();
    expect(told()).toEqual(["Done: Restore", note]);
    expect(useShellStore().said).toBe(`Done: Restore. ${note}`);
  });

  it("leaves focus where the person moved it while the restore ran", async () => {
    const { fetcher } = await home();
    await upload();
    const answered = fetcher.getMockImplementation()!;
    let release: () => void = () => undefined;
    fetcher.mockImplementation((path) => (path === RESTORE ? new Promise<void>((free) => (release = free)).then(() => answered(path)) : answered(path)));
    find("[data-confirm-go]").click();
    await settle();
    expect(restore().disabled).toBe(true);
    const box = find<HTMLInputElement>('input[aria-label^="Find a paper"]');
    box.focus();
    release();
    await vi.waitFor(() => expect(restore().disabled).toBe(false));
    await settle();
    expect(document.activeElement).toBe(box);
  });
});
