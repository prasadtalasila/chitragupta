import type { Mode } from "@/workspace/modes";

export type View = "sections" | Mode;

const FILE: readonly [View, string][] = [["split", "⫼ Side by side"], ["read", "Read"], ["edit", "Edit"]];
const SECTIONS: readonly [View, string][] = [["sections", "Sections"]];

export function viewsOf(sectionsLast: boolean): readonly [View, string][] {
  return sectionsLast ? [...FILE, ...SECTIONS] : [...SECTIONS, ...FILE];
}

// Half the pane has no room for two halves of its own: it shows the text being edited until there is.
export function drawn(view: View, half: boolean): View {
  return half && view === "split" ? "edit" : view;
}
