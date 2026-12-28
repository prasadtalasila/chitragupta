import type { StylesheetJson } from "cytoscape";

import { readTokens } from "@/graph/tokens";


export const TOKENS = [
  "foreground",
  "background",
  "muted",
  "muted-foreground",
  "border",
  "topic-seed",
  "topic-keyword",
  "topic-corroborated",
  "topic-emergent",
  "topic-path",
] as const;

export type Token = (typeof TOKENS)[number];
export type Palette = Readonly<Record<Token, string>>;

export function paletteOf(host: HTMLElement): Palette {
  return readTokens(host, TOKENS);
}

export function styleOf(colour: Palette): StylesheetJson {
  return [
    {
      selector: "node",
      style: {
        label: "data(label)",
        color: colour.foreground,
        "font-size": "data(text)" as never,
        "text-valign": "bottom",
        "text-margin-y": 4,
        "text-background-color": colour.background,
        "text-background-opacity": 0.8,
        width: "data(size)",
        height: "data(size)",
        "border-width": 0,
      },
    },
    { selector: "node.seed", style: { "background-color": colour["topic-seed"] } },
    { selector: "node.keyword", style: { "background-color": colour["topic-keyword"] } },
    { selector: "node.corroborated", style: { "background-color": colour["topic-corroborated"] } },
    { selector: "node.emergent", style: { "background-color": colour["topic-emergent"] } },
    { selector: "node.side-top", style: { "text-valign": "top", "text-margin-y": -4 } },
    { selector: "node.side-left", style: { "text-valign": "center", "text-halign": "left", "text-margin-y": 0, "text-margin-x": -4 } },
    { selector: "node.side-right", style: { "text-valign": "center", "text-halign": "right", "text-margin-y": 0, "text-margin-x": 4 } },
    {
      selector: "node.group",
      style: { shape: "round-rectangle", width: "data(wide)", height: 48, "background-color": colour.muted, "border-width": 1, "border-color": colour.border, "text-valign": "center", "text-margin-y": 0, "text-background-opacity": 0 },
    },
    { selector: "node.box", style: { shape: "round-rectangle", "background-color": colour.muted, "background-opacity": 0.5, "border-width": 1, "border-color": colour.border, "text-valign": "top" } },
    { selector: "node.chosen", style: { "border-width": 3, "border-color": colour.foreground, "font-weight": "bold", "z-index": 1 } },
    { selector: "edge", style: { width: 1.5, "line-color": colour["muted-foreground"], "curve-style": "bezier", opacity: 0.7 } },
    { selector: "edge.semantic", style: { "line-style": "dashed" } },
    { selector: "edge.bundle", style: { width: "mapData(count, 1, 20, 2, 10)", label: "data(count)", "font-size": 9, color: colour["muted-foreground"] } },
    { selector: "node.path", style: { "border-width": 3, "border-color": colour["topic-path"] } },
    { selector: "edge.path", style: { width: 4, "line-color": colour["topic-path"], opacity: 1 } },
    { selector: "node.selected", style: { "border-width": 3, "border-color": colour["topic-path"] } },
    { selector: "edge.selected", style: { width: 4, "line-color": colour.foreground, opacity: 1 } },
    // A name left out shows while the pointer is on its topic.
    { selector: "node.pointed", style: { label: "data(name)", "z-index": 2, "text-background-opacity": 1 } },
  ];
}
