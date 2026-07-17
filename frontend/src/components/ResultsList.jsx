import ResultCard from "./ResultCard.jsx";

function NoResultsIcon() {
  return (
    <svg viewBox="0 0 64 64" width="56" height="56" aria-hidden="true" className="no-results__icon">
      <circle cx="27" cy="27" r="18" fill="none" stroke="currentColor" strokeWidth="3" opacity="0.5" />
      <line x1="40" y1="40" x2="54" y2="54" stroke="currentColor" strokeWidth="3.5" strokeLinecap="round" opacity="0.5" />
      <line x1="20" y1="27" x2="34" y2="27" stroke="currentColor" strokeWidth="3" strokeLinecap="round" />
    </svg>
  );
}

export default function ResultsList({ status, query, results, totalResults, error, latencyMs, cacheHit }) {
  if (status === "idle") {
    return (
      <div className="state state--idle">
        <p>Search crawled financial news by headline and body text.</p>
        <p className="state__hint">Try "Federal Reserve rate" or "Tesla earnings".</p>
      </div>
    );
  }

  if (status === "loading") {
    return (
      <div className="state state--loading" role="status" aria-live="polite">
        <span className="loading-tape" aria-hidden="true">
          <span className="loading-tape__bar" />
          <span className="loading-tape__bar" />
          <span className="loading-tape__bar" />
        </span>
        <span>Searching…</span>
      </div>
    );
  }

  if (status === "error") {
    return (
      <div className="state state--error" role="alert">
        <p className="state__title">Search failed</p>
        <p>{error}</p>
      </div>
    );
  }

  if (results.length === 0) {
    return (
      <div className="no-results" role="status">
        <NoResultsIcon />
        <p className="no-results__title">No results found</p>
        <p className="no-results__hint">
          Nothing matched <strong>"{query}"</strong>. Try fewer or more general terms.
        </p>
      </div>
    );
  }

  const maxScore = results[0]?.score || 1;

  return (
    <div className="results">
      <div className="results__summary">
        <span>
          {totalResults} result{totalResults === 1 ? "" : "s"} for <strong>"{query}"</strong>
        </span>
        {latencyMs != null && (
          <span className="results__meta-badges">
            <span className="badge badge--latency">{latencyMs.toFixed(1)} ms</span>
            {cacheHit && <span className="badge badge--cache">from cache</span>}
          </span>
        )}
      </div>
      {results.map((r, i) => (
        <ResultCard key={r.article_id} result={r} rank={i + 1} maxScore={maxScore} />
      ))}
    </div>
  );
}
