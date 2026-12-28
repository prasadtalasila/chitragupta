<script setup lang="ts">
import { computed, ref, watch } from "vue";

const STEP = 10;

// `all`: how many there are, where `total` is only those that could be drawn.
const props = defineProps<{ shown: number; total: number; all?: number; value: number | null; noun: "papers" | "topics" }>();
const emit = defineEmits<{ set: [value: number | null] }>();
const most = computed(() => Math.ceil(props.total / STEP) * STEP);
const stop = computed(() => (props.value === null ? most.value : Math.min(Math.max(Math.ceil(props.value / STEP) * STEP, STEP), most.value)));
// Where the handle is held, until it is let go or another answer comes.
const held = ref<number | null>(null);
watch(() => [props.shown, props.total, props.value], () => (held.value = null));
const said = computed(() => {
  const drawn = held.value === null ? props.shown : Math.min(held.value, props.total);
  if (props.all === undefined) return `${drawn} of ${props.total} ${props.noun}`;
  return drawn === props.total ? `${drawn} of ${props.all} ${props.noun}` : `${drawn} of the ${props.total} ${props.noun} within reach, ${props.all} in all`;
});

const at = (event: Event) => Number((event.target as HTMLInputElement).value);

function letGo(event: Event): void {
  emit("set", at(event) === most.value ? null : at(event));
}
</script>

<template>
  <div class="flex items-center gap-2">
    <input
      v-if="total > STEP"
      type="range"
      :min="STEP"
      :max="most"
      :step="STEP"
      :value="held ?? stop"
      :aria-label="`How many ${noun} to draw`"
      :aria-valuetext="said"
      class="accent-foreground w-32"
      @input="held = at($event)"
      @change="letGo"
    >
    <span class="tabular-nums">{{ said }}</span>
  </div>
</template>
