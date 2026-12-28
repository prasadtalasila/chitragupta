import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { defaults } from "@/citations/query";

import { ANOMALY, citationsAt, DATA, goTo, HOLM, OVERVIEW, prepare, REVIEWS, serve, settled } from "./citations-fixture";
import { unmountAll } from "./helpers";

beforeEach(prepare);
afterEach(unmountAll);

describe("the citation settings", () => {
  const every = `filter=${REVIEWS}&filter=year:2020..&find=twin&sort=year&desc=1&sel=${HOLM}&around=${OVERVIEW}&around=${HOLM}&dir=cites&cites=2&many=all&names=1&fit=1`;
  const wanted = { filters: [REVIEWS, "year:2020.."], find: "twin", sort: "year", desc: true, sel: HOLM, around: [OVERVIEW, HOLM], direction: "cites", minCitedBy: 1, minCites: 2, many: null, names: true, fit: true };

  it.each(["table", "graph"])("open from a shared link at %s and write the same link back", async (name) => {
    serve();
    const { citations, router } = await citationsAt(`/corpus/citations/${name}?${every}`);
    expect(citations.settings).toEqual(wanted);
    expect(new URLSearchParams(router.currentRoute.value.fullPath.split("?")[1]).toString()).toBe(new URLSearchParams(every).toString());
  });

  it("survive Table to Graph with one question of the graph's own, follow Back, and are dropped on leaving Citations", async () => {
    const server = serve();
    const { citations, router } = await citationsAt(`/corpus/citations/table?${every}`);
    const asked = server.asks().length;
    await goTo("citations-graph");
    expect(router.currentRoute.value.path).toBe("/corpus/citations/graph");
    expect(citations.settings).toEqual(wanted);
    expect(server.asks().slice(asked)).toEqual([expect.objectContaining({ around: [OVERVIEW, HOLM], direction: "cites", min_cites: "2" })]);
    expect(server.asks().at(-1)).not.toHaveProperty("sort");
    await router.push(`/corpus/citations/graph?sel=${ANOMALY}`);
    await settled();
    expect(citations.settings).toEqual({ ...defaults(), sel: ANOMALY });
    await goTo("ledger");
    expect(router.currentRoute.value.fullPath).toBe("/corpus/ledger");
    await goTo("citations-table");
    expect(router.currentRoute.value.fullPath).toBe("/corpus/citations/table");
    expect(citations.settings.sel).toBeNull();
    expect(server.asks().at(-1)).toEqual({});
  });

  it("wait on re-entry for the network to be read, then ask once", async () => {
    const server = serve();
    const { router } = await citationsAt("/corpus/citations/table");
    await goTo("ledger");
    const before = server.asks().length;
    await router.push(`/corpus/citations/table?filter=${REVIEWS}&sel=${HOLM}`);
    await settled();
    expect(server.asks().slice(before)).toEqual([{}, expect.objectContaining({ filter: [REVIEWS] })]);
    expect(server.paper).toHaveBeenCalledTimes(1);
    await goTo("ledger");
    const again = server.asks().length;
    server.network.mockResolvedValue(DATA.absent);
    await router.push(`/corpus/citations/table?filter=${REVIEWS}&sel=${HOLM}`);
    await settled();
    expect(server.asks().slice(again)).toEqual([{}]);
    expect(server.paper).toHaveBeenCalledTimes(1);
  });

  it("are not taken from another screen's URL on the way out", async () => {
    const server = serve();
    const { router } = await citationsAt();
    await router.push("/corpus/search?sort=title&desc=1&sel=x");
    await settled();
    expect(server.asks()).toEqual([{}]);
    expect(server.paper).not.toHaveBeenCalled();
  });
});
