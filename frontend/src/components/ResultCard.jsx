import ScoreBar from "./ScoreBar.jsx";

function formatDate(iso) {
  if (!iso) return null;
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
}

function domainOf(url) {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return url;
  }
}

export default function ResultCard({ result, rank, maxScore }) {
  const date = formatDate(result.publication_date);

  return (
    <article className="result">
      <div className="result__rank">{String(rank).padStart(2, "0")}</div>

      <div className="result__body">
        <div className="result__meta">
          <span className="result__source">{result.source || domainOf(result.url)}</span>
          {date && <span className="result__date">{date}</span>}
        </div>

        <h2 className="result__title">
          <a href={result.url} target="_blank" rel="noreferrer">
            {result.title || result.url}
          </a>
        </h2>

        {result.snippet && <p className="result__snippet">{result.snippet}</p>}

        <a className="result__url" href={result.url} target="_blank" rel="noreferrer">
          {result.url}
        </a>
      </div>

      <ScoreBar score={result.score} maxScore={maxScore} />
    </article>
  );
}
