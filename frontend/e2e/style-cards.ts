import { readFileSync, writeFileSync } from "node:fs";

import type { ElementHandle, Page } from "puppeteer-core";

export const STYLED = "It holds. Obviously the twin is comprised of three parts, and we utilize it.";

export const DISMISSED = "content/dossiers/dt-overview/survey/style-dismissed.md";
export const FIXED = "It holds. The twin comprises three parts, and we utilize it.";

export async function withStyleFindings(page: Page, path: string): Promise<void> {
  const text = readFileSync(path, "utf8");
  if (!text.includes(STYLED)) writeFileSync(path, text.replace("## 1. Introduction\n\n", `## 1. Introduction\n\n${STYLED}\n\n`));
  await page.reload();
}

// On the element, not at its coordinates: cards still arriving move the button between the measuring and the click.
async function press(button: ElementHandle<HTMLButtonElement>): Promise<void> {
  await button.evaluate((found) => found.click());
}

export async function clickOnCard(page: Page, rule: string, name: string): Promise<void> {
  const found = await page.waitForFunction(
    (wanted, label) => {
      const card = [...document.querySelectorAll("[data-style-card]")].find((each) => each.textContent?.includes(wanted));
      return [...(card?.querySelectorAll<HTMLButtonElement>("button") ?? [])].find((button) => button.textContent?.trim() === label && !button.disabled);
    },
    {},
    rule,
    name,
  );
  await press(found as unknown as ElementHandle<HTMLButtonElement>);
}

export async function openCard(page: Page, rule: string): Promise<void> {
  const found = await page.waitForFunction(
    (wanted) => [...document.querySelectorAll("[data-style-card]")].find((each) => each.textContent?.includes(wanted))?.querySelector("[data-row-toggle]"),
    {},
    rule,
  );
  const toggle = found as unknown as ElementHandle<HTMLButtonElement>;
  if ((await toggle.evaluate((button) => button.getAttribute("aria-expanded"))) === "false") await press(toggle);
}

export async function dismissOnCard(page: Page, rule: string, reason: string): Promise<void> {
  await openCard(page, rule);
  await clickOnCard(page, rule, "Dismiss here");
  await page.waitForSelector("[data-style-card] input");
  await page.type("[data-style-card] input", reason);
  await clickOnCard(page, rule, "Dismiss");
}
