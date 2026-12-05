<script setup lang="ts">
import { reactive } from "vue";

import type { AgendaEntry } from "@/api/generated/draft/dossier/status";
import { writeProblem } from "@/api/problems";
import ActionButton from "@/actions/ActionButton.vue";
import { action } from "@/actions/actions";
import { confirmThen } from "@/authored/confirm";

const props = defineProps<{ agenda: AgendaEntry | null; draft: string }>();
const emit = defineEmits<{ accepted: [] }>();
// What each finding's last Accept said, by its id.
const said = reactive<Record<string, string>>({});

// One finding per click, through its confirmation: the person accepts it, never the page.
async function accept(id: string): Promise<void> {
  try {
    const result = await confirmThen("/api/review/agenda/accept", { draft: props.draft, accept: [id] }, { action: "Accept finding" });
    if (result === null) return;
    said[id] = "Accepted.";
    emit("accepted");
  } catch (error) {
    said[id] = writeProblem(error);
  }
}
</script>

<template>
  <p v-if="!agenda">No agenda filed for this draft.</p>
  <ul v-else class="flex flex-col gap-3 text-sm">
    <li v-for="item in agenda.items" :key="item.id" class="flex flex-col gap-1 border-b pb-2">
      <p>{{ item.summary }}</p>
      <p class="text-muted-foreground text-xs">{{ item.class }}<template v-if="item.section"> · {{ item.section }}</template><template v-if="item.citekey"> · {{ item.citekey }}</template></p>
      <ActionButton :action="action('accept-finding')" :label="`Accept finding: ${item.summary}`" class="self-start" @run="accept(item.id)" />
      <p v-if="said[item.id]" role="status" class="text-xs">{{ said[item.id] }}</p>
    </li>
  </ul>
</template>
