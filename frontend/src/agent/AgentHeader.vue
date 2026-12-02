<script setup lang="ts">
import { Copy, SquarePen } from "lucide-vue-next";
import { computed, defineAsyncComponent, ref } from "vue";

import { Button } from "@/components/ui/button";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import IconButton from "@/shell/IconButton.vue";
import { useAgentStore } from "@/stores/agent";
import { useShellStore } from "@/stores/shell";

// Loaded on first open, to keep it out of the initial JS (the 150 KB budget).
const NewConversationDialog = defineAsyncComponent(() => import("./NewConversationDialog.vue"));

const agent = useAgentStore();
const shell = useShellStore();
const loaded = ref(false);
const copied = ref("");
const id = computed(() => agent.session?.session_id);

async function copy(): Promise<void> {
  try {
    await navigator.clipboard.writeText(String(id.value));
    copied.value = "Session id copied";
  } catch {
    copied.value = "The browser did not allow copying";
  }
}

function askFirst(): void {
  loaded.value = true;
  shell.newConversationOpen = true;
}
</script>

<template>
  <div class="ms-auto flex items-center gap-1">
    <span v-if="agent.waiting" data-waiting class="bg-foreground text-background rounded-full px-2 py-0.5 text-xs">waiting for you</span>
    <Tooltip v-if="id">
      <TooltipTrigger as-child>
        <Button variant="ghost" size="sm" class="font-mono text-xs" :aria-label="`Copy session id ${id.slice(0, 8)}`" @click="copy">
          {{ id.slice(0, 8) }}
          <Copy aria-hidden="true" />
        </Button>
      </TooltipTrigger>
      <TooltipContent>Copy session id {{ id }}</TooltipContent>
    </Tooltip>
    <span role="status" class="sr-only">{{ copied }}</span>
    <IconButton label="New conversation" @click="askFirst">
      <SquarePen aria-hidden="true" />
    </IconButton>
    <NewConversationDialog v-if="loaded" v-model:open="shell.newConversationOpen" @confirm="agent.startNew()" />
  </div>
</template>
