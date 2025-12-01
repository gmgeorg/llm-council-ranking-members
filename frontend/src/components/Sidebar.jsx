import { useState } from "react";
import { useTheme } from "../hooks/useTheme";
import DeleteConfirmModal from "./DeleteConfirmModal";
import "./Sidebar.css";

export default function Sidebar({
  conversations,
  currentConversationId,
  onSelectConversation,
  onNewConversation,
  onDeleteConversation,
  onConfigureModels,
}) {
  const { theme, toggleTheme } = useTheme();
  const [deleteModalOpen, setDeleteModalOpen] = useState(false);
  const [conversationToDelete, setConversationToDelete] = useState(null);

  const handleDelete = (e, conversationId) => {
    e.stopPropagation(); // Prevent selecting the conversation when clicking delete
    const conversation = conversations.find((c) => c.id === conversationId);
    setConversationToDelete(conversation);
    setDeleteModalOpen(true);
  };

  const handleConfirmDelete = () => {
    if (conversationToDelete) {
      onDeleteConversation(conversationToDelete.id);
      setConversationToDelete(null);
    }
  };

  const formatTimestamp = (isoString) => {
    const date = new Date(isoString);
    const now = new Date();
    const diffMs = now - date;
    const diffMins = Math.floor(diffMs / 60000);
    const diffHours = Math.floor(diffMs / 3600000);
    const diffDays = Math.floor(diffMs / 86400000);

    if (diffMins < 1) return "Just now";
    if (diffMins < 60) return `${diffMins}m ago`;
    if (diffHours < 24) return `${diffHours}h ago`;
    if (diffDays === 0) return "Today";
    if (diffDays === 1) return "Yesterday";
    if (diffDays < 7) return `${diffDays}d ago`;

    return date.toLocaleDateString("en-US", { month: "short", day: "numeric" });
  };

  return (
    <>
      <div className="sidebar">
        <div className="sidebar-header">
          <div className="header-top">
            <h1>LLM Council Ranking Members</h1>
            <div className="header-actions">
              <button
                className="theme-toggle-btn"
                onClick={toggleTheme}
                title={`Switch to ${theme === "light" ? "dark" : "light"} mode`}
              >
                {theme === "light" ? "☀️" : "🌙"}
              </button>
              <button className="settings-btn-compact" onClick={onConfigureModels} title="Settings">
                ⚙️
              </button>
            </div>
          </div>
          <button className="new-conversation-btn" onClick={onNewConversation}>
            + Start Chat
          </button>
        </div>

        <div className="conversation-list">
          {conversations.length === 0 ? (
            <div className="no-conversations">No conversations yet</div>
          ) : (
            conversations.map((conv) => (
              <div
                key={conv.id}
                className={`conversation-item ${conv.id === currentConversationId ? "active" : ""}`}
                onClick={() => onSelectConversation(conv.id)}
              >
                <div className="conversation-content">
                  <div className="conversation-title">{conv.title || "New Conversation"}</div>
                  <div className="conversation-meta">
                    <span className="conversation-time">{formatTimestamp(conv.created_at)}</span>
                    <span className="conversation-separator">•</span>
                    <span className="conversation-messages">{conv.message_count} msg</span>
                  </div>
                </div>
                <button
                  className="delete-btn"
                  onClick={(e) => handleDelete(e, conv.id)}
                  title="Delete conversation"
                >
                  ×
                </button>
              </div>
            ))
          )}
        </div>
      </div>

      <DeleteConfirmModal
        isOpen={deleteModalOpen}
        onClose={() => setDeleteModalOpen(false)}
        onConfirm={handleConfirmDelete}
        conversationTitle={conversationToDelete?.title || "New Conversation"}
      />
    </>
  );
}
