import { defineStore } from "pinia";
import { computed, ref } from "vue";

import { findGrouped } from "@/api/explorer";
import type { LedgerFound } from "@/api/generated/corpus/ledger";
import type { QueryListPayload } from "@/api/generated/draft/query/list";
import { isSearchBox } from "@/search/focus";
import { type Outcome, schedule } from "@/search/schedule";

export type Choice =
  | { kind: "citekey" | "title"; citekey: string; label: string }
  | { kind: "author"; name: string; label: string }
  | { kind: "all"; text: string; label: string }
  | { kind: "query"; text: string; label: string }
  | { kind: "saved"; id: string; label: string; at: string };

export type Group = "citekeys" | "authors" | "titles";
export type BoxMode = "find" | "query";

export function optionId(index: number): string {
  return `quick-option-${index}`;
}

export const GROUP_TITLES: Readonly<Record<Group, string>> = { citekeys: "Citekeys", authors: "Authors", titles: "Titles" };

type Answer = LedgerFound | QueryListPayload["queries"];

// Loaded on the first use: the initial JS has little room left.
async function savedMatching(text: string): Promise<Answer> {
  return (await (await import("@/api/savedQueries")).listQueries(text)).queries;
}

async function papersMatching(text: string): Promise<Answer> {
  const answer = await findGrouped(text);
  if (answer.view !== "found") throw new Error("no ledger");
  return answer;
}

// The top bar's box: papers to go to in Find, and the query itself with the saved ones like it in Query.
export const useQuickStore = defineStore("quick", () => {
  const mode = ref<BoxMode>("find");
  const text = ref("");
  const found = ref<LedgerFound | null>(null);
  const saved = ref<QueryListPayload["queries"]>([]);
  const open = ref(false);
  const active = ref<number | null>(null);
  const asked = computed(() => text.value.trim());

  const groups = computed<[Group, Choice[]][]>(() => {
    if (found.value === null) return [];
    const shown = found.value;
    return [
      ["citekeys", shown.citekeys.map((row): Choice => ({ kind: "citekey", citekey: row.citekey, label: row.citekey }))],
      ["authors", shown.authors.map((author): Choice => ({ kind: "author", name: author.name, label: `${author.name} (${author.papers})` }))],
      ["titles", shown.titles.map((row): Choice => ({ kind: "title", citekey: row.citekey, label: row.title ?? row.citekey }))],
    ];
  });
  const choices = computed<Choice[]>(() => {
    if (!asked.value) return [];
    if (mode.value === "query") {
      const kept = saved.value.map((row): Choice => ({ kind: "saved", id: row.id, label: row.query, at: row.saved_at }));
      return [{ kind: "query", text: asked.value, label: asked.value }, ...kept];
    }
    const papers = groups.value.flatMap(([, listed]) => listed);
    return papers.length ? [...papers, { kind: "all", text: asked.value, label: "Show all in Find" }] : [];
  });

  function forget(): void {
    found.value = null;
    saved.value = [];
  }

  function deliver(_text: string, outcome: Outcome<Answer>): void {
    forget();
    if (!outcome.ok) {
      if (mode.value === "find") open.value = false;
      return;
    }
    if (Array.isArray(outcome.value)) saved.value = outcome.value;
    else {
      found.value = outcome.value;
      active.value = null;
    }
    // A late answer must not reopen the popup once focus has left the box: it would take the next Esc.
    open.value = isSearchBox(document.activeElement);
  }

  const lane = schedule((sent) => (mode.value === "query" ? savedMatching(sent) : papersMatching(sent)), deliver, () => asked.value);

  function type(value: string): void {
    text.value = value;
    if (!asked.value) return close();
    if (mode.value === "query") {
      // The query is offered at once; the saved ones like it come later.
      active.value = 0;
      open.value = true;
    }
    lane.type(asked.value);
  }

  function close(): void {
    open.value = false;
    active.value = null;
  }

  function clear(): void {
    lane.cancel();
    text.value = "";
    forget();
    close();
  }

  function become(next: BoxMode): void {
    const held = text.value;
    clear();
    mode.value = next;
    type(held);
  }

  // Across every group, stopping at either end.
  function move(by: 1 | -1): void {
    if (!choices.value.length) return;
    open.value = true;
    const last = choices.value.length - 1;
    active.value = active.value === null ? (by === 1 ? 0 : last) : Math.min(last, Math.max(0, active.value + by));
  }

  return { mode, text, found, open, active, groups, choices, type, close, clear, become, move };
});
