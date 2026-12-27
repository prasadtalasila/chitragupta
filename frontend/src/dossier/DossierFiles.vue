<script setup lang="ts">
import { RouterLink } from "vue-router";

import type { DossierFileEntry } from "@/api/generated/api/dossier-files";
import { cn } from "@/lib/utils";
import { draftUrl } from "@/lib/draftUrls";
import { useLayoutStore } from "@/stores/layout";

import { DESCRIPTIONS } from "./descriptions";

defineProps<{ files: readonly DossierFileEntry[]; current: string | null; draftKey: string }>();
const emit = defineEmits<{ choose: [name: string] }>();
const layout = useLayoutStore();
</script>

<template>
  <nav aria-label="Dossier files" class="flex h-full min-h-0 flex-col gap-2">
    <ul class="flex flex-col gap-0.5">
      <li v-for="file in files" :key="file.name">
        <button
          type="button"
          :data-dossier-file="file.name"
          :aria-current="file.name === current || undefined"
          :class="cn('group hover:bg-accent aria-[current]:bg-accent flex w-full flex-col items-start rounded-sm px-2 py-1 text-start', layout.tier === 'narrow' && 'min-h-11 justify-center')"
          @click="emit('choose', file.name)"
        >
          <span class="font-mono text-xs font-medium">{{ file.name }}</span>
          <span class="text-muted-foreground group-hover:text-accent-foreground group-aria-[current]:text-accent-foreground text-xs">{{ DESCRIPTIONS[file.name] }}{{ file.editable ? "" : " · read only" }}</span>
        </button>
      </li>
    </ul>
    <RouterLink data-open-draft :to="draftUrl(draftKey)" class="mt-auto self-start rounded-md border px-2 py-1 text-xs underline-offset-2 hover:underline">Open the draft ▸</RouterLink>
  </nav>
</template>
