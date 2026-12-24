import type { HeadingMismatch, Point, Points, UnusedPick } from "@/api/skeleton";

interface Placed {
  id: string;
  // The lines it covers in the saved text; 0 for none.
  line: number;
  last: number;
}

export type SkeletonItem = Placed &
  (
    | { kind: "claim"; entry: Point }
    | { kind: "pick"; entry: Point; pick: UnusedPick }
    | { kind: "reworded"; was: Point; now: Point }
    | { kind: "heading"; mismatch: HeadingMismatch }
    | { kind: "objective"; number: number; text: string }
    | { kind: "support"; entry: Point; fault: Points["unsupported"][number]["fault"]; missing: string[] }
    | { kind: "unread"; text: string }
  );

export function headingKey({ outline, draft }: HeadingMismatch): string {
  return `${outline}\n${draft ?? ""}`;
}

const over = ({ line, last }: Point) => ({ line, last });

// What the author has to settle, as `dossier points` reads it from the saved files. `left`: the pairs of headings
// the person chose to leave as they are.
export function itemsOf(points: Points, left: readonly string[]): SkeletonItem[] {
  const claims = points.entries.filter((entry) => entry.kind === "not_grounded");
  const lines = new Map(points.entries.map((entry) => [entry.line, entry]));
  return [
    ...claims.map((entry): SkeletonItem => ({ kind: "claim", id: `claim:${entry.line}`, ...over(entry), entry })),
    ...points.unused_picks.map((pick): SkeletonItem => {
      const entry = lines.get(pick.line)!;
      return { kind: "pick", id: `pick:${pick.line}`, ...over(entry), entry, pick };
    }),
    ...points.uncertain.map(({ id, was, now }): SkeletonItem => ({ kind: "reworded", id, ...over(now), was, now })),
    ...points.unsupported.map(({ entry, fault, missing }): SkeletonItem => ({ kind: "support", id: `support:${entry.line}`, ...over(entry), entry, fault, missing })),
    ...points.unparsed.map(({ line, text }): SkeletonItem => ({ kind: "unread", id: `unread:${line}`, line, last: line, text })),
    ...points.heading_mismatches
      .filter((mismatch) => !left.includes(headingKey(mismatch)))
      .map((mismatch): SkeletonItem => ({ kind: "heading", id: `heading:${mismatch.outline}`, line: mismatch.line ?? 0, last: mismatch.line ?? 0, mismatch })),
    ...points.objectives_unserved.map(({ number, text, line }): SkeletonItem => ({ kind: "objective", id: `objective:${number}`, line, last: line, number, text })),
  ];
}

export function pointsIn(points: Points): number {
  return points.entries.filter((entry) => entry.kind === "point").length;
}

const NAMES: Partial<Record<Point["kind"], string>> = {
  figure: "Figure idea",
  table: "Table idea",
  example: "Worked example",
  exercise: "Exercise",
  gap: "Gap",
  result: "Your result",
};

// A point is said as it stands; any other entry with its marker's words before it.
export function wordsOf(entry: Point): string {
  return NAMES[entry.kind] ? `${NAMES[entry.kind]}: ${entry.text}` : entry.text;
}
