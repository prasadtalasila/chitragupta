import { type Assembly, assembly } from "./book-data";

type Built = Assembly["chapters"][number];

const SPAN = { first_page: 5, last_page: 12 };

function built(id: string, title: string, matter: Built["matter"], part: string, fields: Partial<Built> = {}): Built {
  return { id, title, matter, part, tex: `${id}.tex`, ...SPAN, pdf: `pdf/${id}.pdf`, md: `formats/${id}.md`, docx: `formats/${id}.docx`, inputs: "0123456789abcdef", rendered: "0123456789abcdef", ...fields };
}

export function builtChapters(): Built[] {
  return [
    built("ch-intro", "Introduction", "front", "front", { first_page: 3, last_page: 3, pdf: "pdf/01-ch-intro.pdf" }),
    built("ch-vocabulary", "Vocabulary", "main", "part-what", { pdf: "pdf/02-ch-vocabulary.pdf" }),
    built("ch-staleness", "Staleness", "main", "part-what", { first_page: 13, last_page: 20, pdf: "pdf/03-ch-staleness.pdf", md: null, docx: null }),
    built("ch-sync", "Synchronisation", "main", "part-honest", { first_page: 21, last_page: 30, pdf: "pdf/04-ch-sync.pdf" }),
    built("ch-math", "The Mathematics", "appendices", "appendices", { first_page: null, last_page: null, pdf: null }),
  ];
}

export function builtFiles(): Assembly["files"] {
  const files: Assembly["files"] = [
    { path: "book.pdf", kind: "book_pdf", unit: null, size: 4_300_000, modified: "2026-12-17T21:47:00Z" },
    { path: "book.tex", kind: "book_tex", unit: null, size: 1_200, modified: "2026-12-17T21:44:00Z" },
  ];
  for (const chapter of builtChapters().filter((each) => each.pdf)) files.push({ path: chapter.pdf!, kind: "chapter_pdf", unit: chapter.id, size: 90_000, modified: "2026-12-17T21:47:05Z" });
  return files;
}

export function builtAssembly(fields: Partial<Assembly> = {}): Assembly {
  return assembly({ chapters: builtChapters(), files: builtFiles(), ...fields });
}
