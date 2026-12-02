export type StorageKind = "localStorage" | "sessionStorage";

// A browser can refuse storage outright (a privacy setting, a full quota), so none of these throws.
export function storageOf(win: Window, kind: StorageKind): Storage | null {
  try {
    return win[kind];
  } catch {
    return null;
  }
}

export function readItem(storage: Storage | null, key: string): string | null {
  try {
    return storage?.getItem(key) ?? null;
  } catch {
    return null;
  }
}

export function writeItem(storage: Storage | null, key: string, value: string): void {
  try {
    storage?.setItem(key, value);
  } catch {
    return;
  }
}

export function removeItem(storage: Storage | null, key: string): void {
  try {
    storage?.removeItem(key);
  } catch {
    return;
  }
}
