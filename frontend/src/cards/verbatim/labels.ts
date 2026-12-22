import type { VerbatimCard } from "@/api/generated/review/verbatim-cards";

const LOUD = "bg-rejected text-rejected-foreground";
const QUIET = "bg-muted text-muted-foreground";

export const pages = ({ page, end_page }: { page: number; end_page: number }) => (end_page > page ? `pp. ${page}-${end_page}` : `p. ${page}`);

export function badge(card: VerbatimCard): { text: string; tone: string } {
  if (card.state === "accepted") return { text: "accepted", tone: QUIET };
  if (card.state === "cited") return { text: "restated, cited", tone: QUIET };
  return { text: card.kind, tone: card.kind === "restated" ? "bg-kept text-kept-foreground" : LOUD };
}

export function cites(card: VerbatimCard): string {
  if (card.cites_shown) return "this paragraph cites the paper";
  return card.cites_source ? "this paragraph cites another paper the passage matches" : "this paragraph does not cite the paper";
}

// Why a copied passage has no Quote it; a near copy's words are not all the source's, which its card already says.
export function unquotable(card: VerbatimCard): string | null {
  if (card.kind !== "copied" || card.quote) return null;
  if (card.quoted) return "Already in quotation marks";
  return card.cites_shown ? null : "Add the citation first";
}
