import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";

import type { Page } from "puppeteer-core";

export const SURVEY = "content/drafts/dt-overview/survey.md";
const WAS = "A twin is only as trustworthy as its last synchronisation.";
export const SEEDED = `${WAS} Operators act\non very recent readings, and they make a decision within seconds. A very\nsmall delay is tolerable.`;
const COLUMNS = "| id | rule | match | sentence | reason | date | by |\n| --- | --- | --- | --- | --- | --- | --- |\n";

export interface Dismissed {
  draft: string;
  sentence: string;
  reason?: string;
  date: string;
}

export const VERY: Dismissed[] = [
  { draft: "survey", sentence: "operators act on very recent readings.", reason: "emphasis intended", date: "2026-12-22" },
  { draft: "survey", sentence: "a very small delay is tolerable.", date: "2026-12-22" },
  { draft: "staleness-chapter", sentence: "the drift was very slow at first.", reason: "emphasis intended", date: "2026-12-19" },
  { draft: "staleness-chapter", sentence: "this happens very rarely in practice.", date: "2026-12-19" },
  { draft: "staleness-chapter", sentence: "two very different clocks are in play.", date: "2026-12-18" },
];

export function seedDismissals(project: string, choices: readonly Dismissed[], { rule = "proselint.Very", match = () => "very" }: { rule?: string; match?: (at: number) => string } = {}): void {
  for (const draft of new Set(choices.map((one) => one.draft))) {
    const rows = choices.flatMap((one, at) =>
      one.draft === draft ? [`| aaaaaaa.${String(at).padStart(4, "0")} | ${rule} | ${match(at)} | ${one.sentence} | ${one.reason ?? ""} | ${one.date} | person |\n`] : [],
    );
    writeFileSync(join(project, "content", "dossiers", "dt-overview", draft, "style-dismissed.md"), `# Dismissed style findings\n\n${COLUMNS}${rows.join("")}`);
  }
}

export function seedSurvey(project: string): void {
  const path = join(project, SURVEY);
  const text = readFileSync(path, "utf8");
  if (!text.includes(WAS)) throw new Error("the sample survey no longer holds the sentence to seed");
  writeFileSync(path, text.replace(WAS, SEEDED));
}

export async function styleOnly(page: Page): Promise<void> {
  await page.evaluate(() => {
    const off = ["Sources", "Coverage", "Uncited", "Verbatim", "Feedback", "Rewrite"];
    localStorage.setItem("chitragupta.cards.edit", JSON.stringify({ hidden: false, off, filter: {}, width: 360 }));
  });
}
