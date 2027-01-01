import { spawnSync } from "node:child_process";

import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, it } from "vitest";

import { writeAsAnaAndBen } from "./authors-kit";
import { clearConsole, go, launchSample, openWide, OVERVIEW, PAPERS, READ, ROOT, SECOND, shot, SHOTS, SLOW, SURVEY, WEB } from "./docs-shots";
import { type App, pythonPath } from "./harness";
import { clickTool } from "./page-checks";

// A person's mark-revision, a skill that wrote section 2, a milestone, then a person's edit in that section.
const HISTORY = `
import sqlite3
import sys
from pathlib import Path
from chitragupta.core.draft.dossier._runs import finish_skill, mark_run
from chitragupta.core.draft.dossier._versions import take
from chitragupta.core.draft.snapshots import MANUAL, MARK_REVISION
AGENT = ("claude-code", "docs")
# The seed gives one paper a failed parse, whose citekeys Read would mark as unknown.
with sqlite3.connect("content/ledger.sqlite") as ledger:
    ledger.execute("UPDATE items SET status = 'parsed'")
draft, heading = Path(sys.argv[1]), sys.argv[2]
full = draft.read_text(encoding="utf-8")
start = full.index("## " + heading)
end = full.index("\\n## ", start) + 1
take(draft, trigger=MARK_REVISION, revision_label="re-ground after the sync", with_dossier=True)
draft.write_text(full[:start] + full[end:], encoding="utf-8")
mark_run(draft, "start", None, AGENT)
draft.write_text(full, encoding="utf-8")
finish_skill(draft, "draft-reviser", AGENT)
take(draft, trigger=MANUAL, label="sent to supervisor", with_dossier=True)
body = full.index("\\n\\n", start) + 2
sentence = full.index(". ", body) + 2
draft.write_text(full[:body] + "In short, a twin that drifts is worse than none. " + full[sentence:], encoding="utf-8")
`;

describe.skipIf(!SHOTS)("the docs' Versions and agent-text screenshots, on a copy of the sample project", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launchSample({ papers: ["--paragraphs", OVERVIEW, ...PAPERS] });
    page = app.page;
    const seeded = spawnSync(pythonPath(), ["-c", HISTORY, SURVEY, SECOND], {
      cwd: app.project,
      env: { ...process.env, PYTHONPATH: ROOT, CHITRAGUPTA_PROJECT: app.project },
      stdio: ["ignore", "inherit", "inherit"],
    });
    if (seeded.status !== 0) throw new Error(`seeding the history failed (${seeded.status ?? seeded.signal})`);
    await openWide(app);
  }, SLOW);

  afterAll(() => app?.close());

  it("Backup › Versions with a backup file, then with what changed since the first version", { timeout: SLOW }, async () => {
    const versions = "#/drafts/dt-overview/survey?step=versions";
    await go(page, versions, '[data-version^="002"] [data-version-backup]:not([disabled])');
    await page.click('[data-version^="002"] [data-version-backup]');
    await page.waitForSelector("[data-backup][data-new]");
    await page.reload();
    await go(page, versions, '[data-version^="002"] [data-version-backup]:not([disabled])');
    await page.waitForSelector("[data-backup] [data-backup-download]:not([disabled])");
    await shot(page, WEB, "versions-desktop");
    await page.click('[data-version^="001"] [data-version-diff]');
    await page.waitForSelector("[data-change-report] [data-line]");
    await clearConsole(page);
    await shot(page, WEB, "versions-diff-desktop");
  });

  it("Read view with the agent's untouched words tinted", { timeout: SLOW }, async () => {
    await go(page, "#/drafts/dt-overview/survey?step=content", `${READ} h1`);
    await clickTool(page, "tint");
    await page.waitForSelector(`${READ} mark.agent-tint`);
    await page.evaluate((read) => document.querySelector(`${read} mark.agent-tint`)!.scrollIntoView({ block: "start" }), READ);
    await shot(page, WEB, "authorship-tint-desktop", "[data-pane]:has([data-read-side])", -400);
  });
});

describe.skipIf(!SHOTS)("the docs' authors screenshot, on a copy of the sample project", () => {
  let app: App;

  beforeAll(async () => {
    app = await launchSample({ papers: ["--paragraphs", OVERVIEW, ...PAPERS] });
    writeAsAnaAndBen(app);
    await openWide(app);
  }, SLOW);

  afterAll(() => app?.close());

  it("Read view with each author's words tinted apart", { timeout: SLOW }, async () => {
    const { page } = app;
    await go(page, "#/drafts/dt-overview/survey?step=content", `${READ} h1`);
    await clickTool(page, "tint");
    for (const name of ["ana", "ben"]) await page.locator(`[data-author="${name}"]`).click();
    await page.waitForSelector(`${READ} mark[title="Written by ben"]`);
    await page.evaluate((read) => document.querySelector(`${read} mark[title="Written by ben"]`)!.scrollIntoView({ block: "center" }), READ);
    await shot(page, WEB, "authorship-authors-desktop", "[data-pane]:has([data-read-side])", -200);
  });
});
