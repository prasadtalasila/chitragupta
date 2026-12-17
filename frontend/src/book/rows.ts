import type { Run } from "@/workspace/catalogue";

// What the Outline stage's own controls read and post, besides the Seed form.
export const OUTLINE_VIEWS: readonly Run[] = ["GET /api/draft/spec/status", "GET /api/draft/spec/show", "GET /api/draft/spec/align", "POST /api/draft/spec/sign"];

export const BOOK_ROWS: Readonly<Partial<Record<string, readonly Run[]>>> = {
  outline: ["POST /api/draft/spec/seed"],
  chapters: ["GET /api/draft/unit/contract", "GET /api/draft/unit/status"],
  assemble: [
    "POST /api/draft/registry/build",
    "POST /api/draft/registry/build/back-matter",
    "POST /api/draft/registry/index",
    "GET /api/draft/registry/check",
    "GET /api/draft/registry/excerpt",
  ],
};
