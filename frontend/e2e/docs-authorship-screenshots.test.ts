import { spawnSync } from "node:child_process";

import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, it } from "vitest";

import { writeAsAnaAndBen } from "./authors-kit";
import { DESKTOP, go, OVERVIEW, PANE, PAPERS, READ, ROOT, SECOND, shot, SHOTS, size, SLOW, SURVEY, TOOLBAR, WEB, WIDTHS } from "./docs-shots";
import { type App, launch, pythonPath, textOf } from "./harness";

// A person's mark-revision, an agent run that wrote section 2, a milestone, then a person's edit in that section.
const HISTORY = `
import sys
from pathlib import Path
from chitragupta.core.draft.dossier._checkpoints import checkpoint
from chitragupta.core.draft.dossier._versions import MANUAL, MARK_REVISION, take
AGENT = ("claude-code", "docs")
draft, heading = Path(sys.argv[1]), sys.argv[2]
full = draft.read_text(encoding="utf-8")
start = full.index("## " + heading)
end = full.index("\\n## ", start) + 1
take(draft, trigger=MARK_REVISION, revision_label="re-ground after the sync", with_dossier=True)
draft.write_text(full[:start] + full[end:], encoding="utf-8")
checkpoint(draft, "start", None, AGENT)
draft.write_text(full, encoding="utf-8")
checkpoint(draft, "end", "draft-reviser", AGENT)
take(draft, trigger=MANUAL, label="sent to supervisor", with_dossier=True)
body = full.index("\\n\\n", start) + 2
sentence = full.index(". ", body) + 2
draft.write_text(full[:body] + "In short, a twin that drifts is worse than none. " + full[sentence:], encoding="utf-8")
`;

describe.skipIf(!SHOTS)("the docs' Versions and agent-text screenshots, on a copy of the sample project", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: ["--paragraphs", OVERVIEW, ...PAPERS], start: "" });
    page = app.page;
    const seeded = spawnSync(pythonPath(), ["-c", HISTORY, SURVEY, SECOND], {
      cwd: app.project,
      env: { ...process.env, PYTHONPATH: ROOT, CHITRAGUPTA_PROJECT: app.project },
      stdio: ["ignore", "inherit", "inherit"],
    });
    if (seeded.status !== 0) throw new Error(`seeding the history failed (${seeded.status ?? seeded.signal})`);
    await page.evaluate((widths) => {
      for (const [key, px] of Object.entries(widths)) localStorage.setItem(key, px);
    }, WIDTHS);
    await size(page, DESKTOP, "wide");
    await page.reload();
    await textOf(page, PANE, "asks you before");
  }, SLOW);

  afterAll(() => app?.close());

  it("Backup › Versions, agent-run checkpoints hidden behind the box", { timeout: SLOW }, async () => {
    await go(page, "#/drafts/dt-overview/survey?step=versions", "[data-versions] [data-version]");
    await shot(page, WEB, "versions-desktop");
  });

  it("Read view with the agent's untouched words tinted", { timeout: SLOW }, async () => {
    await go(page, "#/drafts/dt-overview/survey?step=content", `${READ} h1`);
    await page.locator(`${TOOLBAR} [data-tint]`).click();
    await page.waitForSelector(`${READ} mark.agent-tint`);
    await page.evaluate((read) => document.querySelector(`${read} mark.agent-tint`)!.scrollIntoView({ block: "start" }), READ);
    await shot(page, WEB, "authorship-tint-desktop");
  });
});

describe.skipIf(!SHOTS)("the docs' authors screenshot, on a copy of the sample project", () => {
  let app: App;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: ["--paragraphs", OVERVIEW, ...PAPERS], start: "" });
    writeAsAnaAndBen(app);
    await app.page.evaluate((widths) => {
      for (const [key, px] of Object.entries(widths)) localStorage.setItem(key, px);
    }, WIDTHS);
    await size(app.page, DESKTOP, "wide");
    await app.page.reload();
    await textOf(app.page, PANE, "asks you before");
  }, SLOW);

  afterAll(() => app?.close());

  it("Read view with each author's words tinted apart", { timeout: SLOW }, async () => {
    const { page } = app;
    await go(page, "#/drafts/dt-overview/survey?step=content", `${READ} h1`);
    await page.locator(`${TOOLBAR} [data-tint]`).click();
    for (const name of ["ana", "ben"]) await page.locator(`[data-author="${name}"]`).click();
    await page.waitForSelector(`${READ} mark[title="Written by ben"]`);
    await page.evaluate((read) => document.querySelector(`${read} mark[title="Written by ben"]`)!.scrollIntoView({ block: "center" }), READ);
    await shot(page, WEB, "authorship-authors-desktop");
  });
});
