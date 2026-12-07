<script setup lang="ts">
import { onBeforeUnmount, watch } from "vue";
import { useRouter } from "vue-router";

import { Button } from "@/components/ui/button";
import { useShellStore } from "@/stores/shell";

const SHOWN_MS = 8000;

const shell = useShellStore();
const router = useRouter();
let timer: ReturnType<typeof setTimeout> | null = null;

function clear(): void {
  if (timer !== null) clearTimeout(timer);
  timer = null;
}

watch(
  () => shell.toast,
  (now) => {
    clear();
    if (now) timer = setTimeout(() => (shell.toast = null), SHOWN_MS);
  },
);
onBeforeUnmount(clear);

function go(to: string): void {
  shell.toast = null;
  void router.push(to);
}
</script>

<template>
  <div role="status" aria-live="polite" class="pointer-events-none fixed inset-x-0 bottom-16 z-50 flex justify-center px-4">
    <div v-if="shell.toast" data-toast class="bg-foreground text-background pointer-events-auto flex items-center gap-3 rounded-md px-3 py-2 text-sm shadow-md">
      <span>{{ shell.toast.text }}</span>
      <Button v-if="shell.toast.action" variant="secondary" size="sm" @click="go(shell.toast.to!)">{{ shell.toast.action }}</Button>
      <Button variant="ghost" size="sm" aria-label="Dismiss" class="text-background" @click="shell.toast = null">×</Button>
    </div>
  </div>
</template>
