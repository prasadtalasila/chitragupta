<script setup lang="ts">
import { onMounted, ref } from "vue";

import { getSpecStatus } from "@/api/book";
import { listDrafts, listVersions } from "@/api/drafts";
import type { SpecBooksPayload } from "@/api/generated/draft/spec/status";
import { Button } from "@/components/ui/button";
import { useDraftTitlesStore } from "@/stores/draftTitles";
import { folderOf, listed, versionLine } from "@/versions/format";

import FieldControl from "./FieldControl.vue";
import type { Field, Values } from "./fields";

const values = defineModel<Values>({ required: true });
const props = withDefaults(defineProps<{ fields: Field[]; problems: Record<string, string>; busy: boolean; action?: string; draft?: string }>(), {
  action: "Run",
  draft: undefined,
});
const emit = defineEmits<{ submit: [] }>();

const suggestions = ref<Record<string, string[]>>({});
const labels = ref<Record<string, string>>({});
const titles = useDraftTitlesStore();

function idOf(field: Field, part = ""): string {
  return `command-field-${field.name}${part}`;
}

function describedBy(field: Field): string {
  return [field.help && idOf(field, "-help"), field.hint && idOf(field, "-hint"), props.problems[field.name] && idOf(field, "-problem")]
    .filter(Boolean)
    .join(" ");
}

function suggestOf(field: Field): string | undefined {
  return suggestions.value[field.name]?.length ? idOf(field, "-suggest") : undefined;
}

function add(field: Field): void {
  (values.value[field.name] as string[]).push("");
}

function remove(field: Field, index: number): void {
  (values.value[field.name] as string[]).splice(index, 1);
}

// Strings a payload gave, never composed; a field works the same without them.
async function suggest(name: string, load: () => Promise<string[]>): Promise<void> {
  if (!props.fields.some((field) => field.name === name)) return;
  try {
    const found = await load();
    suggestions.value = { ...suggestions.value, [name]: found };
  } catch {
    return;
  }
}

onMounted(() => {
  void suggest("draft", async () => {
    const listed = (await listDrafts()).dossiers;
    titles.remember(listed);
    return listed.flatMap((entry) => (entry.draft ? [entry.draft] : []));
  });
  void suggest("book", async () => ((await getSpecStatus({ all: "true" })) as SpecBooksPayload).books.map((entry) => entry.book));
  const draft = props.draft;
  if (!draft) return;
  const versions = (rollable: boolean) => async () => {
    const shown = listed((await listVersions(draft)).dossier_versions, draft).filter((entry) => !rollable || entry.has_dossier);
    labels.value = { ...labels.value, ...Object.fromEntries(shown.map((entry) => [folderOf(entry), versionLine(entry)])) };
    return shown.reverse().map(folderOf);
  };
  void suggest("against", versions(false));
  void suggest("at", versions(false));
  void suggest("version", versions(true));
});
</script>

<template>
  <form class="flex flex-col gap-4" novalidate @submit.prevent="emit('submit')">
    <div v-for="field in fields" :key="field.name" :data-field="field.name" class="flex flex-col gap-1">
      <label v-if="field.kind === 'bool'" class="flex items-center gap-2 text-sm font-medium">
        <input
          :id="idOf(field)"
          v-model="values[field.name]"
          type="checkbox"
          role="switch"
          :aria-describedby="describedBy(field)"
          class="size-4"
        >
        {{ field.label }}
      </label>
      <template v-else>
        <label :for="idOf(field)" class="text-sm font-medium">
          {{ field.label }}<span v-if="field.required" class="text-muted-foreground"> (required)</span>
        </label>
        <ul v-if="field.many" class="flex flex-col gap-1">
          <li v-for="(_, index) in (values[field.name] as string[])" :key="index" class="flex items-center gap-2">
            <FieldControl
              :id="index ? idOf(field, `-${index}`) : idOf(field)"
              v-model="(values[field.name] as string[])[index]!"
              :field="field"
              :label="index ? `${field.label} ${index + 1}` : undefined"
              :describedby="describedBy(field)"
              :invalid="Boolean(problems[field.name])"
              :suggest="suggestOf(field)"
              class="flex-1"
            />
            <Button
              v-if="(values[field.name] as string[]).length > 1"
              type="button"
              variant="ghost"
              size="sm"
              :aria-label="`Remove ${field.label} ${index + 1}`"
              @click="remove(field, index)"
            >
              Remove
            </Button>
          </li>
          <li>
            <Button type="button" variant="outline" size="sm" @click="add(field)">Add another {{ field.label.toLowerCase() }}</Button>
          </li>
        </ul>
        <FieldControl
          v-else
          :id="idOf(field)"
          v-model="(values[field.name] as string)"
          :field="field"
          :describedby="describedBy(field)"
          :invalid="Boolean(problems[field.name])"
          :suggest="suggestOf(field)"
        />
      </template>
      <datalist v-if="suggestOf(field)" :id="suggestOf(field)">
        <option v-for="path in suggestions[field.name]" :key="path" :value="path" :label="field.name === 'draft' ? titles.titleOf(path) : labels[path]" />
      </datalist>
      <p v-if="field.help" :id="idOf(field, '-help')" class="text-muted-foreground text-xs">{{ field.help }}</p>
      <p v-if="field.hint" :id="idOf(field, '-hint')" class="text-muted-foreground text-xs">{{ field.hint }}</p>
      <p v-if="problems[field.name]" :id="idOf(field, '-problem')" role="alert" class="text-destructive text-xs">{{ problems[field.name] }}</p>
    </div>
    <div>
      <Button type="submit" :disabled="busy" :aria-busy="busy || undefined">{{ busy ? "Running" : action }}</Button>
    </div>
  </form>
</template>
