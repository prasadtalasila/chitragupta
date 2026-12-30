import { computed, reactive, watch } from "vue";

import { Refusal } from "@/api/client";
import type { ReaderPayload, ReaderState } from "@/api/generated/review/reader";
import { writeProblem } from "@/api/problems";
import { getReading } from "@/api/reader";
import { patiently } from "@/cards/sources/runs";
import type { SourcesSource } from "@/cards/sources/shared";
import { Flights } from "@/stores/flights";
import { useProfileStore } from "@/stores/profile";

export type ReaderSource = Omit<SourcesSource, "outdated" | "eager" | "claim" | "claimed">;
type Finding = ReaderPayload["findings"][number];

export const READER_NAME = "Reader";
export const WAITED = "Another command is still reading this draft's reader report; the cards update when you save again.";
// Two readers may find the one error, which is one id.
export const keyOf = (finding: Finding) => `${finding.card}:${finding.id}`;

const noReport = (error: unknown) => error instanceof Refusal && error.refusal?.reason === "not_found";
export const newestFirst = (one: ReaderState, other: ReaderState) => (other.latest ?? "").localeCompare(one.latest ?? "");

// The draft's report, and the one card of those read whose findings are shown.
export function readerReads(draft: string, views: ReadonlySet<ReaderSource>) {
  const [profile, flights] = [useProfileStore(), new Flights()];
  // `known`: whether there is a report has been answered.
  const state = reactive({ payload: null as ReaderPayload | null, known: false, unread: null as string | null, picked: null as string | null });
  // Moves with each ask: a read begun before the last one may be older than an answer given since, and is not shown.
  let asked = 0;
  // The time of the newest reading there was; null before the first report.
  let newest: string | null = null;

  const states = computed(() => [...(state.payload?.states ?? [])].sort(newestFirst));
  const now = computed(() => states.value.find((one) => one.card === state.picked) ?? states.value[0] ?? null);
  const parts = computed(() => state.payload!.parts.filter((one) => one.card === now.value?.card));
  const findings = computed(() => (state.payload?.findings ?? []).filter((one) => one.card === now.value?.card && !state.payload!.gone.includes(one.id)));

  function place(view: ReaderSource): void {
    const same = state.payload?.fingerprint === view.expect;
    view.editor?.track(READER_NAME, findings.value.map((one) => ({ id: keyOf(one), line: one.line, span: same ? one.span : null })));
  }
  // At once: a row is asked about only when its view knows its place.
  watch(findings, () => views.forEach(place), { flush: "sync" });

  // A card picked stays while the report holds the same readings: one newer than all of them is shown in its place.
  function take(found: ReaderPayload): void {
    const latest = found.states.reduce((last, { latest: one }) => (one !== null && one > last ? one : last), newest ?? "");
    if (newest !== null && latest !== newest) state.picked = null;
    newest = latest;
    Object.assign(state, { payload: found, known: true, unread: null });
  }

  const none = () => void Object.assign(state, { payload: null, known: true, unread: null });

  async function read(): Promise<void> {
    const mine = asked;
    const wanted = () => mine === asked;
    try {
      const found = await patiently(() => getReading(draft), wanted, WAITED);
      if (!wanted()) return;
      if (found) take(found);
      else none();
    } catch (error) {
      if (!wanted()) return;
      if (noReport(error)) none();
      else state.unread = writeProblem(error);
    }
    if (state.payload && !profile.cards) void profile.load();
  }

  function load(): Promise<void> {
    asked += 1;
    return flights.ask(draft, read);
  }

  function join(view: ReaderSource): void {
    if (state.payload) place(view);
    if (state.payload ? state.payload.fingerprint !== view.expect : !asked) void load();
  }

  const end = () => void (asked = Infinity);
  return { state, states, now, parts, findings, load, join, end };
}

export type ReaderReads = ReturnType<typeof readerReads>;
