<script setup lang="ts">
import type { DossierEntry } from "@/api/generated/draft/dossier/list";
import { Button } from "@/components/ui/button";

import { ageOf } from "./age";
import { genreLabel } from "./genres";

defineProps<{ entry: DossierEntry & { draft: string } }>();
const emit = defineEmits<{ continue: [draft: string] }>();
</script>

<template>
  <li class="flex items-center gap-2 border-b py-2 last:border-b-0">
    <div class="flex min-w-0 flex-1 flex-col">
      <span class="truncate font-medium">{{ entry.name }}</span>
      <span class="text-muted-foreground text-xs">{{ genreLabel(entry.genre) }} · edited {{ ageOf(entry.modified) }}</span>
    </div>
    <Button variant="outline" size="sm" :aria-label="`Continue ${entry.draft}: let the agent write it`" @click="emit('continue', entry.draft)">
      Continue
    </Button>
  </li>
</template>
