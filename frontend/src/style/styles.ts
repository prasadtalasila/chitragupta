import { defineStore } from "pinia";
import { markRaw } from "vue";

import { getDraftText, getStyle } from "@/api/draftText";
import type { AuthoredResult } from "@/api/generated/api/authored";
import type { Dismissal, StylePayload } from "@/api/generated/draft/style";
import { writeProblem } from "@/api/problems";
import { confirmThen } from "@/authored/confirm";
import { logged } from "@/stores/console";
import { useShellStore } from "@/stores/shell";
import { wordsOf } from "@/versions/outcome";

import { type Pick, specsOf } from "./picks";

export const CHECK_FIRST = "Check again first: the draft has changed since.";

// A run of the check: what it answered, the text it read, and when.
export interface Checked {
  payload: StylePayload;
  text: string;
  expect: string;
  at: string;
  // The one asked for in place of the draft's own; "" for none.
  language: string;
}

// Whose a confirmation is: this draft's measurement's.
export const measureOf = (draft: string) => `measure ${draft}`;

export interface DraftStyle {
  checking: boolean;
  fixing: boolean;
  checked: Checked | null;
  // The draft on disk is another than the one checked.
  old: boolean;
  problem: string;
  // What the core added to the last fix.
  words: string[];
  // Asked for, from the confirmation on.
  measuring: boolean;
  measureProblem: string;
  measureNotes: string[];
  // The open picker's choices; null while it is closed. Here, so a page laid out anew opens it with them.
  picking: Pick[] | null;
  // Choices a refusal left unmeasured, offered again.
  unsent: Pick[] | null;
  // Counts the measurements that ended.
  measured: number;
}

// Per draft, so a run outlives the page that started it, and a page that comes back finds it still going.
export const useStyles = defineStore("styles", {
  state: () => ({ drafts: {} as Record<string, DraftStyle> }),
  actions: {
    of(draft: string): DraftStyle {
      this.drafts[draft] ??= { checking: false, fixing: false, checked: null, old: false, problem: "", words: [], measuring: false, measureProblem: "", measureNotes: [], picking: null, unsent: null, measured: 0 };
      return this.drafts[draft];
    },
    async check(draft: string, language = "", done = "Check this draft"): Promise<void> {
      const mine = this.of(draft);
      Object.assign(mine, { checking: true, problem: "" });
      const shell = useShellStore();
      // Emptied first, so the same words are said again.
      shell.said = "";
      try {
        const { text, expect } = await getDraftText(draft);
        const payload = await logged("draft style", getStyle(draft, language), { open: false });
        mine.checked = { payload: markRaw(payload), text, expect, at: new Date().toISOString(), language };
        mine.old = false;
        shell.said = `Done: ${done}`;
      } catch (error) {
        mine.problem = writeProblem(error);
      } finally {
        mine.checking = false;
      }
    },
    // Whether the draft has changed since; one that cannot be read leaves the answer as it was.
    async compare(draft: string): Promise<void> {
      const mine = this.of(draft);
      if (!mine.checked) return;
      const found = await getDraftText(draft).catch(() => null);
      if (found) mine.old = found.expect !== mine.checked.expect;
    },
    // Kept with the findings, so a person who comes back finds it.
    settle(draft: string, id: string, dismissal: Dismissal | null): void {
      const mine = this.of(draft);
      const { payload } = mine.checked!;
      const drafts = payload.drafts.map((report) => ({
        ...report,
        lapsed: report.lapsed.filter((row) => row.id !== id),
        findings: report.findings.map((group) => ({ ...group, occurrences: group.occurrences.map((each) => (each.id === id ? { ...each, dismissed: dismissal ?? undefined } : each)) })),
      }));
      mine.checked = { ...mine.checked!, payload: markRaw({ ...payload, drafts }) };
    },
    // Whether the draft was fixed: false for one cancelled or refused, or changed since it was checked.
    async fix(draft: string, body: { id: string; with_?: string }): Promise<boolean> {
      const mine = this.of(draft);
      const { language } = mine.checked!;
      Object.assign(mine, { fixing: true, problem: "", words: [] });
      try {
        await this.compare(draft);
        if (mine.old) {
          useShellStore().said = CHECK_FIRST;
          return false;
        }
        const result = await confirmThen("/api/draft/style/fix", { draft, ...body }, { action: "Fix", open: false });
        if (!result) return false;
        const { notes, skipped, gate } = result.payload as { notes: string[]; skipped: { reason: string }[]; gate: AuthoredResult["gate"] };
        const words = wordsOf({ ...result, payload: { notes: [...notes, ...skipped.map((each) => each.reason)] }, gate });
        mine.words = words.length ? ["Done: Fix", ...words] : [];
        await this.check(draft, language, "Fix");
        return true;
      } catch (error) {
        mine.problem = writeProblem(error);
        return false;
      } finally {
        mine.fixing = false;
      }
    },
    async measure(draft: string, picks: Pick[]): Promise<"done" | "cancelled" | "refused"> {
      const mine = this.of(draft);
      Object.assign(mine, { measuring: true, measureProblem: "", measureNotes: [], unsent: picks });
      const shell = useShellStore();
      shell.said = "";
      try {
        const result = await confirmThen("/api/draft/dossier/style/from", { draft, from_spec: specsOf(picks) }, { action: "Measure", open: false, by: measureOf(draft) });
        if (!result) return "cancelled";
        Object.assign(mine, { unsent: null, measureNotes: [...(result.payload.edited as string[]), ...wordsOf(result)] });
        shell.said = "Done: Measure";
        return "done";
      } catch (error) {
        mine.measureProblem = writeProblem(error);
        return "refused";
      } finally {
        Object.assign(mine, { measuring: false, measured: mine.measured + 1 });
      }
    },
  },
});
