<script setup lang="ts">
import { computed, ref, watch } from "vue";

export interface Pick {
  value: string;
  title?: string;
}

// `free`: a text that is none of the choices is taken as typed.
const props = defineProps<{ name: string; label: string; noun: string; value: string; placeholder: string; items: readonly Pick[]; free?: boolean }>();
const emit = defineEmits<{ choose: [value: string] }>();

const text = ref(props.value);
const problem = ref("");
const id = computed(() => `ask-${props.name}`);
watch(
  () => props.value,
  (value) => {
    text.value = value;
    problem.value = "";
  },
);

function typed(event: Event): void {
  text.value = (event.target as HTMLInputElement).value;
  problem.value = "";
  // Choosing from the list is an `input` too, and not every browser follows it with a `change`.
  if (props.items.some((item) => item.value === text.value)) emit("choose", text.value);
}

function done(): void {
  const wanted = text.value.trim();
  const same = (one: string | undefined) => one?.toLowerCase() === wanted.toLowerCase();
  const known = props.items.find((item) => same(item.value)) ?? props.items.find((item) => same(item.title));
  if (wanted && !known && !props.free && props.items.length) {
    problem.value = `No ${props.noun} here is called “${wanted}”. Choose one from the list.`;
    return;
  }
  text.value = known?.value ?? wanted;
  emit("choose", text.value);
}
</script>

<template>
  <div class="flex min-w-0 flex-1 basis-60 flex-col gap-1">
    <label :for="id" class="text-muted-foreground text-xs">{{ label }}</label>
    <input
      :id="id"
      :value="text"
      :list="`${id}-suggest`"
      :placeholder="placeholder"
      :aria-invalid="problem ? true : undefined"
      :aria-describedby="problem ? `${id}-problem` : undefined"
      autocomplete="off"
      class="border-input bg-background h-11 w-full min-w-0 rounded-md border px-3 text-sm"
      @input="typed"
      @change="done"
      @keydown.enter.prevent="done"
    >
    <datalist :id="`${id}-suggest`">
      <option v-for="item in items" :key="item.value" :value="item.value" :label="item.title" />
    </datalist>
    <p v-if="problem" :id="`${id}-problem`" role="alert" data-field-problem class="text-destructive text-xs">{{ problem }}</p>
  </div>
</template>
