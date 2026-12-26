import type { MenuAction } from "@/workspace/moreActions";

// A button of the selection bar, and its line under ⋯. `short`: what the button shows in place of the label, and
// `named` its name when that is no word. `expanded`: it opens a form, open now or not.
export interface BarTool extends MenuAction {
  group: "rewrite" | "carry";
  short?: string;
  named?: string;
  expanded?: boolean;
  attrs?: Record<string, string>;
}
