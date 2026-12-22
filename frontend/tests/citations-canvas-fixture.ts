import type cytoscape from "cytoscape";
import type { Core } from "cytoscape";

import type { CitationsNetwork } from "@/api/generated/corpus/citations";

import { citationsAt, prepare, serve } from "./citations-fixture";

export const GRAPH = "/corpus/citations/graph";
export const pane = { width: 800, height: 800 };
export const made: Core[] = [];
export const laid = { count: 0 };

export async function headless(original: () => Promise<unknown>) {
  const { default: real } = (await original()) as { default: typeof cytoscape };
  return {
    default: ({ container, ...options }: cytoscape.CytoscapeOptions) => {
      const cy = real({ ...options, headless: true, styleEnabled: true });
      if (container === undefined) laid.count += 1;
      else {
        cy.width = (() => pane.width) as never;
        cy.height = (() => pane.height) as never;
        made.push(cy);
      }
      return cy;
    },
  };
}

export function prepareGraph(): void {
  prepare();
  made.length = 0;
  laid.count = 0;
  Object.assign(pane, { width: 800, height: 800 });
}

export const last = () => made.at(-1)!;
export const paper = (id: string) => last().getElementById(`p:${id}`);
export const drawn = () => last().nodes().filter((node) => node.style("display") !== "none").map((node) => node.data("paper") as string).sort();
export const places = () => Object.fromEntries(last().nodes().map((node) => [node.id(), { ...node.position() }]));
export const idsOf = (network: CitationsNetwork) => network.papers.map((each) => each.id).sort();

export async function graphAt(query = "", answer?: Parameters<typeof serve>[0]) {
  const server = serve(answer);
  return { ...(await citationsAt(`${GRAPH}${query}`)), server };
}
