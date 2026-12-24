// Wireframes for #1491, drawn on the real webapp: copy into frontend/e2e/ of a built checkout and run
// `npx vitest run --config vitest.e2e.config.ts e2e/<this file>`. Never part of the e2e suite.
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";

import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, it } from "vitest";

import { go, launchSample } from "./docs-shots";
import type { App } from "./harness";

const OUT = "/tmp/wf1491";
let app: App;

const SKELETON = `# Staleness, and Why a Twin Must Know Its Own Age

## How old is a reading?

**Serves:** Objective 1

**Point:** A twin's value has an age, and the age grows between readings.
Synchronisation decides how state moves to the twin [@sample_dt_sync_2023].
<!-- from: claim 3fa2c1 -->

**Point:** A reading without a timestamp cannot be judged at all.
Two readings of 40 degrees may be one second or one hour old. (uncited)

**Not grounded:** Operators notice a stale dashboard within a minute.
<!-- from: claim 81d0be -->

## Choosing a freshness budget

**Serves:** Objective 2

**Point:** The budget comes from the decision, not from the network.
A factory case study ran as a shadow for six months [@sample_dt_factory_2022].
`;

beforeAll(async () => {
  mkdirSync(OUT, { recursive: true });
  app = await launchSample({ papers: ["sample_dt_overview_2024", "sample_dt_sync_2023"] });
  await app.page.setViewport({ width: 1440, height: 900, deviceScaleFactor: 2 });
}, 200_000);

afterAll(() => app?.close());

const pause = (ms: number) => new Promise((done) => setTimeout(done, ms));

async function press(page: Page, name: string): Promise<void> {
  for (const button of await page.$$("button")) {
    if ((await button.evaluate((each) => each.textContent?.trim())) === name) {
      await button.click();
      await pause(1200);
      return;
    }
  }
  throw new Error(`no button ${name}`);
}

type Tools = {
  wfCaption(text: string): void;
  wfMake(html: string): HTMLElement;
  wfByText(selector: string, text: string): HTMLElement | undefined;
  wfSteps(current: "skeleton" | "content", skeleton: [string, string], content: [string, string]): void;
  wfStrip(html: string): void;
  wfCover(html: string): void;
};

async function open(page: Page, route: string): Promise<void> {
  await go(page, route, "[data-pane]");
  await page.reload();
  await pause(2500);
  await page.evaluate(() => {
    (document.activeElement as HTMLElement | null)?.blur();
    const w = window as unknown as Record<string, unknown> & Tools;
    const sheet = new CSSStyleSheet();
    sheet.replaceSync(`
      .wf { outline: 2px dashed #d95f02; outline-offset: 3px; border-radius: 6px; }
      .wf-cap { position: fixed; left: 50%; bottom: 6px; transform: translateX(-50%); background: #d95f02; color: #fff; font: 600 14px system-ui; padding: 6px 14px; border-radius: 6px; z-index: 9999; white-space: nowrap; }
      .wf-b { border: 1px solid #ddd; background: #fff; border-radius: 6px; padding: 3px 9px; font-size: 12.5px; font-weight: 500; white-space: nowrap; }
      .wf-p { background: #171717; color: #fff; border-color: #171717; }
      .wf-big { padding: 6px 12px; font-size: 13.5px; }
      .wf-card { background: #fff; border: 1px solid #ddd; border-inline-start: 4px solid #0b5cad; border-radius: 6px; padding: 7px 10px; font-size: 12.5px; line-height: 1.4; }
      .wf-kind { font-weight: 700; color: #0b5cad; }
      .wf-m { color: #666; }
      .wf-row { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 6px; }
      .wf-stage { font-size: 12px; font-weight: 600; border-radius: 999px; padding: 1px 10px; background: #e8f0fb; color: #0b5cad; }`);
    document.adoptedStyleSheets = [...document.adoptedStyleSheets, sheet];
    w.wfCaption = (text) => {
      const cap = document.createElement("div");
      cap.className = "wf-cap";
      cap.textContent = text;
      document.body.append(cap);
    };
    w.wfMake = (html) => {
      const holder = document.createElement("template");
      holder.innerHTML = html.trim().replaceAll(' style="', ' data-wfs="');
      for (const each of holder.content.querySelectorAll<HTMLElement>("[data-wfs]")) each.style.cssText = each.dataset.wfs!;
      return holder.content.firstElementChild as HTMLElement;
    };
    w.wfByText = (selector, text) =>
      [...document.querySelectorAll<HTMLElement>(selector)].find((each) => (each.textContent ?? "").trim().startsWith(text));
    // The Draft group with a Skeleton step above Content.
    w.wfSteps = (current, skeleton, content) => {
      const item = document.querySelector('[data-step-id="content"]')!.closest("li")!;
      const extra = item.cloneNode(true) as HTMLElement;
      const set = (li: HTMLElement, label: string, [mark, note]: [string, string], now: boolean) => {
        const button = li.querySelector("button")!;
        if (now) button.setAttribute("aria-current", "page");
        else button.removeAttribute("aria-current");
        const [first, second] = [...button.querySelectorAll<HTMLElement>(":scope > span")];
        first!.textContent = mark;
        second!.textContent = label;
        button.querySelector(":scope > span:nth-child(3)")?.remove();
        if (note) button.append(w.wfMake(`<span class="wf-m" style="margin-inline-start:auto;font-size:12px">${note}</span>`));
      };
      item.before(extra);
      set(extra, "Skeleton", skeleton, current === "skeleton");
      set(item, "Content", content, current === "content");
      extra.classList.add("wf");
    };
    w.wfStrip = (html) => {
      document.querySelector('[role="toolbar"][aria-label="Draft"]')!.before(
        w.wfMake(`<div class="wf" style="display:flex;align-items:center;gap:12px;padding:6px 8px;margin-bottom:10px;font-size:14px;background:#f7faff">${html}</div>`),
      );
    };
    // Covers the work pane under its title.
    w.wfCover = (html) => {
      const bar = document.querySelector('[role="toolbar"][aria-label="Draft"]')!;
      let pane = bar.parentElement!;
      while (pane.clientHeight < 400) pane = pane.parentElement!;
      const box = pane.getBoundingClientRect();
      const top = bar.getBoundingClientRect().top - 6;
      const cover = w.wfMake(`<div style="position:fixed;z-index:20;background:#fff;padding:6px 12px;overflow:hidden">${html}</div>`);
      Object.assign(cover.style, { left: `${box.left + 2}px`, width: `${box.width - 4}px`, top: `${top}px`, height: `${box.bottom - top}px` });
      document.body.append(cover);
    };
  });
}

it("5 outline, none yet", { timeout: 200_000 }, async () => {
  const page = app.page;
  await open(page, "#/drafts/dt-overview/survey?step=outline");
  await page.screenshot({ path: `${OUT}/t-outline-absent.png` });
  await page.evaluate(() => {
    const { wfCaption, wfMake } = window as unknown as Tools;
    const absent = document.querySelector("[data-outline-absent]")!;
    absent.replaceChildren(
      wfMake(`<div class="wf" style="display:flex;flex-direction:column;gap:10px;padding:8px;font-size:14px;line-height:1.45">
        <b>No outline yet</b><span class="wf-m">An outline is your plan: per section, a brief, claims, queries and picks. It is optional.</span>
        <div class="wf-row"><button class="wf-b wf-p wf-big">Start from the draft's headings</button><button class="wf-b wf-big">Start empty</button></div>
        <span class="wf-m" style="font-size:12px">Copies 5 headings from the draft into outline.md. The draft does not change.</span></div>`),
    );
    wfCaption("5 · Outline: the old Skeleton step becomes a button here, and leaves the menu");
  });
  await page.screenshot({ path: `${OUT}/5-outline-none-yet.png` });
});

it("the skeleton and the content", { timeout: 200_000 }, async () => {
  const page = app.page;
  const file = join(app.project, "content", "drafts", "dt-overview", "staleness-chapter.md");
  const route = "#/drafts/dt-overview/staleness-chapter";

  // The full draft exists: its Skeleton step is a record.
  await open(page, route);
  await page.evaluate(() => {
    const { wfCaption, wfSteps, wfCover } = window as unknown as Tools;
    wfSteps("skeleton", ["✓", "expanded"], ["✓", ""]);
    const point = (text: string, from: string) =>
      `<div style="border-inline-start:3px solid #0b5cad;padding:2px 10px;margin:8px 0"><b>${text}</b><br><span class="wf-m" style="font-size:12.5px">${from}</span></div>`;
    wfCover(`<div class="wf" style="display:flex;align-items:center;gap:12px;padding:6px 8px;margin:4px 0 12px;font-size:14px;background:#f7faff">
        <span class="wf-stage">Skeleton</span><span>As you approved it on 24 December. Read only.</span>
        <button class="wf-b wf-big" style="margin-inline-start:auto">Roll back to it…</button><button class="wf-b wf-big">Show beside the draft</button></div>
      <div style="font-size:14px;line-height:1.5;padding:4px 8px"><b style="font-size:18px">How old is a reading?</b>
      ${point("A twin's value has an age, and the age grows between readings.", "from claim “Readings go out of date” · sample_dt_sync_2023")}
      ${point("A reading without a timestamp cannot be judged at all.", "from a search · uncited")}
      <b style="font-size:18px;display:block;margin-top:14px">Choosing a freshness budget</b>
      ${point("The budget comes from the decision, not from the network.", "from a pick · sample_dt_factory_2022")}
      <span class="wf-m">Cut: “Dashboards should show the network's delay.”</span></div>`);
    wfCaption("9 · After expanding: Skeleton keeps the approved points, and Content holds the prose");
  });
  await page.screenshot({ path: `${OUT}/9-skeleton-after-expanding.png` });

  writeFileSync(file, SKELETON);

  await open(page, route);
  await page.evaluate(() => {
    const { wfCaption, wfSteps, wfCover } = window as unknown as Tools;
    wfSteps("content", ["◐", "4 to settle"], ["○", "not written"]);
    wfCover(`<div class="wf" style="margin:60px auto;max-width:460px;display:flex;flex-direction:column;gap:12px;align-items:flex-start;padding:16px;font-size:14px;line-height:1.5">
      <b style="font-size:17px">The full draft is not written yet</b>
      <span class="wf-m">This draft is still a skeleton of 3 points. Settle and reorder them first, then expand.</span>
      <div class="wf-row"><button class="wf-b wf-big">Go to the skeleton</button><button class="wf-b wf-p wf-big">Expand to a full draft</button></div></div>`);
    wfCaption("8 · Content while the draft is a skeleton: it never shows points as if they were prose");
  });
  await page.screenshot({ path: `${OUT}/8-content-not-written.png` });

  await open(page, route);
  await press(page, "Edit");
  await press(page, "Console");
  await pause(1500);
  await page.evaluate(() => {
    const { wfCaption, wfMake, wfByText, wfSteps, wfStrip } = window as unknown as Tools;
    wfSteps("skeleton", ["◐", "4 to settle"], ["○", "not written"]);
    wfStrip(`<span class="wf-stage">Skeleton</span><span><b>3</b> points · <u>1 cut</u> · <u>1 moved</u></span>
        <button class="wf-b wf-p wf-big" style="margin-inline-start:auto">Expand to a full draft</button>`);
    const rewrite = wfByText("button", "Rewrite")!;
    const chips = rewrite.parentElement!;
    const chip = rewrite.cloneNode(true) as HTMLElement;
    chip.textContent = "Skeleton";
    chip.style.background = "#0b5cad";
    chip.classList.add("wf");
    chips.prepend(chip);
    let head: HTMLElement = chips;
    while (!(head.textContent ?? "").includes("Cards ·")) head = head.parentElement!;
    let panel: HTMLElement = head;
    while (panel.clientHeight < 350) panel = panel.parentElement!;
    const box = panel.getBoundingClientRect();
    wfByText("h2, h3, span, p", "Cards ·")!.textContent = "Cards · 4";
    const list = wfMake(`<div class="wf" style="position:fixed;z-index:20;display:flex;flex-direction:column;gap:7px;background:#fafafa">
      <div class="wf-card"><span class="wf-kind">Claim without a source</span> <span class="wf-m">· claim 81d0be, <u>see outline</u></span><br>“Operators notice a stale dashboard within a minute.”
        <div class="wf-row"><button class="wf-b">Find a source</button><button class="wf-b">Keep as uncited</button><button class="wf-b">Drop</button></div></div>
      <div class="wf-card"><span class="wf-kind">Pick not used</span> <span class="wf-m">· sample_dt_overview_2024, p. 1</span><br>“A digital twin closes the loop…”
        <div class="wf-row"><button class="wf-b">Add as a point</button><button class="wf-b">Drop, also in outline…</button></div></div>
      <div class="wf-card"><span class="wf-kind">Reworded, or cut?</span><br><span class="wf-m">Was:</span> The network sets the budget.<br><span class="wf-m">Now:</span> The budget comes from the decision, not from the network.
        <div class="wf-row"><button class="wf-b">Same point</button><button class="wf-b">I cut the old one</button></div></div>
      <div class="wf-card"><span class="wf-kind">Heading differs</span><br><span class="wf-m">Outline:</span> Staleness budgets<br><span class="wf-m">Draft:</span> Choosing a freshness budget
        <div class="wf-row"><button class="wf-b">Use draft's</button><button class="wf-b">Use outline's</button><button class="wf-b">Leave both</button></div></div></div>`);
    Object.assign(list.style, { left: `${box.left + 6}px`, width: `${box.width - 12}px`, top: `${head.getBoundingClientRect().bottom + 8}px` });
    document.body.append(list);
    wfCaption("2 · Skeleton: its own step, with the agent's reports as cards");
  });
  await pause(300);
  await page.screenshot({ path: `${OUT}/2-skeleton-cards.png` });
});
