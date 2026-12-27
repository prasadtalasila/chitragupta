import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useShellStore } from "@/stores/shell";

import { answer } from "./corpus-data";
import { CONVENTIONS, figuresAt, flow, FOLDER, LOOK, looked, NEW, pictured, reset, row, server, SYNC } from "./figures-dom";
import { stubResizeObserver, unmountAll } from "./helpers";
import { stubLanding } from "./landing-dom";
import { all, button, confirm, find, press, refused, type Reply, shown, words, wrote } from "./pages-dom";
import { CONFIRMED, DRAFT } from "./steps-data";

vi.mock("@/api/commands", async (original) => ({ ...(await original<typeof import("@/api/commands")>()), validatorFor: async () => () => true }));

let observer: ReturnType<typeof stubResizeObserver>;
const at = (more: Record<string, Reply> = {}) => figuresAt(observer, more);

beforeEach(() => {
  observer = stubLanding();
  reset();
});

afterEach(unmountAll);

describe("what Figures makes and changes", () => {
  it("shows the picture there is, and makes one on Look", async () => {
    server.list.figures = [pictured("a"), flow({ name: "figures/new" })];
    const { bodies, asked } = await at({
      [LOOK]: () => {
        server.list.figures = [pictured("a"), pictured("b", { name: "figures/new" })];
        return looked("wrote");
      },
    });
    expect(row("figures/flow").querySelector("img")!.getAttribute("src")).toMatch(/^data:image\/png;base64,/);
    expect(row("figures/flow").querySelector("img")!.alt).toBe("figures/flow");
    expect(row("figures/new").querySelector("img")).toBeNull();
    await press(button("Look", row("figures/new")));
    expect(bodies(LOOK)).toEqual([{ figure: `${FOLDER}/flow.tex` }]);
    expect(row("figures/new").querySelector("img")).not.toBeNull();
    expect(asked("/api/output?").at(-1)).toContain("flow.look.png");
    expect(button("Look", row("figures/new"))).toBeUndefined();
  });

  it("says why a picture could not be made or shown", async () => {
    await at({ [LOOK]: () => looked("failed", "! Undefined control sequence.") });
    await press(button("Look"));
    expect(words(row("figures/flow").querySelector("[role=alert]"))).toBe("! Undefined control sequence.");
    unmountAll();
    observer = stubLanding();
    await at({ [LOOK]: () => refused("lualatex is not installed.") });
    await press(button("Look"));
    expect(words(row("figures/flow").querySelector("[role=alert]"))).toBe("lualatex is not installed.");
    unmountAll();
    observer = stubLanding();
    server.list.figures = [pictured("a")];
    let gone = true;
    await at({
      "/api/output?": () => (gone ? answer({ detail: "gone" }, 404) : Promise.resolve(new Response("png", { status: 200, headers: { "content-type": "image/png" } }))),
      [LOOK]: () => looked("current"),
    });
    expect(words(row("figures/flow").querySelector("[role=alert]"))).toContain("404");
    gone = false;
    await press(button("Look"));
    expect(row("figures/flow").querySelector("img")).not.toBeNull();
    expect(row("figures/flow").querySelector("[role=alert]")).toBeNull();
  });

  it("takes away a picture of the figure as it was before its style was updated", async () => {
    const stale = { sync: "stale", said: "The house style in this figure is an older one." };
    server.list.figures = [flow(stale)];
    await at({
      [LOOK]: () => {
        server.list.figures = [pictured("a", stale)];
        return looked("wrote");
      },
      [SYNC]: () => {
        server.list.figures = [flow()];
        return wrote({ verb: "figure sync", check: false, outcomes: [] });
      },
    });
    await press(button("Look"));
    expect(row("figures/flow").querySelector("img")).not.toBeNull();
    await press(button("Update the style…"));
    await confirm();
    expect(row("figures/flow").querySelector("img")).toBeNull();
    expect(button("Look")).toBeDefined();
  });

  it("brings a figure's house style up to date after asking, where it needs it", async () => {
    server.list.figures = [flow({ sync: "stale", said: "The house style in this figure is an older one." })];
    const { bodies } = await at({
      [SYNC]: () => {
        server.list.figures = [flow()];
        return wrote({ verb: "figure sync", check: false, outcomes: [] });
      },
    });
    await press(button("Update the style…"));
    await confirm();
    expect(bodies(SYNC)).toEqual([{ paths: [`${FOLDER}/flow.tex`], expect: CONFIRMED.expect }]);
    expect(button("Update the style…")).toBeUndefined();
    expect(words(row("figures/flow"))).toContain("up to date");
  });

  it("writes nothing on Cancel, and says why a sync was refused", async () => {
    server.list.figures = [flow({ sync: "missing" })];
    const { bodies } = await at({ [SYNC]: () => refused("The agent is still working on this draft.") });
    await press(button("Update the style…"));
    await press("[data-confirm-cancel]");
    expect(bodies(SYNC)).toEqual([]);
    await press(button("Update the style…"));
    await confirm();
    expect(words(row("figures/flow").querySelector("[role=alert]"))).toBe("The agent is still working on this draft.");
  });

  it("draws a new figure in the draft's own folder", async () => {
    const { bodies } = await at({
      [NEW]: () => {
        server.list.figures = [flow(), flow({ name: "figures/loop", line: null })];
        return wrote({ verb: "figure new", layout: "pipeline", figure: "f", twin: "t", twin_written: true, sync: { path: "p", action: "current", detail: "" } });
      },
    });
    await press(button("New figure…"));
    const name = find<HTMLInputElement>("[data-new-figure] input");
    expect(document.activeElement).toBe(name);
    const go = button("Draw it…");
    name.value = " loop ";
    name.dispatchEvent(new Event("input"));
    const chosen = find<HTMLSelectElement>("[data-new-figure] select");
    expect([...chosen.options].map((option) => option.text)).toEqual(["map", "pipeline"]);
    chosen.value = "pipeline";
    chosen.dispatchEvent(new Event("change"));
    await shown();
    await press(go);
    await press("[data-confirm-cancel]");
    expect(find("[data-new-figure]")).not.toBeNull();
    await press(go);
    await confirm();
    expect(bodies(NEW)).toEqual([{ figures_dir: FOLDER, name: "loop", layout: "pipeline", expect: CONFIRMED.expect }]);
    expect(find("[data-new-figure]")).toBeNull();
    expect(all("[data-figure]")).toHaveLength(2);
    expect(useShellStore().said).toBe("Done: New figure");
    expect(document.activeElement).toBe(button("New figure…"));
  });

  it("asks for a name before it draws one", async () => {
    await at();
    await press(button("New figure…"));
    const go = button("Draw it…");
    expect(go.disabled).toBe(true);
    expect(words(document.getElementById(go.getAttribute("aria-describedby")!))).toBe("Give it a name first.");
    find<HTMLFormElement>("[data-new-figure]").requestSubmit();
    await shown();
    expect(find("[data-confirm-write]")).toBeNull();
  });

  it("says why a new figure was refused, and closes on a second press", async () => {
    await at({ [NEW]: () => refused("flow.tex is there already.") });
    await press(button("New figure…"));
    const name = find<HTMLInputElement>("[data-new-figure] input");
    name.value = "flow";
    name.dispatchEvent(new Event("input"));
    await shown();
    await press(button("Draw it…"));
    await confirm();
    expect(words(find("[data-new-figure] [role=alert]"))).toBe("flow.tex is there already.");
    await press(button("New figure…"));
    expect(find("[data-new-figure]")).toBeNull();
  });

  it("switches the conventions on after asking, and shows the file", async () => {
    const { bodies } = await at({
      [CONVENTIONS]: () => {
        server.list.conventions = { name: "figure-conventions.md", offered: false, said: "Switched on." };
        return wrote({ verb: "draft dossier init", dossier: "d", draft: DRAFT });
      },
      "/api/draft/dossier/file?": () => answer({ draft: DRAFT, name: "figure-conventions.md", text: "# Figure conventions\n\n## 1. First\n", expect: "e".repeat(64), editable: false }),
    });
    await press(button("Use figure conventions…"));
    await press("[data-confirm-cancel]");
    expect(bodies(CONVENTIONS)).toEqual([]);
    await press(button("Use figure conventions…"));
    await confirm();
    expect(bodies(CONVENTIONS)).toHaveLength(1);
    expect(words(find("[data-conventions]"))).toContain("Switched on.");
    await press(button("Read them"));
    expect(words(find("[data-conventions] [data-read-text]"))).toContain("1. First");
    await press(button("Close them"));
    expect(find("[data-conventions] [data-read-text]")).toBeNull();
  });

  it("says why the conventions could not be switched on", async () => {
    await at({ [CONVENTIONS]: () => refused("No.") });
    await press(button("Use figure conventions…"));
    await confirm();
    expect(words(find("[data-conventions] [role=alert]"))).toBe("No.");
  });
});
