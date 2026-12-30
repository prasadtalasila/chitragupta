<script setup lang="ts">
import { ref } from "vue";
import { RouterLink, useRouter } from "vue-router";

import type { CardRow } from "@/api/profile";
import { Button } from "@/components/ui/button";
import { useLayoutStore } from "@/stores/layout";
import { useProfileStore } from "@/stores/profile";

import CopyCard from "./CopyCard.vue";
import NewCard from "./NewCard.vue";
import { cardPath } from "./views";
import WhoseCard from "./WhoseCard.vue";

// Whether the form for a new card is open; its button stands beside the page's title.
const writing = defineModel<boolean>("writing", { required: true });
const store = useProfileStore();
const layout = useLayoutStore();
const router = useRouter();
const copying = ref(false);
const chosen = ref<CardRow | null>(null);

function copy(row: CardRow): void {
  chosen.value = row;
  copying.value = true;
}

function copied(name: string): void {
  void store.load();
  void router.push(cardPath(name));
}
</script>

<template>
  <div class="flex flex-col gap-3" data-card-list :aria-busy="(store.cards === null && store.problem === null) || undefined">
    <NewCard v-if="writing" @close="writing = false" />
    <p v-if="store.problem" role="alert" class="text-destructive">{{ store.problem }}</p>
    <p v-else-if="store.cards === null" class="text-muted-foreground">Reading the cards…</p>
    <p v-for="note in store.notes" :key="note" class="text-muted-foreground">{{ note }}</p>
    <ul v-if="store.cards && layout.tier === 'narrow'" class="flex flex-col gap-2">
      <li v-for="row in store.cards" :key="row.name" :data-card-row="row.name" class="flex flex-col items-start gap-1.5 rounded-lg border p-3">
        <RouterLink :to="cardPath(row.name)" class="inline-flex flex-col justify-center font-semibold break-words underline-offset-2 hover:underline">{{ row.title }}</RouterLink>
        <span class="text-muted-foreground text-xs">{{ row.name }}</span>
        <span class="line-clamp-2">{{ row.reader }}</span>
        <WhoseCard :row="row" />
        <Button v-if="row.sample" size="sm" variant="outline" :aria-label="`Copy to edit ${row.title}`" @click="copy(row)">Copy to edit</Button>
        <Button v-else size="sm" variant="outline" as-child><RouterLink :to="cardPath(row.name)" :aria-label="`Edit ${row.title}`">Edit</RouterLink></Button>
      </li>
    </ul>
    <div v-else-if="store.cards" class="overflow-x-auto rounded-lg border">
      <table class="w-full text-sm">
        <caption class="sr-only">Each reader card, the reader it describes and whose it is</caption>
        <thead>
          <tr class="text-muted-foreground border-b text-left text-xs">
            <th scope="col" class="p-3 font-semibold">Card</th>
            <th scope="col" class="p-3 font-semibold">Reader</th>
            <th scope="col" class="p-3 font-semibold">Whose</th>
            <td />
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in store.cards" :key="row.name" :data-card-row="row.name" class="border-b align-top last:border-b-0">
            <td class="min-w-40 p-3">
              <RouterLink :to="cardPath(row.name)" class="font-semibold underline-offset-2 hover:underline">{{ row.title }}</RouterLink>
              <div class="text-muted-foreground text-xs">{{ row.name }}</div>
            </td>
            <td class="p-3"><span class="line-clamp-2">{{ row.reader }}</span></td>
            <td class="p-3"><WhoseCard :row="row" /></td>
            <td class="p-3 text-end">
              <Button v-if="row.sample" size="sm" variant="outline" :aria-label="`Copy to edit ${row.title}`" @click="copy(row)">Copy to edit</Button>
              <Button v-else size="sm" variant="outline" as-child><RouterLink :to="cardPath(row.name)" :aria-label="`Edit ${row.title}`">Edit</RouterLink></Button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <CopyCard v-if="chosen" v-model:open="copying" :name="chosen.name" :title="chosen.title" @copied="copied" />
  </div>
</template>
