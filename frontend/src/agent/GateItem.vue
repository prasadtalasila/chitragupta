<script setup lang="ts">
import DraftName from "@/drafts/DraftName.vue";
import { computed } from "vue";

import type { GateEvent } from "@/api/generated/webapp/agent-event";
import { Button } from "@/components/ui/button";
import { useFillPrompt } from "@/composables/useFillPrompt";

import { gateReport } from "./report";

const props = defineProps<{ gate: GateEvent }>();

const fill = useFillPrompt();
const failed = computed(() => props.gate.files.filter((file) => !file.ok));
</script>

<template>
  <p v-if="gate.ok" class="text-muted-foreground text-xs">
    The citation check passed on <DraftName :draft="gate.draft" />.
  </p>
  <details v-else open class="rounded-md border-2 border-dashed p-2">
    <summary class="cursor-pointer font-semibold">
      The citation check failed on <DraftName :draft="gate.draft" />
    </summary>
    <p v-if="gate.problem" class="mt-2 whitespace-pre-wrap">{{ gate.problem }}</p>
    <div v-for="file in failed" :key="file.path" class="mt-2">
      <p class="font-mono text-xs break-all">{{ file.path }}</p>
      <p v-if="file.outside" class="text-xs">{{ file.outside }}</p>
      <ul v-if="file.unknown.length" :aria-label="`Citekeys that are not parsed papers in your corpus, in ${file.path}`" class="ms-4 list-disc text-xs">
        <li v-for="key in file.unknown" :key="`${key.line} ${key.citekey}`">
          Line {{ key.line }}: <code class="break-all">{{ key.citekey }}</code><template v-if="key.status"> ({{ key.status }})</template>
        </li>
      </ul>
    </div>
    <ul v-if="gate.notes.length" class="text-muted-foreground mt-2 text-xs">
      <li v-for="note in gate.notes" :key="note">{{ note }}</li>
    </ul>
    <Button type="button" variant="outline" size="sm" class="mt-2" @click="fill(gateReport(gate), 'Citation report added to the prompt')">
      Send to the agent
    </Button>
  </details>
</template>
