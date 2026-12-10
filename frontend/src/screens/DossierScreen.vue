<script setup lang="ts">
import { PanelLeftOpen } from "lucide-vue-next";
import { computed, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import { getDossierFiles } from "@/api/dossierFile";
import type { DossierFileEntry } from "@/api/generated/api/dossier-files";
import { loadProblem } from "@/api/problems";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import DossierFiles from "@/dossier/DossierFiles.vue";
import { draftOf, draftUrl, notADraft } from "@/lib/draftUrls";
import PaneSection from "@/panes/PaneSection.vue";
import PaneCollapse from "@/shell/PaneCollapse.vue";
import ScreenLayout from "@/shell/ScreenLayout.vue";
import { useLandingStore } from "@/stores/landing";
import { useLayoutStore } from "@/stores/layout";
import { useShellStore } from "@/stores/shell";
import DraftDocument from "@/workspace/DraftDocument.vue";
import { type Mode, modeOf } from "@/workspace/modes";

const OFFLINE = "The server is not answering.";

const route = useRoute();
const router = useRouter();
const landing = useLandingStore();
const layout = useLayoutStore();
const shell = useShellStore();
const key = computed(() => String(route.params.key));
const draft = ref("");
const files = ref<DossierFileEntry[] | null>(null);
const problem = ref<string | null>(null);
const dirty = ref(false);
const asking = ref<string | null>(null);
const shown = ref<InstanceType<typeof DraftDocument> | null>(null);

const current = computed(() => (route.params.file ? String(route.params.file) : (files.value?.[0]?.name ?? null)));
const entry = computed(() => files.value?.find((found) => found.name === current.value) ?? null);
const mode = computed<Mode>(() => (entry.value?.editable ? modeOf(route.query.mode) : "read"));

async function loadFiles(path: string): Promise<void> {
  try {
    files.value = (await getDossierFiles(path)).files;
  } catch (error) {
    problem.value = loadProblem(error, "list") ?? OFFLINE;
  }
}

// The draft's path from the dossier list, as the draft screen reads it; a key no dossier lists goes home.
watch(
  key,
  async (wanted) => {
    const found = await landing.lookup((entries) => draftOf(wanted, entries));
    if (key.value !== wanted) return;
    if (!found) {
      if (landing.listed === "ready") shell.landingNotice = notADraft(wanted);
      void router.replace("/");
      return;
    }
    draft.value = found;
    await loadFiles(found);
  },
  { immediate: true },
);

function open(name: string): void {
  shell.corpusDrawerOpen = false;
  if (name !== current.value) dirty.value = false;
  void router.replace({ path: draftUrl(key.value, "dossier", name), query: layout.tier === "narrow" ? { pane: "file" } : {} });
}

// Unsaved edits are asked about first; the editor would otherwise keep them out of sight.
function choose(name: string): void {
  if (dirty.value && name !== current.value) asking.value = name;
  else open(name);
}

async function discard(): Promise<void> {
  const name = asking.value!;
  asking.value = null;
  await shown.value?.drop();
  open(name);
}

function setMode(next: Mode): void {
  void router.replace({ path: route.path, query: { ...route.query, mode: next === "read" ? undefined : next } });
}

function showFiles(): void {
  if (layout.sideShown && !layout.yielded) layout.setCollapsed("files", false);
  else shell.corpusDrawerOpen = true;
}
</script>

<template>
  <ScreenLayout screen="dossier" side-title="Dossier files">
    <template #side>
      <PaneSection pane="files" title="Dossier">
        <template #end><PaneCollapse pane="files" class="ms-auto" /></template>
        <DossierFiles v-if="files" :files="files" :current="current" :draft-key="key" @choose="choose" />
      </PaneSection>
    </template>
    <template #narrow>
      <PaneSection pane="files" title="Dossier">
        <DossierFiles v-if="files" :files="files" :current="current" :draft-key="key" @choose="choose" />
      </PaneSection>
    </template>
    <template #strip>
      <button
        type="button"
        aria-label="Show the file list"
        class="hover:bg-accent focus-visible:ring-ring flex h-full w-full flex-col items-center gap-2 py-2 outline-none focus-visible:ring-2"
        @click="showFiles"
      >
        <PanelLeftOpen aria-hidden="true" class="size-4" />
        <span class="text-muted-foreground text-xs font-semibold tracking-wide uppercase [writing-mode:vertical-rl]">Files</span>
      </button>
    </template>
    <template #flex>
      <PaneSection pane="file" :title="current ?? 'Dossier'" lead>
        <template #end>
          <p v-if="entry && !entry.editable" class="text-muted-foreground ms-auto text-xs">Read only: the pipeline writes this file</p>
          <div v-else-if="entry" role="group" aria-label="Show the file as" class="ms-auto flex gap-1">
            <Button size="sm" :variant="mode === 'read' ? 'default' : 'outline'" :aria-pressed="mode === 'read'" @click="setMode('read')">Read</Button>
            <Button size="sm" :variant="mode === 'edit' ? 'default' : 'outline'" :aria-pressed="mode === 'edit'" @click="setMode('edit')">Edit</Button>
          </div>
        </template>
        <p v-if="problem" role="alert">{{ problem }}</p>
        <p v-else-if="!files" role="status">Loading the dossier's files…</p>
        <p v-else-if="!current" role="status">This dossier has no files yet.</p>
        <DraftDocument
          v-else
          :key="current"
          ref="shown"
          :draft="draft"
          :name="current"
          :mode="mode"
          :read-only="!entry?.editable"
          class="min-h-0 flex-1"
          @mode="setMode"
          @dirty="dirty = $event"
        />
      </PaneSection>
    </template>
  </ScreenLayout>
  <Dialog :open="asking !== null" @update:open="(open) => open || (asking = null)">
    <DialogContent>
      <DialogHeader>
        <DialogTitle>Open {{ asking }}?</DialogTitle>
        <DialogDescription>You have unsaved changes to {{ current }}.</DialogDescription>
      </DialogHeader>
      <DialogFooter>
        <Button variant="outline" @click="asking = null">Keep editing</Button>
        <Button @click="discard">Discard and open {{ asking }}</Button>
      </DialogFooter>
    </DialogContent>
  </Dialog>
</template>
