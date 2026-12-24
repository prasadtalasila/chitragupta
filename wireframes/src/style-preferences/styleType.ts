import { provide, watch } from "vue";

import type { Level } from "@/editor/findings";

import { STYLE, styleContext, type StyleRow, type StyleSource } from "./style/context";
import { bus } from "./style/bus";
import Preferences from "./style/Preferences.vue";
import StyleDetail from "./style/StyleDetail.vue";
import StyleQuick from "./style/StyleQuick.vue";
import StyleSummary from "./style/StyleSummary.vue";
import type { CardType } from "./types";

const WORST: Record<Level, number> = { error: 3, warning: 2, suggestion: 1 };

export function useStyleType(source: StyleSource): CardType<StyleRow> {
  const context = styleContext(source);
  provide(STYLE, context);
  watch(() => [...bus.silenced], (rules) => source.findings.filter((one) => rules.some((rule) => one.rule.endsWith(rule))).forEach((one) => source.editor?.quiet(one.id, true)));
  const live = (row: StyleRow) => !context.dismissalOf(row.finding);
  const at = (level: Level) => (row: StyleRow) => live(row) && row.finding.level === level;
  return {
    name: "Style",
    tone: "var(--rejected-foreground)",
    views: ["edit"],
    filters: [
      { key: "all", label: "All", test: live },
      { key: "error", label: "Errors", test: at("error") },
      { key: "warning", label: "Warns", test: at("warning") },
      { key: "suggestion", label: "Hints", test: at("suggestion") },
      { key: "dismissed", label: "Done", test: (row) => !live(row) },
    ],
    rows: () => source.findings.filter((one) => !bus.silenced.some((rule) => one.rule.endsWith(rule))).map((finding) => ({ id: finding.id, line: finding.line, worst: WORST[finding.level], finding })),
    note: "Edit view only",
    attrs: (row) => ({ "data-style-card": row.id, "data-fixed": context.fixed.has(row.id) || undefined, class: context.fixed.has(row.id) && "opacity-60" }),
    messages: Preferences,
    summary: StyleSummary,
    quick: StyleQuick,
    detail: StyleDetail,
  };
}

