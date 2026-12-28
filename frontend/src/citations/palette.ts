import type { StylesheetJson } from "cytoscape";

import { COLOURS } from "./elements";
import { CHOSEN, OTHER, TEXT } from "./names";

export const TOKENS = [
  "foreground",
  "background",
  "destructive",
  "topic-seed",
  "topic-keyword",
  "estimated",
  "chosen-1",
  "chosen-2",
  "chosen-3",
  "chosen-4",
  "chosen-5",
  "chosen-6",
] as const;

export type Palette = Readonly<Record<(typeof TOKENS)[number], string>>;

function cross(colour: string): string {
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24"><path d="M5 5 19 19M19 5 5 19" stroke="${colour}" stroke-width="4" stroke-linecap="round"/></svg>`;
  return `data:image/svg+xml;utf8,${encodeURIComponent(svg)}`;
}

export function styleOf(colour: Palette): StylesheetJson {
  const chosen = Array.from({ length: COLOURS }, (_, index) => `chosen-${index + 1}` as (typeof TOKENS)[number]);
  return [
    {
      selector: "node",
      style: {
        label: "data(label)",
        color: colour.foreground,
        "font-size": TEXT,
        "text-valign": "top",
        "text-margin-y": -2,
        "text-margin-x": "data(shift)" as never,
        "text-background-color": colour.background,
        "text-background-opacity": 0.8,
        width: OTHER,
        height: OTHER,
      },
    },
    { selector: "node.below", style: { "text-valign": "bottom", "text-margin-y": 2 } },
    { selector: "node.corpus", style: { shape: "ellipse", "background-color": colour["topic-seed"] } },
    { selector: "node.external", style: { shape: "rectangle", "background-color": colour["topic-keyword"] } },
    { selector: "node.estimated", style: { "background-color": colour.estimated, "border-width": 2.5, "border-style": "dashed", "border-color": colour.foreground } },
    { selector: "node.uncounted", style: { "border-width": 2, "border-style": "dashed", "border-color": colour.foreground } },
    { selector: "node.chosen", style: { width: CHOSEN, height: CHOSEN, "font-weight": "bold", "z-index": 1 } },
    ...chosen.map((name) => ({ selector: `node.${name}`, style: { "background-color": colour[name] } })),
    {
      selector: "node.retracted",
      style: { "border-width": 2, "border-style": "solid" as const, "border-color": colour.destructive, "background-image": cross(colour.background), "background-width": "90%", "background-height": "90%" },
    },
    { selector: "node.selected", style: { "border-width": 3, "border-style": "solid", "border-color": colour.foreground, "z-index": 2 } },
    {
      selector: "edge",
      style: {
        width: 1.3,
        "curve-style": "round-segments" as never,
        "edge-distances": "node-position",
        "segment-weights": ((edge: { data(name: string): number[] }) => edge.data("weights")) as never,
        "segment-distances": ((edge: { data(name: string): number[] }) => edge.data("distances")) as never,
        "source-endpoint": "data(start)",
        "target-endpoint": "data(end)",
        "segment-radii": 6 as never,
        "target-arrow-shape": "triangle",
        "arrow-scale": 0.8,
      },
    },
    { selector: "edge.waiting", style: { display: "none" } },
    ...chosen.map((name, index) => ({ selector: `edge.from-${index + 1}`, style: { "line-color": colour[name], "target-arrow-color": colour[name] } })),
  ];
}
