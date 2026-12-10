import { computed, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import { draftOf, notADraft } from "@/lib/draftUrls";
import { useLandingStore } from "@/stores/landing";
import { useShellStore } from "@/stores/shell";

// A draft view's path from the dossier list, as the draft screen reads it; a key no dossier lists goes home.
export function useDraftKey(found: (draft: string) => Promise<void>) {
  const route = useRoute();
  const router = useRouter();
  const landing = useLandingStore();
  const shell = useShellStore();
  const key = computed(() => String(route.params.key));
  const draft = ref("");

  watch(
    key,
    async (wanted) => {
      const path = await landing.lookup((entries) => draftOf(wanted, entries));
      if (key.value !== wanted) return;
      if (!path) {
        if (landing.listed === "ready") shell.landingNotice = notADraft(wanted);
        void router.replace("/");
        return;
      }
      draft.value = path;
      await found(path);
    },
    { immediate: true },
  );
  return { key, draft };
}
