<script setup lang="ts">
import { inject } from "vue";

import { SKELETON } from "./context";
import DropPick from "./DropPick.vue";

const skeleton = inject(SKELETON)!;
</script>

<template>
  <p v-if="skeleton.own.problem" role="alert" data-skeleton-problem class="text-destructive">{{ skeleton.own.problem }}</p>
  <p v-if="skeleton.own.note" role="status" data-skeleton-note>{{ skeleton.own.note }}</p>
  <DropPick
    v-if="skeleton.own.dropping"
    :draft="skeleton.draft"
    :item="skeleton.own.dropping"
    @close="skeleton.own.dropping = null"
    @dropped="skeleton.dropped(skeleton.own.dropping!.pick.citekey!, $event)"
  />
</template>
