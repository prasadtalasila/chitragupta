import { watch } from "vue";
import { useAgentStore } from "@/stores/agent";
import { api, bus } from "./rewrite/bus";
import Detail from "./rewrite/Detail.vue"; import Messages from "./rewrite/Messages.vue"; import Quick from "./rewrite/Quick.vue"; import Summary from "./rewrite/Summary.vue";
const NAME = "Rewrite";
export function useRewriteType(source: any): any {
  (window as any).__rw = bus; (window as any).__agent = useAgentStore();
  const lc = (text: string, at: number) => { const h = text.slice(0, at).split("\n"); return [h.length, h.at(-1)!.length] as const; };
  const find = (text: string, q: string) => new RegExp(q.trim().split(/\s+/).map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("\\s+")).exec(text);
  (window as any).__select = (quote: string, block: string | null = null) => {
    const view = source.editor.raw(), found = find(source.editor.text(), quote);
    if (!found) throw new Error(`no quote: ${quote}`);
    const from = found.index, to = from + found[0].length;
    view.dispatch({ selection: { anchor: from, head: to } }); view.focus();
    const a = view.coordsAtPos(from), b = view.coordsAtPos(to), c = view.contentDOM.getBoundingClientRect();
    bus.sel = { from, to, words: found[0].replace(/\[@[^\]]*\]/g, "").trim().split(/\s+/).filter((w) => /\w/.test(w)).length, block, box: { x: a.left, y: a.top, bottom: b.bottom, left: c.left + 8, right: c.right } };
  };
  watch(() => [source.editor, bus.threads.map((t) => t.id).join()] as const, ([editor]) => {
    if (!editor || !bus.threads.length) return;
    const text = editor.text();
    for (const t of bus.threads) { if (t.span) continue; const f = find(text, t.quote); if (!f) throw new Error(t.id); const [a, b] = lc(text, f.index), [x, y] = lc(text, f.index + f[0].length); Object.assign(t, { line: a, match: f[0], span: { from_line: a, from_col: b, to_line: x, to_col: y } }); }
    editor.track(NAME, bus.threads.map((t) => ({ id: t.id, line: t.line, span: t.span })));
  });
  api.accept = (t) => { if (!source.editor.replaceClaim(NAME, t.id, t.match, t.turns.at(-1)!.text)) throw new Error("not replaced"); t.state = "accepted"; bus.dirty = true; };
  const margin = () => bus.mode === "margin" && bus.sel;
  return {
    name: NAME, tracked: false, tone: "light-dark(oklch(0.5 0.15 300), oklch(0.82 0.1 300))", views: ["edit"], multi: true,
    filters: [{ key: "all", label: "All", test: () => true }],
    rows: () => [
      ...bus.threads.filter((t) => t.span).map((t) => ({ id: t.id, line: t.line, worst: 3.5, t })),
      ...(margin() ? [{ id: "sel", line: lc(source.editor.text(), bus.sel!.from)[0], worst: 3.6, words: bus.sel!.words }] : []),
    ],
    note: "Edit view only · select text to ask · not saved",
    attrs: (row: any) => ({ "data-rewrite-card": row.id, class: row.t?.state === "accepted" && "opacity-70" }),
    messages: Messages, summary: Summary, quick: Quick, detail: Detail,
  };
}
