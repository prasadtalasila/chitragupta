import { labelSide, type NameSide, type Near, type Places, type Point } from "./circles";

export const TEXT = 11;
// No name is drawn smaller than this on the screen, however far a large graph is zoomed out.
const LEAST = 9.5;
const MOST = 20;

const WIDTH = 0.56;
const LINE = 1.3;
const GAP = 4;
const SIDES: readonly NameSide[] = ["top", "bottom", "right", "left"];

export interface TopicName {
  text: string;
  side: NameSide;
}

interface Box {
  x1: number;
  x2: number;
  y1: number;
  y2: number;
}

export function textAt(zoom: number): number {
  return Math.min(MOST, Math.max(TEXT, Math.ceil(LEAST / zoom)));
}

function boxAt({ x, y }: Point, radius: number, width: number, height: number, side: NameSide): Box {
  const out = radius + GAP;
  if (side === "left") return { x1: x - out - width, x2: x - out, y1: y - height / 2, y2: y + height / 2 };
  if (side === "right") return { x1: x + out, x2: x + out + width, y1: y - height / 2, y2: y + height / 2 };
  const top = side === "top" ? y - out - height : y + out;
  return { x1: x - width / 2, x2: x + width / 2, y1: top, y2: top + height };
}

const meet = (a: Box, b: Box) => a.x1 < b.x2 && a.x2 > b.x1 && a.y1 < b.y2 && a.y2 > b.y1;

// Each name outside its circle where it can be, on another side else; one that would cover another or a topic is left out.
export function topicNames(near: readonly (Near & { radius: number })[], places: Places, text = TEXT): Map<string, TopicName> {
  const middles = near.filter(({ step }) => step === 0).map(({ label }) => places[label]!);
  const away = (at: Point) => [...middles].sort((a, b) => Math.hypot(at.x - a.x, at.y - a.y) - Math.hypot(at.x - b.x, at.y - b.y))[0]!;
  const taken: Box[] = near.map(({ label, radius }) => {
    const { x, y } = places[label]!;
    return { x1: x - radius, x2: x + radius, y1: y - radius, y2: y + radius };
  });
  const found = new Map<string, TopicName>();
  for (const { label, radius } of [...near].sort((a, b) => a.step - b.step)) {
    const at = places[label]!;
    const first = labelSide(at, away(at));
    const width = label.length * text * WIDTH;
    for (const side of [first, ...SIDES.filter((other) => other !== first)]) {
      const box = boxAt(at, radius, width, text * LINE, side);
      if (taken.some((other) => meet(box, other))) continue;
      taken.push(box);
      found.set(label, { text: label, side });
      break;
    }
  }
  return found;
}
