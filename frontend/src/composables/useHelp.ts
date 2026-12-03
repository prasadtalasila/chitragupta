import { computed } from "vue";
import { useRoute, useRouter } from "vue-router";

// The route's help query is the sheet's only record, so a Help page is linkable: absent is closed,
// empty is the contents, and anything else names a page.
export function useHelp() {
  const route = useRoute();
  const router = useRouter();
  const slug = computed<string | null>(() => {
    if (!("help" in route.query)) return null;
    const value = route.query.help;
    return typeof value === "string" ? value : "";
  });
  const show = (page = slug.value ?? "") => router.replace({ path: route.path, query: { ...route.query, help: page } });
  const hide = () => router.replace({ path: route.path, query: Object.fromEntries(Object.entries(route.query).filter(([name]) => name !== "help")) });
  return { slug, show, hide };
}
