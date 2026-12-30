import { defineStore } from "pinia";

// Reader knows this on a sample stopped after the copy was made. `moved`: this draft's findings are the copy's already.
export interface Left {
  draft: string;
  from: string;
  to: string;
  terms: string[];
  moved: boolean;
  says: string;
}

// In the page and not the view: a view opened again must not ask for another copy.
export const useReaderLeft = defineStore("reader-left", {
  state: () => ({ held: [] as Left[] }),
  actions: {
    of(draft: string): Left[] {
      return this.held.filter((one) => one.draft === draft);
    },
    keep(left: Left): Left {
      this.held.push(left);
      return this.held.at(-1)!;
    },
    drop(left: Left): void {
      this.held = this.held.filter((one) => one !== left);
    },
  },
});
