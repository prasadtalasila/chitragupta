import type { Run } from "@/workspace/catalogue";

// What the Outline stage's own controls read and post, besides the Seed form.
export const OUTLINE_VIEWS: readonly Run[] = ["GET /api/draft/spec/status", "GET /api/draft/spec/show", "GET /api/draft/spec/align", "POST /api/draft/spec/sign"];

// What the Assemble stage's own page reads; the job it starts is not a read or write view.
export const ASSEMBLE_VIEWS: readonly Run[] = ["GET /api/draft/book/status"];

// Asked of the book the assembly wrote, which no draft's Checks page opens. Its home is the check there.
export const UNION: Run = "POST /api/review/union/write";

export const BOOK_ROWS: Readonly<Partial<Record<string, readonly Run[]>>> = {
  outline: ["POST /api/draft/spec/seed"],
  assemble: [
    "POST /api/draft/registry/build",
    "POST /api/draft/registry/build/back-matter",
    "POST /api/draft/registry/index",
    "GET /api/draft/registry/check",
    "GET /api/draft/registry/excerpt",
  ],
};
