import { corpusView } from "@/corpus/views";
import { CARDS_PATH } from "@/profiles/views";

import type { Screen } from "./screens";

export const BADGE = "rounded-full bg-amber-500 px-1.5 text-[10px] leading-4 font-bold text-white";

export type Place = "home" | "corpus" | "profiles" | "activity";

export interface PlaceSpec {
  id: Place;
  label: string;
  to: string;
}

export const PLACES: readonly PlaceSpec[] = [
  { id: "home", label: "Home", to: "/" },
  { id: "corpus", label: "Corpus", to: corpusView("ledger").path },
  { id: "profiles", label: "Profiles", to: CARDS_PATH },
  { id: "activity", label: "Activity", to: "/activity" },
];

const OF: Readonly<Record<Screen, Place>> = {
  landing: "home",
  draft: "home",
  book: "home",
  dossier: "home",
  corpus: "corpus",
  reader: "corpus",
  profiles: "profiles",
  activity: "activity",
};

// The place a screen belongs to: drafts and books are reached from Home, papers from Corpus; Home before a route resolves.
export function placeOf(screen: Screen | undefined): Place {
  return screen === undefined ? "home" : OF[screen];
}
