<script setup lang="ts">
import { X } from "lucide-vue-next";
import { computed, nextTick, ref, useId } from "vue";

const SHOWN = 8;

export interface Offer {
  id: string;
  name: string;
  note: string;
}

// `colour`: the class of a chip's mark. `hint` and `more`: what the empty box says, before and after a first choice.
const props = defineProps<{ label: string; hint: string; more: string; chosen: readonly { id: string; name: string; colour?: string }[]; offers: (text: string) => readonly Offer[] }>();
const emit = defineEmits<{ add: [id: string]; remove: [id: string] }>();
const list = useId();
const text = ref("");
const open = ref(false);
const active = ref(0);
const box = ref<HTMLInputElement | null>(null);
const chips = ref<HTMLElement | null>(null);
const asked = computed(() => text.value.trim());
const offered = computed(() => (open.value && asked.value ? props.offers(asked.value).slice(0, SHOWN) : []));
const empty = computed(() => (props.chosen.length ? props.more : props.hint));

function typed(event: Event): void {
  text.value = (event.target as HTMLInputElement).value;
  active.value = 0;
  open.value = true;
}

function add(id: string): void {
  text.value = "";
  open.value = false;
  emit("add", id);
}

function step(by: number): void {
  open.value = true;
  if (offered.value.length) active.value = (active.value + by + offered.value.length) % offered.value.length;
}

function enter(): void {
  const marked = offered.value[active.value];
  if (marked) add(marked.id);
}

function escape(event: KeyboardEvent): void {
  if (!asked.value) return;
  event.stopPropagation();
  if (open.value) open.value = false;
  else text.value = "";
}

async function remove(id: string, index: number): Promise<void> {
  emit("remove", id);
  await nextTick();
  (chips.value!.querySelectorAll("button")[index] ?? box.value!).focus();
}
</script>

<template>
  <div class="border-input relative flex flex-wrap items-center gap-1.5 rounded-md border px-2 py-1">
    <span class="text-sm font-semibold" aria-hidden="true">{{ label }}</span>
    <ul ref="chips" class="contents">
      <li v-for="(each, index) in chosen" :key="each.id" data-around class="bg-muted flex max-w-full items-center gap-1.5 rounded-full ps-2.5 pe-1 text-sm">
        <span v-if="each.colour" :class="['size-2.5 shrink-0 rounded-full', each.colour]" aria-hidden="true" />
        <span class="truncate">{{ each.name }}</span>
        <button type="button" class="hover:bg-background flex size-6 shrink-0 items-center justify-center rounded-full" :aria-label="`Remove ${each.name}`" @click="remove(each.id, index)"><X aria-hidden="true" class="size-3" /></button>
      </li>
    </ul>
    <input
      ref="box"
      type="text"
      role="combobox"
      autocomplete="off"
      :aria-label="`${label}: ${empty}`"
      :aria-expanded="offered.length > 0"
      :aria-controls="offered.length ? list : undefined"
      aria-autocomplete="list"
      :aria-activedescendant="offered.length ? `${list}-${active}` : undefined"
      :placeholder="empty"
      :value="text"
      class="bg-background h-7 min-w-36 flex-1 text-sm"
      @input="typed"
      @focus="open = true"
      @blur="open = false"
      @keydown.down.prevent="step(1)"
      @keydown.up.prevent="step(-1)"
      @keydown.enter.prevent="enter"
      @keydown.esc="escape"
    >
    <ul v-if="offered.length" :id="list" role="listbox" :aria-label="label" class="bg-background absolute inset-x-0 top-full z-40 mt-1 rounded-md border p-1 shadow-lg">
      <li
        v-for="(each, index) in offered"
        :id="`${list}-${index}`"
        :key="each.id"
        role="option"
        :aria-selected="index === active"
        :class="['flex cursor-pointer items-baseline gap-2 rounded px-2 py-1.5 text-sm', index === active ? 'bg-accent' : '']"
        @mousedown.prevent="add(each.id)"
      >
        <span class="min-w-0 flex-1 truncate font-medium">{{ each.name }}</span>{{ " " }}<span class="text-muted-foreground shrink-0 text-xs">{{ each.note }}</span>
      </li>
    </ul>
    <p v-else-if="open && asked" role="status" class="text-muted-foreground bg-background absolute inset-x-0 top-full z-40 mt-1 rounded-md border px-3 py-2 text-sm shadow-lg">Nothing matches.</p>
  </div>
</template>
