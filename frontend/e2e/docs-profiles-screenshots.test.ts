import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, it } from "vitest";

import { clearConsole, go, launchSample, openWide, PAPERS, shot, SHOTS, SLOW, WEB } from "./docs-shots";
import type { App } from "./harness";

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
    await shot(page, WEB, "read-as-desktop", "[data-read-as-form]");
  });
});
