<script setup lang="ts">
import { nextTick, ref } from "vue";

import { Button, type ButtonVariants } from "@/components/ui/button";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";

export interface Choice {
  id: string;
  label: string;
  help?: string;
}

defineOptions({ inheritAttrs: false });
// `busy`: the menu stays shut, and the button keeps the focus a disabled one would lose.
const props = defineProps<{ label: string; choices: readonly Choice[]; name: string; busy?: boolean; variant?: ButtonVariants["variant"] }>();
const emit = defineEmits<{ choose: [id: string] }>();
const open = ref(false);
const trigger = ref<InstanceType<typeof Button> | null>(null);
let chosen: string | null = null;

function choose(id: string): void {
  chosen = id;
  open.value = false;
}

// Told once the menu has closed and given the focus back, so what the choice opens can take it.
async function closed(): Promise<void> {
  const id = chosen;
  chosen = null;
  if (id === null) return;
  await nextTick();
  emit("choose", id);
}

defineExpose({ focus: () => (trigger.value!.$el as HTMLElement).focus() });
</script>

<template>
  <Popover :open="open" @update:open="open = $event && !props.busy">
    <PopoverTrigger as-child>
      <Button ref="trigger" v-bind="$attrs" size="sm" :variant="variant" class="aria-disabled:opacity-50" :aria-disabled="busy || undefined">{{ label }}<span v-if="!busy" aria-hidden="true"> ▾</span></Button>
    </PopoverTrigger>
    <PopoverContent align="end" :collision-padding="16" :aria-label="name" class="flex w-auto max-w-72 min-w-36 flex-col gap-0.5 p-1" @close-auto-focus="closed">
      <Button v-for="choice in choices" :key="choice.id" variant="ghost" size="sm" :data-choice="choice.id" class="h-auto min-h-8 flex-col items-start justify-center gap-0 py-1 text-start whitespace-normal" @click="choose(choice.id)">
        <span :class="choice.help && 'font-semibold'">{{ choice.label }}</span><span v-if="choice.help" class="text-muted-foreground text-xs font-normal">{{ ` ${choice.help}` }}</span>
      </Button>
    </PopoverContent>
  </Popover>
</template>
