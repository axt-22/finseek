import { useCallback, useState } from "react";
import SearchBar from "./components/SearchBar.jsx";
import ResultsList from "./components/ResultsList.jsx";
import Logo from "./components/Logo.jsx";
import { search, SearchError } from "./api.js";

export default function App() {
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("idle"); // idle | loading | done | error
  const [results, setResults] = useState([]);
  const [totalResults, setTotalResults] = useState(0);
  const [meta, setMeta] = useState({ latencyMs: null, cacheHit: false });
  const [error, setError] = useState(null);

  const runSearch = useCallback(async (text) => {
    setQuery(text);
    setStatus("loading");
    setError(null);
    try {
      const data = await search(text, 10);
      setResults(data.results);
      setTotalResults(data.total_results);
      setMeta({ latencyMs: data.latency_ms, cacheHit: data.cache_hit });
      setStatus("done");
    } catch (err) {
      const message = err instanceof SearchError ? err.message : "Couldn't reach the search backend.";
      setError(message);
      setStatus("error");
    }
  }, []);

  return (
    <div className="app">
      <header className="header">
        <div className="header__brand">
          <Logo />
          <h1 className="header__wordmark">FinSeek</h1>
        </div>
        <p className="header__tagline">Search across crawled financial news, ranked by BM25.</p>
        <SearchBar initialValue={query} onSearch={runSearch} disabled={status === "loading"} />
      </header>

      <main className="main">
        <ResultsList
          status={status}
          query={query}
          results={results}
          totalResults={totalResults}
          error={error}
          latencyMs={meta.latencyMs}
          cacheHit={meta.cacheHit}
        />
      </main>

      <footer className="footer">Phase 4 — incremental indexing · autocomplete · query cache</footer>
    </div>
  );
}
