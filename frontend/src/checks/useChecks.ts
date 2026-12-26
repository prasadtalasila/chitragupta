import { computed, onScopeDispose, ref, watch } from "vue";
import { useRoute } from "vue-router";

import type { CheckResult, OtherReport } from "@/api/generated/review/results";
import { writeProblem } from "@/api/problems";
import { getResults } from "@/api/results";
import { focusOf } from "@/document/focus";

import { checkOf } from "./questions";

// The draft's checks and the open one's findings. `alone`: one check at a time in place of the list, so none opens by itself.
export function useChecks(draft: string, alone: () => boolean) {
  const route = useRoute();
  const checks = ref<CheckResult[] | null>(null);
  // Kept with the check they are of: another's never show under its name.
  const held = ref<CheckResult | null>(null);
  const others = ref<OtherReport[]>([]);
  const reading = ref(false);
  const unread = ref("");
  // Chosen once, so the page stays on it when a run gives an earlier check its first result.
  const first = ref<string | null>(null);
  let asked = 0;

  const named = computed(() => checks.value?.find((each) => each.aid === route.query.check)?.aid ?? null);
  // A report no check makes, which the address may name too.
  const other = computed(() => others.value.find((each) => each.kind === route.query.check) ?? null);
  const aid = computed(() => named.value ?? (alone() || other.value ? null : first.value));
  // The paper a link asks about, unless the check it names is not one of this draft's.
  const only = computed(() => (route.query.check !== undefined && named.value === null && other.value === null ? undefined : focusOf(route.query)?.key));
  const open = computed(() => checks.value?.find((each) => each.aid === aid.value) ?? null);
  const mine = computed(() => (held.value?.aid === aid.value ? held.value : null));
  const findings = computed(() => mine.value?.findings ?? null);
  const authors = computed(() => mine.value?.authors ?? null);

  // An answer newer than any still on its way, which is then dropped.
  function show(wanted: string | null, answer: readonly CheckResult[]): void {
    asked += 1;
    const found = answer.filter((each) => checkOf(each.aid));
    if (wanted !== null) held.value = found.find((each) => each.aid === wanted)!;
    first.value ??= (found.find((each) => each.said !== null) ?? found[0]!).aid;
    checks.value = found;
    unread.value = "";
    reading.value = false;
  }

  async function read(): Promise<void> {
    const mine = ++asked;
    const wanted = aid.value;
    reading.value = true;
    try {
      const found = await getResults(draft, wanted);
      if (mine !== asked) return;
      others.value = found.others;
      show(wanted, found.checks);
    } catch (error) {
      if (mine !== asked) return;
      unread.value = writeProblem(error);
      reading.value = false;
    }
  }

  // What a run read as it ended. The open check may be another by now, whose findings are not in it.
  function take(ran: string, answer: readonly CheckResult[]): void {
    const kept = findings.value !== null;
    show(ran === aid.value ? ran : null, answer);
    if (ran !== aid.value && !kept) void read();
  }

  watch(aid, (now) => {
    if (now !== null) void read();
  });
  onScopeDispose(() => (asked = Infinity));

  return { checks, others, other, only, aid, open, findings, authors, reading, unread, read, take };
}
