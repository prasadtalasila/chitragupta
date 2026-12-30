<script setup lang="ts">
import { computed, inject } from "vue";

import { Button } from "@/components/ui/button";
import { DRAFT_READER } from "@/stores/profile";

import { READER, type ReaderRow } from "./context";
import { settledWhole } from "./labels";

const props = defineProps<{ row: ReaderRow }>();
const reader = inject(READER)!;
const finding = computed(() => props.row.finding);
const off = computed(() => props.row.edited || reader.doing !== null);
</script>

<template>
  <div class="flex flex-col gap-1.5 wrap-anywhere">
    <p v-if="row.edited" class="text-muted-foreground">edited, re-checks after save</p>
    <p v-if="row.why" data-settled-why>{{ settledWhole(row.why!, finding, reader.reader(finding.card)) }}</p>
    <p data-where class="text-muted-foreground">{{ reader.title(finding.card) }} · line {{ finding.line }}</p>
    <blockquote class="border-reader-foreground/50 border-s-2 ps-2 whitespace-pre-line">{{ finding.quote }}</blockquote>
    <p v-if="finding.sense" data-sense class="text-muted-foreground">The reader knows this word in another sense.</p>
    <p class="whitespace-pre-line">{{ finding.why }}</p>
    <p v-if="finding.rule" class="text-muted-foreground">{{ finding.card === DRAFT_READER ? "The reader" : "The card" }}: {{ finding.rule }}</p>
    <p class="whitespace-pre-line"><strong>Suggested:</strong> {{ finding.fix }}</p>
    <div class="flex flex-wrap gap-1.5">
      <template v-if="row.state === 'open'">
        <Button size="xs" :disabled="row.edited" @click="reader.fix(finding)">Ask agent to fix</Button>
        <Button v-if="reader.teachable(finding)" size="xs" variant="outline" :disabled="off" @click="reader.knows(finding)">Reader knows this</Button>
        <Button size="xs" variant="outline" :disabled="off" @click="reader.dismiss(finding)">Dismiss</Button>
      </template>
      <Button v-else-if="reader.undoable(row)" size="xs" variant="outline" :disabled="off" @click="reader.undoRow(row)">Undo</Button>
      <Button v-else-if="row.why?.by === 'chapter'" size="xs" variant="outline" :disabled="off" @click="reader.forgetThere(finding, row.why.draft!)">Remove it there</Button>
    </div>
  </div>
</template>
