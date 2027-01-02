import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { waitFor } from "@/checks/questions";
import { reportStep } from "@/lib/draftUrls";
import { useShellStore } from "@/stores/shell";

import { check, checksOf } from "./checks-dom";
import { answer } from "./corpus-data";
import { figuresAt, FILE, finding, flow, FOLDER, LIST, OFF, reset, RESULTS, row, server } from "./figures-dom";
import { stubResizeObserver, unmountAll } from "./helpers";
import { stubLanding } from "./landing-dom";
import { all, button, ENVELOPE, find, pageAt, press, refused, type Reply, shown, unfold, words } from "./pages-dom";
import { DRAFT } from "./steps-data";

vi.mock("@/api/commands", async (original) => ({ ...(await original<typeof import("@/api/commands")>()), validatorFor: async () => () => true }));

let observer: ReturnType<typeof stubResizeObserver>;
const at = (more: Record<string, Reply> = {}) => figuresAt(observer, more);

beforeEach(() => {
  observer = stubLanding();
  reset();
});

afterEach(unmountAll);

describe("Figures", () => {
  it("holds the drawing tools, the check on figures and the figure conventions on Figures", async () => {
    await at();
    expect(all("[data-figure]").map((each) => each.dataset.figure)).toEqual(["figures/flow"]);
    expect(words(row("figures/flow"))).toContain("The house style is up to date.");
    expect(button("New figure…")).toBeDefined();
    expect(words(find('[data-check-detail="figure"] h2'))).toBe("Layout check");
    expect(words(find("[data-conventions]"))).toContain("This draft does not use them.");
    await unfold("[data-figures-more]");
    expect(all("[data-figures-more] [data-run]").map((each) => each.dataset.run)).toEqual(["GET /api/figure/check", "GET /api/figure/sync/check", "POST /api/figure/sync/write", "POST /api/figure/look", "POST /api/figure/look/draft"]);
    expect(find("[data-run*='/api/draft/figures']")).toBeNull();
  });

  it("goes from a figure to its place in the draft, and gives the line that places one", async () => {
    server.list.figures = [flow(), flow({ name: "figures/alone", line: null, marker: "<!-- figure: figures/alone -->" })];
    const { router } = await at();
    expect(words(row("figures/alone"))).toContain("Not in the draft. To place it, put this in the text: <!-- figure: figures/alone -->");
    expect(row("figures/alone").querySelector("a[aria-label^='Show in draft']")).toBeNull();
    await press(row("figures/flow").querySelector<HTMLElement>("a[aria-label^='Show in draft']")!);
    expect(router.currentRoute.value.query).toMatchObject({ step: "content", line: "12" });
  });

  it("names what the draft asks for and does not have", async () => {
    server.list = { figures: [], missing: [{ name: "figures/gone", line: 7, said: "The draft names this figure, and it has no file." }], conventions: OFF };
    server.layout = null;
    await at();
    expect(words(find("[data-missing-figure]"))).toContain("figures/gone The draft names this figure, and it has no file.");
    expect(find("[data-no-figures]")).toBeNull();
  });

  it("says a draft has no figures, with no check to run", async () => {
    server.list = { figures: [], missing: [], conventions: { name: null, offered: false, said: "A survey can use them." } };
    server.layout = null;
    await at();
    expect(words(find("[data-no-figures]"))).toBe("This draft has no figures yet.");
    expect(find("[data-check-detail]")).toBeNull();
    expect(find("[data-conventions] button")).toBeNull();
  });

  it("shows each figure's findings beside it, and the rest with the check", async () => {
    server.layout = check("figure", { said: "2 figures checked: 2 findings.", findings: [finding("0", `${FOLDER}/flow.tex`, "nodes `a` and `b` overlap"), finding("1", `${FOLDER}/removed.tex`, "does not compile")], stale: true });
    await at();
    expect(all('[data-figure="figures/flow"] [data-figure-finding]').map(words)).toEqual(["nodes `a` and `b` overlap"]);
    expect(all("[data-finding]").map(words)).toEqual([`${FOLDER}/removed.texdoes not compile`]);
    expect(words(find("[data-check-said]"))).toBe("2 figures checked: 2 findings.");
    expect(words(find("[data-check-old]"))).toBe("older than the draft or a figure");
  });

  it("runs the check here, and shows what it found", async () => {
    const { bodies } = await at({
      [FILE]: () => {
        server.layout = check("figure", { said: "1 figure checked: 1 finding.", findings: [finding("0", `${FOLDER}/flow.tex`, "does not compile")] });
        return answer({ ...ENVELOPE, verb: "review figure", written: {} });
      },
    });
    await press("[data-check-run]");
    expect(bodies(FILE)).toEqual([{ draft: DRAFT, formats: ["md"] }]);
    expect(words(find("[data-check-said]"))).toBe("1 figure checked: 1 finding.");
    expect(all("[data-figure-finding]")).toHaveLength(1);
    expect(useShellStore().said).toBe("Layout check: 1 figure checked: 1 finding.");
    await press("[data-check-download]");
    await press('[data-download="make"]');
    expect(bodies(FILE)).toHaveLength(2);
    expect(useShellStore().said).toBe("Done: Make the PDF");
    await unfold("[data-check-more]");
    await press(all("[data-check-more] [data-run]").find((each) => each.dataset.run === `POST ${FILE}`)!);
    find<HTMLFormElement>("[data-check-more] form").requestSubmit();
    await shown();
    expect(bodies(FILE)).toHaveLength(3);
  });

  it("says why a check was refused, and nothing as done", async () => {
    await at({ [FILE]: () => refused("lualatex is not installed.") });
    await press("[data-check-run]");
    expect(words(find("[data-check-detail] [role=alert]"))).toBe("lualatex is not installed.");
    expect(useShellStore().said).toBe("");
  });

  it("says why the figures or their check could not be read, and reads them again", async () => {
    let fails = true;
    await at({ [LIST]: () => (fails ? refused("cannot read the house block") : answer({ ...ENVELOPE, verb: "figure list", draft: DRAFT, folder: FOLDER, layouts: ["map", "pipeline"], ...server.list })) });
    expect(words(find("[data-figures-problem]"))).toBe("cannot read the house block");
    fails = false;
    await press(button("Try again"));
    expect(all("[data-figure]")).toHaveLength(1);
    unmountAll();
    observer = stubLanding();
    await at({ [RESULTS]: () => refused("the reports are locked") });
    expect(words(find("[data-figures-problem]"))).toBe("the reports are locked");
    expect(all("[data-figure]")).toHaveLength(1);
  });

  it("is where a filed figure report is read, and never on Checks", async () => {
    expect(reportStep("figure")).toEqual({ step: "figures" });
    unmountAll();
    observer = stubLanding();
    await pageAt(observer, "step=checks", { [RESULTS]: () => answer({ ...ENVELOPE, verb: "review results", draft: DRAFT, checks: [...checksOf(), check("figure")], others: [] }) });
    expect(find('[data-check="figure"]')).toBeNull();
    expect(all("[data-check]")).toHaveLength(8);
  });

  it("says that its layout check is what the others wait for", () => {
    expect([waitFor("figure", false), waitFor("support", false), waitFor("odd", false), waitFor("figure", true)]).toEqual([
      "Wait for Layout check to finish.",
      "Wait for Support to finish.",
      "Wait for Odd to finish.",
      "Wait for the checks to finish, or stop them.",
    ]);
  });
});
