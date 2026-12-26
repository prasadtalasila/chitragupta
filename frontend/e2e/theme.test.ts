import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, FIREFOX, launch, textOf } from "./harness";

const TOGGLE = 'header button[aria-label^="Use the"]';

// The colour drawn at the page's corner, which a browser that darkens pages changes and computed styles do not show.
async function drawn(app: App): Promise<number> {
  const shot = await app.page.screenshot({ encoding: "base64", clip: { x: 700, y: 60, width: 200, height: 200 } });
  const reader = await app.browser.newPage();
  try {
    return await reader.evaluate(async (data) => {
      const image = new Image();
      image.src = `data:image/png;base64,${data}`;
      await image.decode();
      const canvas = document.createElement("canvas");
      [canvas.width, canvas.height] = [image.width, image.height];
      const context = canvas.getContext("2d")!;
      context.drawImage(image, 0, 0);
      const { data: pixels } = context.getImageData(0, 0, image.width, image.height);
      return pixels.reduce((sum, value, index) => (index % 4 === 3 ? sum : sum + value), 0) / ((pixels.length / 4) * 3);
    }, shot);
  } finally {
    await reader.close();
    await app.page.bringToFront();
  }
}

async function press(page: Page): Promise<string> {
  await page.click(TOGGLE);
  return page.$eval(TOGGLE, (button) => button.getAttribute("aria-label")!);
}

describe("the theme button", () => {
  let app: App;

  beforeAll(async () => {
    app = await launch({ start: "" });
    await textOf(app.page, "header", "Connected");
  });

  afterAll(() => app?.close());

  it.skipIf(FIREFOX)("changes the page on every press on a dark system, and follows the system before the first", async () => {
    const { page } = app;
    await page.emulateMediaFeatures([{ name: "prefers-color-scheme", value: "light" }]);
    expect(await drawn(app)).toBeGreaterThan(200);
    await page.emulateMediaFeatures([{ name: "prefers-color-scheme", value: "dark" }]);
    await page.waitForSelector('header button[aria-label="Use the light theme"]');
    expect(await drawn(app)).toBeLessThan(60);
    for (let round = 0; round < 2; round++) {
      expect(await press(page)).toBe("Use the dark theme");
      expect(await drawn(app)).toBeGreaterThan(200);
      expect(await press(page)).toBe("Use the light theme");
      expect(await drawn(app)).toBeLessThan(60);
    }
  });

  it.skipIf(FIREFOX)("keeps the light theme light in a browser that darkens pages", async () => {
    const { page } = app;
    const session = await page.createCDPSession();
    await session.send("Emulation.setAutoDarkModeOverride", { enabled: true });
    expect(await press(page)).toBe("Use the dark theme");
    expect(await drawn(app)).toBeGreaterThan(200);
    await page.evaluate(() => (document.documentElement.style.colorScheme = "light"));
    expect(await drawn(app)).toBeLessThan(60);
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(app.problems).toEqual([]);
  });
});
