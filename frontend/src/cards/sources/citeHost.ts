import { useEventListener } from "@vueuse/core";
import { computed, onScopeDispose, type Ref, shallowRef, useId, watch } from "vue";

import { type At, cardAt, type CiteHost, focusedChip, type Pointed } from "@/document/cited";
import type { Cited } from "@/editor/cited";
import { useLedgerTitlesStore } from "@/stores/ledgerTitles";

import { keyOf, OUT_OF_DATE, type SourcesContext } from "./context";
import { bareReason, passageSays, previewSays } from "./labels";

const OPENS_MS = 350;
const CLOSES_MS = 200;

export interface Preview {
  id: string;
  citekey: string;
  title: string;
  // The page and the wording band; null with no evidence to show.
  facts: string | null;
  says: string;
  // `says` is the paper's own words.
  quoted: boolean;
  opens: boolean;
  read: boolean;
  rect: DOMRect;
  open(): void;
}

type Timer = ReturnType<typeof setTimeout> | undefined;

// What holds the preview open besides its citekey.
export type Holder = "pointer" | "focus";

export interface PreviewHost extends CiteHost {
  readonly shown: Preview | null;
  pointCard(found: Cited): void;
  openCard(found: Cited): void;
  enter(by: Holder, from?: EventTarget | null): void;
  exit(by: Holder): void;
  close(): void;
}

// `at`: where Read view drew the key; null in Edit view, which names the card itself.
interface Target {
  citekey: string;
  at: At | null;
  card: string | null;
  rect: DOMRect;
}

const drawn = ({ citekey, at, rect }: Pointed): Target => ({ citekey, at, card: null, rect });
const typed = ({ citekey, card, rect }: Cited): Target => ({ citekey, at: null, card, rect });
const same = (one: Target | null, other: Target) => one?.citekey === other.citekey && one.rect.x === other.rect.x && one.rect.y === other.rect.y;

// What the cards say now of a citekey, as this view draws them.
function evidence(sources: SourcesContext) {
  const { source } = sources;
  const ledger = useLedgerTitlesStore();
  if (source.enabled) void ledger.load();

  function about({ citekey, at, card }: Target) {
    const read = at !== null;
    const { payload } = sources;
    // Places read from other text than the view shows are not this key's.
    const behind = read && payload !== null && payload.fingerprint !== source.expect;
    const key = read ? cardAt(behind || !payload ? [] : payload.sentences, citekey, at) : card;
    const row = sources.rows().find((one) => keyOf(one.card) === key) ?? null;
    const known = ledger.keys?.has(citekey) ?? true;
    const state = row?.state ?? (behind ? ("edited" as const) : null);
    const opens = known && !row?.card.note;
    return { read, card: row?.card ?? null, state, known, opens, checked: opens && row !== null && state !== "edited" && state !== "unchecked" };
  }

  function preview(now: Target): Omit<Preview, "id" | "open"> {
    const { card, state, known, opens, checked, read } = about(now);
    const quoted = checked && passageSays(card!) === null;
    return {
      citekey: now.citekey,
      title: ledger.titles[now.citekey] ?? now.citekey,
      facts: checked ? `${quoted ? `p. ${card!.passage!.page} · ` : ""}wording: ${card!.band}` : null,
      says: previewSays(card, state, known, card ? sources.says(card) : OUT_OF_DATE, read),
      quoted,
      opens,
      read,
      rect: now.rect,
    };
  }

  // A re-check reads the file on disk: of no use to a sentence with unsaved edits, whose save starts one.
  function check(now: Target): void {
    const { card, state, read } = about(now);
    const onDisk = card ? !sources.unsaved(card) : read;
    if (onDisk && (state === null || state === "edited" || state === "unchecked")) sources.want();
  }

  return { about, preview, check };
}

// A focused citekey is described by its preview, as a tooltip's trigger is; also when it takes the focus with the
// pointer already on it, of which its view says nothing new.
function describing(id: string, target: Ref<Target | null>): void {
  let chip: Element | null = null;
  function drop(): void {
    chip?.removeAttribute("aria-describedby");
    chip = null;
  }
  function describe(): void {
    const shown = target.value;
    drop();
    chip = shown?.at ? focusedChip({ ...shown, at: shown.at }) : null;
    chip?.setAttribute("aria-describedby", id);
  }
  watch(target, describe);
  useEventListener(document, "focusin", describe);
  useEventListener(document, "focusout", drop);
}

function scrolled(element: HTMLElement | null): [number, number] {
  return [element?.scrollLeft ?? 0, element?.scrollTop ?? 0];
}

// Whether nothing has been done since a paper closed: what it uncovers under the pointer, as Firefox tells of one that
// has not moved, or gives the focus back to, is not a citekey the author turned to. `changed`: told of each paper
// opened or closed.
function useUncovered(sources: SourcesContext, changed: () => void): () => boolean {
  let uncovered = false;
  let resting = "";
  watch(
    () => sources.seeing ?? sources.bare,
    (overlay) => {
      changed();
      uncovered = overlay === null;
    },
    { flush: "post" },
  );
  useEventListener(document, "keydown", () => (uncovered = false), { capture: true });
  useEventListener(
    document,
    ["pointerover", "pointermove", "pointerdown"],
    ({ screenX, screenY }: PointerEvent) => {
      const now = `${screenX},${screenY}`;
      if (now !== resting) uncovered = false;
      resting = now;
    },
    { capture: true, passive: true },
  );
  return () => uncovered;
}

// One view's citekeys: the preview beside the one pointed at, and the paper opened from it. `scroller`: the element
// that scrolls the view's text. Called in the view's setup.
export function useCiteHost(sources: SourcesContext, scroller: () => HTMLElement | null): PreviewHost {
  const { source } = sources;
  const { about, preview, check } = evidence(sources);
  const id = useId();
  const target = shallowRef<Target | null>(null);
  const shown = computed(() => target.value && { ...preview(target.value), id, open: () => go(target.value!) });
  describing(id, target);
  const holders = new Set<Holder>();
  let waiting: Target | null = null;
  let opening: Timer, closing: Timer;
  let pointed = false;
  // What had the focus before it entered the preview.
  let back: HTMLElement | null = null;
  // The focus is being given back: a citekey that gets it is not one the author turned to.
  let returning = false;
  const uncovered = useUncovered(sources, close);

  function show(next: Target): void {
    close();
    target.value = next;
    pointed = true;
    check(next);
  }

  function close(): void {
    clearTimeout(opening);
    waiting = null;
    hide();
  }

  // Leaves one that waits to be shown in its place.
  function hide(): void {
    clearTimeout(closing);
    target.value = null;
    const inside = holders.has("focus");
    holders.clear();
    if (!inside) return;
    returning = true;
    back?.focus();
    returning = false;
  }

  function settle(): void {
    clearTimeout(closing);
    if (target.value && !pointed && !holders.size) closing = setTimeout(hide, CLOSES_MS);
  }

  function wait(next: Target): void {
    if (returning || uncovered()) return;
    if (same(target.value, next)) {
      pointed = true;
      settle();
      return;
    }
    clearTimeout(opening);
    waiting = next;
    const [left, top] = scrolled(scroller());
    opening = setTimeout(() => {
      // An overlay still loading has not covered the text yet.
      if (sources.seeing?.by === sources.view || sources.bare?.by === sources.view) return;
      // Focus moved to a key out of sight scrolls to it.
      const [nowLeft, nowTop] = scrolled(scroller());
      const { x, y, width, height } = next.rect;
      show({ ...next, rect: new DOMRect(x + left - nowLeft, y + top - nowTop, width, height) });
    }, OPENS_MS);
  }

  function go(next: Target): void {
    const { card, state, opens, read } = about(next);
    if (!opens) {
      show(next);
      return;
    }
    close();
    check(next);
    if (card && state !== "edited") sources.seeSource(card);
    else sources.bare = { citekey: next.citekey, reason: bareReason(card !== null, read), by: sources.view };
  }

  // On the document, so the shell's own keys, on the window, still come first; the view's never see it.
  useEventListener(
    document,
    "keydown",
    (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      if (target.value) {
        event.preventDefault();
        event.stopPropagation();
      }
      close();
    },
    { capture: true },
  );
  useEventListener(scroller, "scroll", () => target.value && close(), { capture: true, passive: true });
  watch(() => [source.draft, source.expect, source.enabled], close);
  // Edit view names a card of the cards it had: with new ones, the key's card is no longer known here.
  watch(
    () => sources.payload,
    () => {
      const now = target.value ?? waiting;
      if (now?.at === null && !about(now).card) close();
    },
  );
  onScopeDispose(close);

  return {
    get active() {
      return source.enabled;
    },
    get shown() {
      return shown.value;
    },
    point: (found) => wait(drawn(found)),
    pointCard: (found) => wait(typed(found)),
    leave() {
      clearTimeout(opening);
      waiting = null;
      pointed = false;
      settle();
    },
    open: (found) => go(drawn(found)),
    openCard: (found) => go(typed(found)),
    enter(by, from = null) {
      if (by === "focus") back = from as HTMLElement | null;
      holders.add(by);
      settle();
    },
    exit(by) {
      holders.delete(by);
      settle();
    },
    close,
  };
}
