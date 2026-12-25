<script setup lang="ts">
import { computed, ref, watch } from "vue";

import type { Options } from "@/stores/assemble";
import { Button } from "@/components/ui/button";
import { Dialog, DialogClose, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";

const open = defineModel<boolean>("open", { required: true });
const props = defineProps<{ title: string; author: string | null }>();
const emit = defineEmits<{ confirm: [options: Options] }>();

const name = ref("");
const pdf = ref(true);
const style = ref(false);
const verbatim = ref(false);
const named = computed(() => name.value.trim() !== "");

// Each opening starts again from the outline's own line: a name typed here is for one build only.
watch(open, (now) => {
  if (!now) return;
  name.value = props.author ?? "";
  [pdf.value, style.value, verbatim.value] = [true, false, false];
});

function focusCancel(event: Event): void {
  event.preventDefault();
  document.querySelector<HTMLElement>("[data-cancel]")?.focus();
}

function confirm(): void {
  const given = name.value.trim();
  open.value = false;
  emit("confirm", { ...(given !== (props.author ?? "") ? { author: given } : {}), pdf: pdf.value, style: style.value, verbatim: verbatim.value });
}
</script>

<!-- Focus starts on Cancel; only Assemble sends anything, and a click on it is the consent. -->
<template>
  <Dialog v-model:open="open">
    <DialogContent data-assemble-dialog @open-auto-focus="focusCancel">
      <DialogHeader>
        <DialogTitle>Assemble {{ title }}</DialogTitle>
        <DialogDescription>Runs on this machine. Writes under the book's rendered folder and its registry reports, and nothing else: no prose is written and no chapter is edited.</DialogDescription>
      </DialogHeader>
      <fieldset class="flex flex-col gap-1 text-sm">
        <legend class="font-semibold">Steps</legend>
        <label class="flex items-center gap-2"><input type="checkbox" checked disabled />Registries, back matter and chapter fragments</label>
        <label class="flex items-center gap-2"><input type="checkbox" checked disabled />Compose book.tex and book.md, and check its citations</label>
        <label class="flex items-center gap-2"><input v-model="pdf" type="checkbox" name="pdf" />Build the PDF (lualatex, bibtexu) and the index, and cut it per chapter</label>
        <label class="flex items-center gap-2"><input type="checkbox" checked disabled />Each chapter's Markdown and Word</label>
        <label class="flex items-center gap-2"><input v-model="style" type="checkbox" name="style" />Style check on every chapter <span class="text-muted-foreground">(advisory)</span></label>
        <label class="flex items-center gap-2"><input v-model="verbatim" type="checkbox" name="verbatim" />Verbatim scan on every chapter <span class="text-muted-foreground">(advisory; slow, and it rewrites each chapter's dossier sections table)</span></label>
      </fieldset>
      <label class="flex flex-col gap-1 text-sm">
        <span class="font-semibold">Author</span>
        <input v-model="name" type="text" name="author" autocomplete="off" class="border-input bg-background min-h-11 rounded-md border px-3" />
        <span class="text-muted-foreground text-xs">Filled from the outline's "- author:" line, and for this build only: to change it for good, edit the outline, which needs a new sign-off. With no name here and none in the outline, Assemble stays off. Nothing is invented.</span>
      </label>
      <p class="rounded-md border p-3 text-sm">Registry findings are shown and do not stop the run. A tool this machine lacks (TeX Live, pandoc, poppler) stops or skips its own step with a plain message.</p>
      <DialogFooter>
        <DialogClose as-child>
          <Button variant="outline" data-cancel>Cancel</Button>
        </DialogClose>
        <Button data-assemble-confirm :disabled="!named" @click="confirm">Assemble</Button>
      </DialogFooter>
    </DialogContent>
  </Dialog>
</template>
