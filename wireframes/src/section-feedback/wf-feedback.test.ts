import { rmSync } from "node:fs";
import { join } from "node:path";
import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, it } from "vitest";
import { foldConsole, go, PAPERS, settle, size, SLOW, SURVEY, TOOLBAR } from "./docs-shots";
import { type App, launch } from "./harness";

const OUT = process.env.WF_OUT!;
const SYNC = "[@sample_dt_sync_2023]";
const COMMENTS = [
  { id: "c1", kind: "question", quote: `Comparing periodic pull, threshold push and event-driven flows across nine simulated production cells, event-driven synchronisation reduced transmitted volume by 71 percent against one-second polling while holding worst-case staleness under two seconds ${SYNC}.`, text: "What do “threshold push” and “event-driven” mean here? A second-year student has not met them. Define each in a few words first.", warnings: [] },
  { id: "c2", kind: "rewrite", quote: `Threshold push matched that volume but produced the study's two worst staleness excursions, both during slow thermal drift that never crossed its configured delta ${SYNC}.`, text: `Threshold push cut traffic just as far, but it missed slow thermal drift that never crossed its configured delta, and that caused the study's two worst staleness excursions ${SYNC}.`, warnings: [] },
  { id: "c3", kind: "rewrite", quote: `Marking staleness explicitly -- a twin that knows it is stale must say so on every read -- roughly halved operator mistrust incidents in the same trials ${SYNC}.`, text: "When a twin said on every read that its data was stale, operator mistrust incidents roughly halved.", warnings: [`Drops the citation ${SYNC}`] },
  { id: "c4", kind: "note", quote: "Both failures it records were silent divergences between plant and model, and its recommendation is to treat any such divergence as a severity-one defect [@sample_dt_factory_2022].", text: "This is the section's main lesson, and it comes last. Open the paragraph with it.", warnings: [] },
];
const WORDS = "Is the argument clear to a second-year student?";
const ASKED = `Give me feedback on one section with the section-feedback skill.\nDraft: ${SURVEY}\nSection: 2. Keeping the twin true\nLook for: ${WORDS}`;
let app: App; let page: Page;

const shoot = async (name: string) => { await settle(page); await page.evaluate(() => (document.activeElement as HTMLElement | null)?.id === "agent-prompt" && !(document.activeElement as HTMLTextAreaElement).value && (document.activeElement as HTMLElement).blur()); await page.screenshot({ path: join(OUT, `${name}.png`) }); };
const only = (off: string[]) => page.evaluate((types) => localStorage.setItem("chitragupta.cards.edit", JSON.stringify({ hidden: false, off: types, filter: {}, width: 360 })), off);
const OTHERS = ["Sources", "Style", "Coverage", "Uncited", "Verbatim"];
async function toTop(above = 125): Promise<void> {
  for (let step = 0; step < 12; step++) {
    const gap = await page.evaluate((space) => {
      const scroller = document.querySelector(".cm-scroller")!;
      const line = [...document.querySelectorAll(".cm-line")].find((one) => one.textContent?.startsWith("## 2."));
      const by = line ? line.getBoundingClientRect().top - scroller.getBoundingClientRect().top - space : 200;
      scroller.scrollBy(0, by);
      return Math.abs(by);
    }, above);
    await new Promise((done) => setTimeout(done, 120));
    if (gap < 3) return;
  }
}
async function open(line = 27): Promise<void> {
  await page.evaluate(() => sessionStorage.removeItem("chitragupta.agent.session"));
  await page.reload();
  await page.waitForSelector(TOOLBAR);
  await page.locator(`${TOOLBAR} [data-mode="edit"]`).click();
  await page.waitForSelector("[data-edit-side] .cm-content");
  await page.waitForSelector("[data-feedback]");
  // The person's own choice, on the control beside Send.
  await page.waitForFunction(() => (window as any).__agent?.models);
  await page.evaluate(() => (window as any).__agent.pick({ model: "opus", effort: "high" }));
  await new Promise((done) => setTimeout(done, 1500));
  // The cursor in section 2, as a person reading it has it.
  await foldConsole(page);
  await new Promise((done) => setTimeout(done, 400));
  await toTop();
  const at = await page.evaluate(() => { const found = [...document.querySelectorAll(".cm-line")].find((one) => one.textContent?.startsWith("A twin is only"))!.getBoundingClientRect(); return { x: found.x + 60, y: found.y + 8 }; });
  await page.mouse.click(at.x, at.y);
  await toTop();
  void line;
}
const button = (scope: string, words: string) => page.evaluate((where, text) => { const found = [...document.querySelectorAll<HTMLButtonElement>(`${where} button`)].find((one) => one.textContent!.trim() === text); if (!found) throw new Error(`no ${text}`); found.click(); }, scope, words);
const toggle = (id: string) => page.evaluate((which) => document.querySelector<HTMLElement>(`[data-feedback-card="${which}"] [data-row-toggle]`)!.click(), id);
const isOpen = (id: string) => page.evaluate((which) => document.querySelector(`[data-feedback-card="${which}"] [data-row-toggle]`)!.getAttribute("aria-expanded") === "true", id);
async function openOnly(ids: string[]): Promise<void> { for (const { id } of COMMENTS) if ((await isOpen(id)) !== ids.includes(id)) await toggle(id); }
const answered = () => page.evaluate((comments, asked, draft) => {
  const agent = (window as any).__agent; let seq = agent.lastSeq + 1000;
  agent.draftText = "";
  const say = (event: object) => agent.receive({ seq: seq++, agent: null, ...event });
  say({ kind: "prompt", text: asked, turn: 1 });
  say({ kind: "command", call: "a", tool: "Write", subject: "Write feedback.json in the draft's dossier" });
  say({ kind: "result", call: "a", ok: true, output: "", truncated: false });
  say({ kind: "command", call: "b", tool: "Bash", subject: `python -m chitragupta.review feedback ${draft} --json` });
  say({ kind: "result", call: "b", ok: true, output: "", truncated: false });
  say({ kind: "text", delta: "4 comments on “2. Keeping the twin true” are beside the text: 1 question, 1 note and 2 rewrites.\n\nI left out 1 rewrite: it cited a paper this section does not cite." });
  // Once a conversation has begun, its model and effort are fixed.
  say({ ...agent.models, seq: seq++, fixed: true, choice: { model: "opus", effort: "high" }, running: null });
  say({ kind: "turn_end", stop: "done", session_id: null, resume: null });
  (window as any).__feedback(comments);
}, COMMENTS, ASKED, SURVEY);

beforeAll(async () => {
  process.env.FAKE_CLAUDE_MODELS = "1";
  app = await launch({ sample: true, papers: PAPERS, start: "" });
  page = app.page;
  page.on("dialog", (dialog) => void dialog.accept());
  rmSync(join(app.project, "content", "drafts", "notes.md"), { force: true });
  await page.evaluate(() => { for (const [key, px] of Object.entries({ "chitragupta.layout.draft.rail": "200", "chitragupta.layout.agent": "320" })) localStorage.setItem(key, px); });
  await size(page, { width: 1440, height: 900, deviceScaleFactor: 2 }, "wide");
  await only(OTHERS);
  await go(page, "#/drafts/dt-overview/survey", TOOLBAR);
}, SLOW);
afterAll(() => app?.close());

it("asks", { timeout: SLOW }, async () => {
  await open();
  await page.click("[data-feedback]"); await page.waitForSelector("[data-feedback-form]");
  await shoot("01-ask-section");
  await page.type("[data-feedback-words]", WORDS);
  await shoot("02-ask-with-prompt");
  await page.click("[data-feedback-add]");
  await shoot("03-prompt-ready");
});
it("shows", { timeout: SLOW }, async () => {
  await answered(); await new Promise((done) => setTimeout(done, 500));
  await openOnly(["c2"]); await shoot("04-comments");
  await openOnly(["c3"]); await toTop(-60); await shoot("05-dropped-citation"); await toTop();
  await openOnly(["c2"]); await button('[data-feedback-card="c2"]', "Accept"); await shoot("06-accepted");
});
it("mixes", { timeout: SLOW }, async () => {
  await only([]);
  await open(); await answered(); await new Promise((done) => setTimeout(done, 1500));
  await shoot("07-with-other-cards");
  await page.click("[data-cards-filters-toggle]"); await shoot("08-filters");
  await page.keyboard.press("Escape");
});
it("narrows", { timeout: SLOW }, async () => {
  await only(OTHERS);
  await open(); await answered(); await new Promise((done) => setTimeout(done, 800));
  await size(page, { width: 620, height: 1000, deviceScaleFactor: 2 }, "narrow");
  await new Promise((done) => setTimeout(done, 800));
  const tab = await page.evaluate(() => { const box = [...document.querySelectorAll<HTMLElement>("button, a, [role=tab]")].filter((one) => one.textContent?.trim() === "Draft" && one.checkVisibility()).map((one) => one.getBoundingClientRect()).sort((a, b) => b.y - a.y)[0]!; return { x: box.x + box.width / 2, y: box.y + box.height / 2 }; });
  await page.mouse.click(tab.x, tab.y);
  await page.waitForSelector("[data-feedback-card]", { timeout: 5000 });
  await new Promise((done) => setTimeout(done, 600));
  await toTop();
  await openOnly(["c2"]); await shoot("09-narrow");
});
