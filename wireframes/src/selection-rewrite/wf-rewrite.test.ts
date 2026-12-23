import { rmSync } from "node:fs";
import { join } from "node:path";
import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, it } from "vitest";
import { foldConsole, go, PAPERS, settle, size, SLOW, TOOLBAR } from "./docs-shots";
import { type App, launch } from "./harness";
const OUT = process.env.WF_OUT!;
const SYNC = "[@sample_dt_sync_2023]", FAC = "[@sample_dt_factory_2022]";
const Q1 = `Comparing periodic pull, threshold push and event-driven flows across nine simulated production cells, event-driven synchronisation reduced transmitted volume by 71 percent against one-second polling while holding worst-case staleness under two seconds ${SYNC}.`;
const R1 = `Across nine simulated production cells, event-driven synchronisation cut transmitted volume by 71 percent against one-second polling and kept worst-case staleness under two seconds ${SYNC}.`;
const R2 = `Event-driven synchronisation kept worst-case staleness under two seconds across nine simulated cells, while cutting transmitted volume by 71 percent against one-second polling ${SYNC}.`;
const Q3 = "A twin is only as trustworthy as its last synchronisation.", Q4 = "Trust is behavioural as much as technical.";
const PARA = `${Q1} Threshold push matched that volume but produced the study's two worst staleness excursions, both during slow thermal drift that never crossed its configured delta ${SYNC}. ${Q4}`;
let app: App; let page: Page;
const wait = (ms: number) => new Promise((done) => setTimeout(done, ms));
const set = (now: object) => page.evaluate((o) => Object.assign((window as any).__rw, o), now as any);
const select = async (q: string, block: string | null = null) => { await page.evaluate((a, b) => (window as any).__select(a, b), q, block); await wait(250); };
const thread = (action: string, quote: string, turns: object[], state = "ready") => set({ sel: null, form: null, threads: [{ id: "t1", action, quote, turns, state }] });
const OPEN = '[data-rewrite-card="t1"] [data-row-toggle]';
const openCard = async (sel = OPEN) => { await page.waitForSelector(sel); await page.evaluate((s) => { const b = document.querySelector<HTMLElement>(s)!; if (b.getAttribute("aria-expanded") !== "true") b.click(); }, sel); await wait(400); };
const shoot = async (name: string) => { await settle(page); await page.screenshot({ path: join(OUT, `${name}.png`) }); };
async function toTop(above = 150): Promise<void> {
  for (let i = 0; i < 12; i++) {
    const gap = await page.evaluate((space) => { const s = document.querySelector(".cm-scroller")!; const l = [...document.querySelectorAll(".cm-line")].find((o) => o.textContent?.startsWith("## 2.")); const by = l ? l.getBoundingClientRect().top - s.getBoundingClientRect().top - space : 200; s.scrollBy(0, by); return Math.abs(by); }, above);
    await wait(120); if (gap < 3) return;
  }
}
async function fresh(): Promise<void> {
  await page.evaluate(() => sessionStorage.removeItem("chitragupta.agent.session"));
  await page.reload(); await page.waitForSelector(TOOLBAR);
  await page.locator(`${TOOLBAR} [data-mode="edit"]`).click();
  await page.waitForSelector("[data-edit-side] .cm-content"); await page.waitForFunction(() => (window as any).__rw && (window as any).__agent?.models);
  await wait(1200); await foldConsole(page); await wait(400); await toTop();
}
const said = (asked: string, running: boolean) => page.evaluate((text, busy) => {
  const agent = (window as any).__agent; let seq = agent.lastSeq + 1000; const say = (e: object) => agent.receive({ seq: seq++, agent: null, ...e });
  say({ kind: "prompt", text, turn: 1 });
  if (!busy) { say({ kind: "text", delta: "The rewrite is beside the text. The draft has not changed." }); say({ kind: "turn_end", stop: "done", session_id: null, resume: null }); }
}, asked, running);
beforeAll(async () => {
  process.env.FAKE_CLAUDE_MODELS = "1";
  app = await launch({ sample: true, papers: PAPERS, start: "", version: "9.36.7" }); page = app.page;
  page.on("dialog", (d) => void d.accept()); page.on("pageerror", (e) => console.log("PAGEERROR", String(e)));
  rmSync(join(app.project, "content", "drafts", "notes.md"), { force: true });
  await page.evaluate(() => { localStorage.setItem("chitragupta.layout.draft.rail", "200"); localStorage.setItem("chitragupta.layout.agent", "320"); localStorage.setItem("chitragupta.cards.edit", JSON.stringify({ hidden: false, off: ["Sources", "Style", "Coverage", "Uncited", "Verbatim", "Feedback"], filter: {}, width: 360 })); });
  await size(page, { width: 1440, height: 900, deviceScaleFactor: 2 }, "wide");
  await go(page, "#/drafts/dt-overview/survey", TOOLBAR);
}, SLOW);
afterAll(() => app?.close());
it("selects", { timeout: SLOW }, async () => {
  await fresh(); await select(Q1); await shoot("A-floating-bar");
  await set({ mode: "bar" }); await shoot("B-toolbar-row");
  await set({ mode: "margin" }); await openCard('[data-rewrite-card="sel"] [data-row-toggle]'); await page.evaluate(() => (window as any).__select); await select(Q1); await shoot("C-margin-card");
  await set({ mode: "dock" }); await select(Q1); await shoot("D-existing-bar");
  await set({ mode: "dock", form: "own", words: "Lead with the staleness result, and keep every number." }); await select(Q1); await shoot("02-own-instruction");
  await set({ form: "edit" }); await shoot("03-edit-actions");
  await page.evaluate(() => { const b = (window as any).__rw; b.actions.push({ name: "Numbers first", words: "Lead with the measured result. Drop the hedges.", own: true }, { name: "Plain words", words: "Use words a new engineer knows. One idea per sentence.", own: true }); b.form = "menu"; });
  await shoot("04-my-actions");
  await set({ form: null }); await select(PARA, "Select words within one paragraph"); await shoot("05-two-paragraphs");
  await select("## 2. Keeping the twin true", "Headings, tables, equations and code can't be rewritten here"); await shoot("06-heading");
});
it("threads", { timeout: SLOW }, async () => {
  await fresh();
  await thread("Tighten", Q1, [{ ask: "Tighten" }], "working"); await said("Tighten: “Comparing periodic pull, threshold push and…”", true); await openCard(); await shoot("07-working");
  await fresh();
  await said("Tighten: “Comparing periodic pull, threshold push and…”", false);
  await thread("Tighten", Q1, [{ ask: "Tighten", text: R1, meta: "31 → 23 words" }]); await openCard(); await shoot("08-first-reply");
  await thread("Tighten", Q1, [{ ask: "Tighten", text: R1 }, { ask: "Again, and lead with the staleness result", text: R2, meta: "31 → 22 words" }]); await openCard(); await said("Again, and lead with the staleness result", false); await wait(300); await shoot("09-follow-up");
  await page.evaluate(() => document.querySelector<HTMLElement>("[data-accept]")!.click()); await wait(500); await openCard(); await shoot("10-accepted");
});
it("grounds", { timeout: SLOW }, async () => {
  await fresh();
  await thread("Ground it", Q3, [{ ask: "Ground it", text: `A twin that knows it is stale must say so on every read, so it is only as trustworthy as its last synchronisation ${SYNC}.`, evidence: { key: "sample_dt_sync_2023", quote: "a twin that knows it is stale must say so on every read" } }]); await openCard(); await shoot("11-ground-found");
  await thread("Ground it", Q4, [{ ask: "Ground it", why: "None of the five papers kept for this draft supports this sentence.", none: true }]); await openCard(); await toTop(-20); await shoot("12-ground-none"); await toTop();
  await thread("Tighten", Q1, [{ ask: "Tighten", text: "Across nine simulated cells, event-driven synchronisation cut transmitted volume by about 70 percent and kept worst-case staleness under two seconds.", warnings: [`Drops the citation ${SYNC}`, "Adds the number 70"] }]); await openCard(); await shoot("13-warnings");
});
it("narrows", { timeout: SLOW }, async () => {
  await fresh(); await size(page, { width: 620, height: 1000, deviceScaleFactor: 2 }, "narrow"); await wait(800);
  const tab = await page.evaluate(() => { const b = [...document.querySelectorAll<HTMLElement>("button, a, [role=tab]")].filter((o) => o.textContent?.trim() === "Draft" && o.checkVisibility()).map((o) => o.getBoundingClientRect()).sort((a, c) => c.y - a.y)[0]!; return { x: b.x + b.width / 2, y: b.y + b.height / 2 }; });
  await page.mouse.click(tab.x, tab.y); await wait(600); await toTop();
  await set({ mode: "dock" }); await select(Q1); await shoot("14-narrow-select");
  await page.evaluate(() => { const v = document.querySelector(".cm-content") as HTMLElement; v.blur(); getSelection()?.removeAllRanges(); }); await page.mouse.click(300, 300); await wait(300);
  await thread("Tighten", Q1, [{ ask: "Tighten", text: R1, meta: "31 → 23 words" }]); await openCard(); await page.evaluate(() => document.querySelector("[data-accept]")!.scrollIntoView({ block: "end" })); await page.evaluate(() => { const l = document.querySelector('[aria-label="Cards"]')!.parentElement!; l.scrollTop += 50; }); await shoot("15-narrow-reply");
});
