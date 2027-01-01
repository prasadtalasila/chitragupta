<script setup lang="ts">
import { computed, provide, reactive, ref, watch } from "vue";
import { useRouter } from "vue-router";

import { writeProblem } from "@/api/problems";
import { confirmThen } from "@/authored/confirm";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { draftLocation } from "@/lib/draftUrls";
import { useProfileStore } from "@/stores/profile";

import type { Genre } from "./genres";
import ArgumentStep from "./new/ArgumentStep.vue";
import BasicsStep from "./new/BasicsStep.vue";
import { allBlockers, blankForm, blockers, requestBody } from "./new/newDraft";
import OutlineStep from "./new/OutlineStep.vue";
import ScopeStep from "./new/ScopeStep.vue";
import { FORM } from "./new/useForm";
import { suggestedFile } from "./slug";

const open = defineModel<boolean>("open", { required: true });
const props = defineProps<{ genre: Genre }>();

const router = useRouter();
const profile = useProfileStore();
const form = reactive(blankForm());
provide(FORM, form);
const step = ref<1 | 2 | 3 | 4>(1);
const edited = ref(false);
const problem = ref("");
const creating = ref(false);

// On a phone each tab keeps the width of its words, and those that do not fit go to the next row.
const ROOMY = "max-sm:h-auto max-sm:flex-auto max-sm:px-3 max-sm:whitespace-normal";
const STEPS = ["1 Basics", "2 Reader & scope", "3 Argument", "4 Outline"] as const;
const lost = computed(() => profile.problem === null && profile.lost(form.card));
const reasons = computed(() => (step.value === 4 || !form.advanced ? allBlockers(form, props.genre, lost.value) : blockers(form, props.genre, step.value, lost.value)));
const ready = computed(() => reasons.value.length === 0 && !creating.value);
const last = computed(() => !form.advanced || step.value === 4);

watch(() => form.title, (text) => {
  if (!edited.value) form.file = suggestedFile(text, props.genre.suffix);
});
watch(open, (now) => {
  if (!now) return;
  Object.assign(form, blankForm());
  step.value = 1;
  edited.value = false;
  problem.value = "";
});

function go(delta: number): void {
  step.value = (step.value + delta) as 1 | 2 | 3 | 4;
}

async function create(): Promise<void> {
  const body = requestBody(form, props.genre);
  creating.value = true;
  problem.value = "";
  try {
    const result = await confirmThen("/api/draft/dossier/init/draft", body, { action: "Create draft" });
    if (result === null) return;
    await router.push(await draftLocation(body.draft, form.advanced ? { step: "outline", retrieval: "open" } : body.skeleton ? { step: "skeleton" } : {}));
    open.value = false;
  } catch (error) {
    problem.value = writeProblem(error);
  } finally {
    creating.value = false;
  }
}
</script>

<template>
  <Dialog v-model:open="open">
    <DialogContent class="max-h-[calc(100dvh-1rem)] grid-cols-[minmax(0,1fr)] overflow-y-auto sm:max-w-2xl">
      <DialogHeader>
        <DialogTitle>New {{ genre.label.toLowerCase() }}</DialogTitle>
        <DialogDescription>Nothing goes to the agent until you hand it over.</DialogDescription>
      </DialogHeader>
      <Tabs activation-mode="manual" :model-value="form.advanced ? 'advanced' : 'simple'" @update:model-value="form.advanced = $event === 'advanced'">
        <TabsList aria-label="How much to fill in" class="max-sm:h-auto max-sm:max-w-full max-sm:flex-wrap">
          <TabsTrigger value="simple" :class="ROOMY">Simple</TabsTrigger>
          <TabsTrigger value="advanced" :class="ROOMY">Advanced</TabsTrigger>
        </TabsList>
      </Tabs>
      <Tabs v-if="form.advanced" activation-mode="manual" :model-value="String(step)" @update:model-value="step = Number($event) as 1 | 2 | 3 | 4">
        <TabsList aria-label="Steps" class="h-auto w-full flex-wrap justify-start">
          <TabsTrigger v-for="(label, index) in STEPS" :key="label" :value="String(index + 1)" :class="ROOMY">{{ label }}</TabsTrigger>
        </TabsList>
      </Tabs>
      <form class="flex flex-col gap-3" @submit.prevent="last && ready && create()">
        <BasicsStep v-show="step === 1 || !form.advanced" :genre="genre" @typed-file="edited = true" />
        <template v-if="form.advanced">
          <ScopeStep v-show="step === 2" />
          <ArgumentStep v-show="step === 3" />
          <OutlineStep v-if="step === 4" :genre="genre" />
        </template>
        <ul v-if="reasons.length" id="new-draft-reasons" class="text-muted-foreground list-disc ps-5 text-xs">
          <li v-for="reason in reasons" :key="reason">{{ reason }}</li>
        </ul>
        <p id="new-draft-problem" role="alert" class="text-destructive text-sm">{{ problem }}</p>
        <DialogFooter>
          <Button v-if="form.advanced && step > 1" type="button" variant="outline" @click="go(-1)">Back</Button>
          <Button v-if="!last" type="button" :disabled="!ready" @click="go(1)">Next</Button>
          <Button v-else type="submit" :disabled="!ready" aria-describedby="new-draft-reasons">Create draft</Button>
        </DialogFooter>
      </form>
    </DialogContent>
  </Dialog>
</template>
