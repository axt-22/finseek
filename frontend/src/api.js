/**
 * Thin wrapper around the Phase 3 backend's /search endpoint.
 * Dev server proxies /search -> http://127.0.0.1:8000 (see vite.config.js),
 * so this works unmodified against `python run_api.py`.
 */
export class SearchError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

export async function search(query, topK = 10) {
  const params = new URLSearchParams({ q: query, top_k: String(topK) });
  const res = await fetch(`/search?${params.toString()}`);

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (body?.detail) detail = body.detail;
    } catch {
      // response wasn't JSON; keep the generic message
    }
    throw new SearchError(detail, res.status);
  }

  return res.json(); // { query, total_results, results, cache_hit, latency_ms }
}

export async function autocomplete(prefix, limit = 6) {
  if (!prefix.trim()) return { prefix, suggestions: [] };
  const params = new URLSearchParams({ prefix, limit: String(limit) });
  const res = await fetch(`/autocomplete?${params.toString()}`);
  if (!res.ok) return { prefix, suggestions: [] }; // suggestions are non-critical; fail quietly
  return res.json();
}
