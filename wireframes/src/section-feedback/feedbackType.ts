import { watch } from "vue";
import { api, bus } from "./feedback/bus";
import Detail from "./feedback/Detail.vue"; import Messages from "./feedback/Messages.vue"; import Quick from "./feedback/Quick.vue"; import Summary from "./feedback/Summary.vue";
const NAME = "Feedback";
const WORST = { rewrite: 2.9, question: 2.8, note: 2.75 };
export function useFeedbackType(source: any): any {
  (window as any).__feedback = (comments: any[]) => { bus.accepted = []; bus.comments = comments; };
  const lineCol = (text: string, at: number) => { const head = text.slice(0, at).split("\n"); return [head.length, head.at(-1)!.length] as const; };
  const find = (text: string, quote: string) => new RegExp(quote.trim().split(/\s+/).map((word) => word.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("\\s+")).exec(text);
  const placed = new Map<string, { line: number; span: any; match: string }>();
  watch(() => [source.editor, bus.comments] as const, ([editor, comments]) => {
    if (!editor) return;
    const text = editor.text();
    for (const c of comments as any[]) {
      if (placed.has(c.id)) continue;
      const found = find(text, c.quote);
      if (!found) throw new Error(`no quote ${c.id}`);
      const [a, b] = lineCol(text, found.index), [x, y] = lineCol(text, found.index + found[0].length);
      placed.set(c.id, { line: a, span: { from_line: a, from_col: b, to_line: x, to_col: y }, match: found[0] });
    }
    if (!bus.accepted.length) editor.track(NAME, (comments as any[]).map((c) => ({ id: c.id, ...placed.get(c.id)! })));
  });
  api.accept = (c) => { if (source.editor.replaceClaim(NAME, c.id, placed.get(c.id)!.match, c.text)) bus.accepted = [...bus.accepted, c.id]; else throw new Error("not replaced"); };
  api.edit = (c) => { source.editor.selectClaim(NAME, c.id); };
  const kind = (of: string) => (row: any) => row.c.kind === of;
  return {
    name: NAME, tracked: true, tone: "light-dark(oklch(0.55 0.13 60), oklch(0.82 0.1 75))", views: ["edit"], multi: true,
    filters: [{ key: "all", label: "All", test: () => true }, { key: "question", label: "Questions", test: kind("question") }, { key: "note", label: "Notes", test: kind("note") }, { key: "rewrite", label: "Rewrites", test: kind("rewrite") }],
    rows: () => (source.editor ? bus.comments.filter((c) => placed.has(c.id)).map((c) => ({ id: c.id, line: placed.get(c.id)!.line, worst: WORST[c.kind], c })) : []),
    note: "Edit view only · asked for with Feedback… beside Save · not saved",
    attrs: (row: any) => ({ "data-feedback-card": row.id, "data-kind": row.c.kind, class: bus.accepted.includes(row.id) && "opacity-60" }),
    messages: Messages, summary: Summary, quick: Quick, detail: Detail,
  };
}
