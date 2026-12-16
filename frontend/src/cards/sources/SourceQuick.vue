<script setup lang="ts">
import { inject } from "vue";

import { Button } from "@/components/ui/button";

import { type SourceRow, SOURCES } from "./context";

defineProps<{ row: SourceRow }>();
const sources = inject(SOURCES)!;
</script>

<template>
  <Button v-if="row.state === 'accepted'" size="xs" variant="outline" :disabled="sources.busy" @click="sources.unaccept(row.card.accepted_ids)">Un-accept</Button>
  <Button v-else size="xs" variant="outline" :disabled="row.state === 'edited'" @click="sources.seeSource(row.card)">See source</Button>
</template>
