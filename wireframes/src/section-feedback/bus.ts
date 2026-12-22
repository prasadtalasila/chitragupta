import { reactive } from "vue";
// The wireframe's stand-in for the page's memory: nothing here is stored.
export interface Comment { id: string; kind: "note" | "question" | "rewrite"; quote: string; text: string; warnings: string[] }
export const bus = reactive({ comments: [] as Comment[], accepted: [] as string[] });
export const api = reactive({ accept: (_: Comment) => {}, edit: (_: Comment) => {} });
export function discard(id: string | null): void {
  bus.comments = id === null ? [] : bus.comments.filter((one) => one.id !== id);
}
