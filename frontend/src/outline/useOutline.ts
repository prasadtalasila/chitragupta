import { computed, type ComputedRef, type InjectionKey, type Ref, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import { noticeOf } from "@/agent/problems";
import { Refusal } from "@/api/client";
import type { DossierOutlinePayload } from "@/api/generated/draft/dossier/outline";
import { getOutline } from "@/api/outline";
import { digestOf, getPickTargets, postPick } from "@/api/picks";
import { loadProblem, writeProblem } from "@/api/problems";
import { sendQuery } from "@/api/sendQuery";
import { bufferKey, buffers } from "@/editor/buffers";
import { draftUrl, keyOf } from "@/lib/draftUrls";
import { saidOf } from "@/paper/pick";
import { logged, OFFLINE, useConsoleStore } from "@/stores/console";
import { useLandingStore } from "@/stores/landing";
import { usePointsStore } from "@/stores/points";
import { useShellStore } from "@/stores/shell";

import { OUTLINE_MD } from "./folds";

export const NO_DRAFT = "Choose a draft first";
export const NO_SECTION = "Choose a section in the outline first";
export const UNSAVED = "Save or discard the outline first";

export interface Outline {
  draft: Readonly<Ref<string | null>>;
  payload: Ref<DossierOutlinePayload | null>;
  absent: Ref<boolean>;
  // How many headings of the draft an outline would start with, while there is none.
  headings: Ref<number>;
  problem: Ref<string | null>;
  section: ComputedRef<string | null>;
  dirty: Ref<boolean>;
  busy: Ref<boolean>;
  // Counts this page's writes to outline.md, so an open copy of the file knows to load again.
  written: Ref<number>;
  // Counts discards of unsaved edits, so an open editor of the file drops them too.
  discarded: Ref<number>;
  why: ComputedRef<string | null>;
  setSection(heading: string): void;
  setDirty(now: boolean): void;
  reload(): Promise<void>;
  // A write of this page changed outline.md: every reader of it reads again.
  wrote(): Promise<void>;
  pick(citekey: string, index: number, text: string): Promise<void>;
  // The refusal's words, or null once the query is in the cursor section's queries.
  addQuery(query: string): Promise<string | null>;
  discard(): void;
}

export const OUTLINE: InjectionKey<Outline> = Symbol("outline");

export function useOutline(draft: Readonly<Ref<string | null>>, onPicked: () => void = () => undefined): Outline {
  const route = useRoute();
  const router = useRouter();
  const shell = useShellStore();
  const payload = ref<DossierOutlinePayload | null>(null);
  const absent = ref(false);
  const headings = ref(0);
  const points = usePointsStore();
  const problem = ref<string | null>(null);
  const dirty = ref(false);
  const busy = ref(false);
  const written = ref(0);
  const discarded = ref(0);

  const asked = computed(() => (typeof route.query.section === "string" ? route.query.section : null));
  const section = computed(() => payload.value?.sections.find((found) => found.heading === asked.value)?.heading ?? null);
  const why = computed(() => {
    if (!draft.value) return NO_DRAFT;
    if (!section.value) return NO_SECTION;
    return dirty.value ? UNSAVED : null;
  });

  async function reload(): Promise<void> {
    const wanted = draft.value;
    if (!wanted) {
      payload.value = null;
      absent.value = false;
      problem.value = null;
      return;
    }
    try {
      // Asked first, so a draft with no outline costs no refused read.
      const { targets } = await getPickTargets(wanted);
      const exists = targets?.outline_exists === true;
      const found = exists ? await getOutline(wanted) : null;
      if (draft.value !== wanted) return;
      [payload.value, absent.value, problem.value] = [found, !exists, null];
      headings.value = targets?.sections.length ?? 0;
      // Only an outline has a heading to differ from the draft's.
      if (exists) void points.refresh(wanted);
    } catch (error) {
      if (draft.value !== wanted) return;
      payload.value = null;
      absent.value = error instanceof Refusal && error.refusal?.reason === "not_found";
      problem.value = absent.value ? null : (loadProblem(error, "list") ?? OFFLINE);
    }
  }

  // Unsaved text an editor kept when it was taken down is still unsaved, though no editor shows it yet.
  watch(draft, (found) => {
    // The draft before's outline is never this one's, not even until this one's arrives.
    [payload.value, absent.value, problem.value] = [null, false, null];
    dirty.value = found !== null && buffers.has(bufferKey(found, OUTLINE_MD));
    void reload();
  }, { immediate: true });

  async function wrote(): Promise<void> {
    written.value += 1;
    onPicked();
    await reload();
  }

  function setSection(heading: string): void {
    void router.replace({ path: route.path, query: { ...route.query, section: heading } });
  }

  async function pick(citekey: string, index: number, text: string): Promise<void> {
    if (busy.value) return;
    busy.value = true;
    const chosen = { draft: draft.value!, heading: section.value! };
    try {
      const [digest, targets] = await Promise.all([digestOf(text), getPickTargets(chosen.draft)]);
      const picked = await logged("draft dossier pick", postPick({ ...chosen, citekey, passage: index, digest, expect: targets.expect! }), { open: false });
      shell.picked = { ...shell.picked, [`${citekey}#${index}`]: saidOf(picked) };
      const said = picked.added ? `Filed under §${picked.section} ${picked.heading} in ${picked.outline.split("/").pop()}` : saidOf(picked);
      const key = route.name === "drafts" ? null : await useLandingStore().lookup((entries) => keyOf(picked.draft, entries));
      shell.toast = key ? { text: said, action: "Open outline", to: `${draftUrl(key)}?step=outline` } : { text: said };
      written.value += 1;
      onPicked();
    } catch (error) {
      shell.toast = { text: noticeOf(error) };
    } finally {
      busy.value = false;
    }
    await reload();
  }

  async function addQuery(query: string): Promise<string | null> {
    const [wanted, heading] = [draft.value!, section.value!];
    let said: string | null = null;
    busy.value = true;
    try {
      const { expect } = await getPickTargets(wanted);
      await sendQuery({ query, refs: [], draft: wanted, heading, expect: expect!, apply: true });
      written.value += 1;
    } catch (error) {
      said = writeProblem(error);
    }
    busy.value = false;
    useConsoleStore().webapp(`add a query to ${heading}`, said ?? `- ${query}`, said !== null);
    await reload();
    return said;
  }

  function discard(): void {
    buffers.delete(bufferKey(draft.value!, OUTLINE_MD));
    dirty.value = false;
    discarded.value += 1;
  }

  return { draft, payload, absent, headings, wrote, problem, section, dirty, busy, written, discarded, why, setSection, setDirty: (now) => (dirty.value = now), reload, pick, addQuery, discard };
}
