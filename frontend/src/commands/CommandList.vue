<script setup lang="ts">
import { RouterLink } from "vue-router";

import { keyOf, nameOf, useCommandsStore } from "@/stores/commands";

defineProps<{ current: string | null }>();
const emit = defineEmits<{ chosen: [] }>();
const commands = useCommandsStore();
</script>

<template>
  <nav aria-label="Commands" data-command-list class="flex flex-col gap-4">
    <section v-for="layer in commands.layers" :key="layer.name" :aria-labelledby="`commands-layer-${layer.name}`">
      <h3 :id="`commands-layer-${layer.name}`" class="text-muted-foreground mb-1 text-xs font-semibold uppercase">{{ layer.title }}</h3>
      <ul class="flex flex-col">
        <li v-for="view in layer.views" :key="view.path">
          <RouterLink
            :to="commands.linkTo(view)"
            :aria-current="keyOf(view) === current ? 'page' : undefined"
            class="hover:bg-accent aria-[current=page]:bg-accent block rounded-md px-2 py-1 font-mono text-xs"
            @click="emit('chosen')"
          >{{ nameOf(view) }}</RouterLink>
        </li>
      </ul>
    </section>
  </nav>
</template>
