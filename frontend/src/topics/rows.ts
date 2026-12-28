import type { GraphTopic, TopicGraph } from "@/api/generated/api/topic-graph";
import type { DraftUse } from "@/api/topics";
import type { TopicGroup } from "@/api/generated/corpus/discover";
import type { Column, Sort } from "@/stores/topics";

import { type Family, ORIGINS } from "./query";

export interface Row {
  label: string;
  papers: number;
  origin: GraphTopic["origin"];
  role: string;
  links: number;
  drafts?: DraftUse;
}

export interface GroupRows {
  label: string;
  rows: Row[];
}

const SAYS: Readonly<Record<string, string>> = { none: "—", single: "one link", theme: "theme", bridge: "bridge" };

// The core's reading per family (`roles`), shown for the families the Edges choice keeps.
export function roleOf(topic: GraphTopic, families: readonly Family[]): string {
  if (!topic.roles) return "—";
  const said = [...new Set(families.map((family) => SAYS[topic.roles![family]]))];
  return said.join(" · ");
}

export function linksOf(topic: GraphTopic, families: readonly Family[]): number {
  return families.reduce((sum, family) => sum + topic.linked[family].length, 0);
}

export function matches(topic: GraphTopic, text: string): boolean {
  const wanted = text.trim().toLocaleLowerCase();
  return !wanted || [topic.label, ...topic.terms].some((word) => word.toLocaleLowerCase().includes(wanted));
}

const KEYS: Readonly<Record<Column, (row: Row) => string | number | undefined>> = {
  topic: (row) => row.label.toLocaleLowerCase(),
  papers: (row) => row.papers,
  origin: (row) => ORIGINS.indexOf(row.origin),
  role: (row) => row.role,
  links: (row) => row.links,
  drafts: (row) => row.drafts?.used,
};

// A row the key cannot read (no draft summary) stays last whichever way the column runs.
export function sorted(rows: Row[], sort: Sort): Row[] {
  const key = KEYS[sort.column];
  const [known, unknown] = [rows.filter((row) => key(row) !== undefined), rows.filter((row) => key(row) === undefined)];
  const ordered = known.sort((a, b) => {
    const [x, y] = [key(a)!, key(b)!];
    return x < y ? -1 : x > y ? 1 : a.label.localeCompare(b.label);
  });
  return [...(sort.desc ? ordered.reverse() : ordered), ...unknown.sort((a, b) => a.label.localeCompare(b.label))];
}

// The whole graph's topics around a choice, under the cut's groups: a chosen topic the filters took out of the cut heads
// the list, since it always stays.
export function aroundRows(whole: TopicGraph, cut: readonly TopicGroup[], near: readonly string[]): { graph: TopicGraph; groups: TopicGroup[] } {
  const held = new Set(cut.flatMap((group) => group.members));
  const apart = near.filter((label) => !held.has(label));
  return {
    graph: { ...whole, topics: whole.topics.filter((topic) => near.includes(topic.label)) },
    groups: [...(apart.length ? [{ label: "Chosen, outside the filters", members: apart }] : []), ...cut],
  };
}

// The Groups cut's groups in the core's order, each its matching topics sorted; an empty group is left out.
export function groupRows(graph: TopicGraph, groups: readonly TopicGroup[], families: readonly Family[], text: string, sort: Sort, use: readonly DraftUse[] | null = null): GroupRows[] {
  const byLabel = new Map(graph.topics.map((topic) => [topic.label, topic]));
  const usedBy = new Map((use ?? []).map((one) => [one.topic, one]));
  return groups
    .map((group) => ({
      label: group.label,
      rows: sorted(
        group.members
          .map((label) => byLabel.get(label))
          .filter((topic): topic is GraphTopic => topic !== undefined && matches(topic, text))
          .map((topic) => ({ label: topic.label, papers: topic.members.length, origin: topic.origin, role: roleOf(topic, families), links: linksOf(topic, families), drafts: usedBy.get(topic.label) })),
        sort,
      ),
    }))
    .filter((group) => group.rows.length);
}
