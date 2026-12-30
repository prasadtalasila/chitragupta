<script setup lang="ts">
import { computed, onBeforeUnmount, onScopeDispose, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import { Button } from "@/components/ui/button";
import { useLookAgain } from "@/composables/useLookAgain";
import PaneSection from "@/panes/PaneSection.vue";
import CardEditor from "@/profiles/CardEditor.vue";
import CardList from "@/profiles/CardList.vue";
import { titleOf } from "@/profiles/cardText";
import ProfilesIcons from "@/profiles/ProfilesIcons.vue";
import ProfilesMenu from "@/profiles/ProfilesMenu.vue";
import { useCard } from "@/profiles/useCard";
import PaneCollapse from "@/shell/PaneCollapse.vue";
import ScreenLayout from "@/shell/ScreenLayout.vue";
import { useSidePane } from "@/shell/useSidePane";
import { useProfileStore } from "@/stores/profile";
import { useShellStore } from "@/stores/shell";

const LOSS = "Your unsaved changes to this card will be lost. Leave anyway?";

const route = useRoute();
const router = useRouter();
const shell = useShellStore();
const side = useSidePane();
const store = useProfileStore();
const writing = ref(false);
const name = computed(() => (route.name === "card" ? String(route.params.name) : null));
const card = useCard(() => name.value);
const title = computed(() => (name.value === null ? "Reader cards" : titleOf(card.text) || name.value));

void store.load();
onScopeDispose(useLookAgain(() => store.load()));

function hold(event: BeforeUnloadEvent): void {
  event.preventDefault();
}

// The tabs below 900px change the address and leave the card open.
const stop = router.beforeEach((to) => !card.dirty || (to.name === "card" && to.params.name === name.value) || window.confirm(LOSS));
watch(
  () => card.dirty,
  (now) => window[now ? "addEventListener" : "removeEventListener"]("beforeunload", hold),
);
onBeforeUnmount(() => {
  stop();
  window.removeEventListener("beforeunload", hold);
});
</script>

<template>
  <ScreenLayout screen="profiles" side-title="Profiles">
    <template #side>
      <PaneSection pane="profiles" title="Profiles">
        <template #end><PaneCollapse pane="profiles" class="ms-auto" /></template>
        <ProfilesMenu @chosen="shell.corpusDrawerOpen = false" />
      </PaneSection>
    </template>
    <template #narrow>
      <PaneSection pane="profiles" title="Profiles">
        <ProfilesMenu />
      </PaneSection>
    </template>
    <template #strip>
      <ProfilesIcons @open="side.open" />
    </template>
    <template #flex>
      <PaneSection pane="view" :title="title" lead>
        <template v-if="name === null" #end>
          <Button size="sm" class="ms-auto" data-new-card-button :aria-expanded="writing" @click="writing = !writing">New card…</Button>
        </template>
        <CardList v-if="name === null" v-model:writing="writing" />
        <CardEditor v-else-if="card.row" :key="name" :card="card" />
        <p v-else-if="card.unread" role="alert" class="text-destructive">{{ card.unread }}</p>
        <p v-else class="text-muted-foreground">Opening the card…</p>
      </PaneSection>
    </template>
  </ScreenLayout>
</template>
