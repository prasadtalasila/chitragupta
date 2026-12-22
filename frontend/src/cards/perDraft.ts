import { type EffectScope, effectScope, onBeforeUnmount } from "vue";

interface Shared<V> {
  views: Set<V>;
  stop(): void;
}

// One set of a type's cards per draft, shared by every view of it, in a scope that outlives any one view and stops
// with the last. A view that is not of the draft itself (a dossier file) gets a set of its own that never loads.
export function perDraft<V extends { draft: string; enabled: boolean }, S extends Shared<V>>(create: (draft: string, enabled: boolean) => S): (view: V) => S {
  const held = new Map<string, { shared: S; scope: EffectScope; users: number }>();
  let made = 0;
  return (view) => {
    const key = view.enabled ? view.draft : `${view.draft}\u0000${made++}`;
    let entry = held.get(key);
    if (!entry) {
      const scope = effectScope(true);
      entry = { shared: scope.run(() => create(view.draft, view.enabled))!, scope, users: 0 };
      held.set(key, entry);
    }
    const found = entry;
    found.users++;
    found.shared.views.add(view);
    onBeforeUnmount(() => {
      found.shared.views.delete(view);
      if (--found.users > 0) return;
      found.shared.stop();
      found.scope.stop();
      held.delete(key);
    });
    return found.shared;
  };
}
