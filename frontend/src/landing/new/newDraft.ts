import { OTHER } from "@/lib/languages";
import { NO_PICKS, type Pick as StylePick, specsOf, tooMany } from "@/style/picks";

import type { Genre } from "../genres";

export type StyleMode = "papers" | "draft";

export interface SectionRow {
  heading: string;
  brief: string;
  claims: string;
  queries: string;
}

export interface NewDraftForm {
  advanced: boolean;
  title: string;
  topic: string;
  file: string;
  // Whether the agent writes a skeleton first.
  skeleton: boolean;
  // A reader card's name; empty is no card.
  card: string;
  reader: string;
  covers: string;
  doesNotCover: string;
  // A tag, OTHER for the one typed beside it, or empty to settle it later.
  language: string;
  otherLanguage: string;
  condition: string;
  consequence: string;
  question: string;
  keyTerms: string;
  objections: string;
  sections: SectionRow[];
  styleOn: boolean;
  styleMode: StyleMode;
  stylePicks: StylePick[];
  styleDraft: string | null;
  figures: boolean;
}

export type NewDraftBody = {
  draft: string;
  genre: string;
  title: string;
  topic?: string;
  scope?: Record<string, unknown>;
  sections?: { heading: string; brief: string; claims: string[]; queries: string[] }[];
  style_from?: string[];
  style_like?: string;
  figure_conventions?: boolean;
  skeleton?: boolean;
};

export function blankRow(): SectionRow {
  return { heading: "", brief: "", claims: "", queries: "" };
}

export function blankForm(): NewDraftForm {
  return {
    advanced: false,
    title: "",
    topic: "",
    file: "",
    skeleton: false,
    card: "",
    reader: "",
    covers: "",
    doesNotCover: "",
    language: "",
    otherLanguage: "",
    condition: "",
    consequence: "",
    question: "",
    keyTerms: "",
    objections: "",
    sections: [blankRow()],
    styleOn: false,
    styleMode: "papers",
    stylePicks: [],
    styleDraft: null,
    figures: false,
  };
}

function lines(text: string): string[] {
  return text.split("\n").map((line) => line.trim()).filter(Boolean);
}

function empty(row: SectionRow): boolean {
  return [row.heading, row.brief, row.claims, row.queries].every((text) => text.trim() === "");
}

function languageOf(form: NewDraftForm): string {
  return (form.language === OTHER ? form.otherLanguage : form.language).trim();
}

function scopeOf(form: NewDraftForm): Record<string, unknown> {
  const texts = {
    card: form.card,
    reader: form.reader,
    covers: form.covers,
    does_not_cover: form.doesNotCover,
    language: languageOf(form),
    condition: form.condition,
    consequence: form.consequence,
    question: form.question,
  };
  const scope: Record<string, unknown> = {};
  for (const [name, text] of Object.entries(texts)) if (text.trim()) scope[name] = text.trim();
  const terms = lines(form.keyTerms);
  if (terms.length) scope.key_terms = terms;
  const objections = lines(form.objections).map((line) => {
    const [objection = "", ...section] = line.split("|");
    return [objection.trim(), section.join("|").trim()];
  });
  if (objections.length) scope.objections = objections;
  return scope;
}

function styleOf(form: NewDraftForm): Pick<NewDraftBody, "style_from" | "style_like"> {
  if (form.styleMode === "papers") return { style_from: specsOf(form.stylePicks) };
  return { style_like: form.styleDraft! };
}

export function requestBody(form: NewDraftForm, genre: Genre): NewDraftBody {
  const body: NewDraftBody = { draft: form.file.trim(), genre: genre.id, title: form.title.trim() };
  if (form.topic.trim()) body.topic = form.topic.trim();
  if (genre.skeleton && form.skeleton) body.skeleton = true;
  const scope = scopeOf(form.advanced ? form : { ...blankForm(), reader: form.reader });
  if (Object.keys(scope).length) body.scope = scope;
  if (!form.advanced) return body;
  const sections = form.sections.filter((row) => !empty(row)).map((row) => ({
    heading: row.heading.trim(),
    brief: row.brief.trim(),
    claims: lines(row.claims),
    queries: lines(row.queries),
  }));
  if (sections.length) body.sections = sections;
  if (genre.style && form.styleOn) Object.assign(body, styleOf(form));
  if (genre.figures && form.figures) body.figure_conventions = true;
  return body;
}

function styleBlocker(form: NewDraftForm): string | null {
  if (form.styleMode === "draft") return form.styleDraft === null ? "Learning the style needs a draft: pick one" : null;
  return form.stylePicks.length ? tooMany(form.stylePicks) : NO_PICKS;
}

function outlineBlockers(form: NewDraftForm, genre: Genre): string[] {
  const found: string[] = [];
  form.sections.forEach((row, index) => {
    if (empty(row)) return;
    if (row.heading.trim() === "") found.push(`Section ${index + 1} has no heading`);
    else if (![row.brief, row.claims, row.queries].some((text) => text.trim())) {
      found.push(`${row.heading.trim()} is empty: give it a brief, a claim or a query`);
    }
  });
  const unstyled = genre.style && form.styleOn && styleBlocker(form);
  if (unstyled) found.push(unstyled);
  return found;
}

const LANGUAGE_TAG = /^[a-z]{2,3}(-[A-Za-z0-9]{2,8})*$/;

const WHO = '"Who is the reader?"';

const BREAKS_SCOPE = /^[ \t]{0,3}#{1,6}\s|<!--|-->/m;

function breaking(...texts: [string, string][]): string[] {
  return texts.filter(([, text]) => BREAKS_SCOPE.test(text)).map(([name]) => `${name} cannot hold a heading line or an HTML comment`);
}

function scopeBlockers(form: NewDraftForm, lost: boolean): string[] {
  const tag = languageOf(form);
  return [
    ...(lost && form.card ? ["Reader card cannot be used: choose another, or No card"] : []),
    ...(tag && !LANGUAGE_TAG.test(tag) ? ["Language is not a language tag: use a form like en-GB"] : []),
    ...breaking([WHO, form.reader], ["Covers", form.covers], ["Does not cover", form.doesNotCover]),
  ];
}

function argumentBlockers(form: NewDraftForm): string[] {
  const found: string[] = [];
  lines(form.objections).forEach((line, index) => {
    if (line.split("|")[0]!.trim() === "") found.push(`Objection ${index + 1} has no text`);
  });
  return found;
}

// The plain-language reasons Next, or Create from that step, is disabled; `lost`: the picked card can no longer be used.
export function blockers(form: NewDraftForm, genre: Genre, step: 1 | 2 | 3 | 4, lost = false): string[] {
  if (step === 1) {
    return [
      ...(form.title.trim() ? [] : ["Title is empty: give the draft a title"]),
      ...(form.file.trim() ? [] : ["File is empty: give the draft a path"]),
    ];
  }
  if (step === 2) return scopeBlockers(form, lost);
  return step === 3 ? argumentBlockers(form) : outlineBlockers(form, genre);
}

export function allBlockers(form: NewDraftForm, genre: Genre, lost = false): string[] {
  const rest = form.advanced ? [2, 3, 4].flatMap((step) => blockers(form, genre, step as 2 | 3 | 4, lost)) : breaking([WHO, form.reader]);
  return [...blockers(form, genre, 1), ...rest];
}
