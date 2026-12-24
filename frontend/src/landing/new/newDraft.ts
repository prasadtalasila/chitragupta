import type { Genre } from "../genres";

export type StyleMode = "collection" | "papers" | "draft";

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
  reader: string;
  covers: string;
  doesNotCover: string;
  language: string;
  condition: string;
  consequence: string;
  question: string;
  keyTerms: string;
  objections: string;
  sections: SectionRow[];
  styleOn: boolean;
  styleMode: StyleMode;
  styleCollection: string | null;
  stylePapers: string[];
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
  style_from?: string;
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
    reader: "",
    covers: "",
    doesNotCover: "",
    language: "",
    condition: "",
    consequence: "",
    question: "",
    keyTerms: "",
    objections: "",
    sections: [blankRow()],
    styleOn: false,
    styleMode: "collection",
    styleCollection: null,
    stylePapers: [],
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

function scopeOf(form: NewDraftForm): Record<string, unknown> {
  const texts = {
    reader: form.reader,
    covers: form.covers,
    does_not_cover: form.doesNotCover,
    language: form.language,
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
  if (form.styleMode === "collection") return { style_from: `collection "${form.styleCollection}"` };
  if (form.styleMode === "papers") return { style_from: form.stylePapers.join(",") };
  return { style_like: form.styleDraft! };
}

export function requestBody(form: NewDraftForm, genre: Genre): NewDraftBody {
  const body: NewDraftBody = { draft: form.file.trim(), genre: genre.id, title: form.title.trim() };
  if (form.topic.trim()) body.topic = form.topic.trim();
  if (genre.skeleton && form.skeleton) body.skeleton = true;
  if (!form.advanced) return body;
  const scope = scopeOf(form);
  if (Object.keys(scope).length) body.scope = scope;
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

const SOURCES: Record<StyleMode, (form: NewDraftForm) => boolean> = {
  collection: (form) => form.styleCollection !== null,
  papers: (form) => form.stylePapers.length > 0,
  draft: (form) => form.styleDraft !== null,
};
const NEEDS: Record<StyleMode, string> = {
  collection: "a collection: pick one",
  papers: "papers: pick at least one",
  draft: "a draft: pick one",
};

function outlineBlockers(form: NewDraftForm, genre: Genre): string[] {
  const found: string[] = [];
  form.sections.forEach((row, index) => {
    if (empty(row)) return;
    if (row.heading.trim() === "") found.push(`Section ${index + 1} has no heading`);
    else if (![row.brief, row.claims, row.queries].some((text) => text.trim())) {
      found.push(`${row.heading.trim()} is empty: give it a brief, a claim or a query`);
    }
  });
  if (genre.style && form.styleOn && !SOURCES[form.styleMode](form)) found.push(`Learning the style needs ${NEEDS[form.styleMode]}`);
  return found;
}

const LANGUAGE_TAG = /^[a-z]{2,3}(-[A-Za-z0-9]{2,8})*$/;

const BREAKS_SCOPE = /^[ \t]{0,3}#{1,6}\s|<!--|-->/m;

function scopeBlockers(form: NewDraftForm): string[] {
  const tag = form.language.trim();
  const texts: [string, string][] = [["Reader", form.reader], ["Covers", form.covers], ["Does not cover", form.doesNotCover]];
  return [
    ...(tag && !LANGUAGE_TAG.test(tag) ? ["Language is not a language tag: use a form like en-GB"] : []),
    ...texts.filter(([, text]) => BREAKS_SCOPE.test(text)).map(([name]) => `${name} cannot hold a heading line or an HTML comment`),
  ];
}

function argumentBlockers(form: NewDraftForm): string[] {
  const found: string[] = [];
  lines(form.objections).forEach((line, index) => {
    if (line.split("|")[0]!.trim() === "") found.push(`Objection ${index + 1} has no text`);
  });
  return found;
}

// The plain-language reasons Next, or Create from that step, is disabled.
export function blockers(form: NewDraftForm, genre: Genre, step: 1 | 2 | 3 | 4): string[] {
  if (step === 1) {
    return [
      ...(form.title.trim() ? [] : ["Title is empty: give the draft a title"]),
      ...(form.file.trim() ? [] : ["File is empty: give the draft a path"]),
    ];
  }
  if (step === 2) return scopeBlockers(form);
  return step === 3 ? argumentBlockers(form) : outlineBlockers(form, genre);
}

export function allBlockers(form: NewDraftForm, genre: Genre): string[] {
  const advanced = form.advanced ? [2, 3, 4].flatMap((step) => blockers(form, genre, step as 2 | 3 | 4)) : [];
  return [...blockers(form, genre, 1), ...advanced];
}
