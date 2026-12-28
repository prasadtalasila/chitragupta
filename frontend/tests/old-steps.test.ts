import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { stubResizeObserver, unmountAll } from "./helpers";
import { stubLanding } from "./landing-dom";
import { DRAFT } from "./steps-data";
import { stepsAt } from "./steps-dom";
import { CATALOGUE, GUIDED_IDS, stepOf } from "@/workspace/catalogue";
import { readTicks, ticksKey } from "@/workspace/ticks";

const VERSIONS = "step=versions";
const PAPERS = "step=style&tab=papers";
const check = (aid: string) => `step=checks&check=${aid}`;
const notes = (tab?: string) => `step=working-notes${tab ? `&tab=${tab}` : ""}`;

// The menu before its pages were merged, in its order, and the address each now opens.
const OPENS: readonly (readonly [string, string])[] = [
  ["scope", "step=scope"],
  ["outline", "step=outline"],
  ["sections", notes()],
  ["retrieval", "step=outline&retrieval=open"],
  ["language", "step=scope"],
  ["skeleton", "step=skeleton"],
  ["content", "step=content"],
  ["references", "step=content"],
  ["render", "step=render"],
  ["carries", "step=carries"],
  ["evidence-sidecar", "step=render"],
  ["figures", "step=figures"],
  ["redline", VERSIONS],
  ["tldr", "step=content"],
  ["style", "step=style"],
  ["overlap", check("verbatim")],
  ["report", "step=report"],
  ["style-notes", PAPERS],
  ["verbatim", check("verbatim")],
  ["coverage", check("coverage")],
  ["provenance", check("provenance")],
  ["quotation", check("quotation")],
  ["support", check("support")],
  ["synthesis", check("synthesis")],
  ["uncited", check("uncited")],
  ["figure", "step=figures"],
  ["union", check("union")],
  ["authorship", check("authorship")],
  ["digest", check("digest")],
  ["tokens", "step=tokens"],
  ["snapshot", VERSIONS],
  ["versions", VERSIONS],
  ["rollback", VERSIONS],
  ["declare-author", check("authorship")],
  ["restore", VERSIONS],
  ["reviewer-copy", VERSIONS],
  ["mark-revision", VERSIONS],
  ["export", VERSIONS],
  ["status", "step=upkeep"],
  ["brief", notes("evidence")],
  ["check-evidence", "step=upkeep"],
  ["acronyms", "step=upkeep"],
  ["prune", "step=upkeep"],
  ["stage", "step=skeleton"],
  ["style-sample", PAPERS],
  ["steering", notes("steering")],
  ["figure-conventions", "step=figures"],
];

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
});

afterEach(unmountAll);

describe("the fourteen steps", () => {
  it("holds exactly the fourteen steps, guided and not", () => {
    expect(CATALOGUE.map((step) => `${step.group}: ${step.label}`)).toEqual([
      "prepare: Scope",
      "prepare: Outline",
      "draft: Skeleton",
      "draft: Content",
      "draft: Render",
      "draft: Figures",
      "draft: Carries",
      "review: Checks",
      "review: Style",
      "review: Report",
      "cost: Tokens",
      "backup: Versions",
      "dossier: Working notes",
      "dossier: Upkeep",
    ]);
    expect(CATALOGUE.filter((step) => !step.guided).map((step) => step.id)).toEqual(["figures", "carries", "working-notes", "upkeep"]);
    expect(GUIDED_IDS).toHaveLength(10);
  });
});

describe("each of the forty-seven steps there were", () => {
  it("names every one of them once", () => {
    expect(new Set(OPENS.map(([id]) => id)).size).toBe(47);
  });

  it.each(OPENS)("opens the page that has %s now, and moves its saved tick there", async (id, opens) => {
    const { router } = await stepsAt(observer, 1440, {}, `?step=${id}`);
    expect(router.currentRoute.value.query).toEqual(Object.fromEntries(new URLSearchParams(opens)));
    const now = new URLSearchParams(opens).get("step")!;
    expect(document.querySelector("[data-step-view]")!.getAttribute("data-step")).toBe(now);
    expect(stepOf(id)!.id).toBe(now);
    const kept = { getItem: (key: string) => (key === ticksKey(DRAFT) ? JSON.stringify([id]) : null) } as Storage;
    expect(readTicks(kept, DRAFT)).toEqual([now]);
  });

  it("opens Figures from an address that asked Checks for the figure report", async () => {
    const { router } = await stepsAt(observer, 1440, {}, "?step=checks&check=figure");
    expect(router.currentRoute.value.query).toEqual({ step: "figures" });
  });
});
