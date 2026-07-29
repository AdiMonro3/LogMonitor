// Vitest setup: extend `expect` with jest-dom matchers and provide a minimal
// localStorage stub so lib/api.js works under jsdom.
import "@testing-library/jest-dom/vitest";

if (typeof localStorage === "undefined") {
  const store = new Map();
  globalThis.localStorage = {
    getItem: (k) => (store.has(k) ? store.get(k) : null),
    setItem: (k, v) => store.set(k, String(v)),
    removeItem: (k) => store.delete(k),
    clear: () => store.clear(),
  };
}
