import { execFileSync } from "node:child_process";
import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

import type { Page } from "puppeteer-core";

import { type App, pythonPath } from "./harness";
import { confirm, PAPERS, pressText, SURVEY, words } from "./style-kit";

export { confirm, PAPERS, pressText, SURVEY, words };

export const FACTORY = "sample_dt_factory_2022";
export const ANOMALY = "sample_ml_anomaly_2023";
export const INTEROP = "sample_std_interop_2021";
export const DOSSIER = "content/dossiers/dt-overview/survey";
export const FIGURES = "content/drafts/dt-overview/figures";
const ROOT = fileURLToPath(new URL("../..", import.meta.url));

export async function open(page: Page, query: string, ready: string, draft = "survey"): Promise<void> {
  await page.evaluate((hash) => (location.hash = hash), `#/drafts/dt-overview/${draft}?${query}`);
  await page.waitForSelector(ready);
}

export function cli(app: App, argv: readonly string[]): void {
  execFileSync(pythonPath(), argv, { cwd: app.project, env: { ...process.env, PYTHONPATH: ROOT, CHITRAGUPTA_PROJECT: app.project }, encoding: "utf8" });
}

export function edit(app: App, path: string, change: (text: string) => string): void {
  const whole = join(app.project, path);
  writeFileSync(whole, change(readFileSync(whole, "utf8")));
}

export const kept = (app: App, path: string) => readFileSync(join(app.project, path), "utf8");

// Two figures, one of them in the draft, and a marker with no file.
export function plantFigures(app: App): void {
  cli(app, ["-m", "chitragupta.figure", "new", FIGURES, "flow", "--layout", "pipeline"]);
  cli(app, ["-m", "chitragupta.figure", "new", FIGURES, "loop", "--layout", "control-loop"]);
  edit(app, SURVEY, (text) => text.replace("## 2. ", "<!-- figure: figures/flow -->\n\n<!-- figure: figures/lost -->\n\n## 2. "));
}

// Something for each upkeep job to find: a renamed citekey, a paper no longer cited, a claim in its quote's words and
// an acronym.
export function plantUpkeep(app: App): void {
  cli(app, ["-c", `import sqlite3; con = sqlite3.connect('content/ledger.sqlite'); con.execute("INSERT INTO renames VALUES ('${ANOMALY}', '${FACTORY}', 'pdf_hash', 0, '2026-12-01')"); con.commit(); con.close()`]);
  edit(app, SURVEY, (text) => text.replaceAll(INTEROP, "sample_dt_sync_2023").replace("## 2. ", "It ends with an Override Log Review (OLR).\n\n## 2. "));
  edit(app, `${DOSSIER}/evidence.md`, (text) => text.replace(/claim: event-driven[^\n]*/, "claim: on every read a twin that knows it is stale must say so"));
}

export const said = (page: Page, job: string) => words(page, `[data-job="${job}"] [data-job-said]`);

export async function chooseTab(page: Page, name: string): Promise<void> {
  const found = await page.waitForFunction((wanted) => [...document.querySelectorAll<HTMLElement>("[data-working-notes] > [role=tablist] [role=tab]")].find((each) => each.textContent!.trim().startsWith(wanted)), {}, name);
  await (found.asElement() as unknown as { click(): Promise<void> }).click();
}
