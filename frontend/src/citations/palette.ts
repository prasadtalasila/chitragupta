import type { StylesheetJson } from "cytoscape";

import { LINE, TEXT } from "./elements";

export const TOKENS = ["foreground", "background", "muted-foreground", "destructive", "topic-seed", "topic-keyword"] as const;

export type Palette = Readonly<Record<(typeof TOKENS)[number], string>>;

function cross(colour: string): string {
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24"><path d="M5 5 19 19M19 5 5 19" stroke="${colour}" stroke-width="4" stroke-linecap="round"/></svg>`;
  return `data:image/svg+xml;utf8,${encodeURIComponent(svg)}`;
}

export function styleOf(colour: Palette): StylesheetJson {
  return [
    {
      selector: "node",
      style: {
        label: "data(label)",
        color: colour.foreground,
        "font-size": TEXT,
        "min-zoomed-font-size": 7,
        "text-valign": "bottom",
        "text-margin-y": 4,
        width: "data(size)",
        height: "data(size)",
      },
    },
    { selector: 'node[kind = "corpus"]', style: { shape: "ellipse", "background-color": colour["topic-seed"] } },
    { selector: 'node[kind = "external"]', style: { shape: "rectangle", "background-color": colour["topic-keyword"] } },
    { selector: "node[?unknown]", style: { "border-width": 2, "border-style": "dashed", "border-color": colour.foreground } },
    {
      selector: "node[?retracted]",
      style: { "border-width": 3, "border-color": colour.destructive, "background-image": cross(colour.background), "background-width": "80%", "background-height": "80%" },
    },
    {
      selector: "edge",
      style: { width: LINE, "line-color": colour["muted-foreground"], "curve-style": "straight", "target-arrow-shape": "triangle", "target-arrow-color": colour["muted-foreground"], opacity: 0.5 },
    },
    { selector: "node.near", style: { "font-size": "data(text)", "min-zoomed-font-size": 0, "text-background-color": colour.background, "text-background-opacity": 0.7, "z-index": 1 } },
    { selector: "edge.near", style: { width: "data(line)", opacity: 1 } },
    { selector: "node.dim", style: { opacity: 0.3 } },
    { selector: "edge.dim", style: { opacity: 0.08 } },
    { selector: "node.selected", style: { "border-width": 4, "border-color": colour.foreground, "z-index": 2 } },
    { selector: "node.hidden", style: { display: "none" } },
  ];
}
