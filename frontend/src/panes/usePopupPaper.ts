import { computed, type ComputedRef } from "vue";
import { type LocationQuery, type LocationQueryRaw, useRoute, useRouter } from "vue-router";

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
  back(): Promise<unknown>;
  drop(): Promise<unknown>;
} {
  const route = useRoute();
  const router = useRouter();
  const reading = computed(() => (typeof route.query.read === "string" && route.query.read ? route.query.read : null));
  let going = false;

  function details(): { path: string; query: LocationQuery } {
    return { path: route.path, query: Object.fromEntries(Object.entries(route.query).filter(([name]) => name !== "read")) };
  }

  const drop = () => router.replace(details());

  return {
    reading,
    read: (citekey) => router.push({ path: route.path, query: { ...route.query, read: citekey } }),
    // By the browser's own Back where the entry before is these details, or its Back would show them twice.
    async back() {
      const place = details();
      const wanted = router.resolve(place).fullPath;
      if (router.options.history.state.back !== wanted) return drop();
      // It answers later, and a second one before that would leave the page.
      if (going) return;
      going = true;
      // The entry may have been rewritten since for another choice or none, which its successor's `back` never learns.
      // Put right before it is confirmed, so nothing else is ever shown.
      const stopGuard = router.beforeEach((to) => to.fullPath === wanted || { ...place, replace: true });
      const stop = router.afterEach(() => {
        going = false;
        stopGuard();
        stop();
      });
      router.back();
    },
    drop,
  };
}
