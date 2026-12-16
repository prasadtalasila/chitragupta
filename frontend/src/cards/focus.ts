import type { InjectionKey } from "vue";

// A type's dialog closes after the menu that opened it has gone: focus goes back to its own panel's Filters ▾.
export const BACK_TO_FILTERS: InjectionKey<(event: Event) => void> = Symbol("back to filters");
