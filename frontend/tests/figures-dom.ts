import type { CheckFinding } from "@/api/generated/review/results";

import { check, checksOf, NOT_RUN } from "./checks-dom";
import { answer } from "./corpus-data";
import type { stubResizeObserver } from "./helpers";
import { ENVELOPE, find, pageAt, type Reply } from "./pages-dom";
import { CONFIRMED, DRAFT } from "./steps-data";

export const FOLDER = "content/drafts/dt-overview/figures";
export const flow = (more: object = {}) => ({ path: `${FOLDER}/flow.tex`, name: "figures/flow", line: 12, marker: "<!-- figure: figures/flow -->", twin: null, sync: "current", said: "The house style is up to date.", look: null, look_digest: null, ...more });

// The list as it is once a picture of the figure was made; each `digest` is another picture at the one path.
export const pictured = (digest: string, more: object = {}) => flow({ look: `content/rendered/dt-overview/figures/flow.look.png`, look_digest: digest, ...more });
export const OFF = { name: null, offered: true, said: "This draft does not use them." };

export const LIST = "/api/figure/list?";
export const RESULTS = "/api/review/results?";
export const LOOK = "/api/figure/look";
export const SYNC = "/api/figure/sync/write";
export const NEW = "/api/figure/new";
export const CONVENTIONS = "/api/draft/dossier/figure-conventions";
export const FILE = "/api/review/figure/write";

export const finding = (id: string, figure: string, note: string): CheckFinding => ({ id, line: null, section: null, citekey: null, text: figure, note });

// What the server answers with, which a test changes.
export const server = { list: {} as Record<string, unknown>, layout: null as ReturnType<typeof check> | null };

export function reset(): void {
  server.list = { figures: [flow()], missing: [], conventions: OFF };
  server.layout = check("figure", NOT_RUN);
}

export const looked = (action: string, detail = "") => answer({ ...ENVELOPE, verb: "figure look", figure: "f", draft: null, pdf: null, figure_look_lines: [], page: null, note: null, render_refused: null, look: { action, pdf: "p.pdf", png: "content/rendered/dt-overview/figures/flow.look.png", record: "r", width: 1, height: 1, text_width: 2, pixels: [1, 1], detail } });

export function figuresAt(observer: ReturnType<typeof stubResizeObserver>, more: Record<string, Reply> = {}) {
  const base: Record<string, Reply> = {
    [LIST]: () => answer({ ...ENVELOPE, verb: "figure list", draft: DRAFT, folder: FOLDER, layouts: ["map", "pipeline"], ...server.list }),
    [RESULTS]: () => answer({ ...ENVELOPE, verb: "review results", draft: DRAFT, checks: [...checksOf(), ...(server.layout ? [server.layout] : [])], others: [] }),
    "/api/confirm": () => answer(CONFIRMED),
    "/api/output?": () => Promise.resolve(new Response("png", { status: 200, headers: { "content-type": "image/png" } })),
  };
  return pageAt(observer, "step=figures", { ...more, ...base, ...more });
}

export const row = (name: string) => find(`[data-figure="${name}"]`);
