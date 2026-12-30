import { vi } from "vitest";

import * as client from "@/api/client";
import { acceptSources, getSources, unacceptSources } from "@/api/sources";
import { getUncitedCards } from "@/api/uncited";
import { getVerbatimCards } from "@/api/verbatim";

import { FACTORY, SYNC } from "./corpus-data";
import { settle } from "./landing-dom";
import { sources } from "./sources-data";
import { button, chip, click, deferred, open, setUp } from "./sources-dom";
import { BARE, TRUST, uncited } from "./uncited-data";
import { openCard as openUncited, setUpUncited } from "./uncited-dom";
import { verbatim } from "./verbatim-data";
import { openCard as openVerbatim, setUpVerbatim } from "./verbatim-dom";

export const OTHER = "content/drafts/other/survey.md";
const never = () => new Promise<never>(() => undefined);
export const GONE = new client.Refusal("no answer");

export const SOURCES = {
  type: "Sources",
  setUp: () => {
    setUp();
    vi.mocked(getUncitedCards).mockImplementation(never);
    vi.mocked(getVerbatimCards).mockImplementation(never);
  },
  first: () => open(SYNC),
  second: () => open(FACTORY),
  says: [`Accepted ${SYNC}`, `Accepted ${FACTORY}`],
  secondIds: ["u-fac"],
  toast: "[data-accepted-toast]",
  alert: "[data-sources-messages] [role=alert]",
  hold: (read: Promise<void>) => vi.mocked(getSources).mockImplementationOnce(async () => (await read, sources())),
};
export const UNCITED = {
  type: "Uncited",
  setUp: () => {
    setUpUncited();
    vi.mocked(getVerbatimCards).mockImplementation(never);
  },
  first: () => openUncited(BARE),
  second: async () => {
    if (!document.querySelector(`[data-uncited-card^="${TRUST}:"]`)) await chip("in-block", "Uncited");
    return openUncited(TRUST);
  },
  says: ["Accepted the uncited sentence at line 16", "Accepted the uncited sentence at line 31"],
  secondIds: [TRUST],
  toast: "[data-uncited-toast]",
  alert: "[data-uncited-messages] [role=alert]",
  hold: (read: Promise<void>) => vi.mocked(getUncitedCards).mockImplementationOnce(async () => (await read, uncited())),
};
export const VERBATIM = {
  type: "Verbatim",
  setUp: () => {
    setUpVerbatim();
    vi.mocked(getUncitedCards).mockImplementation(never);
  },
  first: () => openVerbatim("copied"),
  toast: "[data-verbatim-toast]",
  hold: (read: Promise<void>) => vi.mocked(getVerbatimCards).mockImplementationOnce(async () => (await read, verbatim())),
};

export const fake = () => vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
export const accept = async (card: Promise<HTMLElement>) => click(button(await card, "Accept"));

export async function pass(milliseconds: number): Promise<void> {
  vi.advanceTimersByTime(milliseconds);
  await settle();
}

export function heldAccept(fail = false) {
  return held(acceptSources, fail);
}

export function heldUndo(fail = false) {
  return held(unacceptSources, fail);
}

function held(write: typeof acceptSources, fail: boolean) {
  const answer = deferred();
  vi.mocked(write).mockImplementationOnce(async () => {
    await answer.promise;
    if (fail) throw GONE;
    return { verb: "review agenda" };
  });
  return answer;
}
