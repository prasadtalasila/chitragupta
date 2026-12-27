import { defineStore } from "pinia";

import { Refusal } from "@/api/client";
import { postWrite } from "@/api/outputs";
import { writeProblem } from "@/api/problems";
import { type Field, placed, type Query, type Values } from "@/runs/fields";
import { writeView } from "@/runs/specs";
import { logged } from "@/stores/console";
import { useRenderedStore } from "@/stores/rendered";
import { useShellStore } from "@/stores/shell";
import { useStepsStore } from "@/stores/steps";

import { LABELS } from "./files";
import { type Pill, RENDER_ORDER, type RenderFormat, renderAll } from "./renderAll";

export interface Typed {
  fields: readonly Field[];
  values: Values;
}

export interface DraftRenders {
  rendering: boolean;
  // The run under way, or the last one: a failure keeps its reason until the next.
  pills: readonly Pill[];
  // What the form held, until a run with every file written; it is offered again after a failure.
  typed: Typed | null;
  // The server's words for a field, by its name.
  refused: Record<string, string>;
  // The first format refused a field, so nothing was rendered and the form comes back.
  reopen: boolean;
  making: boolean;
  evidenceProblem: string;
}

function namedFields(error: unknown, typed: Typed | null): Record<string, string> | null {
  if (!typed || !(error instanceof Refusal) || !["422", "outside_project", "not_found"].includes(error.code)) return null;
  return placed(error.detail, typed.fields, typed.values);
}

// Per draft, so a run outlives the page that started it, and a page that comes back finds it still going.
export const useRenders = defineStore("renders", {
  state: () => ({ drafts: {} as Record<string, DraftRenders> }),
  actions: {
    of(draft: string): DraftRenders {
      this.drafts[draft] ??= { rendering: false, pills: [], typed: null, refused: {}, reopen: false, making: false, evidenceProblem: "" };
      return this.drafts[draft];
    },
    // `options` is what the form sends of `typed`; none of either is a render with the defaults.
    async render(draft: string, options: Query = {}, typed: Typed | null = null): Promise<void> {
      const mine = this.of(draft);
      if (mine.rendering) return;
      const shell = useShellStore();
      Object.assign(mine, { rendering: true, reopen: false, refused: {}, typed: typed ?? mine.typed });
      const view = writeView("/api/draft/render");
      const before = mine.pills;
      let unusable = false;
      const post = (format: RenderFormat, body: Record<string, unknown>) =>
        logged(view.leaf, postWrite(view, body), { open: false }).catch((error: unknown) => {
          const named = namedFields(error, typed);
          Object.assign(mine.refused, named);
          unusable ||= named !== null && format === RENDER_ORDER[0];
          throw error;
        });
      const show = (pills: readonly Pill[]) => {
        mine.pills = pills;
        const running = pills.find((pill) => pill.state === "running");
        if (running) shell.said = `Rendering ${LABELS[running.format]}`;
      };
      const done = await renderAll({ input_path: draft, ...options }, post, show, () => unusable);
      if (unusable) {
        Object.assign(mine, { rendering: false, pills: before, reopen: true });
        shell.said = "";
        return;
      }
      const failed = done.filter((pill) => pill.state === "failed");
      if (!failed.length) mine.typed = null;
      // It counts as under way until its files are read, so the old ones never show as the new.
      await useRenderedStore().refresh(draft);
      void useStepsStore().refresh(draft);
      mine.rendering = false;
      shell.said = failed.length ? `Render failed: ${failed.map((pill) => LABELS[pill.format]).join(", ")}` : "Done: Render";
    },
    async makeEvidence(draft: string, format: string): Promise<void> {
      const mine = this.of(draft);
      if (mine.making) return;
      Object.assign(mine, { making: true, evidenceProblem: "" });
      const view = writeView("/api/draft/evidence");
      const shell = useShellStore();
      // Cleared, or making the same format again would change nothing and be heard by nobody.
      shell.said = "";
      let said = "";
      try {
        const answer = await logged(view.leaf, postWrite(view, { draft, output_format: format }), { open: false });
        // No path: the last quote went while the card still showed some.
        said = (answer as { path?: string | null }).path === null ? "Nothing is quoted yet: no evidence file was made" : `Done: Evidence for reviewers, ${LABELS[format]}`;
      } catch (error) {
        mine.evidenceProblem = writeProblem(error);
      }
      // A failed format may still have written the Markdown it is made from.
      await useRenderedStore().refresh(draft);
      mine.making = false;
      shell.said = said;
    },
  },
});

