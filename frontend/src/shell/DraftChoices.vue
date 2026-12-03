<script setup lang="ts">
import { ref } from "vue";

import type { DossierEntry } from "@/api/generated/draft/dossier/list";
import { Button } from "@/components/ui/button";
import DraftTree from "@/landing/DraftTree.vue";
import { cn } from "@/lib/utils";

defineProps<{ entries: readonly DossierEntry[]; chosen: string | null; listing: string | null; tall: boolean }>();
const emit = defineEmits<{ choose: [draft: string | null]; rollback: [] }>();
const rollback = ref<InstanceType<typeof Button> | null>(null);

defineExpose({ focusRollback: () => (rollback.value?.$el as HTMLElement | undefined)?.focus() });
</script>

<template>
  <div class="flex flex-col gap-1">
    <Button
      variant="ghost"
      size="sm"
      :class="cn('justify-start', tall && 'min-h-11')"
      :aria-pressed="chosen === null"
      @click="emit('choose', null)"
    >No draft: reading only</Button>
    <DraftTree :entries="entries" mode="choose" :chosen="chosen" label="Drafts" @choose="emit('choose', $event)" />
    <p v-if="listing" role="status" class="text-muted-foreground px-2 py-1.5 text-xs">{{ listing }}</p>
    <Button v-if="chosen" ref="rollback" variant="ghost" size="sm" :class="cn('justify-start border-t', tall && 'min-h-11')" @click="emit('rollback')">Roll back…</Button>
  </div>
</template>
