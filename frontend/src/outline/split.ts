import type { InjectionKey, Ref } from "vue";

export type Half = "first" | "second";

// What a split offers the views inside it: whether it is two tabs, and a way to show one of them.
export interface Split {
  tabbed: Readonly<Ref<boolean>>;
  show(half: Half): void;
}

export const SPLIT: InjectionKey<Split> = Symbol("split");
