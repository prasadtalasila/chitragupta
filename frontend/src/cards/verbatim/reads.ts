import { Refusal } from "@/api/client";
import type { VerbatimCard, VerbatimCardsPayload } from "@/api/generated/review/verbatim-cards";
import { writeProblem } from "@/api/problems";
import { busy, full, later, TRIES } from "@/cards/sources/runs";
import type { SourcesSource } from "@/cards/sources/shared";

import { useVerbatimRuns, WAITED } from "./runs";

// One view of the draft's Verbatim cards, as Sources has them; `outdated` is Sources' to tell, and nothing here is
// started by a view coming into sight.
export type VerbatimSource = Omit<SourcesSource, "outdated" | "eager">;

// The same words twice in one section share an id: one row per id and start.
export const keyOf = (card: VerbatimCard) => `${card.id}:${card.line}:${card.span.from_col}`;
export const VERBATIM_NAME = "Verbatim";

export const UNSETTLED = "The cards are still being read; nothing was accepted. Accept again when they settle.";
// An accept looks for its passage in at most this many reads, each overtaken by the next.
const OVERTAKEN = 10;

// What the reads fill in of a draft's shared state.
interface Read {
  payload: VerbatimCardsPayload | null;
  unread: string | null;
  trouble: string | null;
}

function place(view: VerbatimSource, found: VerbatimCardsPayload): void {
  if (!view.editor) return;
  const same = found.fingerprint === view.expect;
  view.editor.track(VERBATIM_NAME, found.cards.map((card) => ({ id: keyOf(card), line: card.line, span: same ? card.span : null })));
}

export function verbatimReads(draft: string, views: ReadonlySet<VerbatimSource>, state: Read) {
  const runs = useVerbatimRuns();
  let asked = 0;
  // The text the running read is of, by fingerprint; empty for a read of whatever the file holds, null for none.
  let reading: string | null = null;
  let latest: Promise<VerbatimCardsPayload | null>;

  // Another page's read of the same draft, or this one's from before a reload, is refused beside: asked again until
  // it answers. So is one the full queue of slow commands refused.
  async function read(mine: number): Promise<VerbatimCardsPayload | null> {
    for (let tries = 0; mine === asked; tries++) {
      try {
        return await runs.read(draft, () => mine === asked);
      } catch (error) {
        if (!busy(error) && (!full(error) || tries >= TRIES)) throw error;
        if (tries >= TRIES) throw new Refusal("conflict", "", { reason: "conflict", message: WAITED, exit_code: 1 });
      }
      await later();
    }
    return null;
  }

  // Null when the read failed, which `unread` says, or a later one overtook it.
  function load(text = ""): Promise<VerbatimCardsPayload | null> {
    return (latest = loaded(text));
  }

  async function loaded(text: string): Promise<VerbatimCardsPayload | null> {
    const mine = ++asked;
    reading = text;
    state.unread = null;
    try {
      const found = await read(mine);
      if (!found || mine !== asked) return null;
      views.forEach((view) => place(view, found));
      state.payload = found;
      if (found.scan_running && !runs.running[draft]) void runs.following(draft);
      return found;
    } catch (error) {
      if (mine === asked) {
        state.unread = writeProblem(error);
        // Cards of text a view no longer shows are not kept.
        if ([...views].some((view) => view.expect !== state.payload?.fingerprint)) state.payload = null;
      }
      return null;
    } finally {
      if (mine === asked) reading = null;
    }
  }

  function join(view: VerbatimSource): void {
    const found = state.payload;
    if (!found) {
      if (reading === null) void load(view.expect);
      return;
    }
    place(view, found);
    if (found.fingerprint !== view.expect) reread(view.expect);
  }

  // A save is told by the view that made it and by the one that shows it: one read serves both.
  function reread(text: string): void {
    if (reading !== text) void load(text);
  }

  // The newest read's answer, whichever read that is by then: a save, a change on disk or a run that ended each start
  // one, and the re-file just before an accept is itself such a change. Null when it failed, which `unread` says.
  async function newest(): Promise<VerbatimCardsPayload | null> {
    for (let read = 0; read < OVERTAKEN; read++) {
      const mine = latest;
      const found = await mine;
      if (mine === latest) return found;
    }
    state.trouble = UNSETTLED;
    return null;
  }

  const end = () => void asked++;
  return { load, newest, join, reread, end };
}
