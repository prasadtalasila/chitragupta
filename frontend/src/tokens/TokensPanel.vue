<script setup lang="ts">
import { computed } from "vue";

import { Card } from "@/components/ui/card";
import { tokensKey, useTokensStore } from "@/stores/tokens";

import { compact, ended, full, harnessName, INCLUDES_EARLIER, plural, share, SUBAGENTS_UNKNOWN, total } from "./format";
import TokensState from "./TokensState.vue";

const props = defineProps<{ draft: string }>();
const tokens = useTokensStore();
const load = computed(() => tokens.answers[tokensKey("session", props.draft)]);
</script>

<template>
  <TokensState :load="load">
    <template #default="{ payload }">
      <div data-tokens-panel class="flex flex-col gap-4 overflow-y-auto text-sm">
        <div class="grid gap-3 sm:grid-cols-3">
          <Card data-tokens-tile class="gap-1 px-4 py-4">
            <p class="text-3xl font-semibold tabular-nums">{{ total(payload.summary, compact) }}</p>
            <p class="text-muted-foreground">tokens spent on this draft</p>
          </Card>
          <Card data-tokens-tile class="gap-1 px-4 py-4">
            <p class="text-3xl font-semibold tabular-nums">{{ payload.summary.sessions }}</p>
            <p class="text-muted-foreground">{{ payload.summary.sessions === 1 ? "session" : "sessions" }} · {{ plural(payload.summary.harnesses, "harness", "harnesses") }}</p>
          </Card>
          <Card data-tokens-tile class="gap-1 px-4 py-4">
            <p class="text-3xl font-semibold tabular-nums">{{ compact(payload.summary.output) }}</p>
            <p class="text-muted-foreground">output tokens<template v-if="share(payload.summary)"> ({{ share(payload.summary) }})</template></p>
          </Card>
        </div>
        <Card class="gap-3 px-4 py-4">
          <h3 class="font-semibold">Sessions that worked on this draft</h3>
          <div class="overflow-x-auto">
            <table data-tokens-sessions class="w-full text-sm [&_td]:px-2 [&_td]:py-1.5 [&_th]:px-2 [&_th]:py-1">
              <thead class="text-muted-foreground border-b text-xs">
                <tr>
                  <th scope="col" class="text-start">Session ended</th>
                  <th scope="col" class="text-start">Harness</th>
                  <th scope="col" class="text-start">Model</th>
                  <th scope="col" class="text-start">Effort</th>
                  <th scope="col" class="text-start">Skill</th>
                  <th scope="col" class="text-end">Input</th>
                  <th scope="col" class="text-end">Output</th>
                  <th scope="col" class="text-end">Total</th>
                  <th scope="col"><span class="sr-only">Note</span></th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="row in payload.rows" :key="row.key" data-tokens-session class="border-b last:border-b-0">
                  <td class="whitespace-nowrap tabular-nums">{{ ended(row.ended) }}</td>
                  <td class="whitespace-nowrap">{{ harnessName(row.harness) }}</td>
                  <td class="whitespace-nowrap">{{ row.model ?? "" }}</td>
                  <td class="whitespace-nowrap">{{ row.effort ?? "not recorded" }}</td>
                  <td class="whitespace-nowrap">{{ row.skills.join(", ") }}</td>
                  <td class="text-end tabular-nums">{{ full(row.input) }}</td>
                  <td class="text-end tabular-nums">{{ full(row.output) }}</td>
                  <td class="text-end font-semibold whitespace-nowrap tabular-nums">{{ total(row, full) }}</td>
                  <td class="text-muted-foreground text-xs">{{ row.lower_bound ? "last call or two missing" : "" }}</td>
                </tr>
              </tbody>
            </table>
          </div>
          <p class="text-muted-foreground text-xs">
            Same answer as <code>chitragupta draft tokens show --draft {{ draft }} --by session</code>.
            ≥ means a figure misses its last call or two: no end-of-turn record closed the session, or a subagent's figure ends at its mark.
            Input = fresh + cache read + cache write.
            <template v-if="payload.summary.includes_earlier"><br /><span data-tokens-earlier>{{ INCLUDES_EARLIER }}</span></template>
            <template v-if="payload.summary.subagents_unknown"><br /><span data-tokens-subagents>{{ SUBAGENTS_UNKNOWN }}</span></template>
          </p>
        </Card>
      </div>
    </template>
  </TokensState>
</template>
