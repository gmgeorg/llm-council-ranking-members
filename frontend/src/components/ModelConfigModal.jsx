import { useState } from "react";
import "./ModelConfigModal.css";

function ModalContent({
  availableModels,
  defaultCouncil,
  defaultchair,
  currentCouncil,
  currentchair,
  onSave,
  onClose,
}) {
  const [councilModels, setCouncilModels] = useState(currentCouncil || defaultCouncil || []);
  const [chairModel, setchairModel] = useState(currentchair || defaultchair || "");

  const handleCouncilToggle = (model) => {
    setCouncilModels((prev) =>
      prev.includes(model) ? prev.filter((m) => m !== model) : [...prev, model]
    );
  };

  const handleSave = () => {
    onSave(councilModels, chairModel);
    onClose();
  };

  const getModelDisplayName = (modelId) => {
    const parts = modelId.split("/");
    const name = parts[parts.length - 1];
    return name.replace(":free", " (free)");
  };

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-content" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h2>Configure Models</h2>
          <button className="modal-close-btn" onClick={onClose}>
            ×
          </button>
        </div>

        <div className="modal-body">
          <div className="model-section">
            <label className="section-label">chair (synthesizes final answer):</label>
            <select
              className="chair-select"
              value={chairModel}
              onChange={(e) => setchairModel(e.target.value)}
            >
              <option value="">Select chair model...</option>
              {availableModels.map((model) => (
                <option key={model} value={model}>
                  {getModelDisplayName(model)}
                </option>
              ))}
            </select>
          </div>

          <div className="model-section">
            <label className="section-label">Council Members (select multiple):</label>
            <div className="model-checkboxes">
              {availableModels.map((model) => (
                <label key={model} className="checkbox-item">
                  <input
                    type="checkbox"
                    checked={councilModels.includes(model)}
                    onChange={() => handleCouncilToggle(model)}
                  />
                  <span className="model-name">{getModelDisplayName(model)}</span>
                </label>
              ))}
            </div>
            <div className="selected-count">
              {councilModels.length} model{councilModels.length !== 1 ? "s" : ""} selected
            </div>
          </div>
        </div>

        <div className="modal-footer">
          <button className="btn-secondary" onClick={onClose}>
            Cancel
          </button>
          <button
            className="btn-primary"
            onClick={handleSave}
            disabled={councilModels.length === 0 || !chairModel}
          >
            Save Configuration
          </button>
        </div>
      </div>
    </div>
  );
}

export default function ModelConfigModal({
  isOpen,
  onClose,
  availableModels,
  defaultCouncil,
  defaultchair,
  currentCouncil,
  currentchair,
  onSave,
}) {
  // Create a stable key from props to reset modal when these values change
  const modalKey = `${JSON.stringify(currentCouncil)}-${currentchair}`;

  if (!isOpen) return null;

  return (
    <ModalContent
      key={modalKey}
      availableModels={availableModels}
      defaultCouncil={defaultCouncil}
      defaultchair={defaultchair}
      currentCouncil={currentCouncil}
      currentchair={currentchair}
      onSave={onSave}
      onClose={onClose}
    />
  );
}
