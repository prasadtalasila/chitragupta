<script setup lang="ts">
import { computed } from "vue";

import type { StepsEntry } from "@/api/generated/draft/dossier/status";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import RenderView from "@/outputs/RenderView.vue";

import { agendaWord, type ChapterLine, gateWord, label, PRIMARY, STATE_WORDS } from "./chapters";

const props = defineProps<{ line: ChapterLine; entry: StepsEntry | null }>();
const emit = defineEmits<{ close: []; draft: []; agenda: []; accept: [] }>();
const primary = computed(() => PRIMARY[props.line.state]);
</script>

<template>
  <Dialog :open="true" @update:open="emit('close')">
    <DialogContent class="max-h-[90dvh] overflow-y-auto sm:max-w-5xl" data-chapter-overlay>
      <DialogHeader>
        <DialogTitle>{{ label(line) }} <span class="text-muted-foreground text-sm font-normal">({{ STATE_WORDS[line.state] }})</span></DialogTitle>
        <DialogDescription>The rendered chapter, as the draft's Render step shows it.</DialogDescription>
      </DialogHeader>
      <div class="flex flex-wrap gap-2">
        <Button size="sm" variant="outline" class="min-h-11" data-overlay-draft @click="emit('draft')">Open draft ▸</Button>
      </div>
      <RenderView :draft="line.draft" />
      <DialogFooter class="items-center sm:justify-between">
        <p class="text-muted-foreground text-sm">Citations {{ gateWord(line, entry) }} · Agenda {{ agendaWord(line, entry) }}<template v-if="agendaWord(line, entry) !== '–'"> open</template></p>
        <div class="flex gap-2">
          <Button variant="outline" class="min-h-11" data-overlay-agenda @click="emit('agenda')">Agenda</Button>
          <Button v-if="primary === 'Accept' || primary === 'Re-accept'" class="min-h-11" data-overlay-accept @click="emit('accept')">{{ primary }}</Button>
        </div>
      </DialogFooter>
    </DialogContent>
  </Dialog>
</template>
