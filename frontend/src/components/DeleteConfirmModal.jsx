import "./DeleteConfirmModal.css";

export default function DeleteConfirmModal({ isOpen, onClose, onConfirm, conversationTitle }) {
  if (!isOpen) return null;

  const handleConfirm = () => {
    onConfirm();
    onClose();
  };

  const handleOverlayClick = (e) => {
    if (e.target === e.currentTarget) {
      onClose();
    }
  };

  return (
    <div className="delete-modal-overlay" onClick={handleOverlayClick}>
      <div className="delete-modal">
        <div className="delete-modal-header">
          <h2>Delete Conversation</h2>
          <button className="delete-modal-close" onClick={onClose}>
            ×
          </button>
        </div>

        <div className="delete-modal-content">
          <p className="delete-modal-warning">⚠️ Warning</p>
          <p className="delete-modal-message">Are you sure you want to delete this conversation?</p>
          {conversationTitle && <p className="delete-modal-title">"{conversationTitle}"</p>}
          <p className="delete-modal-note">This action cannot be undone.</p>
        </div>

        <div className="delete-modal-actions">
          <button className="delete-modal-cancel" onClick={onClose}>
            Cancel
          </button>
          <button className="delete-modal-confirm" onClick={handleConfirm}>
            Delete
          </button>
        </div>
      </div>
    </div>
  );
}
