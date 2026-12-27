import { computed, type ComputedRef } from "vue";
import { type LocationQuery, type LocationQueryRaw, useRoute, useRouter } from "vue-router";

import { popupDepth, stepBack } from "./stepBack";

// What of a view's address names its choice, and the paper read from it.
const CHOICE = ["read", "sel", "paper", "show"];

export function keepsChoice(next: LocationQueryRaw, now: LocationQuery): boolean {
  return ["sel", "paper"].every((name) => (next[name] ?? null) === (now[name] ?? null));
}

// A view writes its settings to the address whole, so the paper read stays only if it is carried over; it goes with the choice it was opened from.
export function withPaper(next: LocationQueryRaw, now: LocationQuery): LocationQueryRaw {
  return now.read && keepsChoice(next, now) ? { ...next, read: now.read } : next;
}

export function usePopupPaper(): {
  reading: ComputedRef<string | null>;
  read(citekey: string): Promise<unknown>;
  back(): void;
  drop(): Promise<unknown>;
  leave(): Promise<unknown>;
} {
  const route = useRoute();
  const router = useRouter();
  const reading = computed(() => (typeof route.query.read === "string" && route.query.read ? route.query.read : null));

  function details(): { path: string; query: LocationQuery } {
    return { path: route.path, query: Object.fromEntries(Object.entries(route.query).filter(([name]) => name !== "read")) };
  }

  const drop = () => router.replace(details());

  return {
    reading,
    read: (citekey) => router.push({ path: route.path, query: { ...route.query, read: citekey }, state: { popup: popupDepth(router) + 1 } }),
    // Where the entry before is not these details, as after a link, they take the place of the paper.
    back() {
      const place = details();
      if (router.options.history.state.back === router.resolve(place).fullPath) stepBack(router, 1, place);
      else void drop();
    },
    drop,
    // Closes the paper and lets the choice it was opened from go with it, so that the browser's Back shows neither again.
    leave() {
      const by = popupDepth(router);
      if (!by) return drop();
      const query = Object.fromEntries(Object.entries(route.query).filter(([name]) => !CHOICE.includes(name)));
      return new Promise<void>((done) => {
        const stop = router.afterEach(() => {
          stop();
          done();
        });
        stepBack(router, by, { path: route.path, query });
      });
    },
  };
}
