<script setup lang="ts">
import { Sheet, SheetContent, SheetDescription, SheetTitle } from "@/components/ui/sheet";
import { useAgentStore } from "@/stores/agent";
import { useShellStore } from "@/stores/shell";

import DraftSelector from "./DraftSelector.vue";
import ThemeToggle from "./ThemeToggle.vue";

const shell = useShellStore();
const agent = useAgentStore();
</script>

<template>
  <Sheet v-model:open="shell.menuOpen">
    <SheetContent side="right" class="p-4">
      <SheetTitle>Menu</SheetTitle>
      <SheetDescription>The draft the conversation may write, and the theme.</SheetDescription>
      <DraftSelector :scope="agent.session?.scope" />
      <ThemeToggle />
    </SheetContent>
  </Sheet>
</template>
