import { vi } from "vitest";

/**
 * Node 22+ ships an experimental global `localStorage` whose methods are
 * undefined unless `--localstorage-file` is set. It shadows jsdom's working
 * Storage, so persistence tests see a broken object. Replace it with a
 * complete in-memory Storage for the test process. Production code uses the
 * real browser `localStorage` and is unaffected.
 */
function createMemoryStorage(): Storage {
  const store = new Map<string, string>();
  return {
    get length(): number {
      return store.size;
    },
    clear(): void {
      store.clear();
    },
    getItem(key: string): string | null {
      return store.has(key) ? (store.get(key) as string) : null;
    },
    key(index: number): string | null {
      return Array.from(store.keys())[index] ?? null;
    },
    removeItem(key: string): void {
      store.delete(key);
    },
    setItem(key: string, value: string): void {
      store.set(key, String(value));
    },
  };
}

vi.stubGlobal("localStorage", createMemoryStorage());
