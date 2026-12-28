import { appendFileSync, existsSync, readdirSync, readFileSync, rmSync } from "node:fs";
import { join } from "node:path";

import type { ElementHandle, HTTPRequest, Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, atWidth, hasHorizontalScroll, launch, seriousViolations } from "./harness";
import { answered } from "./page-checks";

const SURVEY = "content/drafts/dt-overview/survey.md";
const AT = "#/drafts/dt-overview/survey";
const VERSIONS = "[data-versions-snapshot]:not([disabled])";
const CONFIRM = "[data-confirm-write]";
const READY = `${CONFIRM} [data-confirm-go]:not([disabled])`;
const RESTORE = "[data-restore-file]";
const EVERYTHING = "[data-everything]";
const EDITED = "A sentence written after the snapshot. ";
const MINE = "\nA note of mine.\n";
const LABEL = "before the edit";
const LIST = "/api/draft/dossier/backups";
const UPLOAD = `${LIST}/upload`;

async function go(page: Page, hash: string, ready: string): Promise<void> {
  await page.evaluate((to) => (location.hash = to), hash);
  await page.waitForSelector(ready);
}

const words = (page: Page, selector: string) => page.$eval(selector, (found) => found.textContent!.replace(/\s+/g, " ").trim());
const gone = (page: Page, selector: string) => page.waitForFunction((where) => !document.querySelector(where), {}, selector);
const focused = (page: Page, selector: string) => page.waitForFunction((where) => document.activeElement?.matches(where), {}, selector);
const backups = (project: string) => readdirSync(project).filter((name) => name.endsWith(".tar.gz")).sort();

async function choose(page: Page, file: string): Promise<void> {
  const picker = (await page.$(`${RESTORE} input[type=file]`)) as ElementHandle<HTMLInputElement>;
  await picker.uploadFile(file);
}

// What the browser hands the page when files are let go over it.
function drop(page: Page, files: { name: string; base64: string }[]): Promise<void> {
  return page.$eval(`${RESTORE} [data-restore-drop]`, (target, all) => {
    const held = new DataTransfer();
    for (const { name, base64 } of all) held.items.add(new File([Uint8Array.from(atob(base64), (each) => each.charCodeAt(0))], name));
    for (const kind of ["dragover", "drop"]) target.dispatchEvent(new DragEvent(kind, { dataTransfer: held, bubbles: true, cancelable: true }));
  }, files);
}

describe("a draft's versions and backups, on a copy of the sample project", () => {
  let app: App;
  let page: Page;
  let atSnapshot: string;
  // The snapshot's row: the first save keeps a version of its own after it.
  let row: string;
  let archive: string;

  const draft = () => readFileSync(join(app.project, SURVEY), "utf8");
  const steering = () => join(app.project, "content/dossiers/dt-overview/survey/steering.md");
  const savedFirst = () => backups(app.project).find((name) => name.startsWith("drafts-before-restore-"))!;
  const downloaded = () => join(app.downloads, archive);

  beforeAll(async () => {
    app = await launch({ sample: true, papers: [], start: "" });
    page = app.page;
    atSnapshot = draft();
    await go(page, `${AT}?step=versions`, VERSIONS);
  });

  afterAll(() => app?.close());

  it("takes a snapshot under the label given", async () => {
    await page.click("[data-versions-snapshot]");
    await page.waitForSelector(`${CONFIRM} input[name="label"]`);
    await page.type(`${CONFIRM} input[name="label"]`, LABEL);
    await page.waitForSelector(READY);
    await page.click(READY);
    await page.waitForSelector("[data-version][data-new]");
    expect(await words(page, "[data-version][data-new]")).toContain(LABEL);
    row = `[data-version="${await page.$eval("[data-version][data-new]", (found) => found.getAttribute("data-version"))}"]`;
    expect(app.problems).toEqual([]);
  });

  it("takes no second one while nothing has changed, says so as the dialog opens, and still starts a revision pass", async () => {
    const taken = await page.$$eval("[data-version]", (found) => found.length);
    await page.click(VERSIONS);
    await page.waitForFunction((where) => document.querySelector(where)?.textContent?.includes("so there is no new version to take."), {}, CONFIRM);
    expect(await words(page, CONFIRM)).toContain(`No text, TikZ figure or dossier note has changed since 001, ${LABEL}`);
    await page.type(`${CONFIRM} input[name="label"]`, "round two");
    await page.waitForFunction((where) => document.querySelector(where)?.textContent?.includes("so there is no new version to take."), {}, CONFIRM);
    expect(await page.$(READY)).toBeNull();
    expect(await seriousViolations(page)).toEqual([]);
    await page.click(`${CONFIRM} input[name="new_revision"]`);
    await page.waitForSelector(READY);
    expect(await words(page, READY)).toBe("Start a revision pass");
    await page.click(READY);
    await page.waitForSelector("[data-versions-done]");
    expect(await words(page, "[data-versions-done]")).toBe(`No text, TikZ figure or dossier note has changed since 001, ${LABEL}. No new version was taken. A new revision pass was started: round two.`);
    expect(await page.$$eval("[data-version]", (found) => found.length)).toBe(taken);
    expect(readFileSync(join(app.project, "content/dossiers/dt-overview/survey/retrieval.md"), "utf8")).toContain("| revision | round two |");
    expect(app.problems).toEqual([]);
  });

  it("shows what changed since that snapshot, after an edit", async () => {
    await go(page, `${AT}?step=content&mode=edit`, ".cm-content");
    await (await page.waitForSelector(".cm-content ::-p-text(The phrase)"))!.click();
    await page.keyboard.press("Home");
    await page.keyboard.type(EDITED);
    await page.click("[data-editor-save]");
    await page.waitForFunction(() => document.querySelector("[data-edit-side]")?.textContent?.includes("Saved on disk"));
    expect(draft()).toContain(EDITED.trim());

    await go(page, `${AT}?step=versions`, VERSIONS);
    await page.click(`${row} [data-version-diff]`);
    await page.waitForSelector("[data-change-report] [data-line]");
    expect(await words(page, "[data-change-report] h3")).toContain(LABEL);
    expect(await words(page, "[data-change-report]")).toContain("6 words changed in 1 of 8 sections");
    expect(app.problems).toEqual([]);
  });

  it("backs that snapshot up into a file, and downloads the file byte for byte", async () => {
    await page.waitForSelector(`${row} [data-version-backup]:not([disabled])`);
    await page.click(`${row} [data-version-backup]`);
    await page.waitForSelector("[data-backup][data-new] [data-backup-download]:not([disabled])");
    archive = await page.$eval("[data-backup][data-new]", (found) => found.getAttribute("data-backup")!);
    expect(backups(app.project)).toEqual([archive]);
    await page.click("[data-backup][data-new] [data-backup-download]");
    const kept = readFileSync(join(app.project, archive));
    await expect.poll(() => existsSync(downloaded()) && readFileSync(downloaded()).equals(kept), { timeout: 20_000 }).toBe(true);
    expect(app.problems).toEqual([]);
  });

  it.each([
    [1440, "wide"],
    [390, "narrow"],
  ])("scrolls nothing sideways and has no serious or critical axe-core violation at %i px, with a report open and in each dialog", async (width, tier) => {
    const clean = async (where: string) => {
      expect(await hasHorizontalScroll(page), where).toBe(false);
      for (const theme of ["dark", "light"]) {
        await page.evaluate((mode) => (document.documentElement.dataset.theme = mode), theme);
        expect(await seriousViolations(page), `${where}, ${theme}`).toEqual([]);
      }
    };
    await atWidth(page, width, tier);
    await page.waitForSelector("[data-backup] [data-backup-restore]");
    if (await page.$("[data-change-close]")) await page.click("[data-change-close]");
    await gone(page, "[data-change-report]");
    await page.click(`${row} [data-version-diff]:not([disabled])`);
    await page.waitForSelector("[data-change-report] [data-line]");
    await clean("the report");
    for (const [button, dialog] of [
      ["[data-versions-snapshot]", CONFIRM],
      [`${row} [data-version-rollback]`, READY],
      ["[data-backup-everything]", EVERYTHING],
      ["[data-backup-restore-file]", RESTORE],
      ["[data-backup] [data-backup-restore]", READY],
    ] as const) {
      await page.waitForSelector(`${button}:not([disabled])`);
      await page.click(`${button}:not([disabled])`);
      await page.waitForSelector(dialog);
      await clean(button);
      await page.keyboard.press("Escape");
      await gone(page, '[role="dialog"]');
      await focused(page, button);
    }
    await atWidth(page, 1440, "wide");
    await page.waitForSelector("[data-backup] [data-backup-restore]:not([disabled])");
    expect(app.problems).toEqual([]);
  });

  it("changes nothing when an upload is cancelled part way", async () => {
    const before = draft();
    const held: HTTPRequest[] = [];
    const hold = (request: HTTPRequest) => void (new URL(request.url()).pathname === UPLOAD ? held.push(request) : request.continue());
    // Firefox reports no failure for a request held here, so the page notes how its upload ended.
    await page.evaluate((path) => {
      const send = window.fetch;
      window.fetch = (...asked) => {
        const answer = send(...asked);
        if (!String(asked[0]).includes(path)) return answer;
        window.fetch = send;
        void answer.then(() => "answered", (error: Error) => error.name).then((end) => (document.body.dataset.uploadEnded = end));
        return answer;
      };
    }, UPLOAD);
    await page.setRequestInterception(true);
    page.on("request", hold);
    await page.click("[data-backup-restore-file]");
    await page.waitForSelector(RESTORE);
    await choose(page, downloaded());
    await page.click("[data-restore-send]:not([disabled])");
    await page.waitForFunction((where) => document.querySelector(`${where} [role=status]`)?.textContent === "Uploading…", {}, RESTORE);
    await expect.poll(() => held.length).toBe(1);
    // The page reads the list again, since the server may have kept the file.
    const listed = page.waitForResponse((response) => new URL(response.url()).pathname === LIST);
    await page.click("[data-restore-cancel]");
    await gone(page, '[role="dialog"]');
    await focused(page, "[data-backup-restore-file]");
    await page.waitForSelector('body[data-upload-ended="AbortError"]');
    await held[0]!.continue().catch(() => undefined);
    page.off("request", hold);
    await page.setRequestInterception(false);
    await listed;
    expect(app.problems.splice(0).filter((problem) => !/^failed .*\/backups\/upload\?/.test(problem))).toEqual([]);
    expect(await page.$(CONFIRM)).toBeNull();
    expect(backups(app.project)).toEqual([archive]);
    expect(draft()).toBe(before);
  });

  it("takes one file dropped on the restore dialog, refuses two, and asks before it restores", async () => {
    const before = draft();
    const file = { name: archive, base64: readFileSync(downloaded()).toString("base64") };
    await page.click("[data-backup-restore-file]");
    await page.waitForSelector(RESTORE);
    await drop(page, [file, file]);
    await page.waitForSelector(`${RESTORE} [role=alert]`);
    expect(await words(page, `${RESTORE} [role=alert]`)).toBe("Drop one file, the backup itself.");
    expect(await page.$("[data-restore-send][disabled]")).not.toBeNull();
    await drop(page, [file]);
    await page.waitForSelector("[data-restore-send]:not([disabled])");
    expect(await words(page, `${RESTORE} [role=status]`)).toBe(archive);
    await page.click("[data-restore-send]");
    await page.waitForSelector(READY);
    expect(await words(page, CONFIRM)).toContain(SURVEY);
    await page.click(`${CONFIRM} [data-confirm-cancel]`);
    await gone(page, '[role="dialog"]');
    expect(draft()).toBe(before);
    expect(app.problems).toEqual([]);
  });

  it("brings a deleted draft back from the downloaded file on Home, as it was at the snapshot", async () => {
    await go(page, "#/", "[data-home-restore]:not([disabled])");
    // Versions asks for the draft's backups again after each upload, and would find no draft.
    await answered(page);
    rmSync(join(app.project, SURVEY));
    // A restore saves only what it would change.
    appendFileSync(steering(), MINE);
    for (const name of backups(app.project)) rmSync(join(app.project, name));
    await page.click("[data-home-restore]");
    await page.waitForSelector(RESTORE);
    await choose(page, downloaded());
    await page.click("[data-restore-send]:not([disabled])");
    await page.waitForSelector(READY);
    expect(existsSync(join(app.project, SURVEY))).toBe(false);
    expect(await words(page, CONFIRM)).toContain("What is here now of dt-overview/survey is saved first, in a new backup file in the project folder.");
    await page.click(READY);
    await page.waitForSelector("[data-home-restored]");
    const saved = savedFirst();
    expect(await words(page, "[data-home-restored]")).toContain(`Done: RestoreWhat was here of dt-overview/survey was saved first, in ${saved}.`);
    expect(draft()).toBe(atSnapshot);
    expect(readFileSync(steering(), "utf8")).not.toContain(MINE);
    await go(page, AT, "[data-read] [data-line]");
    expect(await words(page, "[data-read]")).not.toContain(EDITED.trim());
    expect(app.problems).toEqual([]);
  });

  it("brings back what that restore overwrote, from the file it saved first", async () => {
    const saved = savedFirst();
    await go(page, `${AT}?step=versions`, `[data-backup="${saved}"]`);
    expect(await words(page, `[data-backup="${saved}"]`)).toContain("no drafts, files of 1 dossier");
    await page.click(`[data-backup="${saved}"] [data-backup-restore]`);
    await page.waitForSelector(READY);
    await page.click(READY);
    await expect.poll(() => readFileSync(steering(), "utf8"), { timeout: 20_000 }).toContain(MINE);
    await page.waitForSelector(VERSIONS);
    expect(draft()).toBe(atSnapshot);
    expect(app.problems).toEqual([]);
  });
});
