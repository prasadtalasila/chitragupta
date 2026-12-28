import type { Core } from "cytoscape";
import type { Page } from "puppeteer-core";

interface Seen {
  ids: string[];
  places: Record<string, { x: number; y: number }>;
  zoom: number;
  pan: { x: number; y: number };
}

export function graph(page: Page): Promise<Seen> {
  return page.$eval("[data-citation-canvas]", (host) => {
    const { cy } = (host as unknown as { _cyreg: { cy: Core } })._cyreg;
    return {
      ids: cy.nodes().map((node) => node.data("paper") as string).sort(),
      places: Object.fromEntries(cy.nodes().map((node) => [node.data("paper") as string, { ...node.position() }])),
      zoom: cy.zoom(),
      pan: { ...cy.pan() },
    };
  });
}

// Until no paper moves, a change of the graph being a glide.
export async function stands(page: Page): Promise<Seen> {
  let seen = JSON.stringify(await graph(page));
  for (let since = Date.now(); Date.now() - since < 500; ) {
    await new Promise((done) => setTimeout(done, 100));
    const now = JSON.stringify(await graph(page));
    if (now !== seen) [seen, since] = [now, Date.now()];
  }
  return JSON.parse(seen) as Seen;
}

export async function pointOf(page: Page, paper: string): Promise<[number, number]> {
  return page.$eval(
    "[data-citation-canvas]",
    (host, id) => {
      const { cy } = (host as unknown as { _cyreg: { cy: Core } })._cyreg;
      const at = cy.getElementById(`p:${id}`).renderedPosition();
      const box = host.getBoundingClientRect();
      return [box.left + at.x, box.top + at.y] as [number, number];
    },
    paper,
  );
}

export async function over(page: Page, paper: string): Promise<string> {
  for (let attempt = 0; attempt < 100; attempt += 1) {
    const [x, y] = await pointOf(page, paper);
    await page.mouse.move(x, y - 60);
    await page.mouse.move(x + 2, y);
    await page.mouse.move(x, y);
    await new Promise((done) => setTimeout(done, 50));
    const told = await page.$("[data-citation-tip]");
    if (told) return told.evaluate((tip) => tip.textContent!);
  }
  throw new Error(`the graph never named ${paper} under the pointer`);
}

// Where each axis stands beside what scrolls, its scroll bars left out.
export function axes(page: Page): Promise<{ years: number; counts: number; across: boolean; down: boolean }> {
  return page.$eval("[data-citation-scroll]", (scroller) => {
    const box = scroller.getBoundingClientRect();
    const years = scroller.querySelector("[data-axis-years]")!.getBoundingClientRect();
    const counts = scroller.querySelector("[data-axis-counts]")!.getBoundingClientRect();
    return {
      years: Math.abs(years.bottom - (box.top + scroller.clientHeight)),
      counts: Math.abs(counts.left - box.left),
      across: scroller.scrollWidth > scroller.clientWidth + 1,
      down: scroller.scrollHeight > scroller.clientHeight + 1,
    };
  });
}
