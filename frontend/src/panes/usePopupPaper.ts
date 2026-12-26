import { computed, type ComputedRef } from "vue";
import { type LocationQuery, type LocationQueryRaw, type RouteLocationRaw, useRoute, useRouter } from "vue-router";

// A view writes its settings to the address whole, so the paper read stays only if it is carried over; it goes with the choice it was opened from.
export function withPaper(next: LocationQueryRaw, now: LocationQuery): LocationQueryRaw {
  const same = ["sel", "paper"].every((name) => (next[name] ?? null) === (now[name] ?? null));
  return same && now.read ? { ...next, read: now.read } : next;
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

  function details(): RouteLocationRaw {
    return { path: route.path, query: Object.fromEntries(Object.entries(route.query).filter(([name]) => name !== "read")) };
  }

  const drop = () => router.replace(details());

  return {
    reading,
    read: (citekey) => router.push({ path: route.path, query: { ...route.query, read: citekey } }),
    // By the browser's own Back where the entry before is these details, or its Back would show them twice.
    async back() {
      if (router.options.history.state.back !== router.resolve(details()).fullPath) return drop();
      // It answers later, and a second one before that would leave the page.
      if (going) return;
      going = true;
      const stop = router.afterEach(() => {
        going = false;
        stop();
      });
      router.back();
    },
    drop,
  };
}
