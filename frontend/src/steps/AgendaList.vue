<script setup lang="ts">
import type { AgendaEntry } from "@/api/generated/draft/dossier/status";
import ActionButton from "@/actions/ActionButton.vue";
import { action } from "@/actions/actions";

defineProps<{ agenda: AgendaEntry | null }>();
</script>

<template>
  <p v-if="!agenda">No agenda filed for this draft.</p>
  <ul v-else class="flex flex-col gap-3 text-sm">
    <li v-for="item in agenda.items" :key="item.id" class="flex flex-col gap-1 border-b pb-2">
      <p>{{ item.summary }}</p>
      <p class="text-muted-foreground text-xs">{{ item.class }}<template v-if="item.section"> · {{ item.section }}</template><template v-if="item.citekey"> · {{ item.citekey }}</template></p>
      <ActionButton :action="action('accept-finding')" :label="`Accept finding: ${item.summary}`" class="self-start" />
    </li>
  </ul>
</template>
