
function ResultCard({ result }) {
  if (!result) return null;

  const risk = result.risk_level?.toLowerCase();

  return (
    <div className={`result-card ${risk}`}>
      <h2>Job Analysis Result</h2>

      <div className="result-item">
        <span>Risk Level</span>
        <strong>{result.risk_level}</strong>
      </div>

      <div className="result-item">
        <span>Risk Score</span>
        <strong>{result.risk_score}/100</strong>
      </div>

      <div className="result-item">
        <span>ML Prediction</span>
        <strong>
          {result.ml_prediction?.prediction}
        </strong>
      </div>

      <div className="result-item">
        <span>Confidence</span>
        <strong>
          {result.ml_prediction?.confidence_score}%
        </strong>
      </div>

      <h3>Suspicious Patterns</h3>
      <p>
        {result.pattern_analysis?.suspicious_patterns?.length
          ? result.pattern_analysis.suspicious_patterns.join(", ")
          : "No suspicious patterns detected"}
      </p>

      <h3>Warnings</h3>
      {result.warnings?.length ? (
        <ul>
          {result.warnings.map((warning, index) => (
            <li key={index}>{warning}</li>
          ))}
        </ul>
      ) : (
        <p>No warnings reported.</p>
      )}

      <p>Job ID: {result.job_id}</p>
    </div>
  );
}

export default ResultCard;
