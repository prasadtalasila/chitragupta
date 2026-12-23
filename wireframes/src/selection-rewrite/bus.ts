import { reactive } from "vue";
// Wireframe only: the page's memory. Every reply here is made up.
export interface Turn { ask: string; text?: string; why?: string; warnings?: string[]; meta?: string; evidence?: { key: string; quote: string }; none?: boolean }
export interface Thread { id: string; action: string; quote: string; turns: Turn[]; state: "working" | "ready" | "accepted"; match?: string; line?: number; span?: any }
export interface Action { name: string; words: string; own?: boolean }
export const bus = reactive({
  mode: "float" as "float" | "bar" | "margin" | "dock" | "none",
  form: null as null | "own" | "edit" | "menu",
  sel: null as null | { from: number; to: number; words: number; block: string | null; box: { x: number; y: number; bottom: number; left: number; right: number } },
  threads: [] as Thread[],
  actions: [
    { name: "Tighten", words: "Say the same in fewer words. Keep every claim, number and citation." },
    { name: "Clarify", words: "Make this clear to the reader named in the dossier's scope." },
    { name: "Ground it", words: "Find support in the dossier's kept evidence, or say there is none." },
  ] as Action[],
  words: "", name: "", dirty: false,
});
export const api = reactive({ accept: (_: Thread) => {}, place: () => {} });
