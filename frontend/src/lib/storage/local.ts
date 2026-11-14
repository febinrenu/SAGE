/**
 * localStorage behind try/catch with versioned keys: a private window, blocked storage or a
 * corrupt value never breaks the page, it only forgets.
 */
const PREFIX = "sage.v1.";

export function readLocal<T>(key: string, fallback: T): T {
  try {
    const raw = window.localStorage.getItem(PREFIX + key);
    return raw === null ? fallback : (JSON.parse(raw) as T);
  } catch {
    return fallback;
  }
}

export function writeLocal<T>(key: string, value: T): void {
  try {
    window.localStorage.setItem(PREFIX + key, JSON.stringify(value));
    window.dispatchEvent(new CustomEvent("sage-storage", { detail: key }));
  } catch {
    // Storage unavailable: the preference lasts for this page only.
  }
}

export function removeLocal(key: string): void {
  try {
    window.localStorage.removeItem(PREFIX + key);
    window.dispatchEvent(new CustomEvent("sage-storage", { detail: key }));
  } catch {
    // Nothing stored, nothing to remove.
  }
}

export const STORAGE_PREFIX = PREFIX;
