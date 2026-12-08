<script setup lang="ts">
import { Sheet, SheetContent, SheetDescription, SheetTitle } from "@/components/ui/sheet";
import { useShellStore } from "@/stores/shell";

import ThemeToggle from "./ThemeToggle.vue";

const shell = useShellStore();
</script>

<template>
  <Sheet v-model:open="shell.menuOpen">
    <SheetContent side="right" class="p-4">
      <SheetTitle>Menu</SheetTitle>
      <SheetDescription>The theme.</SheetDescription>
      <ThemeToggle />
    </SheetContent>
  </Sheet>
</template>
