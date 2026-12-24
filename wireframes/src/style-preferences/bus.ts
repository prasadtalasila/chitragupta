import { reactive } from "vue";
// The wireframe's stand-in for `draft preferences`: nothing here is stored.
export interface Proposal { id: string; says: string; asks: string; count: number; done: string; places: { draft: string; date: string; reason?: string; words: string }[]; row: { kind: string; what: string; from: string } }
export const bus = reactive({ proposal: null as Proposal | null, places: false, said: "", list: [] as Proposal["row"][], open: false, silenced: [] as string[], hidden: 0 });
(window as any).__prefs = bus;
