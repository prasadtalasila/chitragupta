<script setup lang="ts">
import { inject } from "vue";

import { Button } from "@/components/ui/button";

import { VERBATIM, type VerbatimRow } from "./context";

defineProps<{ row: VerbatimRow }>();
const verbatim = inject(VERBATIM)!;
</script>

<template>
  <Button v-if="row.card.state === 'accepted'" size="xs" variant="outline" :disabled="verbatim.busy || row.edited" @click="verbatim.unaccept(row.card.accepted_ids)">Unaccept</Button>
  <Button v-else-if="row.card.quote && verbatim.quotes()" size="xs" variant="outline" :disabled="row.edited" @click="verbatim.quote(row.card)">Quote it</Button>
  <Button v-else size="xs" variant="outline" :disabled="row.edited" @click="verbatim.seeing = row.card">See source</Button>
  <p v-if="verbatim.says(row.card)" role="alert" class="text-destructive basis-full">{{ verbatim.says(row.card) }}</p>
</template>
