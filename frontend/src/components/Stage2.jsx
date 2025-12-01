import { useState, useEffect } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import "./Stage2.css";
import Stage2PLRankings from "./Stage2PLRankings";
import HumanRankingInput from "./HumanRankingInput";
import { api } from "../api";

function deAnonymizeText(text, labelToModel) {
  if (!labelToModel) return text;

  let result = text;
  // Replace each "Response X" with the actual model name
  Object.entries(labelToModel).forEach(([label, model]) => {
    const modelShortName = model === "human" ? "You" : model.split("/")[1] || model;
    result = result.replace(new RegExp(label, "g"), `**${modelShortName}**`);
  });
  return result;
}

export default function Stage2({
  rankings,
  labelToModel,
  aggregateRankings,
  conversationId,
  stage1Results,
  onRankingsUpdate,
}) {
  const [activeTab, setActiveTab] = useState("you"); // Start with 'you' tab
  const [plRankings, setPlRankings] = useState(null);
  const [isCalculatingPL, setIsCalculatingPL] = useState(false);
  const [plError, setPlError] = useState(null);
  const [showRawEvaluations, setShowRawEvaluations] = useState(false);
  const [humanRanking, setHumanRanking] = useState(null);

  // Format model name for display
  const formatModelName = (model) => {
    if (model === "human") return "You";
    return model.split("/")[1] || model;
  };

  // Generate labelToModel mapping if not provided but stage1Results exists
  const effectiveLabelToModel =
    labelToModel ||
    (stage1Results
      ? (() => {
          const labels = [
            "A",
            "B",
            "C",
            "D",
            "E",
            "F",
            "G",
            "H",
            "I",
            "J",
            "K",
            "L",
            "M",
            "N",
            "O",
            "P",
          ];
          const mapping = {};
          stage1Results.forEach((result, idx) => {
            if (idx < labels.length) {
              mapping[`Response ${labels[idx]}`] = result.model;
            }
          });
          return mapping;
        })()
      : null);

  // Detect if human ranking exists
  useEffect(() => {
    if (rankings && rankings.length > 0) {
      const humanRank = rankings.find((r) => r.is_human);
      setHumanRanking(humanRank || null);
    }
  }, [rankings]);

  // Auto-calculate PL rankings when rankings are available
  useEffect(() => {
    if (conversationId && rankings && rankings.length > 0 && !plRankings) {
      handleCalculatePL();
    }
  }, [conversationId, rankings]); // eslint-disable-line react-hooks/exhaustive-deps

  // Handle human ranking submission
  const handleHumanRankingSubmit = async (rankingData) => {
    try {
      const result = await api.submitHumanRanking(conversationId, rankingData);

      // Update the rankings and metadata
      if (onRankingsUpdate) {
        onRankingsUpdate(result.stage2, result.metadata);
      }

      // Refresh PL rankings
      if (result.metadata && result.metadata.aggregate_rankings) {
        setPlRankings(result.metadata.aggregate_rankings);
      }

      // Switch to show the submitted ranking
      const humanRank = result.stage2.find((r) => r.is_human);
      setHumanRanking(humanRank);

      // Stay on 'you' tab to show the submitted ranking
      setActiveTab("you");
    } catch (error) {
      console.error("Failed to submit human ranking:", error);
      throw error; // Re-throw so HumanRankingInput can handle it
    }
  };

  // Handle human ranking deletion
  const handleDeleteRanking = async () => {
    if (
      !window.confirm(
        "Are you sure you want to delete your ranking? This will recalculate the aggregate rankings."
      )
    ) {
      return;
    }

    try {
      const result = await api.deleteHumanRanking(conversationId);

      // Update the rankings and metadata
      if (onRankingsUpdate) {
        onRankingsUpdate(result.stage2, result.metadata);
      }

      // Refresh PL rankings
      if (result.metadata && result.metadata.aggregate_rankings) {
        setPlRankings(result.metadata.aggregate_rankings);
      }

      // Clear human ranking state
      setHumanRanking(null);

      // Stay on 'you' tab to allow re-submission
      setActiveTab("you");
    } catch (error) {
      console.error("Failed to delete human ranking:", error);
      alert(`Failed to delete ranking: ${error.message}`);
    }
  };

  const handleCalculatePL = async () => {
    if (!conversationId) {
      setPlError("No conversation ID available");
      return;
    }

    setIsCalculatingPL(true);
    setPlError(null);

    try {
      const result = await api.calculatePlRankings(conversationId);
      setPlRankings(result.pl_rankings);
    } catch (error) {
      console.error("Failed to calculate PL rankings:", error);
      setPlError("Failed to calculate advanced rankings. Please try again.");
    } finally {
      setIsCalculatingPL(false);
    }
  };

  if (!rankings || rankings.length === 0) {
    return null;
  }

  return (
    <div className="stage stage2">
      <h3 className="stage-title">Stage 2: Peer Rankings</h3>

      {/* Aggregate Rankings Section - At Top */}
      {aggregateRankings && aggregateRankings.length > 0 && (
        <div className="aggregate-rankings">
          <h4>Aggregate Rankings</h4>
          <p className="stage-description">
            Model strength (higher is better) estimates from Plackett-Luce ranking -- similar to an
            Elo rating:
          </p>
          <div className="aggregate-list">
            {aggregateRankings.map((agg, index) => (
              <div key={index} className="aggregate-item">
                <span className="rank-position">#{index + 1}</span>
                <span className="rank-model">{formatModelName(agg.model)}</span>
                <span className="rank-score">Strength: {agg.strength?.toFixed(4) || "N/A"}</span>
                <span className="rank-count">({agg.rankings_count} votes)</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Raw Evaluations Section - Collapsible */}
      <div className="raw-evaluations-section">
        <button
          className="raw-evaluations-toggle"
          onClick={() => setShowRawEvaluations(!showRawEvaluations)}
        >
          <span className="toggle-icon">{showRawEvaluations ? "▼" : "▶"}</span>
          <h4>Raw Evaluations</h4>
        </button>

        {showRawEvaluations && (
          <>
            <p className="stage-description">
              Each model evaluated all responses (anonymized as Response A, B, C, etc.) and provided
              rankings. Below, model names are shown in <strong>bold</strong> for readability, but
              the original evaluation used anonymous labels.
            </p>

            <div className="tabs">
              {/* You tab - always first */}
              <button
                key="you"
                className={`tab ${activeTab === "you" ? "active" : ""} ${humanRanking ? "completed" : ""}`}
                onClick={() => setActiveTab("you")}
              >
                You {humanRanking && <span style={{ color: "#4ade80", marginLeft: "4px" }}>✓</span>}
              </button>

              {/* Model tabs - only show non-human rankings */}
              {rankings
                .filter((r) => !r.is_human)
                .map((rank, index) => (
                  <button
                    key={index}
                    className={`tab ${activeTab === index ? "active" : ""}`}
                    onClick={() => setActiveTab(index)}
                  >
                    {formatModelName(rank.model)}
                  </button>
                ))}
            </div>

            <div className="tab-content">
              {/* You tab content */}
              {activeTab === "you" && (
                <>
                  {humanRanking ? (
                    // Show submitted human ranking
                    <>
                      <div className="human-ranking-success-banner">
                        <span>
                          <strong>✓ Ranking Submitted!</strong> Your ranking has been saved and will
                          be included in the aggregate results.
                        </span>
                        <button onClick={handleDeleteRanking} className="delete-ranking-button">
                          Delete Ranking
                        </button>
                      </div>
                      <div className="ranking-model">You</div>
                      <div className="ranking-content markdown-content">
                        <ReactMarkdown remarkPlugins={[remarkGfm]}>
                          {deAnonymizeText(humanRanking.ranking, effectiveLabelToModel)}
                        </ReactMarkdown>
                      </div>

                      {humanRanking.parsed_ranking && humanRanking.parsed_ranking.length > 0 && (
                        <div className="parsed-ranking">
                          <strong>Your Ranking:</strong>
                          <ol>
                            {humanRanking.parsed_ranking.map((label, i) => (
                              <li key={i}>
                                {effectiveLabelToModel && effectiveLabelToModel[label]
                                  ? formatModelName(effectiveLabelToModel[label])
                                  : label}
                              </li>
                            ))}
                          </ol>
                        </div>
                      )}

                      {humanRanking.rationale && (
                        <div className="human-rationale">
                          <strong>Your Rationale:</strong>
                          <p>{humanRanking.rationale}</p>
                        </div>
                      )}
                    </>
                  ) : (
                    // Show human ranking input form
                    <>
                      {stage1Results && effectiveLabelToModel ? (
                        <HumanRankingInput
                          conversationId={conversationId}
                          anonymizedResponses={stage1Results.map((resp) => ({
                            label: Object.keys(effectiveLabelToModel).find(
                              (key) => effectiveLabelToModel[key] === resp.model
                            ),
                            text: resp.response,
                            model: resp.model,
                          }))}
                          onSubmit={handleHumanRankingSubmit}
                        />
                      ) : (
                        <div className="human-ranking-placeholder">
                          <p>Loading ranking form...</p>
                          <p>
                            Debug: stage1Results={stage1Results ? "present" : "missing"},
                            effectiveLabelToModel={effectiveLabelToModel ? "present" : "missing"}
                          </p>
                        </div>
                      )}
                    </>
                  )}
                </>
              )}

              {/* Model tab content */}
              {activeTab !== "you" && rankings.filter((r) => !r.is_human)[activeTab] && (
                <>
                  <div className="ranking-model">
                    {formatModelName(rankings.filter((r) => !r.is_human)[activeTab].model)}
                  </div>
                  <div className="ranking-content markdown-content">
                    <ReactMarkdown remarkPlugins={[remarkGfm]}>
                      {deAnonymizeText(
                        rankings.filter((r) => !r.is_human)[activeTab].ranking,
                        effectiveLabelToModel
                      )}
                    </ReactMarkdown>
                  </div>

                  {rankings.filter((r) => !r.is_human)[activeTab].parsed_ranking &&
                    rankings.filter((r) => !r.is_human)[activeTab].parsed_ranking.length > 0 && (
                      <div className="parsed-ranking">
                        <strong>Extracted Ranking:</strong>
                        <ol>
                          {}
                          {rankings
                            .filter((r) => !r.is_human)
                            [activeTab].parsed_ranking.map((label, i) => (
                              <li key={i}>
                                {effectiveLabelToModel && effectiveLabelToModel[label]
                                  ? formatModelName(effectiveLabelToModel[label])
                                  : label}
                              </li>
                            ))}
                        </ol>
                      </div>
                    )}
                </>
              )}
            </div>
          </>
        )}
      </div>

      <div className="pl-ranking-section">
        {plError && <div className="pl-error">{plError}</div>}
        {plRankings ? (
          <>
            <Stage2PLRankings plRankings={plRankings} />
            <button
              className="recalculate-pl-button"
              onClick={handleCalculatePL}
              disabled={isCalculatingPL}
            >
              {isCalculatingPL ? "Recalculating..." : "Recalculate Rankings"}
            </button>
          </>
        ) : isCalculatingPL ? (
          <div className="calculating-message">Calculating advanced rankings...</div>
        ) : null}
      </div>
    </div>
  );
}
