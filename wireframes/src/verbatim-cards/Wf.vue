<script setup lang="ts">
import { nextTick, onMounted, ref, shallowRef } from "vue";
import CardPanel from "@/cards/CardPanel.vue";
import { Button } from "@/components/ui/button";
import { editAnchor } from "@/editor/anchor";
import { createEditor, type Editor } from "@/editor/codemirror";
import { bus } from "./bus";
import Detail from "./Detail.vue"; import Messages from "./Messages.vue"; import Quick from "./Quick.vue"; import Report from "./Report.vue"; import Summary from "./Summary.vue";
const S = (window as any).SCENE;
const host = ref<HTMLElement | null>(null); const view = shallowRef<Editor | null>(null); const revision = ref(0);
bus.toast = S.toast ?? null;
const rows = () => (view.value ? S.findings.map((f: any) => ({ id: f.id, line: f.line, worst: f.kind === "copied" ? 2.6 : 2, f, state: f.accepted ? "accepted" : f.kind, quote: (f.kind === "copied" || f.kind === "near copy") && f.cites_source, also: f.also })) : []);
const open = (r: any) => r.state !== "accepted" && r.state !== "restated, cited";
const empty = (name: string, tone: string, labels: string[]) => ({ name, tone, views: ["edit", "read"], multi: true, filters: labels.map((label) => ({ key: label, label, test: () => false })), rows: () => [], attrs: () => ({}), summary: Summary, quick: Quick, detail: Detail });
const types: any[] = [
  empty("Sources", "var(--primary)", ["All", "Weak", "Absent", "Check", "Edited", "Done"]),
  empty("Style", "var(--rejected-foreground)", ["All", "Errors", "Warns", "Hints", "Done"]),
  empty("Coverage", "light-dark(oklch(0.5 0.11 165), oklch(0.82 0.08 165))", ["Open", "Done"]),
  empty("Uncited", "var(--uncited-foreground)", ["Bare", "Nearby", "Done"]),
  { ...empty("Verbatim", "oklch(0.45 0.15 330)", []), tracked: true, additive: true, rows,
    filters: [{ key: "open", label: "Open", test: open }, { key: "cited", label: "Cited", test: (r: any) => r.state === "restated, cited" }, { key: "accepted", label: "Done", test: (r: any) => r.state === "accepted" }],
    status: () => ({ text: "Verbatim 2 d", state: "ok" }), report: Report, messages: Messages },
];
onMounted(async () => {
  const e = createEditor(host.value!, S.text, S.latex ? "latex" : "markdown", undefined, () => {}, () => revision.value++);
  e.track("Verbatim", S.findings.map((f: any) => ({ id: f.id, line: f.line, span: f.span })));
  view.value = e; await nextTick(); e.scrollToLine(S.top);
  setTimeout(() => { e.scrollToLine(S.top); if (S.select) { e.selectClaim("Verbatim", S.select); } revision.value++; }, 300);
  for (const at of [450, 600, 750]) setTimeout(() => e.scrollToLine(S.top), at);
});
</script>
<template>
  <div class="flex flex-col gap-2 p-3" :style="{ height: `${S.height}px` }">
    <div class="flex items-center gap-2"><Button size="sm">Save</Button><span class="text-muted-foreground text-xs">Saved on disk</span><span class="text-muted-foreground ms-auto text-xs">{{ S.draft }}</span></div>
    <CardPanel view="edit" :types="types" :anchor="(row, type) => editAnchor(view!, row, type)" :revision="revision" :scroller="view?.scroller ?? null" @dots="(d, r) => view!.dots(d, r)">
      <div ref="host" class="min-h-40 min-w-0 flex-1 overflow-hidden rounded-md border" />
    </CardPanel>
    <p class="bg-accent rounded-md border px-3 py-2 text-xs"><b>Wireframe note.</b> {{ S.note }}</p>
  </div>
</template>
