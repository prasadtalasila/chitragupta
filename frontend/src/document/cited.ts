import { useEventListener } from "@vueuse/core";
import type { InjectionKey, Ref } from "vue";

import type { CitedSentence } from "@/api/generated/review/sources";

import { pointerMoved } from "./pointer";

// Lines from 1, columns from 0 in characters, as the core counts them. No column: the key is somewhere on the lines.
export interface At {
  line: number;
  column: number | null;
  toLine?: number;
}

export interface Drawn {
  citekey: string;
  at: At;
  rect: DOMRect;
}

export interface Pointed extends Drawn {
  touch: boolean;
}

export interface CiteHost {
  readonly active: boolean;
  // The open preview, if any.
  readonly shown: object | null;
  close(): void;
  point(pointed: Pointed): void;
  leave(): void;
  open(pointed: Pointed): void;
}

export const CITE: InjectionKey<CiteHost> = Symbol("cite");

// The key of its Source card, or null when no one card is meant: the wrong sentence's passage is never opened. A key
// at a column that is in no place is not one the core counts, whatever else its line cites.
export function cardAt(sentences: readonly CitedSentence[], citekey: string, { line, column, toLine = line }: At): string | null {
  const cited = sentences.flatMap((sentence) => sentence.citekeys).filter((each) => each.citekey === citekey);
  if (column !== null) {
    const holding = cited.find((each) => each.places.some((place) => place.line === line && place.from_col <= column && column < place.to_col));
    return holding?.card ?? null;
  }
  const near = cited.filter((each) => each.places.some((place) => place.line >= line && place.line <= toLine));
  const cards = new Set(near.map((each) => each.card));
  return cards.size === 1 ? near[0]!.card : null;
}

const AT = /^(\d+)(?::(\d+))?(?:-(\d+))?$/;

export function placeOf(at: string): At {
  const [, line, column, toLine] = AT.exec(at)!;
  return { line: Number(line), column: column === undefined ? null : Number(column), ...(toLine && { toLine: Number(toLine) }) };
}

function chipOf(target: EventTarget | null, touch = false): Pointed | null {
  const chip = (target as Element).closest<HTMLElement>(".draft-cite[data-at]");
  return chip && { citekey: chip.dataset.citekey!, at: placeOf(chip.dataset.at!), rect: chip.getBoundingClientRect(), touch };
}

function same(one: Pointed | null, other: Pointed | null): boolean {
  return one?.citekey === other?.citekey && one?.at.line === other?.at.line && one?.at.column === other?.at.column;
}

// The chip of this place, when it has the focus.
export function focusedChip(pointed: Pointed): Element | null {
  const focused = document.activeElement!;
  return same(pointed, chipOf(focused)) ? focused : null;
}

export type KeyAt = (x: number, y: number) => Drawn | null;

// The listeners of a read view's root, for `v-on`; none without a host. `keyAt` finds a key drawn as plain text. Called
// in the view's setup.
export function citeListeners(host: CiteHost | null, root: Ref<HTMLElement | null>, keyAt?: KeyAt): Record<string, (event: never) => void> {
  if (!host) return {};
  let over: Pointed | null = null;
  // Focused, or tapped: a finger lifted is no pointer leaving.
  let held: Pointed | null = null;
  let shown: Pointed | null = null;

  // `entered`: the pointer has come to a key, which may have kept the focus since its preview closed.
  // A key still focused gets no preview back as the pointer leaves another: a scroll can take that one away.
  function show(by: "pointer" | "hold", entered = false): void {
    const next = host!.active ? (over ?? held) : null;
    const still = same(shown, next);
    if (still && !entered) return;
    if (shown && !still) host!.leave();
    shown = next;
    if (next && (over || by === "hold")) host!.point(next);
  }
  function under(event: MouseEvent, touch = false): Pointed | null {
    if ((event.target as Element).closest(".draft-cite")) return chipOf(event.target, touch);
    const found = keyAt?.(event.clientX, event.clientY);
    return found ? { ...found, touch } : null;
  }
  function hover(event: PointerEvent): void {
    if (event.pointerType === "touch") return;
    const before = over;
    const next = host!.active ? under(event) : null;
    over = pointerMoved() || same(before, next) ? next : null;
    show("pointer", over !== null && !same(before, over));
  }
  function shifted(event: MouseEvent): Pointed | null {
    return host!.active && event.shiftKey && event.button === 0 ? under(event) : null;
  }

  // A screen reader activates a button by a click no pointer made. Enter with a modifier makes one too.
  function activated(event: MouseEvent): Pointed | null {
    return host!.active && event.detail === 0 && !event.ctrlKey && !event.metaKey && !event.altKey ? chipOf(event.target) : null;
  }

  // A tapped key drawn as text has no focus of its own to lose.
  useEventListener(window, ["pointerup", "focusin"], (event: Event) => {
    if (root.value!.contains(event.target as Node)) return;
    held = null;
    show("hold");
  }, { capture: true });

  return {
    pointerover: hover,
    pointermove: hover,
    pointerleave() {
      over = null;
      show("pointer");
    },
    pointerup(event: PointerEvent) {
      if (event.pointerType !== "touch") return;
      held = under(event, true);
      show("hold");
    },
    focusin(event: FocusEvent) {
      const chip = chipOf(event.target);
      // Focused by the click of the pointer already on it: it is let go when the pointer leaves.
      if (chip && same(chip, over)) return;
      // Off a chip: a redraw took a focused chip away. A tapped text key is kept, as its tap focuses the text.
      if (!chip && keyAt) return;
      held = chip;
      show("hold");
    },
    focusout(event: FocusEvent) {
      if (!same(held, chipOf(event.target))) return;
      held = null;
      show("hold");
    },
    // On the way down, before the browser or CodeMirror extends the selection to the key.
    mousedownCapture(event: MouseEvent) {
      if (shifted(event)) event.preventDefault();
    },
    clickCapture(event: MouseEvent) {
      const pointed = activated(event) ?? shifted(event);
      if (!pointed) return;
      event.preventDefault();
      event.stopPropagation();
      host.open(pointed);
    },
    keydown(event: KeyboardEvent) {
      if (event.key !== "Enter" || event.ctrlKey || event.metaKey || event.altKey || !host.active) return;
      const pointed = chipOf(event.target);
      if (!pointed) return;
      event.preventDefault();
      if (!event.repeat) host.open(pointed);
    },
  };
}
