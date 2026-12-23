import type { PaperPayload } from "@/api/generated/api/paper";
import type { FiguresPayload } from "@/api/generated/draft/figures";
import type { TldrShowPayload } from "@/api/generated/draft/tldr/show";
import { USAGE_LIMIT, type Usage } from "@/api/paper";
import { statusWord } from "@/corpus/labels";
import type { Line } from "@/stores/detail";
import type { Entry } from "@/stores/paper";

export const REST = 300;

function pending(line: { state: string; problem: string | null } | undefined): string | null {
  if (line === undefined || line.state === "loading" || line.state === "idle") return "Loading…";
  if (line.state === "offline") return "This cannot load while the server is not answering.";
  return line.state === "error" ? line.problem : null;
}

export function parseLine(status: string, entry: Entry | undefined): string {
  if (status !== "parsed") return statusWord(status);
  const said = pending(entry);
  if (said !== null) return said;
  const payload = entry!.payload as PaperPayload;
  const passages = payload.passages.length;
  return `parsed · ${payload.source ?? "no source"} · ${passages} passage${passages === 1 ? "" : "s"}`;
}

export function figuresLine(line: Line<FiguresPayload> | undefined): string {
  const said = pending(line);
  if (said !== null) return said;
  const { figures, reason } = line!.payload!;
  if (figures === null) return reason ?? "No figure index";
  return figures.length === 1 ? "1 figure" : `${figures.length} figures`;
}

// The drafts that cite the paper, or what to say in their place.
export function citedIn(line: Line<Usage> | undefined): { drafts: string[]; text: string | null } {
  const said = pending(line);
  if (said !== null) return { drafts: [], text: said };
  const { rows, truncated } = line!.payload!;
  const drafts = [...new Set(rows.filter((row) => row.citations.length).map((row) => row.draft))];
  if (drafts.length) return { drafts, text: truncated ? "and perhaps more: see Usage" : null };
  return { drafts, text: truncated ? `None in the first ${USAGE_LIMIT} uses: see Usage` : "No draft" };
}

const SOURCES: Readonly<Record<string, string>> = { human: "Summary", abstract: "Abstract" };

export function summaryOf(line: Line<TldrShowPayload> | undefined): { heading: string | null; text: string } {
  const said = pending(line);
  if (said !== null) return { heading: null, text: said };
  const payload = line!.payload!;
  if (payload.summary) return { heading: SOURCES[payload.source!] ?? payload.source!, text: payload.summary };
  if (payload.notes.length) return { heading: null, text: payload.notes.join(" ") };
  return { heading: null, text: payload.source === "unknown" ? "Whether it has an abstract is not known until it is parsed with Docling." : "No abstract, and no summary recorded." };
}
