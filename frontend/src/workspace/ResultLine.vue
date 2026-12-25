<script setup lang="ts">
import { computed } from "vue";

import type { GateFile } from "@/api/generated/draft/gate";
import { Button } from "@/components/ui/button";
import { useLayoutStore } from "@/stores/layout";
import type { Outcome } from "@/stores/outcome";

const SIGNS = {
  ok: { sign: "✓", said: "Done: " },
  failed: { sign: "✕", said: "Failed: " },
  refused: { sign: "✕", said: "Refused: " },
} as const;

// `gate`: the steps' own check of the draft, said when nothing has run and citations are missing.
const props = defineProps<{ outcome: Outcome | null; gate: GateFile | null }>();
const emit = defineEmits<{ show: []; command: [] }>();
const layout = useLayoutStore();
const narrow = computed(() => layout.tier === "narrow");
const found = computed(() => props.outcome ?? (props.gate && !props.gate.ok ? { state: "failed" as const, text: props.gate.said, unknown: props.gate.unknown, time: null, entry: null } : null));
</script>

<template>
  <div data-result-line :data-state="found?.state" :class="found ? 'flex min-w-0 shrink-0 items-center gap-2 rounded-md border px-3 py-1 text-sm' : 'sr-only'">
    <!-- Positioned, so the hidden words after a cut-off sentence are cut off with it and never widen the page. -->
    <p role="status" :class="['relative min-w-0 flex-1', narrow ? 'truncate' : 'wrap-anywhere']">
      <template v-if="found">
        <span aria-hidden="true" :class="['me-2 font-semibold', found.state === 'ok' ? 'text-kept-foreground' : 'text-destructive']">{{ SIGNS[found.state].sign }}</span>
        <span class="sr-only">{{ SIGNS[found.state].said }}</span>{{ found.text }}
        <time v-if="found.time !== null" :class="narrow ? 'sr-only' : 'text-muted-foreground ms-2 text-xs'" :datetime="new Date(found.time).toISOString()">{{ new Date(found.time).toLocaleTimeString() }}</time>
      </template>
    </p>
    <template v-if="found">
      <Button v-if="found.unknown.length" size="sm" variant="outline" data-show-unknown @click="emit('show')">Show it</Button>
      <Button v-if="found.entry !== null && !narrow" size="sm" variant="ghost" data-result-command @click="emit('command')">Command</Button>
    </template>
  </div>
</template>
