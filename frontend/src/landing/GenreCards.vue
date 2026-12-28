<script setup lang="ts">
import { useRouter } from "vue-router";

import { writeProblem } from "@/api/problems";
import { authoredShown, confirmThen } from "@/authored/confirm";
import { useShellStore } from "@/stores/shell";

import { type Genre, GENRES } from "./genres";

const emit = defineEmits<{ choose: [genre: Genre] }>();
const router = useRouter();
const shell = useShellStore();

// The folder is the person's to type: the server says whether it names a book, and spec init refuses one that exists.
async function startBook(): Promise<void> {
  const book = { name: "book", label: "Book folder", required: true, start: "content/drafts/" };
  try {
    const result = await confirmThen("/api/draft/spec/init", {}, { action: "Start the book", field: book });
    if (result === null) return;
    shell.said = authoredShown(result, "Started the book.").lines.join(" ");
    void router.push(`/book/${String(result.payload.book)}`);
  } catch (error) {
    shell.said = writeProblem(error);
  }
}
</script>

<template>
  <section aria-labelledby="genre-cards-title" class="flex flex-col gap-2">
    <h3 id="genre-cards-title" class="text-sm font-semibold">Start a draft</h3>
    <ul class="grid gap-2 @[480px]:grid-cols-2">
      <li v-for="genre in GENRES" :key="genre.id">
        <button
          type="button"
          :data-genre="genre.id"
          class="group hover:bg-accent focus-visible:ring-ring flex h-full w-full flex-col items-start gap-1 rounded-md border p-3 text-start focus-visible:ring-2 focus-visible:outline-none"
          @click="emit('choose', genre)"
        >
          <span class="font-medium">{{ genre.label }}</span>
          <span class="text-muted-foreground group-hover:text-accent-foreground text-xs">{{ genre.hint }}</span>
        </button>
      </li>
      <li>
        <button
          type="button"
          data-genre="book"
          class="group hover:bg-accent focus-visible:ring-ring flex h-full w-full flex-col items-start gap-1 rounded-md border p-3 text-start focus-visible:ring-2 focus-visible:outline-none"
          @click="startBook"
        >
          <span class="font-medium">Book</span>
          <span class="text-muted-foreground group-hover:text-accent-foreground text-xs">An outline signed off, then a chapter at a time.</span>
        </button>
      </li>
    </ul>
  </section>
</template>
