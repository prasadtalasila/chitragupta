export interface Chapter {
  id: string;
  title: string;
  state: string;
  part_title: string;
}

export interface Pipeline {
  current: string;
  stops: { id: string; label: string; state: string; next: { said: string } | null }[];
  units: { chapters: Chapter[] };
}

export const PRIMARY: Readonly<Record<string, string>> = { accepted: "Open", stale: "Re-accept", drafted: "Accept", unwritten: "Write…" };

export const WORDS: Readonly<Record<string, string>> = {
  done: "done",
  problems: "has problems",
  pending: "pending",
  changed: "changed since sign-off",
  current: "current",
  blocked: "blocked",
  ready: "ready",
  assembled: "assembled",
  stale: "stale",
  unrecorded: "not recorded",
  accepted: "accepted",
  unwritten: "unwritten",
  drafted: "drafted",
};

export const VOCABULARY = `# Vocabulary and levels of integration

Model, shadow and twin differ by how data flows between the asset and its representation.

## The three levels

A model takes no data from the asset, a shadow takes it one way, and a twin exchanges it both ways.

## What a twin is for

Monitoring, prediction, optimisation and record-keeping.
`;

export interface Built {
  assembly: {
    state: string;
    options: { author: string | null; pdf: boolean };
    steps: { id: string; title: string; state: string }[];
    files: { path: string }[];
    chapters: { id: string; tex: string | null; md: string | null; docx: string | null; pdf: string | null }[];
  } | null;
}
