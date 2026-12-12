<script setup lang="ts">
import type { ShowPayload } from "@/api/generated/draft/tokens/show";
import type { TokensLoad } from "@/stores/tokens";

import { recorded } from "./format";

defineProps<{ load: TokensLoad | undefined }>();
defineSlots<{ default(props: { payload: ShowPayload }): unknown }>();
</script>

<template>
  <p v-if="load?.problem" role="status" data-tokens-problem class="text-muted-foreground text-sm">{{ load.problem }}</p>
  <p v-else-if="load?.state === 'offline'" role="status" class="text-muted-foreground text-sm">The server is not answering.</p>
  <p v-else-if="!load?.payload" role="status" class="text-muted-foreground text-sm">Loading the token log…</p>
  <div v-else-if="!recorded(load.payload)" data-tokens-empty class="text-muted-foreground flex max-w-2xl flex-col gap-2 text-sm">
    <p>No token usage is recorded here yet.</p>
    <p>
      Every writing and revising skill records its session's tokens against the draft it worked on by running
      <code class="text-foreground">python -m chitragupta.draft tokens mark &lt;draft&gt; --skill &lt;name&gt;</code>
      as its last step; the end-of-turn hooks close each session.
    </p>
  </div>
  <slot v-else :payload="load.payload" />
</template>
