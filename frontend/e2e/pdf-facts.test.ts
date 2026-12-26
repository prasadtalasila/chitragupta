import { writeFileSync } from "node:fs";
import { join } from "node:path";

import type { Page, Target } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, launch } from "./harness";

// V1, V2 and V4 of plans/1270-regenerable-outputs.md need a browser with a PDF viewer, which
// chrome-headless-shell is not, and a host with LuaLaTeX. Run by hand, never in CI:
// E2E_PDF_FACTS=1 CHROME_PATH=<Chrome for Testing> CHITRAGUPTA_PYTHON=... npm run e2e -- e2e/pdf-facts.test.ts
const RUN = process.env.E2E_PDF_FACTS === "1";
const PAPERS = ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022", "sample_ml_anomaly_2023", "sample_std_interop_2021"];
const SURVEY = "dt-overview/staleness-tutorial";
const OPEN = '[data-step-view="render"]';
const RENDERING = 180_000;

interface Embedded {
  kind: string;
  violations: string[];
}

async function opened(app: App, delay: number): Promise<{ target: Target | null; page: Page | null }> {
  const page = app.page;
  await page.setRequestInterception(true);
  const held = (request: import("puppeteer-core").HTTPRequest) => {
    if (request.url().includes("/api/output")) setTimeout(() => void request.continue(), delay);
    else void request.continue();
  };
  page.on("request", held);
  const waiting = app.browser.waitForTarget((target) => target.url().startsWith("blob:"), { timeout: 10_000 }).catch(() => null);
  await page.locator(`${OPEN} [aria-label="Open staleness-tutorial.pdf"]`).click();
  const target = await waiting;
  page.off("request", held);
  await page.setRequestInterception(false);
  return { target, page: target ? await target.page() : null };
}

// Each embed the page could use, made in the page under its own policy, with what the policy refused.
function embeds(page: Page, url: string): Promise<Embedded[]> {
  return page.evaluate(async (output) => {
    const blob = URL.createObjectURL(new Blob(["%PDF-1.7"], { type: "application/pdf" }));
    const made: [string, () => HTMLElement][] = [
      ["iframe of /api/", () => Object.assign(document.createElement("iframe"), { src: output })],
      ["iframe of a blob", () => Object.assign(document.createElement("iframe"), { src: blob })],
      ["object", () => Object.assign(document.createElement("object"), { data: blob, type: "application/pdf" })],
      ["embed", () => Object.assign(document.createElement("embed"), { src: blob, type: "application/pdf" })],
    ];
    const found: { kind: string; violations: string[] }[] = [];
    for (const [kind, make] of made) {
      const violations: string[] = [];
      const listen = (event: SecurityPolicyViolationEvent) => violations.push(event.effectiveDirective);
      document.addEventListener("securitypolicyviolation", listen);
      const element = make();
      document.body.append(element);
      await new Promise((done) => setTimeout(done, 1500));
      element.remove();
      document.removeEventListener("securitypolicyviolation", listen);
      found.push({ kind, violations });
    }
    return found;
  }, url);
}

describe.skipIf(!RUN)("a rendered PDF opened from the page (V1, V2, V4)", () => {
  let app: App;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: PAPERS, start: `#/drafts/${SURVEY}?step=render` });
    await app.page.locator(`${OPEN} [data-rerender]`).click();
    await app.page.locator(`${OPEN} [data-render-form] button[type=submit]`).click();
    await app.page.waitForSelector(`${OPEN} [aria-label="Open staleness-tutorial.pdf"]`, { timeout: RENDERING });
  }, RENDERING + 60_000);

  afterAll(() => app?.close());

  it("opens in a new tab in the browser's viewer with no CSP refusal and no download (V1, V2)", async () => {
    for (const delay of [0, 1000]) {
      const { target, page } = await opened(app, delay);
      console.log(`V1/V2 delay=${delay}ms: target=${target?.url() ?? "none"} type=${target?.type() ?? "none"}`);
      expect(target).not.toBeNull();
      if (page) {
        await new Promise((done) => setTimeout(done, 3000));
        const shot = await page.screenshot({ encoding: "base64" });
        if (process.env.E2E_PDF_SHOTS) writeFileSync(join(process.env.E2E_PDF_SHOTS, `v1-${delay}.png`), Buffer.from(shot, "base64"));
        const kinds = await page.evaluate(() => [...document.querySelectorAll("embed, iframe, object")].map((found) => found.outerHTML.slice(0, 120)));
        console.log(`V1 delay=${delay}ms: screenshot ${shot.length} chars; elements ${JSON.stringify(kinds)}`);
        await page.close();
      }
    }
    expect(app.problems).toEqual([]);
  }, 60_000);

  it("finds every embed the page could use blocked by today's CSP (V4)", async () => {
    const found = await embeds(app.page, "/api/output?path=content/rendered/dt-overview/staleness-tutorial.pdf");
    console.log(`V4: ${JSON.stringify(found)}`);
    app.expected.push(...app.problems.splice(0));
    expect(found.map((entry) => entry.kind)).toEqual(["iframe of /api/", "iframe of a blob", "object", "embed"]);
  }, 60_000);
});
