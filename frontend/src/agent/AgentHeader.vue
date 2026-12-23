<script setup lang="ts">
import { Copy, SquarePen } from "lucide-vue-next";
import { computed, defineAsyncComponent, ref, watch } from "vue";

import { Button } from "@/components/ui/button";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import IconButton from "@/shell/IconButton.vue";
import { useAgentStore } from "@/stores/agent";
import { useShellStore } from "@/stores/shell";

// Loaded on first open, to keep it out of the initial JS (the 170 KB budget).
const NewConversationDialog = defineAsyncComponent(() => import("./NewConversationDialog.vue"));

const agent = useAgentStore();
const shell = useShellStore();
const loaded = ref(false);
const copied = ref("");
const id = computed(() => agent.session?.session_id);
// A Codex conversation resumes only from the webapp's own home, so the server sends the command.
const resume = computed(() => agent.session?.resume);
const short = computed(() => String(id.value).slice(0, 8));
const label = computed(() => (resume.value ? `Copy resume command for session ${short.value}` : `Copy session id ${short.value}`));
const tip = computed(() => (resume.value ? `Copy resume command: ${resume.value}` : `Copy session id ${id.value}`));

async function copy(): Promise<void> {
  try {
    await navigator.clipboard.writeText(resume.value ?? String(id.value));
    copied.value = resume.value ? "Resume command copied" : "Session id copied";
  } catch {
    copied.value = "The browser did not allow copying";
  }
}

watch(
  () => shell.newConversationOpen,
  (open) => void (loaded.value ||= open),
);
</script>

<template>
  <div class="ms-auto flex items-center gap-1">
    <span v-if="agent.waiting" data-waiting class="bg-foreground text-background rounded-full px-2 py-0.5 text-xs">waiting for you</span>
    <Tooltip v-if="id">
      <TooltipTrigger as-child>
        <Button variant="ghost" size="sm" class="font-mono text-xs" :aria-label="label" @click="copy">
          {{ short }}
          <Copy aria-hidden="true" />
        </Button>
      </TooltipTrigger>
      <TooltipContent>{{ tip }}</TooltipContent>
    </Tooltip>
    <span role="status" class="sr-only">{{ copied }}</span>
    <IconButton label="New conversation" @click="shell.newConversationOpen = true">
      <SquarePen aria-hidden="true" />
    </IconButton>
    <NewConversationDialog v-if="loaded" v-model:open="shell.newConversationOpen" @confirm="agent.startNew()" />
  </div>
</template>
