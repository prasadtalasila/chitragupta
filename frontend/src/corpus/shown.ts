import { computed, type ComputedRef, onMounted, watch } from "vue";
import { type LocationQuery, type LocationQueryRaw, type RouteLocationNormalizedLoaded, type Router, useRoute, useRouter } from "vue-router";

import { keepsChoice } from "@/panes/usePopupPaper";
import { isTextEntry } from "@/shell/panes";

import { type CorpusView, corpusView, keptQuery } from "./views";

// `show` in the address: what is chosen is marked on that view and its popup stays closed.
const MARKS: Readonly<Record<string, string>> = { table: "row", graph: "node" };
const OTHERS: Readonly<Record<string, string>> = { table: "graph", graph: "table" };

function layoutOf(view: CorpusView): string {
  return view.id.slice(view.group.length + 1);
}

// A view writes its settings to the address whole; the mark goes with the choice it was made for.
export function withShown(next: LocationQueryRaw, now: LocationQuery): LocationQueryRaw {
  return now.show && keepsChoice(next, now) ? { ...next, show: now.show } : next;
}

// The entry's table for its graph and its graph for its table; null on a page that is neither.
export function useOtherView(): ComputedRef<{ name: string; open(chosen: string): Promise<unknown> } | null> {
  const route = useRoute();
  const router = useRouter();
  return computed(() => {
    const from = corpusView(route.meta.view);
    const other = OTHERS[layoutOf(from)];
    if (other === undefined) return null;
    const to = corpusView(`${from.group}-${other}`);
    return {
      name: `Open in ${other}`,
      open: (chosen) => router.push({ path: to.path, query: { ...keptQuery(from, to, route.query), sel: chosen, show: MARKS[other] } }),
    };
  });
}

function arrivalOf(router: Router, { path, query }: Pick<RouteLocationNormalizedLoaded, "path" | "query">): string {
  return JSON.stringify([router.options.history.state.position, path, query.sel, query.show]);
}

// The arrival last handled, kept for the router and not the view, which a new width mounts again. It is forgotten once
// the address leaves it: the browser may come back to the entry, or another entry may take its position.
interface Handled {
  key: string | null;
  memo: { key: string; value: unknown } | null;
}

const arrivals = new WeakMap<Router, Handled>();

function handledBy(router: Router): Handled {
  const known = arrivals.get(router);
  if (known) return known;
  const handled: Handled = { key: null, memo: null };
  arrivals.set(router, handled);
  router.afterEach((to) => {
    const now = arrivalOf(router, to);
    if (now !== handled.key) handled.key = null;
    if (now !== handled.memo?.key) handled.memo = null;
  });
  return handled;
}

// `chosen`: what the view could mark, or null. Until the address follows a new choice, `sel` tells them apart.
export function useShown(chosen: () => string | null, select: (one: string | null) => void) {
  const route = useRoute();
  const router = useRouter();
  const handled = handledBy(router);
  const here = computed(() => arrivalOf(router, route));
  const marked = computed(() => {
    const mark = MARKS[layoutOf(corpusView(route.meta.view))];
    const one = chosen();
    return mark !== undefined && route.query.show === mark && route.query.sel === one ? one : null;
  });

  function letGo(): void {
    if (marked.value !== null) select(null);
  }

  return {
    marked,
    here,
    letGo,
    // Pressing what is marked opens its popup; anything else is the next choice.
    press(one: string): void {
      if (marked.value !== one) return select(one);
      void router.replace({ path: route.path, query: Object.fromEntries(Object.entries(route.query).filter(([name]) => name !== "show")) });
    },
    escaped(event: KeyboardEvent): void {
      if (marked.value === null || event.defaultPrevented) return;
      event.stopPropagation();
      letGo();
    },
    // What a view keeps of the arrival it is handling, which any view mounted later carries on.
    memo<T>(make: () => T): T {
      if (handled.memo?.key !== here.value) handled.memo = { key: here.value, value: make() };
      return handled.memo.value as T;
    },
    // Runs `act` once for each arrival, when the view is `ready` to place it, and never again for a later setting.
    onArrival(ready: () => boolean, act: () => void): void {
      const check = () => {
        if (marked.value === null || !ready() || handled.key === here.value) return;
        handled.key = here.value;
        act();
      };
      onMounted(check);
      watch([marked, ready, here], check, { flush: "post" });
    },
  };
}

// A link's answer never takes the focus from a person who types.
export function focusShown(target: HTMLElement): void {
  if (!isTextEntry(document.activeElement)) target.focus({ preventScroll: true });
}
