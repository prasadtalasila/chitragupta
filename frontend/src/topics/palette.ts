import type { StylesheetJson } from "cytoscape";

export const TOKENS = [
  "foreground",
  "muted",
  "muted-foreground",
  "border",
  "mark-current",
  "topic-seed",
  "topic-keyword",
  "topic-corroborated",
  "topic-emergent",
  "topic-path",
] as const;

export type Token = (typeof TOKENS)[number];
export type Palette = Readonly<Record<Token, string>>;

// cytoscape parses neither light-dark() nor oklch(): a token is resolved on a probe through the CSSOM, which
// style-src 'self' allows, and read back as sRGB from one canvas pixel where the browser has a canvas.
export function readTokens<T extends string>(host: HTMLElement, tokens: readonly T[]): Record<T, string> {
  const probe = host.ownerDocument.createElement("span");
  host.append(probe);
  const pixel = host.ownerDocument.createElement("canvas").getContext("2d", { willReadFrequently: true });
  const read = (token: T): string => {
    probe.style.color = `var(--${token})`;
    const css = getComputedStyle(probe).color;
    if (!pixel) return css;
    pixel.clearRect(0, 0, 1, 1);
    pixel.fillStyle = css;
    pixel.fillRect(0, 0, 1, 1);
    const [r, g, b] = pixel.getImageData(0, 0, 1, 1).data;
    return `rgb(${r}, ${g}, ${b})`;
  };
  const found = Object.fromEntries(tokens.map((token) => [token, read(token)])) as Record<T, string>;
  probe.remove();
  return found;
}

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
        "font-size": 11,
        "text-valign": "bottom",
        "text-margin-y": 4,
        width: "mapData(papers, 1, 60, 14, 44)",
        height: "mapData(papers, 1, 60, 14, 44)",
        "border-width": 0,
      },
    },
    { selector: "node.seed", style: { "background-color": colour["topic-seed"] } },
    { selector: "node.keyword", style: { "background-color": colour["topic-keyword"] } },
    { selector: "node.corroborated", style: { "background-color": colour["topic-corroborated"] } },
    { selector: "node.emergent", style: { "background-color": colour["topic-emergent"] } },
    {
      selector: "node.group",
      style: { shape: "round-rectangle", width: 120, height: 48, "background-color": colour.muted, "border-width": 1, "border-color": colour.border, "text-valign": "center", "text-margin-y": 0 },
    },
    { selector: "node.box", style: { shape: "round-rectangle", "background-color": colour.muted, "background-opacity": 0.5, "border-width": 1, "border-color": colour.border, "text-valign": "top" } },
    { selector: "node.paper", style: { shape: "diamond", width: 12, height: 12, "font-size": 9, "background-color": colour["muted-foreground"] } },
    { selector: "node.bridge", style: { "background-color": colour["mark-current"], "border-width": 2, "border-color": colour.foreground } },
    { selector: "node.pinned", style: { "border-width": 3, "border-color": colour.foreground } },
    { selector: "node.selected, node.opened", style: { "border-width": 3, "border-color": colour["topic-path"] } },
    { selector: "edge", style: { width: 1.5, "line-color": colour["muted-foreground"], "curve-style": "bezier", opacity: 0.7 } },
    { selector: "edge.semantic", style: { "line-style": "dashed" } },
    { selector: "edge.bundle", style: { width: "mapData(count, 1, 20, 2, 10)", label: "data(count)", "font-size": 9, color: colour["muted-foreground"] } },
    { selector: "edge.member", style: { width: 1, "line-color": colour.border } },
    { selector: ".context", style: { opacity: 0.25 } },
    { selector: ".dim", style: { opacity: 0.15 } },
    { selector: "node.path", style: { "border-width": 3, "border-color": colour["topic-path"] } },
    { selector: "edge.path", style: { width: 4, "line-color": colour["topic-path"], opacity: 1 } },
  ];
}
