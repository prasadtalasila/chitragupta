import { computed, nextTick, type Ref, ref, shallowRef, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import { getSections } from "@/api/feedback";
import type { Carried } from "@/api/generated/api/carried";
import type { SectionEntry } from "@/api/generated/draft/dossier/sections";
import { draftLocation } from "@/lib/draftUrls";
import { useAgentStore } from "@/stores/agent";
import { useCarryStore } from "@/stores/carry";

import { moveHeld, SAVE_FIRST, unsaved } from "./labels";
import { blocksOf, headings, type Lines, type Picked, readLines, sectionAt, splitLines } from "./where";

export interface CarryReader {
  scrollToLine(line: number): void;
  el?(): HTMLElement;
}

export interface CarryEditor {
  selected(): Lines | null;
  cursorLine(): number | null;
}

interface Sides {
  draft: () => string;
  text: Ref<string | null>;
  dirty: Ref<boolean>;
  carryable: Ref<boolean>;
  reader: Ref<CarryReader | null>;
  editor: Ref<CarryEditor | null>;
  editShown: Ref<boolean>;
  readShown: Ref<boolean>;
}

export const NOTHING = "Select text, or put the cursor in a section, to carry it.";
export const READING = "The draft's sections are still being read. Carry again in a moment.";
const NONE: readonly SectionEntry[] = [];

function firstText(text: string, line: number): number {
  const lines = splitLines(text);
  let at = Math.max(line, 1);
  while (at < lines.length && !lines[at - 1]!.trim()) at += 1;
  return at;
}

export function useCarry(sides: Sides) {
  const agent = useAgentStore();
  const store = useCarryStore();
  const router = useRouter();
  const route = useRoute();
  const asked = ref<{ picked: Picked; move: boolean; id: number } | null>(null);
  const open = ref(false);
  const note = ref("");
  const editLines = ref<Lines | null>(null);

  const blocked = computed(() => (sides.dirty.value || unsaved(sides.draft()) ? SAVE_FIRST : null));
  const moveBlocked = computed(() => (agent.session?.binding?.draft === sides.draft() ? moveHeld(agent) : null));
  const result = computed(() => (store.result?.target === sides.draft() ? store.result : null));
  const chipLine = computed(() => {
    const chip = store.chips[sides.draft()];
    return chip && sides.text.value !== null ? firstText(sides.text.value, chip.line) : null;
  });
  const root = computed(() => (sides.readShown.value ? (sides.reader.value?.el?.() ?? null) : null));
  // The core's sections of the text shown: a list read for other text is never used, so a pick waits for the next.
  const read = shallowRef<{ text: string; list: readonly SectionEntry[] } | null>(null);
  const listed = computed(() => (read.value !== null && read.value.text === sides.text.value ? read.value.list : null));
  watch(
    [sides.text, sides.carryable],
    async ([text, carryable]) => {
      if (text === null || !carryable) return;
      const found = await getSections(sides.draft()).catch(() => null);
      if (found && sides.text.value === text) read.value = { text, list: found.sections };
    },
    { immediate: true },
  );

  function carry(picked: Picked, move: boolean): void {
    note.value = "";
    asked.value = { picked, move, id: (asked.value?.id ?? 0) + 1 };
    open.value = true;
  }

  function readPicked(text: string, list: readonly SectionEntry[], focused: boolean): Picked | null {
    const found = root.value;
    const selection = document.getSelection();
    const lines = found && selection?.rangeCount && !selection.isCollapsed ? readLines(found, selection.getRangeAt(0), splitLines(text).length) : null;
    if (lines) return blocksOf(lines);
    const block = focused && found?.querySelector<HTMLElement>(':scope > [data-line][tabindex="0"]');
    if (!block) return null;
    const line = Number(block.dataset.line);
    return headings(list).has(line) ? sectionAt(list, line) : blocksOf({ first: line, last: line });
  }

  // The toolbar's Carry…: the selection if there is one, else the section holding the cursor in Edit, else the
  // block that has the focus in Read.
  function here(): void {
    const text = sides.text.value!;
    const list = listed.value;
    if (list === null) return void (note.value = READING);
    const editor = sides.editShown.value ? sides.editor.value : null;
    const lines = editor?.selected() ?? null;
    const cursor = editor?.cursorLine() ?? null;
    const inRead = readPicked(text, list, !editor);
    const picked = lines ? blocksOf(lines) : (inRead ?? (cursor === null ? null : sectionAt(list, cursor)));
    if (picked) carry(picked, false);
    else note.value = NOTHING;
  }

  async function done(answer: Carried): Promise<void> {
    store.carried(answer);
    await router.push(await draftLocation(answer.target, { step: "content" }));
  }

  function changes(): void {
    void router.replace({ path: route.path, query: { ...route.query, step: "carries" } });
  }

  let landing = result.value?.position.line ?? null;
  watch(
    [sides.reader, sides.text],
    async ([reader, text]) => {
      if (landing === null || !reader || text === null) return;
      const line = firstText(text, landing);
      landing = null;
      await nextTick();
      reader.scrollToLine(line);
    },
    { immediate: true },
  );

  const sections = computed(() => listed.value ?? NONE);
  return { asked, open, note, editLines, blocked, moveBlocked, result, chipLine, root, sections, carry, here, done, changes, saved: () => store.saved(sides.draft()) };
}
