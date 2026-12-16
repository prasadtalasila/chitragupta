<script setup lang="ts">
import { inject } from "vue";

import { UNCITED } from "./context";

const uncited = inject(UNCITED)!;
</script>

<template>
  <div v-if="uncited.problem || uncited.accepted" data-uncited-messages class="flex flex-col gap-1">
    <p v-if="uncited.problem" role="alert" class="text-destructive">{{ uncited.problem }}</p>
    <p v-if="uncited.accepted" role="status" data-uncited-toast class="bg-accent rounded px-2 py-1">
      Accepted the uncited sentence at line {{ uncited.accepted.line }} ·
      <button type="button" class="underline underline-offset-2" :disabled="uncited.busy" @click="uncited.undo()">Undo</button>
    </p>
  </div>
</template>
