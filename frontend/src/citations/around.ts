import type { CitationsNetwork, Paper } from "@/api/generated/corpus/citations";
import type { Offer } from "@/graph/AroundBox.vue";

import { fold } from "./filters";

const STARTS = 8;

export interface Linked {
  paper: Paper;
  links: number;
  text: string;
}

// Every paper with its links in the whole network, the most linked first.
export function linkedOf(whole: CitationsNetwork): Linked[] {
  const counts = new Map(whole.papers.map((paper) => [paper.id, 0]));
  for (const { citing, cited } of whole.edges) {
    for (const id of citing === cited ? [] : [citing, cited]) counts.set(id, counts.get(id)! + 1);
  }
  return whole.papers
    .map((paper) => ({ paper, links: counts.get(paper.id)!, text: fold([paper.id, paper.name, paper.title ?? "", ...paper.authors].join("\n")) }))
    .sort((a, b) => b.links - a.links);
}

export const said = (links: number) => `${links} link${links === 1 ? "" : "s"}`;

// Papers with every word typed in their citekey, name, title or authors, and not chosen yet.
export function offersFrom(linked: readonly Linked[], chosen: readonly string[]): (text: string) => Offer[] {
  return (text) => {
    const words = fold(text).split(/\s+/);
    return linked
      .filter((each) => !chosen.includes(each.paper.id) && words.every((word) => each.text.includes(word)))
      .map(({ paper, links }) => ({ id: paper.id, name: paper.name, note: [paper.title, said(links)].filter(Boolean).join(" · ") }));
  };
}

export function startsOf(linked: readonly Linked[]): Linked[] {
  return linked.filter((each) => each.paper.kind === "corpus" && each.links > 0).slice(0, STARTS);
}
