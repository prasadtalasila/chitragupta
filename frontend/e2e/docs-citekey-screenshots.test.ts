import { afterAll, beforeAll, describe, it } from "vitest";

import { check, LINE_14, openedIn, plantTheCitedPassages, point, previewSays } from "./citekey-kit";
import { launchSample, openWide, PAPERS, shot, SHOTS, SLOW, SURVEY, WEB } from "./docs-shots";
import type { App } from "./harness";

const PARAGRAPH = '[data-read-side] [data-read] > [data-line="5"]';
const ROOM_BELOW = 200;
const ROOM_BESIDE = 72;

describe.skipIf(!SHOTS)("the docs' picture of a citekey's preview, on a copy of the sample project", () => {
  let app: App;

  beforeAll(async () => {
    app = await launchSample({ papers: PAPERS });
    plantTheCitedPassages(app);
    check(app, SURVEY);
    await openWide(app);
  }, SLOW);

  afterAll(() => app?.close());

  it("Read view with the pointer on the citekey at line 14", { timeout: SLOW }, async () => {
    const { page } = app;
    await openedIn(page, SURVEY, "read");
    await point(page, { line: 14 });
    await previewSays(page, LINE_14);
    await shot(page, WEB, "citekey-preview-desktop", PARAGRAPH, ROOM_BELOW, ROOM_BESIDE);
  });
});
