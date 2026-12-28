import type { LocationQuery, LocationQueryRaw } from "vue-router";

import type { Ask } from "@/api/topics";
import { FAMILIES, type Family, HOPS, type Hops, type Origin, ORIGINS, parseSettings } from "@/topics/query";

export const QUESTIONS = [
  { id: "subject", title: "Which papers are about a subject?" },
  { id: "paper", title: "What topics is a paper in?" },
  { id: "around", title: "What lies around a topic?" },
  { id: "share", title: "What do two topics share?" },
  { id: "connect", title: "How are two topics connected?" },
  { id: "why", title: "Why are two topics not linked?" },
] as const;

export type Question = (typeof QUESTIONS)[number]["id"];
export type PairQuestion = "share" | "connect" | "why";

export const FOUND = 5;

export interface AskState {
  question: Question;
  about: string;
  paper: string;
  a: string;
  b: string;
  hops: Hops;
  by: Family;
  // How many papers a search lists when no topic matches the subject.
  k: number;
  origins: Origin[];
  // The fewest papers a topic must have.
  papers: number;
}

const PAIRS: Readonly<Record<PairQuestion, string>> = {
  share: "to see what they share",
  connect: "to see how they are connected",
  why: "to see why they are not linked",
};

export function isPair(question: Question): question is PairQuestion {
  return question in PAIRS;
}

function text(value: LocationQuery[string] | undefined): string {
  return (Array.isArray(value) ? value[0] : value)?.trim() ?? "";
}

function oneOf<T extends string>(value: string, allowed: readonly T[]): T {
  return allowed.find((item) => item === value) ?? allowed[0]!;
}

function kept(query: LocationQuery): Pick<AskState, "origins" | "papers"> {
  const { origins, papers } = parseSettings({ origins: query.origins ?? null, papers: query.papers ?? null });
  return { origins, papers };
}

export function parseAsk(query: LocationQuery): AskState {
  const k = Number(text(query.k));
  return {
    question: oneOf(text(query.ask), QUESTIONS.map((question) => question.id)),
    about: text(query.about),
    paper: text(query.paper),
    a: text(query.a),
    b: text(query.b),
    hops: oneOf(text(query.hops), HOPS),
    by: oneOf(text(query.by), FAMILIES),
    k: Number.isInteger(k) && k > FOUND ? k : FOUND,
    ...kept(query),
  };
}

export function originsOf(state: AskState): string | undefined {
  return state.origins.length === ORIGINS.length ? undefined : state.origins.join(",");
}

export function minPapersOf(state: AskState): string | undefined {
  return state.papers === 1 ? undefined : String(state.papers);
}

export function toAskQuery(state: AskState): LocationQueryRaw {
  const entries: [string, string | undefined][] = [
    ["ask", state.question],
    ["about", state.about],
    ["paper", state.paper],
    ["a", state.a],
    ["b", state.b],
    ["hops", state.hops === "1" ? "" : state.hops],
    ["by", state.by === "overlap" ? "" : state.by],
    ["k", state.k === FOUND ? "" : String(state.k)],
    ["origins", originsOf(state)],
    ["papers", minPapersOf(state)],
  ];
  return Object.fromEntries(entries.filter(([, value]) => value));
}

// What the question still lacks, in words; null when it can be asked.
export function lacks(state: AskState): string | null {
  if (state.question === "subject") return state.about ? null : "Type a subject to see its papers.";
  if (state.question === "paper") return state.paper ? null : "Choose a paper to see its topics.";
  if (state.question === "around") return state.a ? null : "Choose a topic to see what lies around it.";
  if (state.a && state.a === state.b) return "Choose two different topics.";
  if (state.a && state.b) return null;
  const which = state.a ? "the second topic" : state.b ? "the first topic" : "two topics";
  return `Choose ${which} ${PAIRS[state.question]}.`;
}

// The topics the question names; none for the two that take a subject or a paper.
export function topicsOf(state: AskState): string[] {
  if (state.question === "around") return [state.a];
  return isPair(state.question) ? [state.a, state.b] : [];
}

// The core walks a path over every topic and refuses both filters with it.
export function askOf(state: AskState): Ask {
  const kept = { origins: originsOf(state), min_papers: minPapersOf(state) };
  const pair = [state.a, state.b];
  switch (state.question) {
    case "subject":
      return { phrase: state.about, k: String(state.k), ...kept };
    case "paper":
      return { paper: state.paper, ...kept };
    case "around":
      return { phrase: state.a, hops: state.hops, ...kept };
    case "share":
      return { compare: pair, ...kept };
    case "connect":
      return { path: pair, family: state.by };
    case "why":
      return { why: pair, ...kept };
  }
}
