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

const SKELETON = `# Digital Twins in Operation: a Short Survey

## 2. Keeping the twin true

**Point:** Event-driven updates send less than polling and miss less than thresholds.
Event-driven synchronisation cut the volume sent [@sample_dt_sync_2023], and threshold updates missed slow drift [@sample_dt_factory_2022].
<!-- from: claim 3fa2c1 = sample_dt_sync_2023; claim 81d0be = sample_dt_sync_2023; claim 5c77a0 = sample_dt_factory_2022 -->

**Point:** Threshold updates fail when a value drifts slowly.
A slow change never crosses the threshold [@sample_dt_factory_2022].
<!-- from: claim 5c77a0 = sample_dt_factory_2022 -->

**Not grounded:** Operators notice a stale dashboard within a minute.
<!-- from: claim e41b90 -->
`;

const OUTLINE = `# Digital Twins in Operation

## 2. Keeping the twin true

brief: Compare the ways of keeping state in step.

claim: Polling wastes bandwidth when little changes.

claim: Event-driven updates cut the data sent.

claim: Threshold updates miss slow drift.

claim: Operators notice a stale dashboard within a minute.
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

const outline = () => join(app.project, "content", "dossiers", "dt-overview", "survey", "outline.md");

async function outlineWithClaims(page: Page): Promise<void> {
  writeFileSync(outline(), OUTLINE);
  await open(page, "#/drafts/dt-overview/survey?step=outline");
  await page.evaluate(() => {
    const { wfMake } = window as unknown as Tools;
    const LINKS: Record<string, string> = { "Polling": "1 point", "Event-driven": "1 point", "Threshold": "2 points", "Operators": "no source found" };
    for (const claim of document.querySelectorAll<HTMLElement>('[data-outline-section] ul[aria-label="Claims"] li')) {
      const text = claim.textContent!.trim();
      const link = LINKS[Object.keys(LINKS).find((each) => text.startsWith(each))!]!;
      claim.replaceChildren(
        wfMake(`<div class="wf" style="display:flex;gap:8px;align-items:center;margin:7px 0"><span style="flex:1">${text}<br><span style="font-size:12px;color:${link.startsWith("no") ? "#9a4a00" : "#0b5cad"}">→ ${link}</span></span><button class="wf-b">Drop…</button></div>`),
      );
    }
  });
}

it("claims in the outline, and dropping one", { timeout: 200_000 }, async () => {
  const page = app.page;
  await outlineWithClaims(page);
  await page.evaluate(() => (window as unknown as Tools).wfCaption("10 · Outline: each claim says how many points came from it"));
  await page.screenshot({ path: `${OUT}/10-claims-in-outline.png` });
  await outlineWithClaims(page);
  await page.evaluate(() => {
    const { wfCaption, wfMake } = window as unknown as Tools;
    document.body.append(
      wfMake('<div style="position:fixed;inset:0;background:#0009;z-index:90"></div>'),
      wfMake(`<div class="wf" style="position:fixed;z-index:100;left:50%;top:130px;transform:translateX(-50%);width:640px;background:#fff;padding:22px;font-size:14px;line-height:1.45;display:flex;flex-direction:column;gap:12px">
        <b style="font-size:17px">Drop this claim?</b>
        <span>“Threshold updates miss slow drift.” <span class="wf-m">· 2. Keeping the twin true</span></span>
        <div class="wf-card" style="border-inline-start-color:#b3261e;font-size:13.5px"><label style="display:flex;gap:8px;align-items:flex-start"><input type="checkbox" checked style="margin-top:4px"><span><b style="color:#b3261e">Drop this point too</b> <span class="wf-m">· came from this claim alone</span><br>Threshold updates fail when a value drifts slowly.<br><span class="wf-m" style="font-size:12px">It has its own source, sample_dt_factory_2022. Untick to keep it as a point of its own.</span></span></label></div>
        <div class="wf-card" style="border-inline-start-color:#1b7a43;font-size:13.5px"><b style="color:#1b7a43">Will stay</b> <span class="wf-m">· 2 other claims ask for it</span><br>Event-driven updates send less than polling and miss less than thresholds.<br>
          <span style="color:#9a4a00">Check its wording: it may still say what the dropped claim said. You get a card for it.</span></div>
        <label style="display:flex;gap:8px;align-items:flex-start"><input type="checkbox" checked style="margin-top:4px"><span>Also remove the claim from outline.md<br><span class="wf-m" style="font-size:12px">Untick to keep it in your plan. It is then marked as dropped for this skeleton.</span></span></label>
        <div style="display:flex;gap:8px;justify-content:flex-end"><button class="wf-b wf-big">Cancel</button><button class="wf-b wf-p wf-big">Drop claim and 1 point</button></div></div>`),
    );
    wfCaption("11 · Dropping a claim: its own points go unless you keep them");
  });
  await page.screenshot({ path: `${OUT}/11-drop-claim.png` });
});

it("a point with several claims", { timeout: 200_000 }, async () => {
  const page = app.page;
  writeFileSync(join(app.project, "content", "drafts", "dt-overview", "survey.md"), SKELETON);
  await open(page, "#/drafts/dt-overview/survey");
  await press(page, "Edit");
  await press(page, "Console");
  await pause(1500);
  await page.evaluate(() => {
    const { wfCaption, wfMake, wfByText, wfSteps, wfStrip } = window as unknown as Tools;
    wfSteps("skeleton", ["◐", "1 to settle"], ["○", "not written"]);
    wfStrip(`<span class="wf-stage">Skeleton</span><span><b>2</b> points · <u>4 claims</u>: 3 covered, 1 without a source</span>
        <button class="wf-b wf-p wf-big" style="margin-inline-start:auto">Expand to a full draft</button>`);
    const rewrite = wfByText("button", "Rewrite")!;
    const chips = rewrite.parentElement!;
    const chip = rewrite.cloneNode(true) as HTMLElement;
    chip.textContent = "Skeleton";
    chip.style.background = "#0b5cad";
    chips.prepend(chip);
    let head: HTMLElement = chips;
    while (!(head.textContent ?? "").includes("Cards ·")) head = head.parentElement!;
    let panel: HTMLElement = head;
    while (panel.clientHeight < 350) panel = panel.parentElement!;
    const box = panel.getBoundingClientRect();
    wfByText("h2, h3, span, p", "Cards ·")!.textContent = "Cards · 3";
    const row = (text: string, key: string) =>
      `<div style="display:flex;gap:6px;align-items:flex-start;border-top:1px solid #eee;padding:5px 0"><span style="flex:1">${text}<br><span class="wf-m" style="font-size:11.5px">${key}</span></span><button class="wf-b" style="padding:1px 7px">Drop…</button></div>`;
    const list = wfMake(`<div class="wf" style="position:fixed;z-index:20;display:flex;flex-direction:column;gap:7px;background:#fafafa">
      <div class="wf-card"><span class="wf-kind">Point from 3 claims</span> <span class="wf-m">· line 5</span>
        ${row("Polling wastes bandwidth when little changes.", "sample_dt_sync_2023")}
        ${row("Event-driven updates cut the data sent.", "sample_dt_sync_2023")}
        ${row("Threshold updates miss slow drift.", "sample_dt_factory_2022")}
        <div class="wf-row"><button class="wf-b">Split into 3 points</button></div></div>
      <div class="wf-card"><span class="wf-kind">Point from 1 claim</span> <span class="wf-m">· line 9</span>
        ${row("Threshold updates miss slow drift.", "sample_dt_factory_2022")}</div>
      <div class="wf-card"><span class="wf-kind">Claim without a source</span><br>“Operators notice a stale dashboard within a minute.”
        <div class="wf-row"><button class="wf-b">Find a source</button><button class="wf-b">Drop…</button></div></div></div>`);
    Object.assign(list.style, { left: `${box.left + 6}px`, width: `${box.width - 12}px`, top: `${head.getBoundingClientRect().bottom + 8}px` });
    document.body.append(list);
    wfCaption("12 · Several claims, one point: usual in a survey, and each claim keeps its own source");
  });
  await pause(300);
  await page.screenshot({ path: `${OUT}/12-several-claims-one-point.png` });
});
