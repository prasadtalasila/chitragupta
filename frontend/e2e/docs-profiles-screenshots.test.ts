import { spawnSync } from "node:child_process";
import { writeFileSync } from "node:fs";
import { join } from "node:path";

import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, it } from "vitest";

import { BOOK, clearConsole, go, launchSample, openWide, PAPERS, ROOT, shot, SHOTS, SLOW, WEB } from "./docs-shots";
import { type App, pythonPath } from "./harness";

const EDIT = "[data-edit-side]";

describe.skipIf(!SHOTS)("the docs' Profiles screenshots, on a copy of the sample project", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launchSample({ papers: PAPERS });
    page = app.page;
    await openWide(app);
  }, SLOW);

  afterAll(() => app?.close());

  it("a card of one's own open in Sections", { timeout: SLOW }, async () => {
    await go(page, "#/profiles/readers/cards/my-engineers", "[data-card-sections]");
    await clearConsole(page);
    await shot(page, WEB, "profiles-card-desktop", "[data-card-editor]", -1360);
  });

  it("the Read as… form beside a draft", { timeout: SLOW }, async () => {
    await go(page, "#/drafts/dt-overview/staleness-chapter?mode=edit", `${EDIT} [data-reader-card]`);
    await page.click(`${EDIT} [data-read-as]`);
    await page.waitForSelector("[data-read-as-add]:not(:disabled)");
    await page.select("[data-read-as-card]", "draft-reader");
    await shot(page, WEB, "read-as-desktop", "[data-read-as-form]");
  });

  it("a word an earlier chapter of a book marked as known", { timeout: SLOW }, async () => {
    const [one, two] = ["ch-vocabulary", "ch-staleness"];
    const at = (name: string, file: string) => join(app.project, BOOK.replace("/drafts/", "/dossiers/"), name, file);
    const cli = (...argv: string[]) => {
      const env = { ...process.env, PYTHONPATH: ROOT, CHITRAGUPTA_PROJECT: app.project };
      const done = spawnSync(pythonPath(), ["-m", ...argv], { cwd: app.project, env, encoding: "utf8" });
      if (done.status !== 0) throw new Error(done.stderr);
      return done.stdout;
    };
    const read = (name: string, quote: string) => {
      const draft = `${BOOK}/${name}.md`;
      cli("chitragupta.draft", "dossier", "init", draft, "--genre", "textbook-chapter");
      const found = { kind: "wording", term: "threshold push", quote, rule: "Explain at first use: threshold push", why: "New to this reader, who has met polling alone.", fix: "threshold push, which sends a value only when it moved far enough" };
      writeFileSync(at(name, "reader.json"), JSON.stringify({ card: "ece-me", section: null, findings: [found] }));
      return JSON.parse(cli("chitragupta.review", "reader", draft, "--card", "ece-me", "--formats", "md", "--json")) as { findings: { id: string }[] };
    };
    writeFileSync(join(app.project, BOOK, `${one}.md`), "# Vocabulary and levels of integration\n\nA shadow may learn of a change by threshold push.\n");
    const { findings } = read(one, "A shadow may learn of a change by threshold push.");
    cli("chitragupta.review", "reader", `${BOOK}/${one}.md`, "--card", "ece-me", "--knows", findings[0]!.id);
    read(two, "and threshold push, the seemingly sensible middle ground,");
    await go(page, `#/drafts/twin-basics/${two}?mode=edit`, `${EDIT} [data-status-dot="Reader"]`);
    await page.click(`${EDIT} [data-cards-filters-toggle]`);
    await page.waitForSelector('[data-menu-section="Reader"] [data-chip="settled"]');
    await page.click('[data-menu-section="Reader"] [data-chip="settled"]');
    await page.keyboard.press("Escape");
    await page.waitForSelector(`${EDIT} [data-reader-card][data-state="known"]`);
    await page.click(`${EDIT} [data-reader-card] [data-row-toggle]`);
    await page.waitForSelector("[data-settled-why]");
    await shot(page, WEB, "reader-known-since-desktop", `${EDIT} [data-reader-card]`);
  });
});
