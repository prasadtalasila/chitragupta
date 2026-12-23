import RewriteBar from "./RewriteBar.vue";
import { useRewriteStore } from "./store";

export { RewriteBar };

export function readActions(): Promise<void> {
  return useRewriteStore().load();
}

export function noActions(): boolean {
  return !useRewriteStore().rows.length;
}
