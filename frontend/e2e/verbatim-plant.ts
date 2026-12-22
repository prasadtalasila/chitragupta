import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { DatabaseSync } from "node:sqlite";

const OVERVIEW = "sample_dt_overview_2024";
const SYNC = "sample_dt_sync_2023";
const REVIEW = "content/review/dt-overview/survey";

// What the two papers say on their first pages, which the survey copies.
const PAPERS: Record<string, string[]> = {
  [OVERVIEW]: [
    "A digital twin is a virtual representation of a physical system that is kept consistent with that system for the length of its operating life.",
    "We distinguish three levels of integration between a physical object and its virtual counterpart. A digital model exchanges data with its physical counterpart only through manual steps: an engineer updates the model when the plant changes, and nothing flows back automatically.",
    "The distinction matters in practice because the engineering cost rises sharply at each level.",
  ],
  [SYNC]: [
    "A digital twin is only as trustworthy as its last synchronisation. The engineering question underneath every twin deployment is how state moves from the asset to its representation.",
    "Event-driven flows reduced transmitted volume by 71 percent against one-second periodic pull while keeping worst-case staleness under two seconds during active periods.",
  ],
};

const RESTATED = "holding worst-case staleness under two seconds";

// In the seeded copy only: the stand-in papers given the words above, and the filed report one restatement the
// embedding tier would find, with the time its run took two days ago.
export function plantVerbatim(project: string): void {
  const ledger = new DatabaseSync(join(project, "content", "ledger.sqlite"));
  for (const [citekey, passages] of Object.entries(PAPERS)) {
    // The overlap index takes only papers whose PDF was hashed, which the seeded ones are not.
    ledger.prepare("UPDATE items SET pdf_hash = ? WHERE citekey = ?").run(`planted-${citekey}`, citekey);
    writeFileSync(join(project, "content", "parsed", `${citekey}.txt`), passages.join("\n\n"));
    const sidecar = citekey === OVERVIEW ? "docling" : "parsed";
    writeFileSync(join(project, "content", sidecar, `${citekey}.passages.json`), JSON.stringify(passages.map((text) => ({ text, label: "text", page: 1 }))));
  }
  ledger.close();
  const text = readFileSync(join(project, "content/drafts/dt-overview/survey.md"), "utf8");
  const at = text.indexOf(RESTATED);
  const finding = {
    id: "5a3d1c0b9e77",
    citekey: SYNC,
    page: 1,
    end_page: 1,
    tier: "embedding",
    span_words: 7,
    matched_words: 6,
    start: 0,
    line: text.slice(0, at).split("\n").length,
    paragraph: 1,
    end_paragraph: 1,
    char_start: at,
    char_end: at + RESTATED.length,
    draft_text: RESTATED,
    fragment: RESTATED,
    context: RESTATED,
    cites_source: true,
    quoted: false,
    score: 0.71,
    source_text: "while keeping worst-case staleness under two seconds during active periods",
    aligned_citekeys: [SYNC],
    severity: "short",
  };
  const filed = join(project, `${REVIEW}.verbatim.json`);
  const report = JSON.parse(readFileSync(filed, "utf8"));
  writeFileSync(filed, JSON.stringify({ ...report, findings: [...report.findings, finding] }));
  writeFileSync(join(project, `${REVIEW}.verbatim.run.json`), JSON.stringify({ at: new Date(Date.now() - 2 * 86_400_000).toISOString(), seconds: 101 }));
}
