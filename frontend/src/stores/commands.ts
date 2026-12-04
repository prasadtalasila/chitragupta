import { defineStore } from "pinia";
import type { RouteLocationRaw } from "vue-router";

import { labelOf } from "@/commands/report";
import type { Query } from "@/commands/fields";
import { READ_VIEWS, type ReadView, WRITE_VIEWS, type WriteView } from "@/commands/specs";

export type View = ReadView | WriteView;

export interface Layer {
  name: string;
  title: string;
  views: View[];
}

export function isWrite(view: View): view is WriteView {
  return "label" in view;
}

// The list holds every read view and each write that is no second button on a read view.
export const LISTED: View[] = [...READ_VIEWS, ...WRITE_VIEWS.filter((view) => !view.beside)];

const DRAFT_FIELDS = ["draft", "drafts"];

export function leafPath(leaf: string): string {
  return leaf.split(" ").join("/");
}

// A read view is reached by its leaf; a write by its route, since a leaf can have several.
export function keyOf(view: View): string {
  return isWrite(view) ? view.path.replace(/^\/api\//, "") : leafPath(view.leaf);
}

export function nameOf(view: View): string {
  return isWrite(view) ? `${view.leaf}: ${view.label.toLowerCase()}` : view.leaf;
}

// By each leaf's first word, in the order the read-views table lists them.
export function layersOf(views: readonly View[]): Layer[] {
  const layers = new Map<string, Layer>();
  for (const view of views) {
    const name = view.leaf.split(" ")[0]!;
    if (!layers.has(name)) layers.set(name, { name, title: labelOf(name), views: [] });
    layers.get(name)!.views.push(view);
  }
  return [...layers.values()];
}

export function viewAt(path: string, views: readonly View[] = LISTED): View | null {
  return views.find((view) => keyOf(view) === path) ?? null;
}

// A step's command opens its view with the draft filled in, where the view takes one; a command with no view, nothing.
export function viewLink(leaf: string, draft: string | null, views: readonly ReadView[] = READ_VIEWS): RouteLocationRaw | null {
  const view = views.find((found) => found.leaf === leaf);
  if (!view) return null;
  const field = DRAFT_FIELDS.find((name) => name in view.fields);
  return { path: `/commands/${leafPath(leaf)}`, query: field && draft ? { [field]: draft } : {} };
}

export const useCommandsStore = defineStore("commands", {
  state: () => ({
    // What each view's form held when it was left, so the list takes the person back to it.
    queries: {} as Record<string, Query>,
  }),
  getters: {
    layers: (): Layer[] => layersOf(LISTED),
  },
  actions: {
    remember(key: string, query: Query): void {
      this.queries[key] = query;
    },
    linkTo(view: View): RouteLocationRaw {
      return { path: `/commands/${keyOf(view)}`, query: this.queries[keyOf(view)] ?? {} };
    },
  },
});
