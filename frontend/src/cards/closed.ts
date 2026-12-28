import type { InjectionKey, Ref } from "vue";

// Why the cards' own buttons may not open the editor; null while they may.
export const CLOSED: InjectionKey<Readonly<Ref<string | null>>> = Symbol("the editor is closed");
