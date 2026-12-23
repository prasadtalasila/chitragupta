<script setup lang="ts">
import { Button } from "@/components/ui/button";
import { bus } from "./bus";
</script>
<template>
  <form v-if="bus.form === 'own'" class="flex flex-col gap-2 text-sm" data-own-form @submit.prevent>
    <p class="font-semibold">Rewrite {{ bus.sel?.words }} selected words</p>
    <textarea rows="3" :value="bus.words" aria-label="What should change?" class="border-input bg-background w-full resize-y rounded-md border p-2 text-sm" />
    <label class="flex items-center gap-2 text-xs"><input type="checkbox" :checked="Boolean(bus.name)" /> Save as my action
      <input v-if="bus.name" :value="bus.name" aria-label="Name" class="border-input bg-background min-w-0 flex-1 rounded-md border px-2 py-1" /></label>
    <div class="flex items-center gap-2"><Button size="sm">Send to agent</Button><Button size="sm" variant="outline">Cancel</Button></div>
  </form>
  <div v-else-if="bus.form === 'menu'" class="flex flex-col text-sm" data-menu>
    <p class="text-muted-foreground px-2 py-1 text-xs font-medium">My actions</p>
    <div v-for="one in bus.actions.filter((a) => a.own)" :key="one.name" class="hover:bg-accent flex items-start gap-2 rounded px-2 py-1.5">
      <span class="min-w-0 flex-1"><span class="font-medium">{{ one.name }}</span><span class="text-muted-foreground block truncate text-xs">{{ one.words }}</span></span>
      <Button size="xs" variant="ghost" :aria-label="`Edit ${one.name}`">✎</Button>
    </div>
    <div class="mt-1 border-t px-2 pt-2 pb-1"><Button size="xs" variant="outline">Edit actions…</Button></div>
  </div>
  <form v-else-if="bus.form === 'edit'" class="flex flex-col gap-2 text-sm" data-edit-form @submit.prevent>
    <p class="font-semibold">Edit actions</p>
    <div class="flex gap-3">
      <ul class="w-40 shrink-0 border-e pe-2 text-xs"><li v-for="(one, i) in bus.actions" :key="one.name" :class="['rounded px-2 py-1.5', i === 0 && 'bg-accent font-medium']">{{ one.name }}<span v-if="one.own" class="text-muted-foreground"> · mine</span></li><li class="px-2 pt-2"><Button size="xs" variant="outline">+ New action</Button></li></ul>
      <div class="flex flex-1 flex-col gap-2">
        <label class="flex flex-col gap-1 text-xs font-medium">Name<input value="Tighten" class="border-input bg-background rounded-md border px-2 py-1 text-sm font-normal" /></label>
        <label class="flex flex-col gap-1 text-xs font-medium">Instruction<textarea rows="4" class="border-input bg-background rounded-md border p-2 text-sm font-normal">Keep every number. Drop the hedges. Lead with the result.</textarea></label>
        <p class="text-muted-foreground text-xs">Changed from the built-in. The agent still keeps every citation, whatever the instruction says.</p>
        <div class="flex flex-wrap gap-2"><Button size="sm">Save</Button><Button size="sm" variant="outline">Save as new</Button><Button size="sm" variant="outline">Restore built-in</Button></div>
      </div>
    </div>
  </form>
</template>
