<script setup lang="ts">
import { computed, ref, watch } from "vue";

import { COPY } from "@/api/profile";
import { askConfirm, postAuthored } from "@/api/authored";
import { writeProblem } from "@/api/problems";
import { Button } from "@/components/ui/button";
import { Dialog, DialogClose, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { useConsoleStore } from "@/stores/console";

const NAME = /^[a-z0-9]+(-[a-z0-9]+)*$/;
const LONGEST = 40;

const open = defineModel<boolean>("open", { required: true });
const props = defineProps<{ name: string; title: string }>();
const emit = defineEmits<{ copied: [name: string] }>();
const typed = ref("");
const problem = ref<string | null>(null);
const busy = ref(false);
const fits = computed(() => typed.value.length <= LONGEST && NAME.test(typed.value));

watch(open, () => ([typed.value, problem.value] = ["", null]));
watch(typed, () => (problem.value = null));

// The new name typed here is the person's confirmation, so the server's is asked for and answered in one go; what it
// says of a name it refuses is shown in the form.
async function create(): Promise<void> {
  if (!fits.value || busy.value) return;
  const [body, log] = [{ name: props.name, new_name: typed.value }, useConsoleStore()];
  busy.value = true;
  try {
    const asked = await askConfirm(COPY, body);
    if (asked.blocked) return void (problem.value = asked.text);
    log.payload((await postAuthored(COPY, body, asked.expect)).payload, false);
    open.value = false;
    emit("copied", body.new_name);
  } catch (error) {
    problem.value = writeProblem(error);
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <Dialog v-model:open="open">
    <DialogContent data-copy-card>
      <form class="grid gap-4" @submit.prevent="create">
        <DialogHeader>
          <DialogTitle>Copy {{ title }} to edit</DialogTitle>
          <DialogDescription>The copy is yours to change, and {{ title }} stays as it is. The copy keeps that title until you change it in its Title box.</DialogDescription>
        </DialogHeader>
        <slot />
        <div class="flex flex-col gap-1 text-sm">
          <label for="copy-card-name" class="font-semibold">Name of the copy</label>
          <input id="copy-card-name" v-model="typed" name="new_name" autocomplete="off" autocapitalize="none" spellcheck="false" :aria-invalid="Boolean(typed) && !fits" aria-describedby="copy-card-hint" class="border-input bg-background aria-invalid:border-destructive rounded-md border px-2 py-1" />
          <p id="copy-card-hint" class="text-muted-foreground text-xs">Lower-case letters, digits and single hyphens, at most {{ LONGEST }} characters, such as civil-engineers.</p>
        </div>
        <p v-if="problem" role="alert" class="text-destructive text-sm">{{ problem }}</p>
        <DialogFooter>
          <DialogClose as-child><Button type="button" variant="outline">Cancel</Button></DialogClose>
          <Button type="submit" :disabled="!fits || busy" aria-describedby="copy-card-hint">Create</Button>
        </DialogFooter>
      </form>
    </DialogContent>
  </Dialog>
</template>
