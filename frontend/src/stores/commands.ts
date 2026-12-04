import { defineStore } from "pinia";
import type { RouteLocationRaw } from "vue-router";

import { labelOf } from "@/commands/report";
import type { Query } from "@/commands/fields";
import { READ_VIEWS, type ReadView } from "@/commands/specs";

export interface Layer {
  name: string;
  title: string;
  views: ReadView[];
}

const DRAFT_FIELDS = ["draft", "drafts"];

export function leafPath(leaf: string): string {
  return leaf.split(" ").join("/");
}

// By each leaf's first word, in the order the read-views table lists them.
export function layersOf(views: readonly ReadView[]): Layer[] {
  const layers = new Map<string, Layer>();
  for (const view of views) {
    const name = view.leaf.split(" ")[0]!;
    if (!layers.has(name)) layers.set(name, { name, title: labelOf(name), views: [] });
    layers.get(name)!.views.push(view);
  }
  return [...layers.values()];
}

export function viewAt(path: string, views: readonly ReadView[] = READ_VIEWS): ReadView | null {
  return views.find((view) => leafPath(view.leaf) === path) ?? null;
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
    layers: (): Layer[] => layersOf(READ_VIEWS),
  },
  actions: {
    remember(leaf: string, query: Query): void {
      this.queries[leaf] = query;
    },
    linkTo(view: ReadView): RouteLocationRaw {
      return { path: `/commands/${leafPath(view.leaf)}`, query: this.queries[view.leaf] ?? {} };
    },
  },
});
