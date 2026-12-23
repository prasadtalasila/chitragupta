import { useEventListener } from "@vueuse/core";
import { computed, onScopeDispose, shallowRef, useId, watch } from "vue";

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
    const key = read ? cardAt(sources.payload?.sentences ?? [], citekey, at) : card;
    const row = sources.rows().find((one) => keyOf(one.card) === key) ?? null;
    // Places read from newer text than the view shows are not this key's.
    const behind = read && sources.payload !== null && sources.payload.fingerprint !== source.expect;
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

  return { about, preview };
}

// A focused citekey is described by its preview, as a tooltip's trigger is.
function describing(id: string): (next: Element | null) => void {
  let chip: Element | null = null;
  return (next) => {
    chip?.removeAttribute("aria-describedby");
    chip = next;
    chip?.setAttribute("aria-describedby", id);
  };
}

// One view's citekeys: the preview beside the one pointed at, and the paper opened from it. `scroller`: the element
// that scrolls the view's text. Called in the view's setup.
export function useCiteHost(sources: SourcesContext, scroller: () => HTMLElement | null): PreviewHost {
  const { source } = sources;
  const { about, preview } = evidence(sources);
  const id = useId();
  const target = shallowRef<Target | null>(null);
  const shown = computed(() => target.value && { ...preview(target.value), id, open: () => go(target.value!) });
  const describe = describing(id);
  const holders = new Set<Holder>();
  let waiting: Target | null = null;
  let opening: Timer, closing: Timer;
  let pointed = false;
  // What had the focus before it entered the preview.
  let back: HTMLElement | null = null;
  let returning = false;

  function show(next: Target): void {
    close();
    target.value = next;
    pointed = true;
    describe(next.at && focusedChip({ ...next, at: next.at }));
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
    describe(null);
    const inside = holders.has("focus");
    holders.clear();
    if (!inside) return;
    // A citekey given the focus back is not one the author turned to.
    returning = true;
    back?.focus();
    returning = false;
  }

  function settle(): void {
    clearTimeout(closing);
    if (target.value && !pointed && !holders.size) closing = setTimeout(hide, CLOSES_MS);
  }

  function wait(next: Target): void {
    if (returning) return;
    if (same(target.value, next)) {
      pointed = true;
      settle();
      return;
    }
    clearTimeout(opening);
    waiting = next;
    const [left, top] = scrolled();
    opening = setTimeout(() => {
      // An overlay still loading has not covered the text yet.
      if (sources.seeing?.by === sources.view || sources.bare?.by === sources.view) return;
      // Focus moved to a key out of sight scrolls to it.
      const [nowLeft, nowTop] = scrolled();
      const { x, y, width, height } = next.rect;
      show({ ...next, rect: new DOMRect(x + left - nowLeft, y + top - nowTop, width, height) });
    }, OPENS_MS);
  }

  function scrolled(): [number, number] {
    const element = scroller();
    return [element?.scrollLeft ?? 0, element?.scrollTop ?? 0];
  }

  function go(next: Target): void {
    const { card, state, opens, read } = about(next);
    if (!opens) {
      show(next);
      return;
    }
    close();
    if (card && state !== "edited") sources.seeSource(card);
    else sources.bare = { citekey: next.citekey, reason: bareReason(state, read), by: sources.view };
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
