<script setup lang="ts">
import { Ellipsis } from "lucide-vue-next";
import { nextTick, ref } from "vue";

import ToggleButton from "@/components/ToggleButton.vue";
import { Button } from "@/components/ui/button";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";

import type { MenuAction } from "./moreActions";

// `pending`: what waits in here and is marked nowhere else. `unplaced`: what it will hold is not known yet.
const { variant = "outline" } = defineProps<{ actions: readonly MenuAction[]; pending?: string | null; variant?: "outline" | "secondary"; unplaced?: boolean }>();
const open = ref(false);
const forming = ref(false);
const trigger = ref<InstanceType<typeof Button> | null>(null);
let chosen: MenuAction | null = null;

function choose(action: MenuAction): void {
  chosen = action;
  open.value = false;
}

// An action runs once the menu has closed and given focus back, so a dialog it opens keeps the focus and returns it here.
async function closed(): Promise<void> {
  const action = chosen;
  chosen = null;
  forming.value = false;
  if (!action) return;
  await nextTick();
  if (action.run) return action.run();
  forming.value = true;
  open.value = true;
}

defineExpose({ open, focus: () => (trigger.value!.$el as HTMLElement).focus() });
</script>

<template>
  <Popover v-model:open="open">
    <PopoverTrigger as-child>
      <Button ref="trigger" data-tool data-more size="sm" :variant="variant" :class="['relative', unplaced && 'invisible']" :aria-label="pending ? `More actions, ${pending} pending` : 'More actions'"><Ellipsis aria-hidden="true" /><span v-if="pending" data-more-sign aria-hidden="true" class="border-foreground absolute end-1 top-1 size-1.5 rounded-full border" /></Button>
    </PopoverTrigger>
    <PopoverContent data-more-menu align="end" :collision-padding="16" aria-label="More actions" :class="forming ? 'w-[min(26rem,calc(100vw-2rem))] p-4 text-sm' : 'flex w-64 flex-col gap-1 p-1'" @close-auto-focus="closed">
      <slot v-if="forming" name="form" :done="() => (open = false)" />
      <template v-for="action in actions" v-else :key="action.id">
        <hr v-if="action.apart && action !== actions[0]">
        <p v-if="action.heading" class="text-muted-foreground border-t px-3 pt-2 text-xs">{{ action.heading }}</p>
        <component
          :is="action.pressed === undefined ? Button : ToggleButton"
          v-bind="action.pressed === undefined ? { variant: 'ghost' } : { pressed: action.pressed }"
          size="sm"
          class="justify-start"
          :data-more-item="action.id"
          :disabled="action.disabled"
          :title="action.title"
          :aria-describedby="action.note ? `more-${action.id}` : action.said"
          @click="choose(action)"
        >{{ action.label }}<template v-if="action.mark"><span aria-hidden="true">{{ action.mark.icon }}</span><span class="sr-only">, {{ action.mark.words }}</span></template></component>
        <p v-if="action.note" :id="`more-${action.id}`" class="text-muted-foreground px-3 pb-1 text-xs">{{ action.note }}</p>
        <hr v-if="action.last && action !== actions.at(-1)">
      </template>
      <slot v-if="!forming" />
    </PopoverContent>
  </Popover>
</template>
