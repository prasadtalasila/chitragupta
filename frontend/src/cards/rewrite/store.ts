import { defineStore } from "pinia";
import { ref } from "vue";

import { deleteAction, listActions, saveAction } from "@/api/actions";
import type { ActionRow } from "@/api/generated/draft/actions/list";
import { writeProblem } from "@/api/problems";

// A request the server accepted. Its `rewrite` events, which say the rest, name it by `id`.
export interface AskedRewrite {
  id: string;
  draft: string;
}

// The core still takes an action's earlier name for it (`core/draft/actions.py`).
const ONCE: Readonly<Record<string, string>> = { ground: "Ground it" };

const folded = (name: string) => name.trim().split(/\s+/).join(" ").toLowerCase();

// The project's actions, and what the bar asked for, in this page's memory alone.
export const useRewriteStore = defineStore("rewrite", () => {
  const rows = ref<ActionRow[]>([]);
  const problem = ref<string | null>(null);
  const asking = ref(false);
  // Oldest first. The Rewrite card takes each out once it holds its thread.
  const asked = ref<AskedRewrite[]>([]);
  // What is typed in the Ask for… form, kept while the bar is closed.
  const words = ref("");
  let turn = 0;
  let answered = 0;

  // A read older than an answer already shown is dropped; a write's own list never is.
  async function shown(request: Promise<ActionRow[]>, wrote: boolean): Promise<string | null> {
    const mine = ++turn;
    try {
      const found = await request;
      if (wrote || mine > answered) [answered, rows.value, problem.value] = [mine, found, null];
      return null;
    } catch (error) {
      return writeProblem(error);
    }
  }

  async function load(): Promise<void> {
    problem.value = await shown(listActions(), false);
  }

  // The core folds a name's case and spaces, and knows a built-in action by its id too.
  function named(name: string): ActionRow | undefined {
    return rows.value.find((row) => [row.id, row.label, ONCE[row.id] ?? row.id].some((one) => folded(one) === folded(name)));
  }

  return {
    rows,
    problem,
    asking,
    asked,
    words,
    load,
    named,
    // Each answers why it was refused, or null.
    save: (name: string, instruction: string) => shown(saveAction(name.trim(), instruction.trim()), true),
    remove: (id: string) => shown(deleteAction(id), true),
  };
});
