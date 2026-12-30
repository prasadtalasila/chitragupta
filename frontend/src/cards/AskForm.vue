<script setup lang="ts">
import { computed } from "vue";

import { Button } from "@/components/ui/button";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";

// A button beside Save that opens a form filling the agent's box. `name`: its parts' data attributes. `dirty`: the
// button is off, since the agent reads the saved file, and `said` is the id of the line that says so. `adds`: what the
// button that fills the box says. `busy`: what it asked for is under way, so the form can be neither closed nor cancelled.
const props = defineProps<{ name: string; label: string; title: string; dirty: boolean; said: string; ready: boolean; adds?: string; busy?: boolean }>();
const open = defineModel<boolean>("open", { required: true });
defineEmits<{ add: [] }>();
const named = computed(() => (part: string) => ({ [`data-${props.name}${part}`]: "" }));
</script>

<template>
  <Button v-if="dirty" size="sm" variant="outline" disabled :aria-describedby="said" v-bind="named('')">{{ label }}</Button>
  <Popover v-else :open="open" @update:open="busy || (open = $event)">
    <PopoverTrigger as-child><Button size="sm" variant="outline" v-bind="named('')">{{ label }}</Button></PopoverTrigger>
    <PopoverContent align="start" :collision-padding="16" :aria-label="title" class="w-[min(24rem,calc(100vw-2rem))] p-3 text-sm" v-bind="named('-form')">
      <form class="flex flex-col gap-3" @submit.prevent="ready && $emit('add')">
        <p class="font-semibold">{{ title }}</p>
        <slot />
        <div class="flex items-center gap-2">
          <slot name="action"><Button type="submit" size="sm" :disabled="!ready" v-bind="named('-add')">{{ adds ?? "Add to prompt" }}</Button></slot>
          <Button type="button" size="sm" variant="outline" :disabled="busy" @click="open = false">Cancel</Button>
        </div>
      </form>
    </PopoverContent>
  </Popover>
</template>
