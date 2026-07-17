/**
 * Signature element: renders BM25 relevance as a filled signal bar,
 * normalized against the top result in the current result set, plus
 * the raw score printed in mono type -- the ticker-strip motif that
 * carries through the rest of the UI.
 */
export default function ScoreBar({ score, maxScore }) {
  const pct = maxScore > 0 ? Math.max(4, Math.round((score / maxScore) * 100)) : 4;

  return (
    <div className="score-bar" title={`BM25 score: ${score}`}>
      <span className="score-bar__value">{score.toFixed(2)}</span>
      <span className="score-bar__track">
        <span className="score-bar__fill" style={{ width: `${pct}%` }} />
      </span>
    </div>
  );
}
