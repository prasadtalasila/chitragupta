<script setup lang="ts">
import { PanelLeftOpen } from "lucide-vue-next";
import { computed, ref } from "vue";
import { RouterLink, useRoute, useRouter } from "vue-router";

import CommandList from "@/commands/CommandList.vue";
import CommandView from "@/commands/CommandView.vue";
import type { Query } from "@/commands/fields";
import { Button } from "@/components/ui/button";
import { match, platformOf } from "@/keys/shortcuts";
import PaneSection from "@/panes/PaneSection.vue";
import ScreenLayout from "@/shell/ScreenLayout.vue";
import { keyOf, nameOf, useCommandsStore, viewAt } from "@/stores/commands";
import { useLayoutStore } from "@/stores/layout";
import { useShellStore } from "@/stores/shell";

const route = useRoute();
const router = useRouter();
const commands = useCommandsStore();
const layout = useLayoutStore();
const shell = useShellStore();
const platform = platformOf(navigator);
const shown = ref<InstanceType<typeof CommandView> | null>(null);

const leaf = computed(() => String(route.params.leaf ?? ""));
const view = computed(() => viewAt(leaf.value));
const title = computed(() => (view.value ? nameOf(view.value) : "Commands"));

// The form's values ride on the query, so a view is linkable; filling the form from it runs nothing.
function changed(query: Query): void {
  commands.remember(keyOf(view.value!), query);
  void router.replace({ path: route.path, query });
}

// Ctrl+Enter (Cmd+Enter on macOS) runs the view from anywhere inside it.
function keyed(event: KeyboardEvent): void {
  if (match(event, platform) !== "send") return;
  event.preventDefault();
  void shown.value!.run();
}
</script>

<template>
  <ScreenLayout screen="commands" side-title="Commands">
    <template #side>
      <PaneSection pane="commands" title="Commands">
        <CommandList :current="view ? keyOf(view) : null" @chosen="shell.corpusDrawerOpen = false" />
      </PaneSection>
    </template>
    <template #flex>
      <PaneSection pane="view" :title="title" lead>
        <template #start>
          <Button v-if="layout.tier === 'medium'" variant="outline" size="sm" @click="shell.corpusDrawerOpen = true">
            <PanelLeftOpen aria-hidden="true" />All commands
          </Button>
          <Button v-else-if="layout.tier === 'narrow' && view" variant="outline" size="sm" as-child>
            <RouterLink to="/commands">All commands</RouterLink>
          </Button>
        </template>
        <div v-if="view" data-command-host @keydown="keyed">
          <CommandView :key="view.path" ref="shown" :view="view" :query="route.query" @change="changed" />
        </div>
        <template v-else>
          <p v-if="leaf" role="alert" class="mb-3">No command view is called {{ leaf }}.</p>
          <p v-if="layout.tier === 'wide'" class="text-muted-foreground">Choose a command from the list to see its form.</p>
          <CommandList v-else :current="null" />
        </template>
      </PaneSection>
    </template>
  </ScreenLayout>
</template>
