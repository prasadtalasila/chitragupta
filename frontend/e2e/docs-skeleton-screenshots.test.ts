import { afterAll, beforeAll, describe, it } from "vitest";

import { go, launchSample, openWide, PAPERS, shot, SHOTS, SLOW, WEB } from "./docs-shots";
import type { App } from "./harness";
import * as kit from "./skeleton-kit";

const DELAY = /\*\*Point:\*\* Dashboards[^]*?\n\n/;

describe.skipIf(!SHOTS)("the documentation's screenshots of a skeleton", () => {
  let app: App;

  beforeAll(async () => {
    app = await launchSample({ papers: PAPERS });
    kit.cli(app.project, "init", kit.DRAFT, "--genre", "textbook-chapter", "--skeleton");
    kit.agentWritesTheSkeleton(app.project);
    const edited = kit.POINTS.replace(DELAY, "").replace("The network sets the budget.", "The budget comes from the decision.");
    kit.write(app.project, kit.DRAFT, edited);
    await openWide(app);
  }, SLOW);

  afterAll(() => app?.close());

  it("the Skeleton step, with what is left to settle beside the points", { timeout: SLOW }, async () => {
    await go(app.page, `${kit.PAGE}?step=skeleton`, kit.card("claim"));
    await app.page.waitForSelector(`${kit.STRIP} [data-expand]:not([disabled])`);
    await app.page.waitForFunction(() => {
      const cards = [...document.querySelectorAll("[data-source-card]")];
      return cards.length > 0 && !cards.some((card) => /not checked yet|re-checking/.test(card.textContent!)) && !document.querySelector("[data-cards-status]")!.textContent!.includes("checking");
    });
    await shot(app.page, WEB, "skeleton-desktop");
  });

  it("the approved points as a record, once the prose is written", { timeout: SLOW }, async () => {
    const reworded = JSON.parse(kit.cli(app.project, "points", kit.DRAFT, "--json")).uncertain as { id: string }[];
    kit.cli(app.project, "points", kit.DRAFT, ...reworded.flatMap(({ id }) => ["--settle", id, "same"]));
    kit.cli(app.project, "stage", kit.DRAFT, "expanding");
    kit.write(app.project, kit.DRAFT, `# Staleness\n\n## How old is a reading?\n\nA twin's value has an age, and the age grows between readings [@${kit.SYNC}].\n`);
    kit.cli(app.project, "stamp", kit.DRAFT);
    await app.page.reload();
    await go(app.page, `${kit.PAGE}?step=skeleton`, "[data-record-points] li");
    await shot(app.page, WEB, "skeleton-record-desktop");
  });
});
