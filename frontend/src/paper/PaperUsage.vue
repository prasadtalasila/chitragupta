<script setup lang="ts">
import { ref, watch } from "vue";
import { RouterLink } from "vue-router";

import { Refusal } from "@/api/client";
import { getUsage, USAGE_LIMIT, type Usage } from "@/api/paper";
import { writeProblem } from "@/api/problems";
import { draftUrl } from "@/lib/draftUrls";

import { plural } from "./labels";

const props = defineProps<{ citekey: string }>();
const usage = ref<Usage | null>(null);
const problem = ref<string | null>(null);
let asked = 0;
const NONE: Usage = { verb: "draft dossier discover", command: "", version: "", view: "paper", group_by: "paper", filters: { paper: null, title: null, draft: null, topic: null, verdict: null, query: null, group_by: "paper" }, summary: { drafts: 0, papers: 0, kept: 0, rejected: 0, cited: 0, citations: 0 }, rows: [], gaps: [], drafts_read: 0, truncated: false, total: 0, notes: [] };

async function load(citekey: string): Promise<void> {
  const mine = ++asked;
  usage.value = null;
  problem.value = null;
  try {
    const found = await getUsage(citekey);
    if (mine === asked) usage.value = found;
  } catch (error) {
    if (mine !== asked) return;
    if (error instanceof Refusal && error.refusal?.reason === "not_found") usage.value = { ...NONE };
    else problem.value = writeProblem(error);
  }
}

watch(() => props.citekey, (citekey) => void load(citekey), { immediate: true });
</script>

<template>
  <div class="flex min-h-0 flex-1 flex-col gap-2 overflow-y-auto text-sm" data-usage :aria-busy="(usage === null && problem === null) || undefined">
    <p v-if="problem" role="status" class="text-muted-foreground">{{ problem }}</p>
    <p v-else-if="usage === null" class="text-muted-foreground">Loading usage…</p>
    <template v-else>
      <p v-if="usage.gaps.length" role="status" class="text-muted-foreground">
        {{ plural(usage.gaps.length, "dossier block") }} could not be read
      </p>
      <p v-if="usage.rows.length === 0" class="text-muted-foreground">Not used in any draft</p>
      <ul v-else class="flex flex-col gap-3" aria-label="Drafts that use this paper">
        <li v-for="(row, index) in usage.rows" :key="index" data-usage-row class="flex flex-col gap-1">
          <p class="font-medium break-words">
            <RouterLink v-if="row.path" :to="draftUrl(row.draft)" class="underline">{{ row.draft }}</RouterLink>
            <template v-else>{{ row.draft }}</template>
            <span class="text-muted-foreground ms-2 font-normal">{{ row.verdicts.join(", ") }}</span>
          </p>
          <p v-for="(judgement, at) in row.judgements" :key="at" class="text-muted-foreground break-words">
            {{ judgement.verdict }}: {{ judgement.claim || judgement.reason || judgement.relevance }}
          </p>
          <p v-if="row.citations.length" class="text-muted-foreground text-xs break-words">
            Cited in {{ row.citations.map((citation) => citation.section).join("; ") }}
          </p>
        </li>
      </ul>
      <p v-if="usage.truncated" class="text-muted-foreground">Showing the first {{ USAGE_LIMIT }}; see all in Usage</p>
      <RouterLink to="/corpus/usage" class="self-start underline">Usage</RouterLink>
    </template>
  </div>
</template>
