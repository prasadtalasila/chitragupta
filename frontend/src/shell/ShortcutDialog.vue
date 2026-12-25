<script setup lang="ts">
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { CARD_SHORTCUT } from "@/cards/keys";
import { GROUPS, keysFor, platformOf, SHORTCUTS } from "@/keys/shortcuts";
import { useShellStore } from "@/stores/shell";

const shell = useShellStore();
const platform = platformOf(navigator);
// The cards chord is matched by the lazily loaded panel, not by SHORTCUTS; listed beside the mode switch.
const rows = SHORTCUTS.flatMap((row) => (row.action === "mode" ? [row, CARD_SHORTCUT] : [row]));
const sections = GROUPS.map((group) => ({ group, rows: rows.filter((row) => row.group === group) }));
</script>

<template>
  <Dialog v-model:open="shell.shortcutsOpen">
    <DialogContent class="max-h-[85dvh] overflow-y-auto sm:max-w-xl">
      <DialogHeader>
        <DialogTitle>Keyboard shortcuts</DialogTitle>
        <DialogDescription>They work anywhere on the page, text boxes included.</DialogDescription>
      </DialogHeader>
      <section v-for="section in sections" :key="section.group" :aria-label="section.group">
        <h3 class="pb-1 font-semibold">{{ section.group }}</h3>
        <table class="w-full text-left text-sm">
          <thead>
            <tr>
              <th scope="col" class="pe-4 pb-2">Command</th>
              <th scope="col" class="w-44 pb-2">Key</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in section.rows" :key="row.keys + row.description" class="border-t align-top">
              <td class="py-2 pe-4">{{ row.description }}</td>
              <td class="py-2"><kbd class="font-mono">{{ keysFor(row, platform) }}</kbd></td>
            </tr>
          </tbody>
        </table>
      </section>
    </DialogContent>
  </Dialog>
</template>
