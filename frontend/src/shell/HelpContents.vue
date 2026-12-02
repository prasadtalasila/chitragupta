<script setup lang="ts">
import { useHelp } from "@/composables/useHelp";
import type { HelpEntry } from "@/help/contents";

defineProps<{ entries: readonly HelpEntry[] }>();
const help = useHelp();
</script>

<template>
  <ul class="ms-4 list-disc space-y-1">
    <li v-for="(entry, index) in entries" :key="index">
      <a
        v-if="'slug' in entry"
        class="underline"
        :href="`#/?help=${entry.slug}`"
        @click.prevent="help.show(entry.slug)"
      >{{ entry.title }}</a>
      <template v-else>
        <span class="font-semibold">{{ entry.title }}</span>
        <HelpContents :entries="entry.children" />
      </template>
    </li>
  </ul>
</template>
