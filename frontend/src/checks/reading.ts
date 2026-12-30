import { computed, onScopeDispose, ref, watch } from "vue";

import type { ReaderPayload } from "@/api/generated/review/reader";
import type { CheckFinding, CheckResult } from "@/api/generated/review/results";
import { getReading } from "@/api/reader";
import { STALE } from "@/cards/reader/labels";
import { WAITED } from "@/cards/reader/reads";
import { patiently } from "@/cards/sources/runs";
import { Flights } from "@/stores/flights";
import { useProfileStore } from "@/stores/profile";

export const CHANGED = "the draft, a card or an earlier chapter changed since";

// What the reader's own report says beside its result: which cards were read, whose finding is whose, and what changed.
// With no report, or while it cannot be read, the page says only what the result does.
export function useReading(draft: string, result: () => CheckResult | null) {
  const profile = useProfileStore();
  const payload = ref<ReaderPayload | null>(null);
  const flights = new Flights();
  let over = false;

  // Each read of the results brings a new one: a card changed since leaves the report's file as it was.
  watch(
    result,
    (now) => {
      if (!now?.files.json) return void (payload.value = null);
      if (!profile.cards) void profile.load();
      // The server turns away a second read of the same report while one runs, so they follow each other.
      void flights.ask(draft, async () => void (payload.value = await patiently(() => getReading(draft), () => !over, WAITED).catch(() => null)));
    },
    { immediate: true },
  );
  onScopeDispose(() => (over = true));

  const states = computed(() => payload.value?.states ?? []);
  const old = computed(() => {
    const known = states.value.flatMap(({ card, why }) => (why ? [`Out of date for ${profile.labelOf(card)}: ${STALE[why]}.`] : []));
    return known.length ? known : [`Out of date: ${CHANGED} it was read.`];
  });

  // Two readers may find the one error, which is one finding.
  function named(finding: CheckFinding): CheckFinding {
    const cards = states.value.length > 1 ? payload.value!.findings.filter((one) => one.id === finding.id).map((one) => profile.labelOf(one.card)) : [];
    return cards.length ? { ...finding, note: [cards.join(", "), ...(finding.note ? [finding.note] : [])].join(": ") } : finding;
  }

  return { states, old, named };
}
