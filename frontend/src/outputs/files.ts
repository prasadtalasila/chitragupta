import type { Payload } from "@/api/commands";

export const LABELS: Readonly<Record<string, string>> = { pdf: "PDF", md: "Markdown", tex: "LaTeX", docx: "Word" };
export const VIEWABLE: readonly string[] = ["pdf", "md", "tex"];

// Every file path the payload names under the view's keys, in the payload's own order; a dotted key reaches into a nested object.
export function filesOf(payload: Payload, keys: readonly string[]): string[] {
  return keys.flatMap((key) => {
    const found = key.split(".").reduce<unknown>((value, part) => (value as Record<string, unknown> | null)?.[part], payload);
    const values = typeof found === "object" && found !== null ? Object.values(found) : [found];
    return values.filter((value): value is string => typeof value === "string");
  });
}

export function nameOf(path: string): string {
  return path.split(/[\\/]/).at(-1)!;
}

export function isPdf(path: string): boolean {
  return path.toLowerCase().endsWith(".pdf");
}

export interface Urls {
  createObjectURL(blob: Blob): string;
  revokeObjectURL(url: string): void;
}

// A download is a click on an anchor to a blob URL, which no CSP directive governs; the URL is revoked on the next task.
export function save(blob: Blob, name: string, doc: Document, urls: Urls): void {
  const url = urls.createObjectURL(blob);
  const anchor = doc.createElement("a");
  anchor.href = url;
  anchor.download = name;
  anchor.click();
  setTimeout(() => urls.revokeObjectURL(url));
}

const OPEN_FOR_MS = 60_000;

// The page types the blob as a PDF, never the server's header, and the new tab gets no opener.
export function open(blob: Blob, win: Window, urls: Urls): void {
  const url = urls.createObjectURL(new Blob([blob], { type: "application/pdf" }));
  win.open(url, "_blank", "noopener");
  setTimeout(() => urls.revokeObjectURL(url), OPEN_FOR_MS);
}
