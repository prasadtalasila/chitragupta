<script setup lang="ts">
import { computed, onMounted, watch } from "vue";
import { RouterLink, useRoute, useRouter } from "vue-router";

import type { TokensRow } from "@/api/generated/draft/tokens/show";
import type { TokensBy } from "@/api/tokens";
import { Button } from "@/components/ui/button";
import { draftUrl } from "@/lib/draftUrls";
import { useLandingStore } from "@/stores/landing";
import { tokensKey, useTokensStore } from "@/stores/tokens";

import { compact, INCLUDES_EARLIER, SUBAGENTS_UNKNOWN, total } from "./format";
import TokensState from "./TokensState.vue";

const GROUPINGS: readonly { by: TokensBy; label: string }[] = [
  { by: "draft", label: "Draft" },
  { by: "skill", label: "Skill" },
  { by: "harness", label: "Harness" },
  { by: "session", label: "Session" },
];

const route = useRoute();
const router = useRouter();
const tokens = useTokensStore();
const landing = useLandingStore();
const by = computed<TokensBy>(() => GROUPINGS.find((found) => found.by === route.query.by)?.by ?? "draft");
const draft = computed(() => (typeof route.query.draft === "string" ? route.query.draft : ""));
const load = computed(() => tokens.answers[tokensKey(by.value, draft.value)]);
const choices = computed(() => tokens.answers[tokensKey("draft", "")]?.payload?.rows.map((row) => row.key) ?? []);
const heading = computed(() => GROUPINGS.find((found) => found.by === by.value)!.label);
const command = computed(() => `chitragupta draft tokens show --by ${by.value}${draft.value ? ` --draft ${draft.value}` : ""}`);

void tokens.ensure(by.value, draft.value);
watch([by, draft], ([nextBy, nextDraft]) => void tokens.refresh(nextBy, nextDraft));
onMounted(() => {
  void landing.ensure();
  if (!tokens.answers[tokensKey("draft", "")]) void tokens.refresh("draft");
});

function setQuery(changes: Record<string, string | undefined>): void {
  void router.replace({ path: route.path, query: { ...route.query, ...changes } });
}

// The token log names a draft by its path under the drafts folder; the dossier list holds the key its workspace opens by.
function linkOf(key: string, draftsDir: string): string | null {
  const found = landing.drafts.find((entry) => entry.draft === `${draftsDir}/${key}`);
  return found ? `${draftUrl(found.name)}?step=tokens` : null;
}

function width(row: TokensRow, all: TokensRow): string {
  return `${((row.total / all.total) * 100).toFixed(1)}%`;
}
</script>

<template>
  <div data-tokens-page class="flex flex-col gap-4 text-sm">
    <div class="flex flex-wrap items-center gap-x-6 gap-y-2">
      <div class="flex items-center gap-2">
        <span id="tokens-by" class="text-muted-foreground">Group by</span>
        <div role="group" aria-labelledby="tokens-by" data-tokens-by class="flex">
          <Button
            v-for="(found, at) in GROUPINGS"
            :key="found.by"
            size="sm"
            :variant="found.by === by ? 'default' : 'outline'"
            :aria-pressed="found.by === by"
            :class="[at > 0 && 'rounded-s-none border-s-0', at < GROUPINGS.length - 1 && 'rounded-e-none']"
            @click="setQuery({ by: found.by === 'draft' ? undefined : found.by })"
          >{{ found.label }}</Button>
        </div>
      </div>
      <label class="flex items-center gap-2">
        <span class="text-muted-foreground">Draft</span>
        <select
          data-tokens-draft
          :value="draft"
          class="border-input bg-background h-8 max-w-72 min-w-0 rounded-md border px-2 text-sm"
          @change="setQuery({ draft: ($event.target as HTMLSelectElement).value || undefined })"
        >
          <option value="">All drafts</option>
          <option v-for="key in choices" :key="key" :value="key">{{ key }}</option>
          <option v-if="draft && !choices.includes(draft)" :value="draft">{{ draft }}</option>
        </select>
      </label>
      <p v-if="load?.payload" data-tokens-lines class="text-muted-foreground ms-auto text-xs">
        {{ load.payload.log }} · {{ load.payload.lines.toLocaleString("en") }} {{ load.payload.lines === 1 ? "line" : "lines" }}<template v-if="load.payload.skipped_lines">, {{ load.payload.skipped_lines }} unreadable</template>
      </p>
    </div>
    <TokensState :load="load">
      <template #default="{ payload }">
        <div class="overflow-x-auto rounded-xl border px-4 py-3">
          <table data-tokens-table class="w-full text-sm [&_td]:px-2 [&_td]:py-1.5 [&_th]:px-2 [&_th]:py-1.5">
            <thead class="text-muted-foreground border-b text-xs">
              <tr>
                <th scope="col" class="text-start">{{ heading }}</th>
                <th scope="col" class="text-end">Sessions</th>
                <th scope="col" class="text-end">Input</th>
                <th scope="col" class="text-end">Output</th>
                <th scope="col" class="text-end">Total</th>
                <th scope="col" aria-label="Share of the total" class="w-1/4" />
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in [...payload.rows, ...(payload.unattributed ? [payload.unattributed] : [])]" :key="row.key" data-tokens-row class="border-b">
                <th scope="row" class="text-start font-normal break-all">
                  <em v-if="row === payload.unattributed">unattributed</em><template v-if="row === payload.unattributed"> (not tied to a draft)</template>
                  <RouterLink v-else-if="by === 'draft' && linkOf(row.key, payload.drafts_dir)" :to="linkOf(row.key, payload.drafts_dir)!" class="underline decoration-muted-foreground/50 underline-offset-2 hover:decoration-current">{{ row.key }}</RouterLink>
                  <template v-else>{{ row.key }}</template>
                </th>
                <td class="text-end tabular-nums">{{ row.sessions }}</td>
                <td class="text-end tabular-nums">{{ compact(row.input) }}</td>
                <td class="text-end tabular-nums">{{ compact(row.output) }}</td>
                <td class="text-end font-semibold whitespace-nowrap tabular-nums">{{ total(row, compact) }}</td>
                <td><div v-if="payload.summary.total" data-tokens-bar class="bg-primary/25 h-2 rounded-full" :style="{ width: width(row, payload.summary) }" /></td>
              </tr>
              <tr data-tokens-row class="font-semibold">
                <th scope="row" class="text-start">All</th>
                <td class="text-end tabular-nums">{{ payload.summary.sessions }}</td>
                <td class="text-end tabular-nums">{{ compact(payload.summary.input) }}</td>
                <td class="text-end tabular-nums">{{ compact(payload.summary.output) }}</td>
                <td class="text-end whitespace-nowrap tabular-nums">{{ total(payload.summary, compact) }}</td>
                <td />
              </tr>
            </tbody>
          </table>
        </div>
      </template>
    </TokensState>
    <p class="text-muted-foreground text-xs">
      Same answer as <code>{{ command }}</code>. ≥ means a figure misses its last call or two: no end-of-turn record closed the session, or a subagent's figure ends at its mark.
      Input = fresh + cache read + cache write.
      <template v-if="load?.payload?.summary.includes_earlier"><br /><span data-tokens-earlier>{{ INCLUDES_EARLIER }}</span></template>
      <template v-if="load?.payload?.summary.subagents_unknown"><br /><span data-tokens-subagents>{{ SUBAGENTS_UNKNOWN }}</span></template>
    </p>
  </div>
</template>
