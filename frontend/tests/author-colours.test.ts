import { readFileSync } from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

const TOKENS = readFileSync(path.resolve(__dirname, "../src/styles/tokens.css"), "utf8");

const SET = "oklch\\(([\\d.]+) ([\\d.]+) ([\\d.]+)\\)";

function shades(name: string): [number[], number[]] {
  const found = new RegExp(`--${name}: light-dark\\(${SET}, ${SET}\\)`).exec(TOKENS);
  if (!found) throw new Error(`no --${name}`);
  const numbers = found.slice(1).map(Number);
  return [numbers.slice(0, 3), numbers.slice(3)];
}

function luminance([l, c, h]: number[]): number {
  const [a, b] = [c! * Math.cos((h! * Math.PI) / 180), c! * Math.sin((h! * Math.PI) / 180)];
  const [long, medium, short] = [
    (l! + 0.3963377774 * a + 0.2158037573 * b) ** 3,
    (l! - 0.1055613458 * a - 0.0638541728 * b) ** 3,
    (l! - 0.0894841775 * a - 1.291485548 * b) ** 3,
  ];
  const linear = [
    4.0767416621 * long! - 3.3077115913 * medium! + 0.2309699292 * short!,
    -1.2684380046 * long! + 2.6097574011 * medium! - 0.3413193965 * short!,
    -0.0041960863 * long! - 0.7034186147 * medium! + 1.707614701 * short!,
  ].map((channel) => Math.min(1, Math.max(0, channel)));
  return 0.2126 * linear[0]! + 0.7152 * linear[1]! + 0.0722 * linear[2]!;
}

function contrast(one: number[], other: number[]): number {
  const [dark, light] = [luminance(one), luminance(other)].sort((a, b) => a - b);
  return (light! + 0.05) / (dark! + 0.05);
}

describe("the authors' colours", () => {
  it.each([1, 2, 3, 4, 5, 6])("author %i is readable under the text in both themes", (number) => {
    const text = shades("foreground");
    shades(`author-${number}`).forEach((shade, theme) => expect(contrast(shade, text[theme]!)).toBeGreaterThanOrEqual(4.5));
  });
});

describe("the card types' colours", () => {
  const TYPES = ["uncited", "feedback", "rewrite", "verbatim", "skeleton", "reader"];

  it.each(TYPES)("%s is readable on its own fill and on the page in both themes", (name) => {
    const [text, fill, page] = [shades(`${name}-foreground`), shades(name), shades("background")];
    [0, 1].forEach((theme) => [fill, page].forEach((under) => expect(contrast(text[theme]!, under[theme]!)).toBeGreaterThanOrEqual(4.5)));
  });

  it("are told apart by their hue", () => {
    const hues = TYPES.map((name) => shades(`${name}-foreground`)[0][2]!).sort((one, other) => one - other);
    hues.forEach((hue, index) => expect((hues[(index + 1) % hues.length]! - hue + 360) % 360).toBeGreaterThanOrEqual(30));
  });
});
