import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

import type { Page } from "puppeteer-core";

// What the webapp offers, read from the same files the webapp is built from, so a new corpus view or draft step
// reaches every tour without a script change (tests/test_demo_recorder_coverage.py pins that both tours use this).
const SRC = fileURLToPath(new URL("../../../../frontend/src/", import.meta.url));
const VIEW_READY = '[data-screen="corpus"] [data-pane="view"] [data-screen-heading]';
const NOT_RUN_HERE = new Set(["sync"]);

export interface Feature {
  id: string;
  label: string;
}

function ids(file: string, pattern: RegExp): string[] {
  return [...readFileSync(join(file), "utf8").matchAll(pattern)].map((found) => found[1]!);
}

function join(file: string): string {
  return `${SRC}${file}`;
}

export function corpusViews(): (Feature & { path: string })[] {
  const text = readFileSync(join("corpus/views.ts"), "utf8");
  const plain = [...text.matchAll(/\{ id: "([a-z-]+)", group: "[a-z]+", label: "([^"]+)", path: "([^"]+)"/g)].map((found) => ({ id: found[1]!, label: found[2]!, path: found[3]! }));
  const topics = (/type TopicsView = ([^;]+);/.exec(text)?.[1] ?? "").match(/"([a-z]+)"/g)?.map((quoted) => quoted.slice(1, -1)) ?? [];
  return [...plain, ...topics.map((view) => ({ id: `topics-${view}`, label: `Topics · ${view}`, path: `/corpus/topics/${view}` }))];
}

export function draftSteps(): string[] {
  return ids("workspace/catalogue.ts", /^ {2}(?:step|report)\(\s*"([a-z-]+)"/gm);
}

export interface Context {
  page: Page;
  focus: string | null;
  narrow: boolean;
  caption(words: string, seconds?: number): Promise<void>;
  go(hash: string, ready: string): Promise<void>;
  step(id: string, run: () => Promise<void>): Promise<void>;
  quiet(): Promise<void>;
}

// Every webapp screen the registries list: Activity, the reader cards, each Corpus view, and each of a draft's steps. A view that would
// print the project's path (a sync, an enrich) is opened, not run.
export async function featureSteps(c: Context): Promise<void> {
  await c.step("activity", async () => {
    await c.go("#/activity", '[data-screen="activity"] [data-activity-row]');
    await c.caption("Activity: each draft, its step, its gate, and which reviews are stale", 4);
  });
  await c.step("profiles", async () => {
    await c.go("#/profiles/readers/cards", '[data-card-list] [data-card-row]');
    await c.caption("Profiles › Cards: who a draft is for, and which terms that reader knows", 3);
    await c.go("#/profiles/readers/cards/ece-me", "[data-card-sections], [data-card-editor]");
    await c.caption("One card: terms to use freely, to remind of and to explain, and the reader's wrong beliefs", 4);
  });
  for (const view of corpusViews()) {
    await c.step(`corpus-${view.id}`, async () => {
      await c.go(`#${view.path}`, VIEW_READY);
      await c.caption(`Corpus › ${view.label}${NOT_RUN_HERE.has(view.id) ? ": a job, started here with Start (not run in this recording)" : ""}`, 3);
      await c.quiet();
    });
  }
  for (const id of draftSteps()) {
    await c.step(`step-${id}`, async () => {
      if (!c.focus) throw new Error("no draft to open the step on");
      await c.go(`#/drafts/${c.focus}?step=${id}${c.narrow ? "&pane=draft" : ""}`, `[data-step-view][data-step="${id}"]`);
      await c.caption(`Draft step: ${id}`, 2);
      await c.quiet();
    });
  }
}
