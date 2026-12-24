import { defineStore } from "pinia";

import type { HeadingMismatch, Points } from "@/api/skeleton";
import { readItem, storageOf, writeItem } from "@/lib/storage";
import { headingKey, itemsOf } from "@/skeleton/rows";

export interface PointsLoad {
  points: Points | null;
  problem: string | null;
}

const NONE: PointsLoad = { points: null, problem: null };

function leftKey(draft: string): string {
  return `chitragupta.headings.${draft}`;
}

function readLeft(draft: string): string[] {
  try {
    const found: unknown = JSON.parse(readItem(storageOf(window, "localStorage"), leftKey(draft)) ?? "[]");
    return Array.isArray(found) ? found.filter((each) => typeof each === "string") : [];
  } catch {
    return [];
  }
}

// `dossier points` per draft, read from the saved files. `left`: the heading pairs this browser's person leaves as
// they are; a pair is asked about again once either heading changes.
export const usePointsStore = defineStore("points", {
  state: () => ({ drafts: {} as Record<string, PointsLoad>, left: {} as Record<string, string[]>, asked: 0 }),
  getters: {
    of: (state) => (draft: string): PointsLoad => state.drafts[draft] ?? NONE,
  },
  actions: {
    // The latest answer wins: one asked for before a save says where the points were.
    async refresh(draft: string): Promise<void> {
      const mine = ++this.asked;
      this.left[draft] ??= readLeft(draft);
      const kept = this.of(draft).points;
      let found: PointsLoad;
      try {
        const { getPoints } = await import("@/api/skeleton");
        found = { points: await getPoints(draft), problem: null };
      } catch (error) {
        const { writeProblem } = await import("@/api/problems");
        found = { points: kept, problem: writeProblem(error) };
      }
      if (mine === this.asked) this.drafts[draft] = found;
    },
    toSettle(draft: string): number {
      const { points } = this.of(draft);
      return points ? itemsOf(points, this.left[draft]!).length : 0;
    },
    isLeft(draft: string, mismatch: HeadingMismatch): boolean {
      return this.left[draft]?.includes(headingKey(mismatch)) ?? false;
    },
    leave(draft: string, mismatch: HeadingMismatch, on = true): void {
      const others = (this.left[draft] ?? []).filter((key) => key !== headingKey(mismatch));
      this.left[draft] = on ? [...others, headingKey(mismatch)] : others;
      writeItem(storageOf(window, "localStorage"), leftKey(draft), JSON.stringify(this.left[draft]));
    },
  },
});
