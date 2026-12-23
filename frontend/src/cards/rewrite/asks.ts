import { computed, reactive, ref } from "vue";

import { noticeOf } from "@/agent/problems";
import { askedOnceMore, notReady, showAgent } from "@/agent/ready";
import type { ActionRow } from "@/api/generated/draft/actions/list";
import { askRewrite, type RewriteRequest } from "@/api/rewrite";
import { useAgentStore } from "@/stores/agent";

import { useRewriteStore } from "./store";
import { spanOf } from "./where";

export interface AskEditor {
  selection(): { from: number; to: number } | null;
  text(): string;
  // Of the saved file the editor holds.
  fingerprint(): string;
  deselect(): void;
  focus(): void;
}

export interface RewriteAsk {
  readonly actions: ActionRow[];
  readonly cannotAsk: string | null;
  // Why the last request was refused.
  refused: string | null;
  // Whether the server accepted the request.
  run(action: string): Promise<boolean>;
  own(words: string): Promise<boolean>;
}

export function useRewriteAsk(draft: () => string, editor: () => AskEditor): RewriteAsk {
  const agent = useAgentStore();
  const store = useRewriteStore();
  const refused = ref<string | null>(null);
  const cannotAsk = computed(() => notReady(store.asking));

  async function ask(request: RewriteRequest): Promise<boolean> {
    const at = editor().selection();
    if (cannotAsk.value !== null || !at) return false;
    const text = editor().text();
    const place = { draft: draft(), expect: editor().fingerprint(), span: spanOf(text, at.from, at.to) };
    store.asking = true;
    refused.value = null;
    showAgent();
    try {
      const { id } = await askedOnceMore(() => askRewrite(agent.tab, place, request, agent.choice));
      store.asked.push({ id, draft: place.draft });
      const now = editor().selection();
      if (now?.from === at.from && now.to === at.to && editor().text() === text) editor().deselect();
      return true;
    } catch (error) {
      refused.value = noticeOf(error);
      return false;
    } finally {
      store.asking = false;
    }
  }

  return reactive({
    actions: computed(() => store.rows),
    cannotAsk,
    refused,
    run: (action: string) => ask({ action }),
    own: (words: string) => ask({ instruction: words }),
  });
}
