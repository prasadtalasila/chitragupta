<script setup lang="ts">
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { CARD_SHORTCUT } from "@/cards/keys";
import { keysFor, platformOf, SHORTCUTS } from "@/keys/shortcuts";
import { useShellStore } from "@/stores/shell";

const shell = useShellStore();
const platform = platformOf(navigator);
// The cards chord is matched by the lazily loaded panel, not by SHORTCUTS; listed beside the mode switch.
const rows = SHORTCUTS.flatMap((row) => (row.action === "mode" ? [row, CARD_SHORTCUT] : [row]));
</script>

<template>
  <Dialog v-model:open="shell.shortcutsOpen">
    <DialogContent class="max-h-[85dvh] overflow-y-auto sm:max-w-xl">
      <DialogHeader>
        <DialogTitle>Keyboard shortcuts</DialogTitle>
        <DialogDescription>They work anywhere on the page, text boxes included.</DialogDescription>
      </DialogHeader>
      <table class="w-full text-left text-sm">
        <thead>
          <tr>
            <th scope="col" class="pe-4 pb-2">Keys</th>
            <th scope="col" class="pb-2">Action</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in rows" :key="row.keys + row.description" class="border-t align-top">
            <td class="py-2 pe-4 whitespace-nowrap"><kbd class="font-mono">{{ keysFor(row, platform) }}</kbd></td>
            <td class="py-2">{{ row.description }}</td>
          </tr>
        </tbody>
      </table>
    </DialogContent>
  </Dialog>
</template>
