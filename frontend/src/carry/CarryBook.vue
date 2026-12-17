<script setup lang="ts">
import type { BookChapter, BookPanel } from "@/api/generated/draft/carry";

import BookLeft from "./BookLeft.vue";
import { nameOf } from "./labels";

defineProps<{ panel: BookPanel; busy: boolean }>();
const emit = defineEmits<{ spec: [add: boolean]; go: [] }>();

const heading = "text-muted-foreground mb-1 text-xs font-semibold tracking-wide uppercase";

function changed(chapter: BookChapter): string {
  const [before, after] = [chapter.state ?? "no state", chapter.state_after];
  return after && after !== before ? `${before} → ${after}` : before;
}
</script>

<template>
  <section data-review="book" class="flex flex-col gap-3 rounded-md border p-2">
    <h3 :class="heading">Book · {{ nameOf(panel.book) }}</h3>
    <div data-book="chapters">
      <b>Chapter state</b>
      <ul>
        <li v-for="chapter in panel.chapters" :key="chapter.draft">{{ chapter.unit ?? nameOf(chapter.draft) }} ({{ chapter.role }}): {{ changed(chapter) }}</li>
      </ul>
    </div>
    <div data-book="registry">
      <b>Registry check</b> <span class="text-muted-foreground">(new findings only)</span>
      <ul v-if="panel.registry.length">
        <li v-for="[kind, message] in panel.registry" :key="`${kind}${message}`" data-book-finding>{{ kind }}: {{ message }}</li>
      </ul>
      <p v-else>None new.</p>
    </div>
    <div data-book="align">
      <b>Spec check</b> <span class="text-muted-foreground">(new findings only)</span>
      <ul v-if="panel.align.length">
        <li v-for="found in panel.align" :key="`${found.unit}${found.finding}`" data-book-finding>{{ found.unit }}: {{ found.finding }}</li>
      </ul>
      <p v-else>None new.</p>
    </div>
    <div v-if="panel.spec.length" data-book="spec" class="flex flex-col gap-1">
      <p>
        <span class="rounded-full border px-2 text-xs">not in the spec</span>
        {{ panel.spec.map((found) => `“${found}”`).join(", ") }} {{ panel.spec.length === 1 ? "is" : "are" }} not declared in the chapter's outline.
      </p>
      <label class="flex min-h-11 items-center gap-2">
        <input type="checkbox" data-add-to-spec :checked="panel.spec_added" :disabled="busy" @change="emit('spec', ($event.target as HTMLInputElement).checked)" />
        Add it to the spec
      </label>
      <p class="text-muted-foreground text-xs">The outline then needs your re-approval. The carry never signs it for you.</p>
    </div>
    <div v-if="panel.left.length" data-book="left">
      <b>Left for you</b>
      <BookLeft :book="panel.book" :left="panel.left" @go="emit('go')" />
    </div>
  </section>
</template>
