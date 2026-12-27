import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import {
  type App,
  atWidth,
  FIREFOX,
  focusedPane,
  hasHorizontalScroll,
  launch,
  paneFocused,
  seriousViolations,
  shortcut,
  textOf,
  visiblePanes,
  widthOf,
} from "./harness";
import { panesShown } from "./page-checks";

const ICONS = 'nav[aria-label="Draft steps, icons"]';
const STEPS = `${ICONS} button[aria-label="Show the draft steps"]`;

describe("the webapp's shell: tiers, panes, keyboard and accessibility", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch();
    page = app.page;
  });

  afterAll(() => app?.close());

  it.each([
    [1440, "wide", ["rail", "step", "agent"]],
    [1024, "medium", ["step", "agent"]],
    [768, "narrow", ["step"]],
    [375, "narrow", ["step"]],
  ])("at %ipx lays out the %s tier with no horizontal scroll", async (width, tier, panes) => {
    const agent = await page.$('[data-pane="agent"]');
    await atWidth(page, width, tier);
    expect(await visiblePanes(page)).toEqual(panes);
    expect(await hasHorizontalScroll(page)).toBe(false);
    expect(await page.evaluate((kept) => kept === document.querySelector('[data-pane="agent"]'), agent)).toBe(true);
    expect(await page.$eval("body [data-tier]", (shell) => getComputedStyle(shell).height)).toBe("900px");
  });

  it("scrolls each pane on its own, never the page", async () => {
    await atWidth(page, 1440, "wide");
    await page.$eval('[data-pane="step"] [data-pane-body]', (body) => {
      const filler = document.createElement("div");
      filler.id = "filler";
      filler.style.height = "3000px";
      body.append(filler);
    });
    const scroll = await page.evaluate(() => ({
      page: document.documentElement.scrollHeight > document.documentElement.clientHeight,
      step: (document.getElementById("filler")?.parentElement as HTMLElement).scrollHeight > 2000,
      panes: [...document.querySelectorAll("[data-pane-body]")].map((body) => getComputedStyle(body).overflowY),
    }));
    await page.$eval("#filler", (filler) => filler.remove());
    expect(scroll).toEqual({ page: false, step: true, panes: ["auto", "auto", "auto"] });
  });

  it("opens the steps drawer on a medium screen and closes it with Esc", async () => {
    await atWidth(page, 1024, "medium");
    await page.locator(STEPS).click();
    await page.waitForFunction(() => document.querySelector('[data-pane="rail"]')?.checkVisibility());
    expect(await page.evaluate(() => document.activeElement?.closest('[data-slot="sheet-content"]')?.contains(document.querySelector('[data-pane="rail"]')))).toBe(true);
    await page.keyboard.press("Escape");
    await page.waitForFunction(() => !document.querySelector('[data-pane="rail"]')?.checkVisibility());
  });

  it("switches the bottom tabs on a narrow screen, by the route's pane", async () => {
    await atWidth(page, 375, "narrow");
    await page.locator('[role="tab"]::-p-text(Agent)').click();
    await page.waitForFunction(() => location.hash.includes("pane=agent"));
    expect(await visiblePanes(page)).toEqual(["agent"]);
    expect(await page.$('[role="tablist"][aria-label="Screens"]')).not.toBeNull();
    await page.locator('[role="tab"]::-p-text(Steps)').click();
    await page.waitForFunction(() => location.hash.includes("pane=steps"));
  });

  it("focuses each pane with Ctrl+Shift+1/2/3 from inside a text box, and leaves the box with Esc", async () => {
    await atWidth(page, 1440, "wide");
    await page.evaluate(() => {
      const box = document.createElement("textarea");
      box.id = "probe";
      document.querySelector('[data-pane="step"]')?.append(box);
    });
    for (const [digit, pane] of [["1", "rail"], ["3", "agent"], ["2", "step"]]) {
      await page.focus("#probe");
      await shortcut(page, digit as string);
      await paneFocused(page, pane as string);
    }
    await page.focus("#probe");
    await page.keyboard.press("Escape");
    expect(await focusedPane(page)).toBe("step");
    await page.$eval("#probe", (box) => box.remove());
  });

  it("switches the tab for a pane shortcut on a narrow screen", async () => {
    await atWidth(page, 375, "narrow");
    await shortcut(page, "3");
    await page.waitForFunction(() => location.hash.includes("pane=agent"));
    await paneFocused(page, "agent");
  });

  it("resizes the panes with the keyboard, collapses with Enter, and keeps the size after a reload", async () => {
    await atWidth(page, 1440, "wide");
    const before = await widthOf(page, "#agent");
    await page.focus('[aria-label="Resize Agent pane"]');
    await page.keyboard.press("ArrowLeft");
    const wider = await widthOf(page, "#agent");
    expect(wider).toBeGreaterThan(before + 20);
    await page.keyboard.press("Enter");
    await page.waitForSelector('[aria-label="Show the Agent pane"]');
    expect(await widthOf(page, "#agent")).toBeLessThan(60);
    await page.keyboard.press("Enter");
    await page.waitForFunction((px) => Math.abs(document.getElementById("agent")!.getBoundingClientRect().width - px) < 2, {}, wider);
    await page.focus('[aria-label="Resize draft steps"]');
    await page.keyboard.press("Enter");
    await page.waitForSelector(ICONS);
    await page.reload();
    await page.waitForSelector(ICONS);
    expect(await page.$('[data-pane="rail"]').then((rail) => rail?.isVisible() ?? false)).toBe(false);
    expect(Math.abs((await widthOf(page, "#agent")) - wider)).toBeLessThan(2);
    await page.focus('[aria-label="Resize draft steps"]');
    await page.keyboard.press("Enter");
    await page.waitForFunction(() => document.querySelector('[data-pane="rail"]')?.checkVisibility());
  });

  it("resets a pane to its default width from its handle's menu", async () => {
    await page.click('[aria-label="Resize Agent pane"]');
    await page.locator("[data-handle-menu] button::-p-text(Reset width)").click();
    await page.waitForFunction(() => Math.abs(document.getElementById("agent")!.getBoundingClientRect().width - 380) < 2);
  });

  it("hovers and drags a handle with Reka's cursor style admitted by this page load's nonce", async () => {
    const box = await page.$eval('[aria-label="Resize Agent pane"]', (handle) => {
      const rect = handle.getBoundingClientRect();
      return { x: rect.x + rect.width / 2, y: rect.y + rect.height / 2 };
    });
    await page.evaluate(() => {
      const counted = window as unknown as { refused: number };
      counted.refused = 0;
      document.addEventListener("securitypolicyviolation", () => (counted.refused += 1));
    });
    const before = await widthOf(page, "#agent");
    await page.mouse.move(box.x, box.y);
    await page.mouse.down();
    await page.mouse.move(box.x - 60, box.y, { steps: 5 });
    const dragging = await page.evaluate(() => {
      const nonce = document.querySelector<HTMLMetaElement>('meta[name="csp-nonce"]')?.content;
      const styles = [...document.querySelectorAll("style")];
      return { cursor: getComputedStyle(document.body).cursor, labelled: styles.length > 0 && styles.every((style) => style.nonce === nonce) };
    });
    expect(dragging).toEqual({ cursor: "ew-resize", labelled: true });
    await page.mouse.up();
    await page.mouse.move(box.x - 300, box.y + 200);
    expect(await widthOf(page, "#agent")).toBeGreaterThan(before + 40);
    expect(await page.evaluate(() => getComputedStyle(document.body).cursor)).toBe("auto");
    expect(await page.evaluate(() => (window as unknown as { refused: number }).refused)).toBe(0);
  });

  it("has landmarks, a skip link first in the tab order, and a visible focus ring", async () => {
    await page.reload();
    await page.waitForSelector('[data-screen="draft"] [data-pane="agent"] [data-pane-focus]');
    expect(await page.$$eval("header, main", (found) => found.length)).toBe(2);
    await page.keyboard.press("Tab");
    const skip = await page.evaluate(() => {
      const active = document.activeElement as HTMLElement;
      const box = active.getBoundingClientRect();
      const style = getComputedStyle(active);
      return { text: active.textContent, width: box.width, outline: `${style.outlineStyle} ${style.outlineWidth}` };
    });
    expect(skip).toEqual({ text: "Skip to the main content", width: expect.any(Number), outline: "solid 2px" });
    expect(skip.width).toBeGreaterThan(40);
    await page.keyboard.press("Enter");
    await page.waitForFunction(() => document.activeElement?.matches("h1[data-screen-heading]"));
  });

  it("gives every control a 44px target below 900px", async () => {
    await atWidth(page, 375, "narrow");
    const small = await page.$$eval("button, a, [role=tab], [role=separator], input, textarea", (controls) =>
      controls
        .filter((control) => control.checkVisibility())
        .map((control) => ({ name: control.textContent || control.getAttribute("aria-label"), box: control.getBoundingClientRect() }))
        .filter(({ box }) => box.width < 44 || box.height < 44)
        .map(({ name }) => name),
    );
    expect(small).toEqual([]);
  });

  it.skipIf(FIREFOX)("runs no sheet transition under prefers-reduced-motion", async () => {
    await page.emulateMediaFeatures([{ name: "prefers-reduced-motion", value: "reduce" }]);
    await atWidth(page, 1024, "medium");
    await page.locator(STEPS).click();
    await page.waitForSelector('[data-slot="sheet-content"][data-state="open"]');
    const motion = await page.$eval('[data-slot="sheet-content"][data-state="open"]', (sheet) => {
      const style = getComputedStyle(sheet);
      return `${style.transitionDuration} ${style.animationName}`;
    });
    expect(motion).toBe("0s none");
    await page.keyboard.press("Escape");
    await page.emulateMediaFeatures([{ name: "prefers-reduced-motion", value: "no-preference" }]);
  });

  it.each([
    ["light", 1440, "wide"],
    ["dark", 1440, "wide"],
    ["light", 375, "narrow"],
    ["dark", 375, "narrow"],
  ])("has no serious or critical axe-core violation in the %s theme at %ipx", async (theme, width, tier) => {
    await page.evaluate((mode) => localStorage.setItem("chitragupta.theme", mode), theme);
    await page.reload();
    await atWidth(page, width, tier);
    await textOf(page, "header", "Connected");
    expect(await page.evaluate(() => document.documentElement.dataset.theme)).toBe(theme);
    expect(await seriousViolations(page)).toEqual([]);
  });

  it("keeps the step wide when a drag stops at its minimum, the rail yielding to its icon form after a reload", async () => {
    await page.evaluate(() => {
      localStorage.setItem("chitragupta.layout.draft.rail", "280");
      localStorage.setItem("chitragupta.layout.draft.rail.collapsed", "false");
      localStorage.setItem("chitragupta.layout.agent", "380");
    });
    await page.reload();
    await atWidth(page, 1440, "wide");
    expect(await panesShown(page, 3)).toEqual(["rail", "step", "agent"]);
    const step = await widthOf(page, "#step");
    const box = await page.$eval('[aria-label="Resize Agent pane"]', (handle) => {
      const rect = handle.getBoundingClientRect();
      return { x: rect.x + rect.width / 2, y: rect.y + rect.height / 2 };
    });
    await page.mouse.move(box.x, box.y);
    await page.mouse.down();
    await page.mouse.move(box.x - (step - 380) - 3, box.y, { steps: 10 });
    await page.mouse.up();
    await page.mouse.move(box.x, box.y + 300);
    await page.waitForFunction(
      () => (document.querySelector("#step")?.getBoundingClientRect().width ?? 0) > 379.5 && document.querySelector('[data-pane="agent"]')?.checkVisibility(),
    );
    expect(await page.$eval("body [data-tier]", (shell) => shell.getAttribute("data-tier"))).toBe("wide");
    expect(await widthOf(page, "#step")).toBeGreaterThan(379.5);
    await page.reload();
    await page.waitForSelector('body [data-tier="wide"]');
    expect(await panesShown(page, 2)).toEqual(["step", "agent"]);
    expect(await page.$(ICONS)).not.toBeNull();
    expect(await widthOf(page, "#step")).toBeGreaterThan(379.5);
  });

  it("fits saved widths too wide for the window beside the step, the rail in its icon form", async () => {
    await page.evaluate(() => {
      localStorage.setItem("chitragupta.layout.draft.rail", "700");
      localStorage.setItem("chitragupta.layout.agent", "700");
      localStorage.setItem("chitragupta.layout.draft.rail.collapsed", "false");
    });
    await page.reload();
    await atWidth(page, 1440, "wide");
    expect(await panesShown(page, 2)).toEqual(["step", "agent"]);
    expect(await page.$(ICONS)).not.toBeNull();
    expect(await widthOf(page, "#step")).toBeGreaterThan(379.5);
    expect(await hasHorizontalScroll(page)).toBe(false);
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(app.problems).toEqual([]);
  });
});
