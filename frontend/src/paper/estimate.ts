import type { PaperPassage } from "@/api/generated/api/paper";

import { heightOf, type Placed } from "./figures";

export const CHARS = 80;
export const LINE = 20;
export const PAD = 24;

// A first guess only: the list measures each passage once it renders.
export function estimate(passage: PaperPassage, placed?: Placed): number {
  const lines = passage.text.split("\n").reduce((sum, line) => sum + Math.max(1, Math.ceil(line.length / CHARS)), 0);
  const figures = placed ? [...placed.above, ...placed.below] : [];
  return PAD + LINE * (1 + lines) + figures.reduce((sum, figure) => sum + heightOf(figure), 0);
}
