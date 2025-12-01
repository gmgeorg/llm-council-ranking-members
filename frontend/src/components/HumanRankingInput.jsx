import { useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import "./HumanRankingInput.css";

export default function HumanRankingInput({
  anonymizedResponses, // [{ label: "Response A", text: "...", model: "gpt-4" }]
  onSubmit,
}) {
  const [rankingMode, setRankingMode] = useState("pairwise"); // 'full' or 'pairwise'
  const [fullRanking, setFullRanking] = useState([]);
  const [pairwiseComparisons, setPairwiseComparisons] = useState([]);
  const [rationale, setRationale] = useState("");
  const [expandedResponse, setExpandedResponse] = useState(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState(null);

  const handleAddPairwise = () => {
    setPairwiseComparisons([...pairwiseComparisons, { better: "", worse: "" }]);
  };

  const handleRemovePairwise = (index) => {
    setPairwiseComparisons(pairwiseComparisons.filter((_, i) => i !== index));
  };

  const handlePairwiseChange = (index, field, value) => {
    const updated = [...pairwiseComparisons];
    updated[index][field] = value;
    setPairwiseComparisons(updated);
  };

  const handleDragStart = (e, label) => {
    e.dataTransfer.effectAllowed = "move";
    e.dataTransfer.setData("text/plain", label);
  };

  const handleDragOver = (e) => {
    e.preventDefault();
    e.dataTransfer.dropEffect = "move";
  };

  const handleDrop = (e, dropIndex) => {
    e.preventDefault();
    const draggedLabel = e.dataTransfer.getData("text/plain");
    const dragIndex = fullRanking.indexOf(draggedLabel);

    if (dragIndex === -1) {
      // Adding new item
      const updated = [...fullRanking];
      updated.splice(dropIndex, 0, draggedLabel);
      setFullRanking(updated);
    } else {
      // Reordering
      const updated = [...fullRanking];
      updated.splice(dragIndex, 1);
      updated.splice(dropIndex, 0, draggedLabel);
      setFullRanking(updated);
    }
  };

  const handleAddToRanking = (label) => {
    if (!fullRanking.includes(label)) {
      setFullRanking([...fullRanking, label]);
    }
  };

  const handleRemoveFromRanking = (label) => {
    setFullRanking(fullRanking.filter((l) => l !== label));
  };

  const validateAndSubmit = async () => {
    setError(null);

    // Validation
    if (rankingMode === "full" && fullRanking.length === 0) {
      setError("Please rank at least one response.");
      return;
    }

    if (rankingMode === "pairwise" && pairwiseComparisons.length === 0) {
      setError("Please add at least one pairwise comparison.");
      return;
    }

    if (rankingMode === "pairwise") {
      for (const comp of pairwiseComparisons) {
        if (!comp.better || !comp.worse) {
          setError("Please complete all pairwise comparisons.");
          return;
        }
        if (comp.better === comp.worse) {
          setError("A response cannot be compared with itself.");
          return;
        }
      }
    }

    setIsSubmitting(true);

    try {
      const payload = {
        ranking_type: rankingMode === "full" ? "full_ranking" : "pairwise_comparisons",
        full_ranking: rankingMode === "full" ? fullRanking : null,
        pairwise_comparisons: rankingMode === "pairwise" ? pairwiseComparisons : null,
        rationale: rationale || null,
      };

      await onSubmit(payload);
    } catch (err) {
      setError(err.message || "Failed to submit ranking. Please try again.");
      setIsSubmitting(false);
    }
  };

  const unrankedResponses = anonymizedResponses.filter((r) => !fullRanking.includes(r.label));

  return (
    <div className="human-ranking-input">
      <div className="ranking-instructions">
        <h4>📊 Rank the Anonymized Responses</h4>
        <p>Evaluate the responses below and rank them. You can either:</p>
        <ul style={{ margin: "8px 0 12px 20px", fontSize: "0.9rem", lineHeight: "1.6" }}>
          <li>
            <strong>Pairwise:</strong> Just pick which response is better in each pair (easier)
          </li>
          <li>
            <strong>Full Ranking:</strong> Drag and drop to sort all responses from best to worst
          </li>
        </ul>
        <p style={{ fontSize: "0.85rem", color: "var(--color-text-primary)" }}>
          💡 You don't have to rank all responses - partial rankings work too!
        </p>
      </div>

      {/* Mode Selector */}
      <div className="mode-selector">
        <label>
          <input
            type="radio"
            name="rankingMode"
            value="pairwise"
            checked={rankingMode === "pairwise"}
            onChange={(e) => setRankingMode(e.target.value)}
          />
          Pairwise Comparisons (just pick which is better between pairs)
        </label>
        <label>
          <input
            type="radio"
            name="rankingMode"
            value="full"
            checked={rankingMode === "full"}
            onChange={(e) => setRankingMode(e.target.value)}
          />
          Full Ranking (drag and drop to sort all responses)
        </label>
      </div>

      {/* Anonymized Responses Display */}
      <div className="anonymized-responses">
        <h5>Anonymized Responses:</h5>
        {anonymizedResponses.map((resp) => (
          <div key={resp.label} className="anonymized-response-card">
            <div className="response-header">
              <strong>{resp.label}</strong>
              <button
                className="expand-button"
                onClick={() =>
                  setExpandedResponse(expandedResponse === resp.label ? null : resp.label)
                }
              >
                {expandedResponse === resp.label ? "Collapse" : "Expand"}
              </button>
            </div>
            <div
              className={`response-preview ${expandedResponse === resp.label ? "expanded" : ""}`}
            >
              {expandedResponse === resp.label ? (
                <div className="markdown-content">
                  <ReactMarkdown remarkPlugins={[remarkGfm]}>{resp.text}</ReactMarkdown>
                </div>
              ) : (
                <p>{resp.text.substring(0, 200)}...</p>
              )}
            </div>
          </div>
        ))}
      </div>

      {/* Ranking Input Interface */}
      {rankingMode === "pairwise" && (
        <div className="pairwise-mode">
          <h5>Your Comparisons:</h5>
          {pairwiseComparisons.map((comp, index) => (
            <div key={index} className="pairwise-comparison">
              <select
                value={comp.better}
                onChange={(e) => handlePairwiseChange(index, "better", e.target.value)}
              >
                <option value="">Select better response...</option>
                {anonymizedResponses.map((r) => (
                  <option key={r.label} value={r.label}>
                    {r.label}
                  </option>
                ))}
              </select>
              <span className="comparison-symbol">&gt;</span>
              <select
                value={comp.worse}
                onChange={(e) => handlePairwiseChange(index, "worse", e.target.value)}
              >
                <option value="">Select worse response...</option>
                {anonymizedResponses.map((r) => (
                  <option key={r.label} value={r.label}>
                    {r.label}
                  </option>
                ))}
              </select>
              <button
                className="remove-comparison-button"
                onClick={() => handleRemovePairwise(index)}
              >
                Remove
              </button>
            </div>
          ))}
          <button className="add-comparison-button" onClick={handleAddPairwise}>
            + Add Another Comparison
          </button>
        </div>
      )}

      {rankingMode === "full" && (
        <div className="full-ranking-mode">
          <h5>Your Ranking (drag to reorder):</h5>
          <div className="ranked-items">
            {fullRanking.length === 0 && (
              <p className="empty-ranking">No responses ranked yet. Click "Add" below to start.</p>
            )}
            {fullRanking.map((label, index) => (
              <div
                key={label}
                className="ranked-item"
                draggable
                onDragStart={(e) => handleDragStart(e, label)}
                onDragOver={handleDragOver}
                onDrop={(e) => handleDrop(e, index)}
              >
                <span className="rank-number">{index + 1}.</span>
                <span className="rank-label">{label}</span>
                <button
                  className="remove-rank-button"
                  onClick={() => handleRemoveFromRanking(label)}
                >
                  ✕
                </button>
              </div>
            ))}
          </div>

          <div className="unranked-items">
            <h6>Available Responses:</h6>
            {unrankedResponses.length === 0 && <p>All responses ranked</p>}
            {unrankedResponses.map((resp) => (
              <button
                key={resp.label}
                className="add-to-ranking-button"
                onClick={() => handleAddToRanking(resp.label)}
              >
                + {resp.label}
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Rationale Input */}
      <div className="rationale-section">
        <label htmlFor="rationale">
          <h5>Rationale (optional):</h5>
          <p className="rationale-description">
            Explain your reasoning. This will be shown to the council chair.
          </p>
        </label>
        <textarea
          id="rationale"
          className="rationale-textarea"
          value={rationale}
          onChange={(e) => setRationale(e.target.value)}
          placeholder="Why did you rank them this way?"
          rows={4}
        />
      </div>

      {/* Error Display */}
      {error && <div className="ranking-error">{error}</div>}

      {/* Submit Button */}
      <div className="submit-section">
        <p>Ready to submit your ranking?</p>
        <button
          className="submit-ranking-button"
          onClick={validateAndSubmit}
          disabled={isSubmitting}
        >
          {isSubmitting ? "Submitting Your Ranking..." : "✓ Submit My Ranking"}
        </button>
        <p style={{ fontSize: "0.85rem", marginTop: "12px", color: "var(--text-secondary)" }}>
          Your ranking will be included in the aggregate results and shown to the council chair.
        </p>
      </div>
    </div>
  );
}
