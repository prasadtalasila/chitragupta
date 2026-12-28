<script setup lang="ts">
import { usePopupPaper } from "@/panes/usePopupPaper";

defineProps<{ papers: readonly { citekey: string; title: string }[]; caption: string }>();
const { read } = usePopupPaper();
</script>

<template>
  <table data-papers-table class="w-full table-fixed text-sm [&_td]:py-1 [&_td]:align-top [&_th]:py-1">
    <caption class="sr-only">{{ caption }}</caption>
    <thead class="text-muted-foreground text-xs">
      <tr class="border-b"><th scope="col" class="w-2/5 pe-2 text-start">Citekey</th><th scope="col" class="text-start">Title</th></tr>
    </thead>
    <tbody>
      <tr v-for="paper in papers" :key="paper.citekey" class="border-b last:border-0">
        <td class="pe-2"><button type="button" class="text-start font-mono text-xs break-all underline underline-offset-4" @click="read(paper.citekey)">{{ paper.citekey }}</button></td>
        <td><button v-if="paper.title" type="button" class="text-start underline-offset-4 hover:underline" @click="read(paper.citekey)">{{ paper.title }}</button></td>
      </tr>
    </tbody>
  </table>
</template>
