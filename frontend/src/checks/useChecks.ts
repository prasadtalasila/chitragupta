import { computed, onScopeDispose, ref, watch } from "vue";
import { useRoute } from "vue-router";

import type { CheckFinding, CheckResult } from "@/api/generated/review/results";
import { writeProblem } from "@/api/problems";
import { getResults } from "@/api/results";

import { checkOf } from "./questions";

// The draft's checks and the open one's findings. `alone`: one check at a time in place of the list, so none opens by itself.
export function useChecks(draft: string, alone: () => boolean) {
  const route = useRoute();
  const checks = ref<CheckResult[] | null>(null);
  // Kept with the check they are of: another's never show under its name.
  const held = ref<{ aid: string; findings: CheckFinding[] } | null>(null);
  const reading = ref(false);
  const unread = ref("");
  // Chosen once, so the page stays on it when a run gives an earlier check its first result.
  const first = ref<string | null>(null);
  let asked = 0;

  const named = computed(() => checks.value?.find((each) => each.aid === route.query.check)?.aid ?? null);
  const aid = computed(() => named.value ?? (alone() ? null : first.value));
  const open = computed(() => checks.value?.find((each) => each.aid === aid.value) ?? null);
  const findings = computed(() => (held.value?.aid === aid.value ? held.value!.findings : null));

  // An answer newer than any still on its way, which is then dropped.
  function show(wanted: string | null, answer: readonly CheckResult[]): void {
    asked += 1;
    const found = answer.filter((each) => checkOf(each.aid));
    if (wanted !== null) held.value = { aid: wanted, findings: found.find((each) => each.aid === wanted)!.findings };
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
      if (mine === asked) show(wanted, found.checks);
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

  return { checks, aid, open, findings, reading, unread, read, take };
}
