import { vi } from "vitest";

import type { SpecPipelinePayload } from "@/api/generated/draft/spec/status";

import { answer } from "./corpus-data";
import { dossierList } from "./runs-data";
import { FILED, GATE, stepsAnswer, stepsEntry } from "./steps-data";

export const BOOK = "content/drafts/twin-basics";
export const UNIT_DRAFT = "content/drafts/twin-basics/ch-staleness.md";
const ENVELOPE = { verb: "draft spec status" as const, command: "c", version: "7.7.9", notes: [] };

export function pipeline(fields: Partial<SpecPipelinePayload> = {}): SpecPipelinePayload {
  return {
    ...ENVELOPE,
    view: "pipeline",
    book: BOOK,
    title: "Digital Twin Basics",
    spec: { ...ENVELOPE, view: "status", spec: "content/specs/twin-basics/spec.md", title: "Digital Twin Basics", breakdown: { part: 2, chapter: 2 }, recorded: "abc", digest: "abd", chapters: { moved: ["ch-staleness"], gone: ["ch-old"] }, state: "changed" },
    units: {
      ...ENVELOPE,
      verb: "draft unit status",
      units: [
        { id: "ch-vocabulary", state: "unwritten", fingerprint: "no dossier", title: "Vocabulary", chapter: "ch-vocabulary", draft: "content/drafts/twin-basics/ch-vocabulary.md" },
        { id: "ch-staleness", state: "accepted", fingerprint: "agrees", title: "Staleness", chapter: "ch-staleness", draft: UNIT_DRAFT },
      ],
      accepted: 1,
      orphaned: [],
      chapters: [
        { id: "ch-vocabulary", title: "Vocabulary", state: "unwritten", units: ["ch-vocabulary"] },
        { id: "ch-staleness", title: "Staleness", state: "accepted", units: ["ch-staleness"] },
      ],
    },
    stops: [
      { id: "spec", label: "Spec", state: "done", detail: null },
      { id: "signoff_1", label: "Sign-off 1", state: "changed", detail: "Changed since sign-off: ch-staleness." },
      { id: "chapters", label: "Chapters", state: "pending", detail: "1 / 2" },
      { id: "assemble", label: "Assemble", state: "blocked", detail: "Waits for a signed outline and every unit accepted." },
      { id: "signoff_2", label: "Sign-off 2", state: "unrecorded", detail: "Not recorded: reading the assembled book is your own judgement, and no command records it." },
    ],
    current: "signoff_1",
    ...fields,
  };
}

const SHOW = { ...ENVELOPE, verb: "draft spec show", view: "tree", title: "Digital Twin Basics", author: null, solutions: "none", units: [{ id: "part-what", title: "What a Twin Is", depth: 1 }, { id: "ch-vocabulary", title: "Vocabulary", depth: 2 }], unit: null, signed_off: null };

const CONFIRM = { title: "Sign the outline?", text: "This records that YOU approved outline.", details: [], choices: ["sample_dt_sync_2023", "sample_dt_factory_2022"], expect: "e".repeat(64), snapshot: false };
const GATED = { path: UNIT_DRAFT, ok: true, citations: 2, unknown: [], outside: null };
const SIGNED = { payload: { verb: "draft spec sign", command: "c", version: "1", notes: [], breakdown: { chapter: 2 }, digest: "d1", path: "p", stamped: null }, snapshot: null, gate: null };
const ACCEPTED = { payload: { verb: "draft unit accept", command: "c", version: "1", notes: [], unit: "ch-staleness", input_digest: "d2", path: "p", gate: GATED }, snapshot: null, gate: null };

export interface BookPlan {
  confirm?: unknown;
  pipeline?: unknown;
  status?: unknown;
}

export function bookServer(plan: BookPlan = {}) {
  const fetcher = vi.fn((path: string) => {
    if (path.includes("pipeline=true")) {
      if (plan.pipeline === "never") return new Promise(() => undefined);
      if (plan.pipeline === "offline") return Promise.reject(new TypeError("network"));
      if (typeof plan.pipeline === "number") return answer({ detail: "boom" }, plan.pipeline);
      return answer(plan.pipeline ?? pipeline());
    }
    if (path.startsWith("/api/draft/spec/status")) return answer(plan.status ?? pipeline().spec);
    if (path.startsWith("/api/draft/spec/show")) return answer(SHOW);
    if (path.includes("steps=true")) return answer(stepsAnswer(stepsEntry({ draft: UNIT_DRAFT })));
    if (path.startsWith("/api/draft/gate")) return answer(GATE);
    if (path === "/api/draft/dossier/list") return answer(dossierList(["twin-basics/ch-staleness"]));
    if (path === "/api/agent/scope") return answer({ scope: "draft" });
    if (path === "/api/confirm") return answer(plan.confirm ?? CONFIRM);
    if (path === "/api/draft/spec/sign") return answer(SIGNED);
    if (path === "/api/draft/unit/accept") return answer(ACCEPTED);
    if (path === "/api/draft/spec/seed") return answer({ payload: { verb: "draft spec seed", command: "c", version: "1", dry_run: false, chapters: [], notes: [] }, snapshot: null, gate: null });
    if (path === "/api/review/agenda/accept") return answer({ payload: FILED, snapshot: null, gate: null });
    return new Promise(() => undefined);
  });
  vi.stubGlobal("fetch", fetcher);
  return fetcher;
}
