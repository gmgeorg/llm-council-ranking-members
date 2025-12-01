import { useState, useEffect } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import SimilarityHeatmap from "./SimilarityHeatmap";
import "./Stage1.css";

export default function Stage1({
  responses,
  availableModels,
  onAddCouncilMember,
  onAddHumanResponse,
  onRemoveResponse,
  isAddingMember,
  onCalculateSimilarities,
  similarityData,
  useNormalizedEmbeddings,
  onToggleNormalization,
}) {
  const [activeTab, setActiveTab] = useState(0);
  const [showRawResponses, setShowRawResponses] = useState(false);
  const [humanResponseText, setHumanResponseText] = useState("");

  // Auto-calculate similarities when responses change
  useEffect(() => {
    if (responses && responses.length >= 2 && onCalculateSimilarities && !similarityData) {
      onCalculateSimilarities();
    }
  }, [responses, onCalculateSimilarities, similarityData]);

  if (!responses || responses.length === 0) {
    return null;
  }

  // Get models that haven't been called yet
  const usedModels = responses.map((r) => r.model);
  const unusedModels = availableModels?.filter((m) => !usedModels.includes(m)) || [];

  // Check if user has already added their response
  const hasHumanResponse = responses.some((r) => r.model === "human");
  const humanResponseIndex = responses.findIndex((r) => r.model === "human");

  // Check if the active tab is the "Add LLM" or "Join Council" tab
  const addTabIndex = responses.length;
  const joinCouncilTabIndex = responses.length + 1;
  const isAddTabActive = activeTab === addTabIndex;
  const isJoinCouncilTabActive = activeTab === joinCouncilTabIndex;

  const handleModelSelect = (model) => {
    onAddCouncilMember(model);
  };

  const handleAddTabClick = () => {
    setActiveTab(addTabIndex);
  };

  const handleJoinCouncilTabClick = () => {
    setActiveTab(joinCouncilTabIndex);
  };

  const handleCancelHumanInput = () => {
    setHumanResponseText("");
    setActiveTab(0);
  };

  const handleSubmitHumanResponse = () => {
    if (humanResponseText.trim()) {
      onAddHumanResponse(humanResponseText);
      setHumanResponseText("");
      // Switch to the human response tab after submitting
      setActiveTab(humanResponseIndex >= 0 ? humanResponseIndex : responses.length);
    }
  };

  const handleEditHumanResponse = () => {
    if (humanResponseIndex >= 0) {
      setHumanResponseText(responses[humanResponseIndex].response);
      setActiveTab(joinCouncilTabIndex);
    }
  };

  return (
    <div className="stage stage1">
      <h3 className="stage-title">Stage 1: Individual Responses</h3>
      <p className="stage-description">
        Click "👤 Join the Council" to add your own response, or "🤖 + Add LLM Model" to query
        additional AI models.
      </p>
      {/* Raw Responses Section - Collapsible */}
      <div className="raw-responses-section">
        <button
          className="raw-responses-toggle"
          onClick={() => setShowRawResponses(!showRawResponses)}
        >
          <span className="toggle-icon">{showRawResponses ? "▼" : "▶"}</span>
          <h4>Raw Responses</h4>
        </button>

        {showRawResponses && (
          <>
            <div className="tabs">
              {responses.map((resp, index) => (
                <div key={index} className="tab-wrapper">
                  <button
                    className={`tab ${activeTab === index ? "active" : ""} ${resp.model === "human" ? "human-tab" : ""}`}
                    onClick={() => setActiveTab(index)}
                  >
                    {resp.model === "human" ? "👤 You" : resp.model.split("/")[1] || resp.model}
                  </button>
                  <button
                    className="tab-remove-btn"
                    onClick={(e) => {
                      e.stopPropagation();
                      if (
                        window.confirm(
                          `Remove ${resp.model === "human" ? "your response" : resp.model}?`
                        )
                      ) {
                        onRemoveResponse(resp.model);
                        if (activeTab === index) {
                          setActiveTab(0);
                        }
                      }
                    }}
                    title="Remove this response"
                  >
                    ×
                  </button>
                </div>
              ))}
              {!hasHumanResponse && (
                <button
                  key="join-council-tab"
                  className={`tab join-council-tab ${isJoinCouncilTabActive ? "active" : ""}`}
                  onClick={handleJoinCouncilTabClick}
                >
                  👤 Join the Council
                </button>
              )}
              {unusedModels.length > 0 && (
                <button
                  key="add-tab"
                  className={`tab add-tab ${isAddTabActive ? "active" : ""}`}
                  onClick={handleAddTabClick}
                >
                  🤖 + Add LLM Model
                </button>
              )}
            </div>

            <div className="tab-content">
              {isJoinCouncilTabActive ? (
                <div className="join-council-panel">
                  <div className="join-council-header">
                    <h4>👤 Join the Council</h4>
                    <p className="join-council-desc">
                      Enter your own answer to be evaluated alongside the AI models
                    </p>
                    <button
                      className="cancel-add-btn"
                      onClick={() => setActiveTab(0)}
                      title="Cancel"
                    >
                      ×
                    </button>
                  </div>
                  <div className="human-input-panel">
                    <textarea
                      className="human-textarea"
                      placeholder="Enter your response to the question... (Markdown supported)"
                      value={humanResponseText}
                      onChange={(e) => setHumanResponseText(e.target.value)}
                      rows={12}
                      autoFocus
                    />
                    <div className="human-input-buttons">
                      <button className="human-cancel-btn" onClick={handleCancelHumanInput}>
                        Cancel
                      </button>
                      <button
                        className="human-submit-btn"
                        onClick={handleSubmitHumanResponse}
                        disabled={!humanResponseText.trim()}
                      >
                        Submit Response
                      </button>
                    </div>
                  </div>
                </div>
              ) : isAddTabActive ? (
                <div className="add-member-panel">
                  <div className="add-panel-header">
                    <h4>🤖 Add LLM Model</h4>
                    <p className="add-instruction">
                      Select a model to query from the available list:
                    </p>
                    <button
                      className="cancel-add-btn"
                      onClick={() => setActiveTab(0)}
                      title="Cancel"
                    >
                      ×
                    </button>
                  </div>
                  {isAddingMember ? (
                    <div className="loading-message">Querying model...</div>
                  ) : (
                    <div className="model-dropdown">
                      {unusedModels.map((model) => (
                        <button
                          key={model}
                          className="model-option"
                          onClick={() => handleModelSelect(model)}
                        >
                          {model.split("/")[1]?.replace(":free", " (free)") || model}
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              ) : (
                <>
                  <div className="response-header">
                    <div
                      className={`model-name ${responses[activeTab].model === "human" ? "human-model" : ""}`}
                    >
                      {responses[activeTab].model === "human"
                        ? "👤 You"
                        : responses[activeTab].model}
                    </div>
                    {responses[activeTab].model === "human" && (
                      <button
                        className="edit-human-btn"
                        onClick={handleEditHumanResponse}
                        title="Edit your response"
                      >
                        ✏️ Edit
                      </button>
                    )}
                  </div>
                  <div className="response-text markdown-content">
                    <ReactMarkdown remarkPlugins={[remarkGfm]}>
                      {responses[activeTab].response}
                    </ReactMarkdown>
                  </div>
                </>
              )}
            </div>
          </>
        )}
      </div>

      {/* Similarity Heatmap */}
      {similarityData && (
        <SimilarityHeatmap
          key={JSON.stringify(similarityData.matrix)}
          similarityData={similarityData}
          useNormalizedEmbeddings={useNormalizedEmbeddings}
          onToggleNormalization={onToggleNormalization}
        />
      )}
    </div>
  );
}
