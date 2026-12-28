import { writeProblem } from "@/api/problems";

export const RENDER_ORDER = ["md", "tex", "pdf", "docx"] as const;
export type RenderFormat = (typeof RENDER_ORDER)[number];
export type Pill = { format: RenderFormat; state: "waiting" | "running" | "done" | "failed"; problem?: string };
// The core refuses omit_solutions on anything but a tex fragment.
export const TEX_ONLY = ["fragment", "index_terms", "omit_solutions"] as const;

// The first format carries the term table only for the server to check it before anything runs.
const dropped = (format: RenderFormat): readonly string[] => (format === "tex" ? [] : TEX_ONLY.filter((key) => format !== RENDER_ORDER[0] || key !== "index_terms"));

export function bodyFor(format: RenderFormat, body: Record<string, unknown>): Record<string, unknown> {
  const kept = Object.fromEntries(Object.entries(body).filter(([key]) => !dropped(format).includes(key)));
  return { ...kept, output_format: format };
}

export async function renderAll(
  body: Record<string, unknown>,
  post: (format: RenderFormat, body: Record<string, unknown>) => Promise<unknown>,
  onPill: (pills: readonly Pill[]) => void,
  // Asked after each format: a yes leaves the rest unrendered.
  stop: () => boolean = () => false,
): Promise<readonly Pill[]> {
  let pills: Pill[] = RENDER_ORDER.map((format) => ({ format, state: "waiting" }));
  const set = (format: RenderFormat, pill: Omit<Pill, "format">) => {
    pills = pills.map((each) => (each.format === format ? { format, ...pill } : each));
    onPill(pills);
  };
  for (const format of RENDER_ORDER) {
    set(format, { state: "running" });
    try {
      await post(format, bodyFor(format, body));
      set(format, { state: "done" });
    } catch (error) {
      set(format, { state: "failed", problem: writeProblem(error) });
    }
    if (stop()) break;
  }
  return pills;
}
