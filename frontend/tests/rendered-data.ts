import type { EvidenceFiles, RenderedFile, RenderedFiles } from "@/api/generated/api/rendered-files";

import { DRAFT } from "./steps-data";

export const FOLDER = "content/rendered/dt-overview";

export function renderedFile(format: string, fields: Partial<RenderedFile> = {}): RenderedFile {
  return { format, path: `${FOLDER}/survey.${format}`, size: 1024, modified: "2026-12-11T10:42:00Z", stale: false, ...fields };
}

export function missing(format: string): RenderedFile {
  return { format, path: null, size: null, modified: null, stale: false };
}

export function rendered(fields: Partial<RenderedFiles> = {}): RenderedFiles {
  const files = fields.files ?? ["pdf", "md", "tex", "docx"].map((format) => renderedFile(format));
  return { draft: DRAFT, folder: FOLDER, draft_modified: "2026-12-11T10:40:00Z", files, stale: files.some((file) => file.stale), evidence: evidence(), ...fields };
}

export function evidenceFile(format: string, fields: Partial<RenderedFile> = {}): RenderedFile {
  return renderedFile(format, { path: `${FOLDER}/survey.evidence.${format}`, ...fields });
}

export function evidence(fields: Partial<EvidenceFiles> = {}): EvidenceFiles {
  return { files: ["pdf", "md", "tex", "docx"].map(missing), papers: 5, quotes: 6, genre_emits: true, problem: null, said: null, ...fields };
}
