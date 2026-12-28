import type cytoscape from "cytoscape";
import type { Core } from "cytoscape";
import { vi } from "vitest";

import { citationsAt, OVERVIEW, prepare, resizeTo, serve, settled } from "./citations-fixture";

export const GRAPH = "/corpus/citations/graph";
export const pane = { width: 800, height: 626 };
export const made: Core[] = [];

export async function headless(original: () => Promise<unknown>) {
  const { default: real } = (await original()) as { default: typeof cytoscape };
  return {
    default: (options: cytoscape.CytoscapeOptions) => {
      const cy = real({ ...options, container: undefined, headless: true, styleEnabled: true });
      made.push(cy);
      return cy;
    },
  };
}

function sized(name: "clientWidth" | "clientHeight", key: "width" | "height"): void {
  vi.spyOn(HTMLElement.prototype, name, "get").mockImplementation(function (this: HTMLElement) {
    return this.matches("[data-citation-scroll]") ? pane[key] : 0;
  });
}

export function prepareGraph(motion = false): void {
  prepare();
  made.length = 0;
  Object.assign(pane, { width: 800, height: 626 });
  sized("clientWidth", "width");
  sized("clientHeight", "height");
  vi.stubGlobal("matchMedia", (media: string) => ({ media, matches: !motion && media.includes("reduced-motion"), addEventListener() {}, removeEventListener() {} }));
}

export const last = () => made.at(-1)!;
export const paper = (id: string) => last().getElementById(`p:${id}`);
export const drawn = () => last().nodes().map((node) => node.data("paper") as string).sort();
export const places = () => Object.fromEntries(last().nodes().map((node) => [node.data("paper") as string, { ...node.position() }]));
export const scroller = () => document.querySelector("[data-citation-scroll]") as HTMLElement;

export async function resizePane(size: Partial<typeof pane>): Promise<void> {
  Object.assign(pane, size);
  resizeTo(scroller());
  await settled();
}

export async function graphAt(query = `?around=${OVERVIEW}`, answer?: Parameters<typeof serve>[0]) {
  const server = serve(answer);
  return { ...(await citationsAt(`${GRAPH}${query}`)), server };
}
