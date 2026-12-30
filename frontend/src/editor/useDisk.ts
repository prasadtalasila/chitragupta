import { type Ref, ref } from "vue";

const KEPT = "This file changed on disk while you were typing. Your text is kept here, unsaved.";

export interface OnDisk {
  text: string;
  expect: string;
}

interface Edited {
  read: () => Promise<OnDisk>;
  // Once the editor holds its first text, or could not read it.
  loaded: () => Promise<void>;
  // The editor's text; null once it is taken down, or where it holds none.
  text: () => string | null;
  expect: Ref<string>;
  dirty: Ref<boolean>;
  take: (found: OnDisk) => unknown;
  told: (found: OnDisk) => void;
}

// The file an editor holds, when something else has written it.
export function useDisk({ read, loaded, text, expect, dirty, take, told }: Edited) {
  const problem = ref<string | null>(null);
  // The version on disk after a refused save, or a write while words were typed: what Compare shows and Keep mine replaces.
  const theirs = ref<OnDisk | null>(null);

  // A save that answers during the read makes what was read old.
  async function latest(): Promise<OnDisk> {
    const from = expect.value;
    const found = await read();
    return from === expect.value ? found : latest();
  }

  // Another write of this page put a new file on disk: it is shown, unless words were typed by the time it is read.
  // They stay, with the choice a refused save gives, which goes once there is nothing left to choose. False where
  // nothing was read.
  async function moved(): Promise<boolean> {
    await loaded();
    const found = await latest().catch(() => null);
    const held = text();
    if (!found || held === null) return false;
    told(found);
    const same = found.expect === expect.value;
    if (!same && dirty.value) [theirs.value, problem.value] = [found, KEPT];
    else if (!same || theirs.value) [theirs.value, problem.value] = [null, null];
    if (!same && !dirty.value) void take(found);
    return true;
  }

  return { problem, theirs, moved };
}
