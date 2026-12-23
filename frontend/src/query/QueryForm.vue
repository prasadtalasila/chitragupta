<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";

import { useQueryStore } from "@/stores/query";

import CollectionPicker from "./CollectionPicker.vue";
import { type Asked, queryOf } from "./url";

const props = defineProps<{ asked: Asked }>();
const emit = defineEmits<{ ask: [asked: Asked] }>();
const query = useQueryStore();
const text = ref(props.asked.q);
const semantic = ref(props.asked.mode === "semantic");
const collection = ref(props.asked.collection);
const reason = computed(() => (query.semantic?.available === false ? query.semantic.reason : null));

watch(() => props.asked, (asked) => {
  text.value = asked.q;
  semantic.value = asked.mode === "semantic";
  collection.value = asked.collection;
});

function ask(): void {
  const q = queryOf(text.value);
  if (q) emit("ask", { q, mode: semantic.value ? "semantic" : "keyword", collection: collection.value });
}

function chose(slug: string | null): void {
  collection.value = slug;
  ask();
}

function switched(): void {
  semantic.value = !semantic.value;
  ask();
}

onMounted(() => void query.loadSemantic());
</script>

<template>
  <form role="search" aria-label="Query your papers" class="flex flex-col gap-1" @submit.prevent="ask">
    <div class="flex flex-wrap items-center gap-2">
      <input
        v-model="text"
        data-query-box
        type="search"
        aria-label="Your query"
        placeholder="Query your papers, then press Enter"
        maxlength="512"
        class="border-input bg-background h-9 min-w-48 flex-1 rounded-md in-data-[tier=narrow]:basis-full border px-3 text-sm"
      >
      <CollectionPicker :chosen="collection" @choose="chose" />
      <button
        type="button"
        role="switch"
        :aria-checked="semantic"
        :disabled="reason !== null && !semantic"
        :aria-describedby="reason === null ? undefined : 'query-semantic-off'"
        class="border-input hover:bg-accent inline-flex h-9 items-center gap-2 rounded-md border px-3 text-sm disabled:pointer-events-none disabled:opacity-50"
        @click="switched"
      >
        <span aria-hidden="true" :class="['flex h-4 w-7 items-center rounded-full p-0.5', semantic ? 'bg-primary justify-end' : 'bg-muted-foreground/40']">
          <span class="bg-background size-3 rounded-full" />
        </span>
        Semantic
      </button>
    </div>
    <p v-if="reason !== null" id="query-semantic-off" class="text-muted-foreground text-xs">{{ reason }}</p>
  </form>
</template>
