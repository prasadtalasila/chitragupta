import { computed, reactive, ref, watch } from "vue";

import { acceptPreference, declinePreference, listPreferences, type PreferenceRow, type PreferencesPayload, type ProposalRow, removePreference } from "@/api/preferences";
import { writeProblem } from "@/api/problems";
import type { StyleFinding } from "@/editor/findings";
import { useConsoleStore } from "@/stores/console";

import type { StyleSource } from "./context";

type Named = Pick<StyleFinding, "rule" | "match">;

// As the core compares a match: up and down again spells out "ß" as Python's casefold does. Only "ı" differs, read as "i".
const folded = (match: string) => match.trim().split(/\s+/).join(" ").toLowerCase().toUpperCase().toLowerCase();
const silences = (row: PreferenceRow, one: Named) => row.kind === "silence" && row.applies && row.rule === one.rule && (row.match === null || folded(row.match) === folded(one.match));

// `live`: neither dismissed nor fixed, so its card and underline are a preference's to hide.
export function usePreferences(source: StyleSource, live: (finding: StyleFinding) => boolean) {
  const proposal = ref<ProposalRow | null>(null);
  const inForce = ref<PreferenceRow[]>([]);
  // What the last answer did, shown until the next read. `undo`: the preference its Undo removes.
  const said = ref<{ text: string; undo: string | null } | null>(null);
  const problem = ref<string | null>(null);
  const refused = ref<{ id: string; text: string } | null>(null);
  const listing = ref(false);
  let turn = 0;
  let writing = false;
  let wanted = false;

  const silenced = (one: Named) => inForce.value.some((row) => silences(row, one));
  const hides = (one: StyleFinding) => live(one) && silenced(one);
  const hiddenHere = computed(() => source.findings.filter(hides));
  const hidden = computed(() => hiddenHere.value.length + source.silenced);

  watch(hiddenHere, (now, before) => {
    for (const one of now) if (!before.includes(one)) source.editor!.quiet(one.id, true);
    for (const one of before) if (!now.includes(one) && live(one) && source.findings.includes(one)) source.editor!.quiet(one.id, false);
  });

  // An answer's own list is newer than any read begun before it, and one asked for meanwhile waits for it.
  async function read(): Promise<void> {
    wanted = writing;
    if (writing) return;
    const mine = ++turn;
    try {
      const { proposals, preferences } = await listPreferences();
      if (mine !== turn) return;
      proposal.value = proposals.find((one) => one.id === proposal.value?.id) ?? proposals[0] ?? null;
      inForce.value = preferences;
      said.value = problem.value = refused.value = null;
    } catch (error) {
      if (mine === turn) problem.value = `The style preferences could not be read: ${writeProblem(error)}`;
    }
  }

  // Whether the server took it.
  async function write(verb: string, id: string, send: (id: string) => Promise<PreferencesPayload>, done: string): Promise<boolean> {
    if (writing) return false;
    writing = true;
    turn++;
    refused.value = null;
    try {
      const payload = await send(id);
      useConsoleStore().payload(payload, false, done);
      inForce.value = payload.preferences;
      said.value = null;
      return true;
    } catch (error) {
      useConsoleStore().refused(`draft preferences ${verb}`, error, false);
      refused.value = { id, text: writeProblem(error) };
      return false;
    } finally {
      writing = false;
      if (wanted) void read();
    }
  }

  // The next question waits for the next read.
  async function answer(id: string, yes: boolean): Promise<boolean> {
    const { done } = proposal.value!;
    const taken = await (yes ? write("accept", id, acceptPreference, done) : write("decline", id, declinePreference, "Not now."));
    if (!taken) return false;
    proposal.value = null;
    if (yes) said.value = { text: done, undo: id };
    return true;
  }

  // Whether what `row` alone silenced may be missing from the last style run, or from one under way.
  function leftOut(row: PreferenceRow): boolean {
    if (row.kind !== "silence" || !row.applies || silenced({ rule: row.rule, match: row.match ?? "" })) return false;
    return source.running || source.silenced > 0;
  }

  async function remove(id: string): Promise<boolean> {
    const row = inForce.value.find((one) => one.id === id)!;
    if (!(await write("remove", id, removePreference, `Removed. ${row.says}`))) return false;
    if (leftOut(row)) {
      if (source.dirty) said.value = { text: "Save to see its findings again.", undo: null };
      else void source.restyle!();
    }
    return true;
  }

  const shown = computed(() => Boolean(problem.value ?? proposal.value ?? said.value) || hidden.value > 0 || inForce.value.length > 0);
  // Also while its dialog is open, or removing the last one would take the dialog with it.
  const active = computed(() => shown.value || listing.value);

  watch(() => source.enabled && source.eager, (open) => open && void read(), { immediate: true });
  watch(() => source.saves, read);

  return reactive({ proposal, inForce, said, problem, refused, listing, hides, hidden, shown, active, read, answer, remove });
}
