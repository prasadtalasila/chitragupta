import type { Core, NodeSingular } from "cytoscape";
import type { Page } from "puppeteer-core";
import { expect } from "vitest";

export const POPUP = "[data-detail-popup]";
const BODY = `${POPUP} [data-popup-body]`;
const CANVAS = "[data-topic-canvas], [data-citation-canvas]";

export type Press = (page: Page, at: [number, number]) => Promise<void>;
export const byMouse: Press = (page, at) => page.mouse.click(...at);
export const byTouch: Press = (page, at) => page.touchscreen.tap(...at);

export async function longPress(page: Page, [x, y]: [number, number]): Promise<void> {
  const session = await page.createCDPSession();
  await session.send("Input.synthesizeTapGesture", { x, y, duration: 1_000, gestureSourceType: "touch" });
  await session.detach();
}

export const PHONE = { width: 390, height: 844, tier: "narrow", hand: "touch", press: byTouch, side: "bottom", axis: "y" } as const;
export const TABLET = { ...PHONE, width: 1024, height: 768, tier: "medium" } as const;
export const LAPTOP = { width: 1440, height: 640, tier: "wide", hand: "mouse", press: byMouse, side: "right", axis: "x" } as const;

export interface Seen {
  point: [number, number];
  box: { x1: number; y1: number; x2: number; y2: number };
  pan: { x: number; y: number };
}

export function node(page: Page, id: string): Promise<Seen | null> {
  return page.$eval(
    CANVAS,
    (host, wanted) => {
      const { cy } = (host as unknown as { _cyreg: { cy: Core } })._cyreg;
      const found = cy.getElementById(wanted);
      if (found.empty()) return null;
      const { left, top } = host.getBoundingClientRect();
      const { x, y } = found.renderedPosition();
      const { x1, y1, x2, y2 } = found.renderedBoundingBox({ includeLabels: false });
      return { point: [left + x, top + y] as [number, number], box: { x1: left + x1, y1: top + y1, x2: left + x2, y2: top + y2 }, pan: { ...cy.pan() } };
    },
    id,
  );
}

// The node the popup would cover: the one furthest right in the wide tier, lowest below it.
export function furthest(page: Page, axis: "x" | "y"): Promise<string> {
  return page.$eval(
    CANVAS,
    (host, along) => {
      const { cy } = (host as unknown as { _cyreg: { cy: Core } })._cyreg;
      const seen = cy.nodes().filter((each) => each.style("display") !== "none" && !each.isParent());
      return seen.max((each) => (each as NodeSingular).renderedPosition(along)).ele.id();
    },
    axis,
  );
}

export async function nodeShown(page: Page, id: string, shown = true): Promise<void> {
  await page.waitForFunction(
    (host, wanted, expected) => {
      const found = document.querySelector(host) as unknown as { _cyreg?: { cy: Core } } | null;
      return found?._cyreg !== undefined && found._cyreg.cy.getElementById(wanted).nonempty() === expected;
    },
    {},
    CANVAS,
    id,
    shown,
  );
}

export async function pressNode(page: Page, id: string, press: Press): Promise<void> {
  await page.$eval(CANVAS, (host) => host.scrollIntoView({ block: "nearest" }));
  await press(page, (await node(page, id))!.point);
}

export async function openedAs(page: Page, label: string): Promise<void> {
  await page.waitForSelector(`${POPUP}[role="dialog"][aria-label="${label}"]`);
  await page.waitForFunction((body) => document.activeElement === document.querySelector(body), {}, BODY);
}

export async function settledPopup(page: Page): Promise<void> {
  await page.evaluate(() => delete (window as unknown as { popupSize?: string }).popupSize);
  await page.waitForFunction(
    (popup) => {
      const own = window as unknown as { popupSize?: string; popupSince?: number };
      const host = document.querySelector("[data-topic-canvas], [data-citation-canvas]") as unknown as { _cyreg: { cy: Core } } | null;
      const size = JSON.stringify([document.querySelector(popup)?.getBoundingClientRect(), host?._cyreg.cy.pan()]);
      if (own.popupSize !== size) Object.assign(own, { popupSize: size, popupSince: performance.now() });
      return !document.querySelector(popup)?.textContent?.includes("Reading ") && performance.now() - own.popupSince! > 600;
    },
    { polling: 50 },
    POPUP,
  );
}

export async function clearOf(page: Page, id: string): Promise<void> {
  await settledPopup(page);
  const { box } = (await node(page, id))!;
  const [over, view] = await page.evaluate((popup) => [popup, "[data-popup-view]"].map((found) => document.querySelector(found)!.getBoundingClientRect().toJSON() as DOMRect), POPUP);
  expect(box.x2 <= over!.left || box.x1 >= over!.right || box.y2 <= over!.top || box.y1 >= over!.bottom, `${id} is under the popup`).toBe(true);
  expect([box.x1 >= view!.left, box.y1 >= view!.top, box.x2 <= view!.right, box.y2 <= view!.bottom]).toEqual([true, true, true, true]);
}

interface Placed {
  popup: DOMRect;
  view: DOMRect;
  heading: DOMRect;
  bar: DOMRect;
  pane: DOMRect;
  scrolls: boolean;
}

// Where something else is painted over the popup: a browser finds nothing inert at a point, so the view behind is not for a moment.
function coveredAt(page: Page): Promise<string[]> {
  return page.$eval(POPUP, (popup) => {
    const { left, top, width, height } = popup.getBoundingClientRect();
    const steps = Array.from({ length: 21 }, (_, index) => 0.02 + index * 0.048);
    const behind = document.querySelector<HTMLElement>("[data-popup-view]")!;
    const { inert } = behind;
    behind.inert = false;
    const over = steps.flatMap((across) =>
      steps.flatMap((down) => {
        const [x, y] = [left + across * width, top + down * height];
        const seen = document.elementFromPoint(x, y);
        return popup.contains(seen) ? [] : [`${Math.round(x)}, ${Math.round(y)}: ${seen?.outerHTML.slice(0, 80)}`];
      }),
    );
    behind.inert = inert;
    return over;
  });
}

export async function wellPlaced(page: Page, side: "right" | "bottom"): Promise<void> {
  const placed = () =>
    page.evaluate((popup) => {
      const rect = (selector: string) => document.querySelector(selector)!.getBoundingClientRect().toJSON() as DOMRect;
      const body = document.querySelector('[data-pane="view"] [data-pane-body]')!;
      return {
        popup: rect(popup), view: rect("[data-popup-view]"), heading: rect("[data-screen-heading]"), bar: rect("[data-view-bar]"), pane: rect('[data-pane="view"]'),
        scrolls: body.scrollHeight > body.clientHeight || body.scrollWidth > body.clientWidth,
      } as Placed;
    }, POPUP);
  const { popup, view, heading, bar, pane, scrolls } = await placed();
  expect(await coveredAt(page)).toEqual([]);
  expect(scrolls).toBe(false);
  expect(popup.top).toBeGreaterThanOrEqual(Math.max(heading.bottom, bar.bottom));
  expect([popup.left >= view.left, popup.right <= view.right, popup.top >= view.top, popup.bottom <= view.bottom]).toEqual([true, true, true, true]);
  expect(view.bottom).toBeLessThanOrEqual(pane.bottom + 1);
  if (side === "bottom") {
    expect(popup.height).toBeLessThanOrEqual(pane.height / 2);
    expect(view.bottom - popup.bottom).toBeCloseTo(8, 0);
  } else expect([popup.width, view.right - popup.right].map(Math.round)).toEqual([384, 8]);
  await page.evaluate(() => document.querySelectorAll("[data-popup-view], [data-popup-view] *").forEach((each) => (each.scrollTop = 9_999)));
  expect((await placed()).popup).toEqual(popup);
  await page.evaluate(() => document.querySelectorAll("[data-popup-view], [data-popup-view] *").forEach((each) => (each.scrollTop = 0)));
}

export async function keysScroll(page: Page): Promise<void> {
  await settledPopup(page);
  const cut = (height: string) => page.$eval(BODY, (body, to) => ((body as HTMLElement).style.maxHeight = to), height);
  await cut("4rem");
  expect(await page.$eval(BODY, (body) => [body.scrollTop, body.scrollHeight > body.clientHeight])).toEqual([0, true]);
  await page.keyboard.press("PageDown");
  await page.waitForFunction((body) => document.querySelector(body)!.scrollTop > 0, {}, BODY);
  await cut("");
}

export function besidePopup(page: Page): Promise<string> {
  return page.$eval(CANVAS, (host) => {
    const { cy } = (host as unknown as { _cyreg: { cy: Core } })._cyreg;
    const { left, top } = host.getBoundingClientRect();
    const clear = cy.nodes().filter((each) => {
      const { x, y } = (each as NodeSingular).renderedPosition();
      return !each.isParent() && !each.hasClass("selected") && document.elementFromPoint(left + x, top + y)?.matches("[data-popup-scrim]") === true;
    });
    return clear[0]!.id();
  });
}

export const WAYS = ["✕", "Esc", "a press on the view behind"] as const;

export async function closeBy(page: Page, way: (typeof WAYS)[number], press: Press): Promise<void> {
  if (way === "Esc") await page.keyboard.press("Escape");
  else {
    const { left, top, width, height } = await page.$eval(way === "✕" ? `${POPUP} [aria-label="Close"]` : "[data-popup-scrim]", (found) => found.getBoundingClientRect().toJSON() as DOMRect);
    await press(page, way === "✕" ? [left + width / 2, top + height / 2] : [left + 40, top + 12]);
  }
  await page.waitForFunction((popup) => !document.querySelector(popup) && !document.querySelector("[data-popup-view]")!.closest("[inert]"), {}, POPUP);
}

export async function focusIsOn(page: Page, selector: string): Promise<void> {
  await page.waitForFunction((wanted) => document.activeElement?.matches(wanted), {}, selector);
}

export const READING = `${POPUP}[data-reading]`;

export async function reads(page: Page, citekey: string): Promise<void> {
  await page.waitForSelector(`${READING}[aria-label="${citekey}"] article[data-passage]`);
  await page.waitForFunction((popup) => document.activeElement === document.querySelector(`${popup} [data-reader-heading]`), {}, READING);
}

export async function fillsView(page: Page): Promise<number> {
  const boxes = () =>
    page.evaluate((popup) => [popup, "[data-popup-view]", '[data-pane="view"]', "[data-view-bar]"].map((found) => document.querySelector(found)!.getBoundingClientRect().toJSON() as DOMRect), READING);
  const [over, view, pane, bar] = (await boxes()) as [DOMRect, DOMRect, DOMRect, DOMRect];
  expect(over).toEqual(view);
  expect(over.width).toBeCloseTo(pane.width, 0);
  expect(bar.bottom).toBeLessThanOrEqual(over.top);
  return over.width;
}

// The passage at the top of what the reader shows, by its index.
export function topPassage(page: Page, within: string): Promise<string | null> {
  return page.$eval(`${within} [role="feed"]`, (feed) => {
    const top = feed.parentElement!.getBoundingClientRect().top;
    const shown = [...feed.querySelectorAll("article[data-passage]")].filter((each) => each.getBoundingClientRect().bottom > top + 1);
    return shown.sort((a, b) => a.getBoundingClientRect().top - b.getBoundingClientRect().top)[0]?.getAttribute("data-index") ?? null;
  });
}

export async function sized(page: Page, { width, height, tier, hasTouch }: { width: number; height: number; tier: string; hasTouch?: boolean }): Promise<void> {
  await page.setViewport({ width, height, hasTouch });
  await page.waitForSelector(`body [data-tier="${tier}"]`);
}

export async function open(page: Page, hash: string, first: string): Promise<void> {
  await page.evaluate((to) => (location.hash = to), hash);
  await page.reload();
  await nodeShown(page, first);
}

export const hashOf = (page: Page) => page.evaluate(() => location.hash);

export async function pressButton(page: Page, name: string, press: Press): Promise<void> {
  const { left, top, width, height } = await page.$eval(`${POPUP} ::-p-xpath(.//button[normalize-space(.)='${name}'])`, (found) => {
    found.scrollIntoView({ block: "nearest" });
    return found.getBoundingClientRect().toJSON() as DOMRect;
  });
  await press(page, [left + width / 2, top + height / 2]);
}
