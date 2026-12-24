<script setup lang="ts">
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { bus } from "./bus";
function yes(): void {
  const one = bus.proposal!;
  bus.list = [...bus.list, one.row]; bus.said = one.done; bus.proposal = null; bus.places = false;
  if (one.id === "very") { bus.silenced = ["Very"]; bus.hidden = 3; }
}
</script>
<template>
  <div v-if="bus.proposal || bus.said || bus.list.length" data-preferences class="flex flex-col gap-1.5">
    <section v-if="bus.proposal" aria-label="Suggested preference" class="bg-background flex flex-col gap-1.5 rounded-lg border p-2 shadow-xs" :style="{ borderInlineStart: '3px solid var(--rejected-foreground)' }">
      <p class="text-muted-foreground">{{ bus.proposal.says }}</p>
      <p class="font-semibold">{{ bus.proposal.asks }}</p>
      <div class="flex flex-wrap items-center gap-1.5">
        <Button size="xs" data-yes @click="yes">Yes</Button>
        <Button size="xs" variant="outline" @click="bus.proposal = null">Not now</Button>
        <button type="button" data-pref-places class="ms-auto underline underline-offset-2" :aria-expanded="bus.places" @click="bus.places = !bus.places">{{ bus.places ? "Hide the places" : `Show the ${bus.proposal.count} places` }}</button>
      </div>
      <ul v-if="bus.places" class="flex max-h-64 flex-col divide-y overflow-y-auto border-t">
        <li v-for="(one, at) in bus.proposal.places" :key="at" class="py-1">
          <p class="flex gap-2"><span class="truncate font-medium">{{ one.draft }}</span><span class="text-muted-foreground ms-auto shrink-0">{{ one.date }}</span></p>
          <p class="truncate">“{{ one.words }}…”</p>
          <p v-if="one.reason" class="text-muted-foreground">{{ one.reason }}</p>
        </li>
      </ul>
    </section>
    <p v-if="bus.said" role="status" class="bg-accent rounded px-2 py-1">{{ bus.said }} · <button type="button" class="underline underline-offset-2">Undo</button></p>
    <p v-if="bus.list.length" class="text-muted-foreground flex items-center gap-1">
      <span v-if="bus.hidden">{{ bus.hidden }} style findings not shown</span>
      <button type="button" data-open-preferences class="ms-auto underline underline-offset-2" @click="bus.open = true">Preferences ({{ bus.list.length }})</button>
    </p>
  </div>
  <Dialog :open="bus.open" @update:open="bus.open = $event">
    <DialogContent class="sm:max-w-xl">
      <DialogHeader>
        <DialogTitle>Style preferences</DialogTitle>
        <DialogDescription>They apply to every draft in this project. The writing standards still win.</DialogDescription>
      </DialogHeader>
      <ul class="flex flex-col divide-y text-sm">
        <li v-for="(one, at) in bus.list" :key="at" class="flex items-center gap-3 py-2">
          <span class="text-muted-foreground w-24 shrink-0 text-xs">{{ one.kind }}</span>
          <span class="min-w-0 flex-1"><span class="block font-medium">{{ one.what }}</span><span class="text-muted-foreground block text-xs">{{ one.from }}</span></span>
          <Button size="xs" variant="outline">Remove</Button>
        </li>
      </ul>
    </DialogContent>
  </Dialog>
</template>
