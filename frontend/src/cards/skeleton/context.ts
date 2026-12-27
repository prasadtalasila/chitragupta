import { type InjectionKey, reactive, watch } from "vue";
import { useRouter } from "vue-router";

import { writeProblem } from "@/api/problems";
import { type Answer, settlePoint } from "@/api/skeleton";
import { confirmThen } from "@/authored/confirm";
import { settledBy } from "@/cards/settled";
import type { CardRow } from "@/cards/types";
import { bufferKey, buffers } from "@/editor/buffers";
import type { Editor } from "@/editor/codemirror";
import { OUTLINE_MD } from "@/outline/folds";
import { UNSAVED } from "@/outline/useOutline";
import { queryOf } from "@/query/url";
import { useConsoleStore } from "@/stores/console";
import { usePointsStore } from "@/stores/points";
import { useStepsStore } from "@/stores/steps";
import { itemsOf, type SkeletonItem } from "@/skeleton/rows";

import { addPoint, keepUncited } from "./edits";

export const SKELETON_NAME = "Skeleton";
export const CHANGED = "The text here changed since the skeleton was read. Save, then look again.";

export interface SkeletonSource {
  draft: string;
  editor: Editor | null;
  revision: number;
  reads: number;
}

export type SkeletonRow = CardRow & {
  item: SkeletonItem;
  // Its words were changed since the last save, by a card or by hand.
  edited: boolean;
};

export type PickItem = Extract<SkeletonItem, { kind: "pick" }>;
export type HeadingItem = Extract<SkeletonItem, { kind: "heading" }>;

const folded = (text: string) => text.split(/\s+/).join(" ").trim();

export function skeletonContext(source: SkeletonSource) {
  const store = usePointsStore();
  const steps = useStepsStore();
  const router = useRouter();
  const own = reactive({ busy: false, problem: null as string | null, note: null as string | null, dropping: null as PickItem | null });

  const points = () => store.of(source.draft).points;
  const items = (): SkeletonItem[] => {
    const found = points();
    return found ? itemsOf(found, store.left[source.draft]!) : [];
  };
  // The whole paragraph, or the heading's line: a card's edit replaces it, and marks it edited until the save.
  const WHOLE = Number.MAX_SAFE_INTEGER;
  watch(
    () => [source.editor, source.reads, points(), store.left[source.draft]] as const,
    ([editor]) =>
      editor?.track(
        SKELETON_NAME,
        items().map(({ id, line, last }) => ({ id, line, span: { from_line: line, from_col: 0, to_line: line ? last : 0, to_col: line ? WHOLE : 0 } })),
      ),
    { immediate: true },
  );

  function rows(): SkeletonRow[] {
    void source.revision;
    const { editor } = source;
    if (!editor) return [];
    return items().flatMap((item) => {
      const now = editor.claim(SKELETON_NAME, item.id);
      const settled = item.line > 0 ? settledBy(editor.unsaved(SKELETON_NAME, item.id), editor.saved(SKELETON_NAME, item.id)) : null;
      // Not tracked yet, or dropped from the open text.
      if (now === null || (item.line > 0 && now === "")) return [];
      // Each on a card of its own, whatever is near: every one is a question to answer.
      return [{ id: item.id, group: item.id, line: item.line, worst: 3.5, item, edited: settled !== null, settled }];
    });
  }

  // The paragraph as it stands, or null once it no longer reads as the core read it.
  function standing(id: string, text: string): string | null {
    const now = source.editor!.claim(SKELETON_NAME, id)!;
    const same = folded(now).includes(folded(text));
    own.problem = same ? null : CHANGED;
    return same ? now : null;
  }

  function rewrite(id: string, text: string, change: (now: string) => string): boolean {
    const now = standing(id, text);
    return now !== null && source.editor!.replaceClaim(SKELETON_NAME, id, now, change(now));
  }

  function drop(item: SkeletonItem & { entry: { text: string } }): void {
    if (standing(item.id, item.entry.text) !== null) source.editor!.dropClaim(SKELETON_NAME, item.id);
  }

  // The cursor goes where the point's own words belong.
  function add(item: PickItem): void {
    const made = addPoint(item.pick, source.draft.endsWith(".tex"));
    if (!rewrite(item.id, item.entry.text, () => made.text)) return;
    source.editor!.caretIn(SKELETON_NAME, item.id, made.caret);
  }

  async function writing(act: () => Promise<void>): Promise<void> {
    Object.assign(own, { busy: true, problem: null, note: null });
    try {
      await act();
      void steps.refresh(source.draft);
      await store.refresh(source.draft);
    } catch (error) {
      own.problem = writeProblem(error);
    } finally {
      own.busy = false;
    }
  }

  const settle = (id: string, answer: Answer) =>
    writing(async () => void useConsoleStore().payload(await settlePoint(source.draft, id, answer), false));

  const outlineOpen = (): boolean => {
    own.problem = buffers.has(bufferKey(source.draft, OUTLINE_MD)) ? `${UNSAVED}.` : null;
    return own.problem !== null;
  };

  // `outline.md` takes the draft's heading.
  async function useDrafts({ mismatch }: HeadingItem): Promise<void> {
    if (outlineOpen()) return;
    const body = { draft: source.draft, old: mismatch.outline, new: mismatch.draft! };
    await writing(async () => void (await confirmThen("/api/draft/dossier/rename-heading/apply", body, { action: "Use the draft's heading", open: false })));
  }

  // The open text takes the outline's.
  function useOutlines({ id, mismatch }: HeadingItem): void {
    rewrite(id, mismatch.draft!, (now) => now.replace(mismatch.draft!, () => mismatch.outline));
  }

  function askDrop(item: PickItem): void {
    if (!outlineOpen() && standing(item.id, item.entry.text) !== null) own.dropping = item;
  }

  // The dialog's write has answered: outline.md no longer holds the pick.
  function dropped(citekey: string, prunable: boolean): void {
    source.editor!.dropClaim(SKELETON_NAME, own.dropping!.id);
    own.dropping = null;
    own.note = prunable ? `Nothing cites ${citekey} now, so its evidence.md block can be pruned (Dossier › Upkeep).` : null;
    void steps.refresh(source.draft);
    void store.refresh(source.draft);
  }

  return reactive({
    draft: source.draft,
    textbook: () => points()?.genre === "textbook-chapter",
    own,
    rows,
    settle,
    drop,
    add,
    keep: (item: SkeletonItem & { entry: { text: string } }) => rewrite(item.id, item.entry.text, keepUncited),
    useDrafts,
    useOutlines,
    leave: ({ mismatch }: HeadingItem) => store.leave(source.draft, mismatch),
    askDrop,
    dropped,
    editHere: (item: SkeletonItem) => source.editor!.goto(item.line),
    find: (text: string) => router.push({ path: "/corpus/query", query: { q: queryOf(text) } }),
  });
}

export type SkeletonContext = ReturnType<typeof skeletonContext>;
export const SKELETON: InjectionKey<SkeletonContext> = Symbol("skeleton cards");

