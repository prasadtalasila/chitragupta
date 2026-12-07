import type { Run } from "@/workspace/catalogue";

export const BOOK_ROWS: Readonly<Partial<Record<string, readonly Run[]>>> = {
  spec: ["POST /api/draft/spec/seed", "GET /api/draft/spec/align"],
  chapters: ["GET /api/draft/unit/contract", "GET /api/draft/unit/status"],
  assemble: [
    "POST /api/draft/registry/build",
    "POST /api/draft/registry/build/back-matter",
    "POST /api/draft/registry/index",
    "GET /api/draft/registry/check",
    "GET /api/draft/registry/excerpt",
  ],
};
