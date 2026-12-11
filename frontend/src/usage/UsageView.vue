<script setup lang="ts">
import { computed, defineAsyncComponent } from "vue";
import { useRoute, useRouter } from "vue-router";

import { askOf, queryOf, type UsageAsk } from "./ask";
import UsageForm from "./UsageForm.vue";

const UsageResults = defineAsyncComponent(() => import("./UsageResults.vue"));

const route = useRoute();
const router = useRouter();
const ask = computed(() => askOf(route.query));
const shown = computed(() => route.query.ask === "1");

function asked(next: UsageAsk): void {
  void router.push({ path: route.path, query: queryOf(next, true) });
}
</script>

<template>
  <div class="flex flex-col gap-4">
    <UsageResults v-if="shown" :ask="ask" />
    <UsageForm v-else :key="route.fullPath" :ask="ask" @ask="asked" />
  </div>
</template>
