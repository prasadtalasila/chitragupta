import { readFileSync } from "node:fs";
import { join } from "node:path";

import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, launch, seriousViolations } from "./harness";

const PAPERS = ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022", "sample_ml_anomaly_2023", "sample_std_interop_2021"];
const SURVEY = "content/drafts/dt-overview/survey.md";
const DIALOG = "[data-confirm-write]";
const PICK = "[data-scope-language-pick]";

async function go(page: Page, hash: string, ready: string): Promise<void> {
  await page.evaluate((to) => (location.hash = to), hash);
  await page.waitForSelector(ready);
}

describe("the language on Scope and the references on Content, on a copy of the sample project", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: PAPERS, start: "" });
    page = app.page;
  });

  afterAll(async () => {
    await app?.close();
  });

  it("sets the draft's language above Scope, whose file shows it at once", async () => {
    await go(page, "#/drafts/dt-overview/survey?step=language", PICK);
    await page.waitForFunction(() => location.hash.includes("step=scope"));
    await page.select(PICK, "en-IN");
    await page.waitForFunction((dialog) => document.querySelector(dialog)?.textContent?.includes("This records en-IN"), {}, DIALOG);
    expect(await seriousViolations(page)).toEqual([]);
    await page.click(`${DIALOG} [data-confirm-go]:not([disabled])`);
    await page.waitForFunction(() => document.querySelector("[data-read-side]")?.textContent?.includes("language: en-IN"));
    await page.waitForFunction((pick) => document.querySelector<HTMLSelectElement>(pick)?.value === "en-IN", {}, PICK);
    expect(app.problems).toEqual([]);
  });

  it("takes another language through Other…, and puts the list back on Cancel", async () => {
    const typed = async (tag: string) => {
      await page.select(PICK, "Other…");
      await page.waitForSelector(`${DIALOG} input[name="language"]`);
      await page.click(`${DIALOG} input[name="language"]`, { count: 3 });
      await page.type(`${DIALOG} input[name="language"]`, tag);
      await page.waitForFunction((dialog, words) => document.querySelector(dialog)?.textContent?.includes(`This records ${words}`), {}, DIALOG, tag);
    };
    await typed("de-DE");
    await page.click(`${DIALOG} [data-confirm-go]:not([disabled])`);
    await page.waitForFunction((pick) => document.querySelector<HTMLSelectElement>(pick)?.value === "de-DE", {}, PICK);
    await typed("fr-FR");
    await page.click(`${DIALOG} [data-confirm-cancel]`);
    await page.waitForFunction((pick) => document.querySelector<HTMLSelectElement>(pick)?.value === "de-DE", {}, PICK);
    expect(readFileSync(join(app.project, "content/dossiers/dt-overview/survey/scope.md"), "utf-8")).toContain("- language: de-DE\n");
    expect(app.problems).toEqual([]);
  });

  it("writes the references from the last item of Content's menu, under the heading the draft has", async () => {
    await go(page, "#/drafts/dt-overview/survey?step=references", '[data-step="content"] [data-read-side] h1');
    const file = join(app.project, SURVEY);
    const own = /^#+ (.*(?:References|Bibliography))$/m.exec(readFileSync(file, "utf-8"))?.[1] ?? "References";
    await page.locator("[data-more]").click();
    await page.waitForSelector('[data-more-item="references"]', { visible: true });
    expect(await page.$$eval("[data-more-item]", (all) => all.at(-1)!.getAttribute("data-more-item"))).toBe("references");
    await page.locator('[data-more-item="references"]').click();
    await page.waitForSelector(`${DIALOG} [data-confirm-go]:not([disabled])`);
    expect(await page.$eval(`${DIALOG} input[name="heading"]`, (found) => (found as HTMLInputElement).value)).toBe(own);
    await page.click(`${DIALOG} input[name="heading"]`, { count: 3 });
    await page.type(`${DIALOG} input[name="heading"]`, "9. References");
    await page.waitForFunction((dialog) => document.querySelector(dialog)?.textContent?.includes("under `## 9. References`"), {}, DIALOG);
    await page.waitForSelector(`${DIALOG} [data-confirm-go]:not([disabled])`);
    await page.click(`${DIALOG} [data-confirm-go]`);
    await page.waitForFunction(() => document.querySelector('[data-result-line]')?.textContent?.includes("Wrote the section 9. References."));
    await page.waitForFunction(() => [...document.querySelectorAll("[data-read-side] h2")].some((found) => found.textContent?.includes("9. References")));
    expect(readFileSync(file, "utf-8").match(/^#+ .*References$/gm)).toEqual(["## 9. References"]);
    expect(app.problems).toEqual([]);
  });

  it("keeps what is typed while the references are written, with the choice for a changed file", async () => {
    await go(page, "#/drafts/dt-overview/survey?step=content&mode=edit", ".cm-content");
    const file = join(app.project, SURVEY);
    // The write is held until the words are typed.
    await page.evaluate(() => {
      const send = window.fetch;
      window.fetch = async (...args) => {
        if (String(args[0]) === "/api/draft/references") await new Promise((done) => document.addEventListener("typed", done, { once: true }));
        return send(...args);
      };
    });
    await page.locator("[data-more]").click();
    await page.locator('[data-more-item="references"]').click();
    await page.waitForSelector(`${DIALOG} input[name="heading"]`);
    await page.click(`${DIALOG} input[name="heading"]`, { count: 3 });
    await page.type(`${DIALOG} input[name="heading"]`, "10. References");
    await page.waitForFunction((dialog) => document.querySelector(dialog)?.textContent?.includes("under `## 10. References`"), {}, DIALOG);
    await page.waitForSelector(`${DIALOG} [data-confirm-go]:not([disabled])`);
    await page.click(`${DIALOG} [data-confirm-go]`);
    await page.waitForFunction((dialog) => !document.querySelector(dialog), {}, DIALOG);
    await page.click(".cm-content");
    await page.keyboard.type("Typed meanwhile. ");
    await page.evaluate(() => document.dispatchEvent(new Event("typed")));
    await page.waitForSelector("[data-moved]");
    expect(await page.$eval(".cm-content", (found) => found.textContent)).toContain("Typed meanwhile.");
    expect(readFileSync(file, "utf-8")).not.toContain("Typed meanwhile.");
    expect(await seriousViolations(page)).toEqual([]);
    await page.locator("[data-moved] button::-p-text(Discard mine)").click();
    await page.waitForFunction(() => !document.querySelector("[data-moved]") && !document.querySelector(".cm-content")?.textContent?.includes("Typed meanwhile."));
    expect(app.problems).toEqual([]);
  });
});
