// Only the lazily loaded banner and Carries step import this, so its words stay out of the initial JS.
export function stillToPlace(done: "Carried" | "Undone", unplaced: readonly { path: string }[]): string {
  return `${done}, but these files are still to be placed: ${unplaced.map((found) => found.path).join(", ")}. The next carry, Undo or rollback on these drafts, or the next webapp start, places them.`;
}

export function placementNotes(done: "Carried" | "Undone", result: { notes: readonly string[]; overwritten: readonly string[]; unplaced: readonly { path: string }[] }): string[] {
  const act = done === "Carried" ? "carry" : "Undo";
  const noted = result.notes.map((note) => note.replace(/^\[warning\] /, ""));
  const overwrote = result.overwritten.length ? [`These files were changed after the ${act} began and were overwritten by it: ${result.overwritten.join(", ")}.`] : [];
  return [...noted, ...overwrote, ...(result.unplaced.length ? [stillToPlace(done, result.unplaced)] : [])];
}
