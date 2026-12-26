import type { LocationQueryRaw, Router } from "vue-router";

// A place whose full path can be compared: its path, or its route's name, with the whole query.
export interface Place {
  path?: string;
  name?: string;
  query: LocationQueryRaw;
}

const going = new WeakSet<Router>();

// Kept in the history entry, which a reload keeps too: how many entries before it the view stood with no popup.
export function popupDepth(router: Router): number {
  return Number(router.options.history.state.popup ?? 0);
}

// `by` entries back, by the browser's own Back, so its Back never shows again what was left. The entry reached may have
// been rewritten since; it is put right before it is confirmed, so nothing else is ever shown.
export function stepBack(router: Router, by: number, place: Place): void {
  // The browser answers later, and a second one before that would leave the page.
  if (going.has(router)) return;
  going.add(router);
  const wanted = router.resolve(place).fullPath;
  const stopGuard = router.beforeEach((to) => to.fullPath === wanted || { ...place, replace: true });
  const stop = router.afterEach(() => {
    going.delete(router);
    stopGuard();
    stop();
  });
  router.go(-by);
}
