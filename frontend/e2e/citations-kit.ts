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
      ids: cy.nodes().filter((node) => node.style("display") !== "none").map((node) => node.data("paper") as string).sort(),
      places: Object.fromEntries(cy.nodes().map((node) => [node.id(), { ...node.position() }])),
      zoom: cy.zoom(),
      pan: { ...cy.pan() },
    };
  });
}

async function pointOf(page: Page, paper: string): Promise<[number, number]> {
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

export async function over(page: Page, paper: string): Promise<[number, number]> {
  for (let attempt = 0; attempt < 100; attempt += 1) {
    const [x, y] = await pointOf(page, paper);
    await page.mouse.move(x, y - 60);
    await page.mouse.move(x + 2, y);
    await page.mouse.move(x, y);
    await new Promise((done) => setTimeout(done, 50));
    if (await page.$eval("[data-citation-canvas]", (host) => (host as HTMLElement).title !== "")) return [x, y];
  }
  throw new Error(`the graph never named ${paper} under the pointer`);
}

export function fitted(page: Page) {
  return page.$eval("[data-citation-canvas]", (host) => {
    const { cy } = (host as unknown as { _cyreg: { cy: Core } })._cyreg;
    const { x1, x2, y1, y2, w } = cy.nodes().renderedBoundingBox();
    return { across: w, height: host.clientHeight, margin: Math.min(x1, y1, host.clientWidth - x2, host.clientHeight - y2) };
  });
}
