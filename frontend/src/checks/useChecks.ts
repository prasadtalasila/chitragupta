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
  const unread = ref("");
  // Chosen once, so the page stays on it when a run gives an earlier check its first result.
  const first = ref<string | null>(null);
  let asked = 0;

  const named = computed(() => checks.value?.find((each) => each.aid === route.query.check)?.aid ?? null);
  const aid = computed(() => named.value ?? (alone() ? null : first.value));
  const open = computed(() => checks.value?.find((each) => each.aid === aid.value) ?? null);
  const findings = computed(() => (held.value?.aid === aid.value ? held.value!.findings : null));

  async function read(): Promise<void> {
    const mine = ++asked;
    const wanted = aid.value;
    try {
      const found = (await getResults(draft, wanted)).checks.filter((each) => checkOf(each.aid));
      if (mine !== asked) return;
      if (wanted !== null) held.value = { aid: wanted, findings: found.find((each) => each.aid === wanted)!.findings };
      first.value ??= (found.find((each) => each.said !== null) ?? found[0]!).aid;
      checks.value = found;
      unread.value = "";
    } catch (error) {
      if (mine === asked) unread.value = writeProblem(error);
    }
  }

  watch(aid, (now) => {
    if (now !== null) void read();
  });
  onScopeDispose(() => (asked = Infinity));

  return { checks, aid, open, findings, unread, read };
}
