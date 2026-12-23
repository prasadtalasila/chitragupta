import { computed, reactive, ref } from "vue";

import { noticeOf } from "@/agent/problems";
import { askedOnceMore, notReady, showAgent } from "@/agent/ready";
import type { ActionRow } from "@/api/generated/draft/actions/list";
import { askRewrite, type RewritePlace, type RewriteRequest } from "@/api/rewrite";
import { useAgentStore } from "@/stores/agent";

import { useRewriteStore } from "./store";
import { cannotRewrite, spanOf } from "./where";

const CHANGED = "The selection or the text changed, so nothing was sent.";

export interface AskEditor {
  selection(): { from: number; to: number } | null;
  text(): string;
  unsaved(): boolean;
  // Of the saved file the editor holds.
  fingerprint(): string;
  deselect(): void;
  focus(): void;
}

// What was selected when the person asked, and the text it was read from.
export interface Taken {
  place: RewritePlace;
  from: number;
  to: number;
  text: string;
}

export interface RewriteAsk {
  readonly actions: ActionRow[];
  readonly cannotAsk: string | null;
  // Why the last request was refused.
  refused: string | null;
  take(): Taken | null;
  // Whether the server accepted the request. `taken`: what was selected earlier, when something came between; the
  // request is not sent unless that still stands.
  run(action: string, taken?: Taken | null): Promise<boolean>;
  own(words: string, taken?: Taken | null): Promise<boolean>;
}

export function useRewriteAsk(draft: () => string, editor: () => AskEditor): RewriteAsk {
  const agent = useAgentStore();
  const store = useRewriteStore();
  const refused = ref<string | null>(null);
  const cannotAsk = computed(() => notReady(store.asking));

  // Null when nothing here can be asked about: the bar and its forms say why.
  function take(): Taken | null {
    const at = editor().selection();
    const text = editor().text();
    if (!at || editor().unsaved() || cannotRewrite(text, at.from, at.to, draft().endsWith(".tex")) !== null) return null;
    return { place: { draft: draft(), expect: editor().fingerprint(), span: spanOf(text, at.from, at.to) }, ...at, text };
  }

  const stands = ({ from, to, text }: Taken) => {
    const now = editor().selection();
    return now?.from === from && now.to === to && editor().text() === text;
  };

  async function ask(request: RewriteRequest, taken: Taken | null): Promise<boolean> {
    refused.value = null;
    if (cannotAsk.value !== null || !taken || take() === null) return false;
    if (!stands(taken)) {
      refused.value = CHANGED;
      return false;
    }
    store.asking = true;
    showAgent();
    try {
      const { id } = await askedOnceMore(() => askRewrite(agent.tab, taken.place, request, agent.choice));
      store.asked.push({ id, draft: taken.place.draft });
      if (stands(taken)) editor().deselect();
      return true;
    } catch (error) {
      refused.value = noticeOf(error);
      // The action may have been deleted or renamed elsewhere.
      if ("action" in request) void store.load();
      return false;
    } finally {
      store.asking = false;
    }
  }

  return reactive({
    actions: computed(() => store.rows),
    cannotAsk,
    refused,
    take,
    run: (action: string, taken: Taken | null = take()) => ask({ action }, taken),
    own: (words: string, taken: Taken | null = take()) => ask({ instruction: words }, taken),
  });
}
