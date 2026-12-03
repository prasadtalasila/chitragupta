import type { Page } from "puppeteer-core";
import { expect } from "vitest";

import { atWidth, visiblePanes, widthOf } from "./harness";

export async function threePanes(page: Page): Promise<void> {
  await page.waitForFunction(() => [...document.querySelectorAll("[data-pane]")].filter((pane) => pane.checkVisibility()).length === 3);
  expect(await visiblePanes(page)).toEqual(["corpus", "paper", "agent"]);
}

export async function resetWidePanes(page: Page): Promise<void> {
  await page.evaluate(() => {
    localStorage.setItem("chitragupta.layout.workspace.corpus", "260");
    localStorage.setItem("chitragupta.layout.workspace.corpus.collapsed", "false");
    localStorage.setItem("chitragupta.layout.agent", "380");
    localStorage.setItem("chitragupta.layout.workspace.agent.collapsed", "false");
  });
  await page.reload();
  await atWidth(page, 1440, "wide");
  await threePanes(page);
}

export async function dragHandle(page: Page, label: string, dx: number): Promise<void> {
  const box = await page.$eval(`[aria-label="${label}"]`, (handle) => {
    const rect = handle.getBoundingClientRect();
    return { x: rect.x + rect.width / 2, y: rect.y + rect.height / 2 };
  });
  await page.mouse.move(box.x, box.y);
  await page.mouse.down();
  await page.mouse.move(box.x + dx, box.y, { steps: 10 });
  await page.mouse.up();
  await page.mouse.move(box.x, box.y + 300);
}

export async function expectFarKept(
  page: Page,
  handle: string,
  sign: -1 | 1,
  far: string,
  key: string,
  collapsedKey: string,
  expected: number,
  strip: string,
): Promise<void> {
  await resetWidePanes(page);
  const paper = await widthOf(page, "#paper");
  await dragHandle(page, handle, sign * (paper - 380 + 250));
  expect(Math.abs((await widthOf(page, far)) - expected)).toBeLessThan(2);
  expect(await page.$(`[aria-label="${strip}"]`)).toBeNull();
  expect(await page.evaluate((k, ck) => [localStorage.getItem(k), localStorage.getItem(ck)], key, collapsedKey)).toEqual([String(expected), "false"]);
  expect(await widthOf(page, "#paper")).toBeGreaterThan(379.5);
  await page.reload();
  await page.waitForSelector('body [data-tier="wide"]');
  await threePanes(page);
  expect(Math.abs((await widthOf(page, far)) - expected)).toBeLessThan(2);
}

export async function expectOwnCollapse(page: Page, handle: string, dx: number, pane: string, strip: string): Promise<void> {
  await dragHandle(page, handle, dx);
  await page.waitForSelector(`[aria-label="${strip}"]`);
  expect(await widthOf(page, pane)).toBeLessThan(60);
  await page.locator(`[aria-label="${strip}"]`).click();
  await threePanes(page);
}
