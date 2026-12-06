<script setup lang="ts">
import DraftName from "@/drafts/DraftName.vue";
import type { RollbackEvent } from "@/api/generated/webapp/agent-event";
import { Button } from "@/components/ui/button";
import { useFillPrompt } from "@/composables/useFillPrompt";

import { rollbackNote } from "./report";

defineProps<{ rollback: RollbackEvent }>();

const fill = useFillPrompt();
</script>

<template>
  <div class="flex flex-col items-start gap-2 rounded-md border p-2">
    <p>
      You rolled <DraftName :draft="rollback.draft" /> back to
      <code class="break-all">{{ rollback.restored_from }}</code>. What it replaced is saved as
      <code class="break-all">{{ rollback.saved_as }}</code>.
    </p>
    <details>
      <summary class="cursor-pointer text-xs">Restored {{ rollback.restored.length }} {{ rollback.restored.length === 1 ? "file" : "files" }}</summary>
      <ul class="font-mono text-xs break-all">
        <li v-for="path in rollback.restored" :key="path">{{ path }}</li>
      </ul>
    </details>
    <template v-if="rollback.left.length">
      <p class="text-xs">Made since you bound it, and left as they are:</p>
      <ul class="font-mono text-xs break-all">
        <li v-for="path in rollback.left" :key="path">{{ path }}</li>
      </ul>
    </template>
    <p class="font-semibold">The agent has not been told.</p>
    <Button type="button" variant="outline" size="sm" @click="fill(rollbackNote(rollback), 'Note added to the prompt')">
      Tell the agent
    </Button>
  </div>
</template>
