import { useState, useEffect, useRef } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import Stage1 from "./Stage1";
import Stage2 from "./Stage2";
import Stage3 from "./Stage3";
import "./ChatInterface.css";

export default function ChatInterface({
  conversation,
  onSendMessage,
  isLoading,
  availableModels,
  onAddCouncilMember,
  onAddHumanResponse,
  onRemoveResponse,
  isAddingMember,
  onCalculateSimilarities,
  similarityData,
  useNormalizedEmbeddings,
  onToggleNormalization,
  automationMode,
  onSetAutomationMode,
  onRunStage2,
  onRunStage3,
  councilModels,
  onConfigureModels,
  onUpdateConversation,
}) {
  const [input, setInput] = useState("");
  const messagesEndRef = useRef(null);
  const maxMembersDisplay = 5;

  // Handle rankings update from human input
  const handleRankingsUpdate = (stage2Results, metadata) => {
    if (!conversation || !onUpdateConversation) return;

    // Find the last assistant message and update its stage2 and metadata
    const updatedMessages = [...conversation.messages];
    const lastAssistantIdx = updatedMessages
      .map((m, i) => (m.role === "assistant" ? i : -1))
      .filter((i) => i !== -1)
      .pop();

    if (lastAssistantIdx !== undefined) {
      const lastMsg = updatedMessages[lastAssistantIdx];
      updatedMessages[lastAssistantIdx] = {
        ...lastMsg,
        stage2: stage2Results,
        metadata: {
          ...lastMsg.metadata,
          ...metadata,
        },
        // Update pendingStages: remove stage2, ensure stage3 is present
        pendingStages: lastMsg.pendingStages
          ? [...lastMsg.pendingStages.filter((s) => s !== "stage2"), "stage3"].filter(
              (s, i, arr) => arr.indexOf(s) === i
            )
          : ["stage3"],
      };

      // Update the conversation
      onUpdateConversation({
        ...conversation,
        messages: updatedMessages,
      });
    }
  };
  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    // Check if any message has stage3, and scroll to it if present
    const hasStage3 = conversation?.messages?.some((msg) => msg.stage3);
    if (hasStage3) {
      const stage3Element = document.getElementById("stage-3-anchor");
      if (stage3Element) {
        stage3Element.scrollIntoView({ behavior: "smooth" });
      } else {
        scrollToBottom();
      }
    } else {
      scrollToBottom();
    }
  }, [conversation]);

  const handleSubmit = (e) => {
    e.preventDefault();
    if (input.trim() && !isLoading) {
      onSendMessage(input);
      setInput("");
    }
  };

  const handleKeyDown = (e) => {
    // Submit on Enter (without Shift)
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSubmit(e);
    }
  };

  if (!conversation) {
    return (
      <div className="chat-interface">
        <div className="empty-state">
          <h2>Welcome to LLM Council Ranking Members</h2>
          <p>Create a new conversation to get started</p>
        </div>
      </div>
    );
  }

  return (
    <div className="chat-interface">
      <div className="messages-container">
        {conversation.messages.length === 0 ? (
          <div className="empty-state">
            <h2>Start a conversation</h2>
            <p>Ask a question to consult the LLM Council Ranking Members</p>
            <div className="model-config-inline">
              <div className="council-info">
                <div className="council-header">
                  <span className="council-label">Current Council:</span>
                  <span className="council-count">{councilModels?.length || 0} Members</span>
                </div>
                {councilModels && councilModels.length > 0 && (
                  <div className="council-members-preview">
                    {councilModels.slice(0, maxMembersDisplay).map((modelId, idx) => {
                      const displayName = modelId.split("/").pop().split(":")[0];
                      return (
                        <span key={idx} className="model-badge" title={modelId}>
                          {displayName}
                        </span>
                      );
                    })}
                    {councilModels.length > maxMembersDisplay && (
                      <span className="model-badge more">+{councilModels.length - 3}</span>
                    )}
                  </div>
                )}
              </div>
              <button
                type="button"
                className="config-models-button-inline"
                onClick={onConfigureModels}
              >
                ⚙️ Edit
              </button>
            </div>
          </div>
        ) : (
          conversation.messages.map((msg, index) => (
            <div key={index} className="message-group">
              {msg.role === "user" ? (
                <div className="user-message">
                  <div className="message-label">You</div>
                  <div className="message-content">
                    <div className="markdown-content">
                      <ReactMarkdown remarkPlugins={[remarkGfm]}>{msg.content}</ReactMarkdown>
                    </div>
                  </div>
                </div>
              ) : (
                <div className="assistant-message">
                  <div className="message-label">LLM Council Ranking Members</div>

                  {/* Stage 1 */}
                  {msg.loading?.stage1 && (
                    <div className="stage-loading">
                      <div className="spinner"></div>
                      <span>Running Stage 1: Collecting individual responses...</span>
                    </div>
                  )}
                  {msg.stage1 && (
                    <Stage1
                      responses={msg.stage1}
                      availableModels={availableModels}
                      onAddCouncilMember={onAddCouncilMember}
                      onAddHumanResponse={onAddHumanResponse}
                      onRemoveResponse={onRemoveResponse}
                      isAddingMember={isAddingMember}
                      conversationId={conversation.id}
                      onCalculateSimilarities={onCalculateSimilarities}
                      similarityData={similarityData}
                      useNormalizedEmbeddings={useNormalizedEmbeddings}
                      onToggleNormalization={onToggleNormalization}
                    />
                  )}

                  {/* Stage 1 → Stage 2 Continuation Button */}
                  {msg.stage1 && !msg.stage2 && msg.pendingStages?.includes("stage2") && (
                    <div className="stage-continuation">
                      <button
                        className="continue-button"
                        onClick={onRunStage2}
                        disabled={isLoading}
                      >
                        ▶ Continue to Stage 2: Peer Rankings
                      </button>
                    </div>
                  )}

                  {/* Stage 2 */}
                  {msg.loading?.stage2 && (
                    <div className="stage-loading">
                      <div className="spinner"></div>
                      <span>Running Stage 2: Peer rankings...</span>
                    </div>
                  )}
                  {msg.stage2 && (
                    <Stage2
                      rankings={msg.stage2}
                      labelToModel={msg.metadata?.label_to_model}
                      aggregateRankings={msg.metadata?.aggregate_rankings}
                      conversationId={conversation.id}
                      stage1Results={msg.stage1}
                      onRankingsUpdate={handleRankingsUpdate}
                    />
                  )}

                  {/* Stage 2 → Stage 3 Continuation Button */}
                  {msg.stage2 && !msg.stage3 && msg.pendingStages?.includes("stage3") && (
                    <div className="stage-continuation">
                      <button
                        className="continue-button"
                        onClick={onRunStage3}
                        disabled={isLoading}
                      >
                        ▶ Continue to Stage 3: Final Synthesis
                      </button>
                    </div>
                  )}

                  {/* Stage 3 */}
                  {msg.loading?.stage3 && (
                    <div className="stage-loading">
                      <div className="spinner"></div>
                      <span>Running Stage 3: Final synthesis...</span>
                    </div>
                  )}
                  {msg.stage3 && <Stage3 finalResponse={msg.stage3} />}
                </div>
              )}
            </div>
          ))
        )}

        {isLoading && (
          <div className="loading-indicator">
            <div className="spinner"></div>
            <span>Consulting the council...</span>
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      {conversation.messages.length === 0 && (
        <form className="input-form-new" onSubmit={handleSubmit}>
          <textarea
            className="message-input"
            placeholder="Ask the Council a question... (Shift+Enter for new line, Enter to send)"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            disabled={isLoading}
            rows={3}
          />
          <div className="send-controls">
            <div className="automation-toggle-compact">
              <span className="mode-label">Mode:</span>
              <button
                type="button"
                className={`toggle-compact ${automationMode === "auto" ? "active" : ""}`}
                onClick={() => onSetAutomationMode("auto")}
                title="Automatically run all stages without pausing"
              >
                🤖 Auto
              </button>
              <button
                type="button"
                className={`toggle-compact ${automationMode === "manual" ? "active" : ""}`}
                onClick={() => onSetAutomationMode("manual")}
                title="Approve each stage before it runs"
              >
                👆 Manual
              </button>
            </div>
            <button type="submit" className="send-button" disabled={!input.trim() || isLoading}>
              Send
            </button>
          </div>
        </form>
      )}
    </div>
  );
}
