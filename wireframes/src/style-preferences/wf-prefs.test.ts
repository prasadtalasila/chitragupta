import { readFileSync, rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, it } from "vitest";
import { foldConsole, go, PAPERS, settle, size, SLOW, SURVEY, TOOLBAR } from "./docs-shots";
import { type App, launch } from "./harness";
const OUT = process.env.WF_OUT!;
let app: App; let page: Page;
const wait = (ms: number) => new Promise((done) => setTimeout(done, ms));
const set = (now: object) => page.evaluate((o) => Object.assign((window as any).__prefs, o), now as any);
const press = (s: string) => page.evaluate((q) => document.querySelector<HTMLElement>(q)!.click(), s);
const shoot = async (name: string) => { await wait(500); await settle(page); await page.screenshot({ path: join(OUT, `${name}.png`) }); };
const S = "dt-overview/survey", C = "dt-overview/staleness-chapter", T = "dt-overview/trust-chapter";
const VERY = { id: "very", says: "You dismissed “very” 7 times in 3 drafts.", asks: "Stop reporting “very”?", count: 7, done: "“very” is no longer reported.",
  row: { kind: "Not reported", what: "“very”", from: "proselint.Very · 7 dismissals in 3 drafts · 2026-12-23" },
  places: [
    { draft: S, date: "2026-12-22", reason: "emphasis intended", words: "Operators act on very recent readings" },
    { draft: S, date: "2026-12-22", words: "A very small delay is tolerable" },
    { draft: C, date: "2026-12-19", reason: "emphasis intended", words: "The drift was very slow at first" },
    { draft: C, date: "2026-12-19", words: "This happens very rarely in practice" },
    { draft: C, date: "2026-12-18", words: "Two very different clocks are in play" },
    { draft: T, date: "2026-12-15", reason: "emphasis intended", words: "Operators were very quick to notice" },
    { draft: T, date: "2026-12-15", words: "The very first reading sets the baseline" }] };
const WRITE = { id: "write", says: "You fixed “make a decision” → “decide” 6 times in 2 drafts.", asks: "Tell the skills to write “decide”?", count: 6, done: "The skills will write “decide”.",
  row: { kind: "Write", what: "“decide”, not “make a decision”", from: "LightVerbs · 6 fixes in 2 drafts · 2026-12-23" }, places: [] };
const RULE = { id: "rule", says: "You dismissed 6 findings about long dashes in 2 drafts.", asks: "Stop reporting more than one pair of dashes in a sentence?", count: 6, done: "", places: [],
  row: { kind: "Not reported", what: "More than one pair of dashes in a sentence", from: "DashOveruse · 6 dismissals in 2 drafts · 2026-12-20" } };
const clean = { proposal: null, places: false, said: "", list: [], open: false, silenced: [], hidden: 0 };
beforeAll(async () => {
  process.env.FAKE_CLAUDE_MODELS = "1";
  app = await launch({ sample: true, papers: PAPERS, start: "", version: "9.42.0" }); page = app.page;
  page.on("dialog", (d) => void d.accept()); page.on("pageerror", (e) => console.log("PAGEERROR", String(e)));
  rmSync(join(app.project, "content", "drafts", "notes.md"), { force: true });
  const path = join(app.project, SURVEY); const text = readFileSync(path, "utf8");
  const next = text.replace("A twin is only as trustworthy as its last synchronisation.", "A twin is only as trustworthy as its last synchronisation. Operators act\non very recent readings, and they make a decision within seconds. A very\nsmall delay is tolerable.");
  if (next === text) throw new Error("not seeded"); writeFileSync(path, next);
  await page.evaluate(() => { localStorage.setItem("chitragupta.layout.draft.rail", "200"); localStorage.setItem("chitragupta.layout.agent", "300"); localStorage.setItem("chitragupta.cards.edit", JSON.stringify({ hidden: false, off: ["Sources", "Coverage", "Uncited", "Verbatim", "Feedback", "Rewrite"], filter: {}, width: 360 })); });
  await size(page, { width: 1440, height: 900, deviceScaleFactor: 2 }, "wide");
  await go(page, "#/drafts/dt-overview/survey", TOOLBAR);
  await page.locator(`${TOOLBAR} [data-mode="edit"]`).click();
  await page.waitForSelector("[data-edit-side] .cm-content"); await page.waitForSelector("[data-style-card]", { timeout: 60000 });
  await wait(1500); await foldConsole(page); await wait(400);
  for (let i = 0; i < 12; i++) { const gap = await page.evaluate(() => { const s = document.querySelector(".cm-scroller")!; const l = [...document.querySelectorAll(".cm-line")].find((o) => o.textContent?.startsWith("## 2.")); const by = l ? l.getBoundingClientRect().top - s.getBoundingClientRect().top - 200 : 200; s.scrollBy(0, by); return Math.abs(by); }); await wait(120); if (gap < 3) break; }
}, SLOW);
afterAll(() => app?.close());
it("shoots", { timeout: SLOW }, async () => {
  await set({ ...clean, proposal: VERY }); await shoot("1-stop-reporting");
  await press("[data-pref-places]"); await shoot("2-show-the-places");
  await press("[data-yes]"); await shoot("3-after-yes");
  await set({ ...clean, proposal: WRITE }); await shoot("4-tell-the-skills");
  await set({ ...clean, proposal: RULE }); await shoot("5-a-whole-rule");
  await set({ ...clean, list: [VERY.row, RULE.row, WRITE.row], silenced: ["Very"], hidden: 3 }); await press("[data-open-preferences]"); await shoot("6-preferences");
  await set({ ...clean, proposal: VERY });
  await size(page, { width: 620, height: 1000, deviceScaleFactor: 2 }, "narrow"); await wait(800);
  const tab = await page.evaluate(() => { const b = [...document.querySelectorAll<HTMLElement>("button, a, [role=tab]")].filter((o) => o.textContent?.trim() === "Draft" && o.checkVisibility()).map((o) => o.getBoundingClientRect()).sort((a, c) => c.y - a.y)[0]!; return { x: b.x + b.width / 2, y: b.y + b.height / 2 }; });
  await page.mouse.click(tab.x, tab.y); await wait(800);
  await page.evaluate(() => document.querySelector("[data-preferences]")!.scrollIntoView({ block: "center" })); await shoot("7-narrow");
});
