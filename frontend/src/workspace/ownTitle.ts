// The core names a draft that has no title by its file, without the extension.
export function ownTitle(draft: string, title: string | null): boolean {
  return title !== null && title !== draft.slice(draft.lastIndexOf("/") + 1).replace(/\.[^.]*$/, "");
}
