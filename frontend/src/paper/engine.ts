import { shallowRef } from "vue";

type Typeset = (tex: string) => string | null;

export const engine = shallowRef<Typeset | null>(null);

// KaTeX stays out of the initial JS; once loaded, an equation scrolled into view is typeset at once.
export async function loadEngine(): Promise<void> {
  engine.value ??= (await import("./typeset")).typeset;
}
