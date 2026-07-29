// Shared React hooks: polling auto-refresh and offset-based pagination.

import { useEffect, useRef, useState, useCallback } from "react";

// Call `fn` every `intervalMs` while `enabled`. `fn` should be memoised
// (useCallback) so the interval isn't torn down on every render.
export function useAutoRefresh(fn, intervalMs, enabled) {
  const saved = useRef(fn);
  useEffect(() => {
    saved.current = fn;
  }, [fn]);

  useEffect(() => {
    if (!enabled) return;
    const id = setInterval(() => saved.current(), intervalMs);
    return () => clearInterval(id);
  }, [intervalMs, enabled]);
}

// Offset pagination without a server-side total: "next" is available when the
// last page came back full (i.e. there may be more).
export function usePagination(pageSize = 50) {
  const [offset, setOffset] = useState(0);
  const [hasNext, setHasNext] = useState(false);

  const onLoaded = useCallback(
    (count) => setHasNext(count === pageSize),
    [pageSize]
  );
  const next = useCallback(() => setOffset((o) => o + pageSize), [pageSize]);
  const prev = useCallback(
    () => setOffset((o) => Math.max(0, o - pageSize)),
    [pageSize]
  );
  const reset = useCallback(() => setOffset(0), []);

  return {
    offset,
    limit: pageSize,
    page: Math.floor(offset / pageSize) + 1,
    hasPrev: offset > 0,
    hasNext,
    next,
    prev,
    reset,
    onLoaded,
  };
}
