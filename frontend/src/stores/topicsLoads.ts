import { computed, reactive, type Ref, ref } from "vue";

import type { TopicGraph } from "@/api/generated/api/topic-graph";
import type { DiscoverAround, DiscoverClusters, DiscoverGroups, DiscoverPath, DiscoverPayload, DiscoverWhy } from "@/api/generated/corpus/discover";
import { type Ask, discover, type DraftUse, getDraftUse, getTopicGraph } from "@/api/topics";
import { type Family, ORIGINS, type TopicsSettings } from "@/topics/query";

import { logged } from "./console";
import { type Loaded, loaded, type Request } from "./loaded";

function viewOf<T extends DiscoverPayload>(view: T["view"]) {
  return (payload: DiscoverPayload): T => {
    if (payload.view !== view) throw new Error(`shape: ${payload.view}`);
    return payload as T;
  };
}

function discovered(ask: Ask): Promise<DiscoverPayload> {
  return logged("corpus discover", discover(ask), { open: false });
}

function keyOf(ask: unknown): string {
  return JSON.stringify(ask);
}

function asking<T extends DiscoverPayload>(view: T["view"], ask: () => Ask | null): () => Request<T> | null {
  return () => {
    const found = ask();
    return found === null ? null : { key: keyOf(found), run: () => discovered(found).then(viewOf<T>(view)) };
  };
}

// `--path` refuses `--origins` and `--min-papers`: the stored next-hop matrices span the whole graph.
function answerAsk(settings: TopicsSettings, kept: Ask): { view: "path" | "why" | "clusters"; ask: Ask } | null {
  const answer = settings.answer;
  if (answer === "grid") return { view: "clusters", ask: { clusters: "true", inflation: settings.inflation.toFixed(1), ...kept } };
  if (settings.pins.length !== 2) return null;
  if (answer === "why") return { view: "why", ask: { why: settings.pins, ...kept } };
  if (answer === "path-overlap" || answer === "path-semantic") return { view: "path", ask: { path: settings.pins, family: answer.slice(5) } };
  return null;
}

// The whole graph, read once, and what the Topics and Papers filters leave of it, which the core decides.
function graphs(origins: Readonly<Ref<string | undefined>>, minPapers: Readonly<Ref<string | undefined>>) {
  const whole = loaded<TopicGraph>(() => ({ key: "", run: () => getTopicGraph() }));
  const some = loaded<TopicGraph>(() =>
    origins.value === undefined && minPapers.value === undefined ? null : { key: keyOf([origins.value, minPapers.value]), run: () => getTopicGraph(origins.value, minPapers.value) },
  );
  const filtered = computed(() => some.state !== "idle");
  const failed = computed(() => some.state === "error" || some.state === "offline");
  const now = computed(() => (filtered.value && whole.value !== null ? some : whole));
  const graph = reactive({
    // Never without the whole graph, from which the canvas and the popups draw.
    value: computed(() => (whole.value === null || failed.value ? null : (some.value ?? whole.value))),
    state: computed(() => now.value.state),
    problem: computed(() => now.value.problem),
    retry: () => now.value.retry(),
  }) as Loaded<TopicGraph>;
  return { whole, graph };
}

// Every answer the view shows, each asked of a route with the settings it depends on and nothing else.
export function loads(settings: TopicsSettings) {
  // Left out when every class is chosen, as `--origins` is left out.
  const origins = computed(() => (settings.origins.length === ORIGINS.length ? undefined : settings.origins.join(",")));
  const minPapers = computed(() => (settings.papers === 1 ? undefined : String(settings.papers)));
  const kept = computed<Ask>(() => ({ origins: origins.value, min_papers: minPapers.value }));
  const family = computed<Family | undefined>(() => (settings.families.length === 1 ? settings.families[0] : undefined));
  // Which view is on screen: only it asks for the topics around the pinned ones.
  const showing = ref<"table" | "graph" | null>(null);
  const aroundAsk = (view: "table" | "graph", limit?: string) => (settings.pins.length && showing.value === view ? { around: settings.pins, steps: settings.hops, family: family.value, ...kept.value, limit } : null);
  const asked = computed(() => answerAsk(settings, kept.value));
  return {
    ...graphs(origins, minPapers),
    showing,
    // The request behind `answered`, as its key.
    askedFor: computed(() => keyOf(asked.value)),
    // Kept apart from the graph: what the drafts decided, never merged into the overlap or semantic numbers.
    use: loaded<DraftUse[]>(() => ({ key: "", run: getDraftUse })),
    cut: loaded(asking<DiscoverGroups>("groups", () => ({ groups: String(settings.groups), ...kept.value }))),
    // What the graph draws, and what the table lists: every topic within the steps.
    around: loaded(asking<DiscoverAround>("around", () => aroundAsk("graph", settings.many === null ? undefined : String(settings.many))), { keep: true }),
    near: loaded(asking<DiscoverAround>("around", () => aroundAsk("table")), { keep: true }),
    answered: loaded<DiscoverPath | DiscoverWhy | DiscoverClusters>(() => {
      const found = asked.value;
      return found === null ? null : { key: keyOf(found.ask), run: () => discovered(found.ask).then(viewOf<DiscoverPath | DiscoverWhy | DiscoverClusters>(found.view)) };
    }),
  };
}

export type Loads = ReturnType<typeof loads>;
