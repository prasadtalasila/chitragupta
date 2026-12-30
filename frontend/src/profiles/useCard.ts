import { computed, onScopeDispose, reactive, ref, shallowRef, watch } from "vue";

import { Refusal } from "@/api/client";
import { writeProblem } from "@/api/problems";
import { type CardShowPayload, getCard, saveCard } from "@/api/profile";
import { changedOnDisk } from "@/authored/confirm";
import { useLookAgain } from "@/composables/useLookAgain";
import { type OnDisk, useDisk } from "@/editor/useDisk";
import { useProfileStore } from "@/stores/profile";

import { useProblems } from "./useProblems";

export type CardMode = "sections" | "markdown";

const LEFT = "Another card was opened.";

// The card the address names, and the one text both editors change. The screen holds it, so a change of tier, which
// draws the editor afresh, loses nothing typed.
export function useCard(name: () => string | null) {
  const store = useProfileStore();
  const row = shallowRef<CardShowPayload["row"] | null>(null);
  const [text, disk, expect] = [ref(""), ref(""), ref("")];
  const mode = ref<CardMode>("sections");
  // Why the card could not be opened.
  const unread = ref<string | null>(null);
  // A save is out; one was refused, since the file is no longer there.
  const [busy, gone] = [ref(false), ref(false)];
  const dirty = computed(() => text.value !== disk.value);
  let loaded = Promise.resolve();
  // Raised with each card opened: an answer for one that was left, and perhaps opened again since, changes nothing.
  let opened = 0;

  async function read(): Promise<CardShowPayload> {
    const mine = opened;
    const found = await getCard(name()!);
    if (mine !== opened) throw new Error(LEFT);
    return found;
  }

  function take(found: OnDisk): void {
    [row.value, unread.value] = [(found as CardShowPayload).row, null];
    [text.value, disk.value, expect.value] = [found.text, found.text, found.expect];
    if (row.value.problems) mode.value = "markdown";
  }

  const { problem, theirs, mine, moved } = useDisk({ read, loaded: () => loaded, text: () => (row.value ? text.value : null), expect, dirty, take, told: () => undefined });
  const check = useProblems({ name: () => row.value && name(), text, disk });

  async function load(): Promise<void> {
    const mine = opened;
    try {
      take(await read());
    } catch (error) {
      if (mine === opened) unread.value = writeProblem(error);
    }
  }

  function write(now: string): void {
    text.value = now;
  }

  // Lets the card go, unsaved words included.
  function drop(): void {
    row.value = null;
    [text.value, disk.value] = ["", ""];
  }

  function open(asked: string | null): void {
    opened += 1;
    [unread.value, problem.value, theirs.value] = [null, null, null];
    [busy.value, gone.value, mode.value] = [false, false, "sections"];
    drop();
    if (asked !== null) loaded = load();
  }

  async function refused(error: unknown): Promise<void> {
    problem.value = writeProblem(error);
    if (!changedOnDisk(error)) return;
    const typed = text.value;
    try {
      theirs.value = await read();
      [mine.value, gone.value] = [typed, false];
    } catch (missing) {
      gone.value = missing instanceof Refusal && missing.refusal?.reason === "not_found";
    }
  }

  // `over`: the fingerprint of the file to replace; null where it is gone.
  async function save(over: string | null = expect.value): Promise<void> {
    const [asked, sent] = [opened, text.value];
    busy.value = true;
    problem.value = null;
    try {
      const saved = await saveCard(name()!, sent, over);
      void store.load();
      if (asked !== opened) return;
      [expect.value, disk.value, theirs.value, gone.value] = [saved.expect, sent, null, false];
    } catch (error) {
      if (asked === opened) await refused(error);
    } finally {
      if (asked === opened) busy.value = false;
    }
  }

  function discard(): void {
    take(theirs.value!);
    [theirs.value, problem.value] = [null, null];
  }

  async function show(asked: CardMode): Promise<void> {
    const card = opened;
    if (asked === "sections") await check.ask();
    if (card === opened && (asked === "markdown" || !check.problems.value.length)) mode.value = asked;
  }

  // A card that was not there may have been written since.
  function look(): void {
    if (row.value) void moved();
    else if (unread.value !== null) loaded = load();
  }

  watch(name, open, { immediate: true });
  onScopeDispose(useLookAgain(look));

  return reactive({ row, text, mode, unread, busy, gone, dirty, problem, theirs, mine, problems: check.problems, unchecked: check.unchecked, write, save, discard, show, drop });
}

export type OpenCard = ReturnType<typeof useCard>;
