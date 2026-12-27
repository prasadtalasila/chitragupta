import { execFileSync } from "node:child_process";
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import type { Page } from "puppeteer-core";

import type { App } from "./harness";
import { STYLED } from "./style-cards";

export const PAPERS = ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022", "sample_ml_anomaly_2023", "sample_std_interop_2021"] as const;
export const SURVEY = "content/drafts/dt-overview/survey.md";
const DOSSIER = "content/dossiers/dt-overview/survey";
export const STYLE = "#/drafts/dt-overview/survey?step=style&pane=draft";
export const PICKER = "[data-paper-picker]";
const ROOT = fileURLToPath(new URL("../..", import.meta.url));

export async function open(page: Page, tab: "check" | "papers", ready: string): Promise<void> {
  await page.evaluate((hash) => (location.hash = hash), `${STYLE}${tab === "papers" ? "&tab=papers" : ""}`);
  await page.waitForSelector(ready);
}

export function plantFindings(app: App): void {
  const path = join(app.project, SURVEY);
  const text = readFileSync(path, "utf8");
  writeFileSync(path, text.replace("## 1. Introduction\n\n", `## 1. Introduction\n\n${STYLED}\n\n`));
}

function python(app: App, argv: readonly string[], input = ""): void {
  const named = process.env.CHITRAGUPTA_PYTHON ?? "python3";
  execFileSync(named.includes("/") ? resolve(named) : named, argv, { cwd: app.project, env: { ...process.env, PYTHONPATH: ROOT, CHITRAGUPTA_PROJECT: app.project }, input, encoding: "utf8" });
}

// The seeded papers have no PDF hash, which a note's comparison with the paper needs.
export function plantNote(app: App, citekey: string, note: string): void {
  python(app, ["-c", "import sqlite3; con = sqlite3.connect('content/ledger.sqlite'); con.execute(\"UPDATE items SET pdf_hash = 'h1'\"); con.commit(); con.close()"]);
  python(app, ["-m", "chitragupta.draft", "style-notes", "write", citekey], note);
}

// What the drafting skill writes, and a line broken by hand under Conflicts.
export function plantPatterns(app: App, stray = ""): void {
  const path = join(app.project, DOSSIER, "style.md");
  const [head, rest] = readFileSync(path, "utf8").split("## Observed\n") as [string, string];
  const [, conflicts] = rest.split("## Conflicts with the writing standards\n") as [string, string];
  const observed = `- Opens each section with the problem, then the approach\n  seen-in: ${PAPERS[0]}, ${PAPERS[1]}, ${PAPERS[2]}\n- Defines a term where it is first used\n  seen-in: ${PAPERS[0]}, ${PAPERS[1]}\n`;
  writeFileSync(path, `${head}## Observed\n\n${observed}\n## Conflicts with the writing standards\n${conflicts}- pattern: Related work in the order of its dates\n  standard: §11, related work is grouped by theme\n  found-by: skill\n${stray}`);
}

export const learnt = (app: App) => existsSync(join(app.project, DOSSIER, "style.md"));
export const words = (page: Page, selector: string) => page.$eval(selector, (found) => (found as HTMLElement).innerText.replace(/\s+/g, " ").trim());

export async function pressText(page: Page, within: string, label: string): Promise<void> {
  const found = await page.waitForFunction(
    (where, wanted) => [...document.querySelectorAll<HTMLButtonElement>(`${where} button`)].find((each) => each.textContent?.trim() === wanted && !each.disabled),
    {},
    within,
    label,
  );
  await found.asElement()!.evaluate((each) => (each as HTMLElement).click());
}

export async function confirm(page: Page): Promise<void> {
  await page.waitForSelector("[data-confirm-go]:not([disabled])");
  await page.click("[data-confirm-go]");
  await page.waitForSelector("[data-confirm-write]", { hidden: true });
}

export async function check(page: Page): Promise<void> {
  await page.click("[data-style-check]");
  await page.waitForFunction(() => document.querySelector("[data-style-check]")?.textContent === "Check again");
}

export async function add(page: Page, id: string): Promise<void> {
  await page.click(`${PICKER} [data-pick="${id}"]:not([disabled])`);
}

export async function openPicker(page: Page): Promise<void> {
  await page.waitForSelector("[data-choose-papers]:not([aria-disabled])");
  await page.click("[data-choose-papers]");
  await page.waitForSelector(`${PICKER} [data-pick]`);
}

export async function counted(page: Page, said: string): Promise<void> {
  await page.waitForFunction((where, wanted) => document.querySelector(where)?.textContent?.includes(wanted), {}, `${PICKER} [data-count]`, said);
}
