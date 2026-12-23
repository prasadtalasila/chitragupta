<script setup lang="ts">
import { PopoverAnchor } from "reka-ui";
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";

import type { Lines } from "@/carry/where";
import { Button } from "@/components/ui/button";
import { Popover, PopoverContent } from "@/components/ui/popover";

import { type AskEditor, useRewriteAsk } from "./asks";
import EditActions from "./EditActions.vue";
import MyActions from "./MyActions.vue";
import OwnForm from "./OwnForm.vue";
import { useRewriteStore } from "./store";
import { cannotRewrite, wordsIn } from "./where";

type Form = "own" | "mine" | "edit";
const NAMES: Record<Form, string> = { own: "Ask for a rewrite", mine: "My actions", edit: "Edit actions" };
const WIDTHS: Record<Form, string> = { own: "w-[min(21rem,calc(100vw-2rem))]", mine: "w-[min(21rem,calc(100vw-2rem))]", edit: "w-[min(35rem,calc(100vw-2rem))]" };

// `lines`: the editor's selection as last told; a new one each time it moves.
const props = defineProps<{ draft: string; editor: AskEditor; lines: Lines }>();
const store = useRewriteStore();
const ask = useRewriteAsk(() => props.draft, () => props.editor);
const part = ref<HTMLElement | null>(null);
const form = ref<Form | null>(null);
const edited = ref<string | null>(null);

const place = computed(() => {
  void props.lines;
  const { from, to } = props.editor.selection()!;
  const text = props.editor.text();
  return { why: cannotRewrite(text, from, to, props.draft.endsWith(".tex")), words: wordsIn(text.slice(from, to)) };
});
// A request on its way leaves the buttons where they are, so the one pressed keeps the focus.
const blocked = computed(() => (props.editor.unsaved() ? "Save first: the agent reads the saved file" : (place.value.why ?? (store.asking ? null : ask.cannotAsk))));
const builtIn = computed(() => ask.actions.filter((row) => row.built_in));
const mine = computed(() => ask.actions.filter((row) => !row.built_in));

// A live region is read out for what changes in it once it is there, so it starts empty.
const heard = ref(false);
let timer: ReturnType<typeof setTimeout>;
onMounted(() => {
  timer = setTimeout(() => (heard.value = true), 100);
  // With none held, they would come into the open bar: useRewritePart reads them again once it has closed.
  if (store.rows.length) void store.load();
});
onBeforeUnmount(() => clearTimeout(timer));
watch(
  () => props.lines,
  () => (ask.refused = null),
);

const inside = (found: EventTarget | null) => found instanceof Node && Boolean(part.value?.contains(found));

// Back to the editor, unless the person has put the focus elsewhere.
function refocus(): void {
  const at = document.activeElement;
  if (at === null || at === document.body || inside(at) || at.closest("[data-rewrite-form]")) props.editor.focus();
}

function toggle(next: Form): void {
  ask.refused = null;
  edited.value = null;
  form.value = form.value === next ? null : next;
}

function edit(id: string | null): void {
  edited.value = id;
  form.value = "edit";
}

// An accepted request clears the selection, which takes the bar and its form away before this goes on.
async function settled(request: Promise<boolean>): Promise<boolean> {
  const accepted = await request;
  if (accepted) {
    form.value = null;
    refocus();
  }
  return accepted;
}

function run(action: string): void {
  form.value = null;
  void settled(ask.run(action));
}

function closed(event: Event): void {
  event.preventDefault();
  if (form.value === null) refocus();
}
</script>

<template>
  <Popover :open="form !== null" @update:open="form = null">
    <PopoverAnchor as-child>
      <span ref="part" data-rewrite role="group" aria-label="Rewrite" class="inline-flex flex-wrap items-center justify-center gap-2">
        <span role="status" class="sr-only">{{ heard ? blocked : "" }}</span>
        <span v-if="blocked" data-rewrite-blocked class="px-1 text-xs"><span aria-hidden="true" class="me-1">⚠</span> {{ blocked }}</span>
        <template v-else>
          <span data-rewrite-count>{{ place.words }} {{ place.words === 1 ? "word" : "words" }}</span>
          <Button v-for="row in builtIn" :key="row.id" size="sm" variant="secondary" :title="row.instruction" @click="run(row.id)">{{ row.label }}</Button>
          <Button v-if="mine.length" size="sm" variant="secondary" aria-haspopup="dialog" :aria-expanded="form === 'mine'" @click="toggle('mine')">My actions ▾</Button>
          <Button size="sm" variant="secondary" aria-haspopup="dialog" :aria-expanded="form === 'own'" @click="toggle('own')">Ask for…</Button>
          <Button size="sm" variant="secondary" aria-haspopup="dialog" :aria-expanded="form === 'edit'" aria-label="Edit actions" title="Edit actions" @click="toggle('edit')">✎</Button>
        </template>
        <span v-if="form === null && (ask.refused ?? store.problem)" role="alert" class="px-1 text-xs">{{ ask.refused ?? store.problem }}</span>
      </span>
    </PopoverAnchor>
    <PopoverContent
      v-if="form"
      :key="form"
      data-rewrite-form
      side="top"
      align="start"
      :side-offset="12"
      :collision-padding="16"
      :aria-label="NAMES[form]"
      :class="['max-h-(--reka-popover-content-available-height) overflow-y-auto p-3 text-sm', WIDTHS[form]]"
      @interact-outside="(event) => inside(event.target) && event.preventDefault()"
      @close-auto-focus="closed"
    >
      <OwnForm v-if="form === 'own'" :count="place.words" :blocked="blocked" :refused="ask.refused" :take="ask.take" :run="(id, taken) => settled(ask.run(id, taken))" :own="(words, taken) => settled(ask.own(words, taken))" @cancel="form = null" />
      <MyActions v-else-if="form === 'mine'" :actions="mine" @run="run" @edit="edit" />
      <EditActions v-else :start="edited" />
    </PopoverContent>
  </Popover>
</template>
