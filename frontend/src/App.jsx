import { useState, useEffect } from "react";
import Sidebar from "./components/Sidebar";
import ChatInterface from "./components/ChatInterface";
import ModelConfigModal from "./components/ModelConfigModal";
import { api } from "./api";
import "./App.css";

function App() {
  const [conversations, setConversations] = useState([]);
  const [currentConversationId, setCurrentConversationId] = useState(null);
  const [currentConversation, setCurrentConversation] = useState(null);
  const [isLoading, setIsLoading] = useState(false);

  // Model selection state
  const [availableModels, setAvailableModels] = useState([]);
  const [defaultCouncil, setDefaultCouncil] = useState([]);
  const [defaultchair, setDefaultchair] = useState("");
  const [councilModels, setCouncilModels] = useState([]);
  const [chairModel, setchairModel] = useState("");
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [isAddingMember, setIsAddingMember] = useState(false);

  // Similarity data state
  const [similarityData, setSimilarityData] = useState(null);
  const [useNormalizedEmbeddings, setUseNormalizedEmbeddings] = useState(true);

  // Automation mode state
  const [automationMode, setAutomationMode] = useState("auto"); // 'auto' or 'manual'

  // Load conversations and models on mount
  useEffect(() => {
    loadConversations();
    loadAvailableModels();
  }, []);

  // Load conversation details when selected
  useEffect(() => {
    if (currentConversationId) {
      loadConversation(currentConversationId);
    }
  }, [currentConversationId]);

  const loadConversations = async () => {
    try {
      const convs = await api.listConversations();
      setConversations(convs);
    } catch (error) {
      console.error("Failed to load conversations:", error);
    }
  };

  const loadAvailableModels = async () => {
    try {
      const data = await api.getAvailableModels();
      setAvailableModels(data.available_models);
      setDefaultCouncil(data.default_council);
      setDefaultchair(data.default_chair);

      // Load from localStorage if available, otherwise use defaults
      const savedCouncil = localStorage.getItem("councilModels");
      const savedchair = localStorage.getItem("chairModel");

      if (savedCouncil) {
        try {
          const parsedCouncil = JSON.parse(savedCouncil);
          setCouncilModels(parsedCouncil);
        } catch (e) {
          console.error("Failed to parse saved council models:", e);
          setCouncilModels(data.default_council);
        }
      } else {
        setCouncilModels(data.default_council);
      }

      if (savedchair) {
        setchairModel(savedchair);
      } else {
        setchairModel(data.default_chair);
      }
    } catch (error) {
      console.error("Failed to load available models:", error);
    }
  };

  const loadConversation = async (id) => {
    try {
      const conv = await api.getConversation(id);

      // Add pendingStages to messages that don't have them
      const messagesWithPending = conv.messages.map((msg) => {
        if (msg.role !== "assistant") return msg;

        const pendingStages = [];
        if (msg.stage1 && !msg.stage2) pendingStages.push("stage2");
        if (msg.stage2 && !msg.stage3) pendingStages.push("stage3");

        return {
          ...msg,
          pendingStages: msg.pendingStages || pendingStages,
        };
      });

      setCurrentConversation({
        ...conv,
        messages: messagesWithPending,
      });
    } catch (error) {
      console.error("Failed to load conversation:", error);
    }
  };

  const handleNewConversation = async () => {
    try {
      const newConv = await api.createConversation();
      setConversations([
        { id: newConv.id, created_at: newConv.created_at, message_count: 0 },
        ...conversations,
      ]);
      setCurrentConversationId(newConv.id);
    } catch (error) {
      console.error("Failed to create conversation:", error);
    }
  };

  const handleSelectConversation = (id) => {
    setCurrentConversationId(id);
  };

  const handleDeleteConversation = async (id) => {
    try {
      await api.deleteConversation(id);

      // Remove from conversations list
      setConversations(conversations.filter((conv) => conv.id !== id));

      // If the deleted conversation was selected, clear the current conversation
      if (currentConversationId === id) {
        setCurrentConversationId(null);
        setCurrentConversation(null);
      }
    } catch (error) {
      console.error("Failed to delete conversation:", error);
      alert("Failed to delete conversation. Please try again.");
    }
  };

  const handleConfigureModels = () => {
    setIsModalOpen(true);
  };

  const handleSaveModelConfig = (council, chair) => {
    setCouncilModels(council);
    setchairModel(chair);

    // Persist to localStorage
    localStorage.setItem("councilModels", JSON.stringify(council));
    localStorage.setItem("chairModel", chair);
  };

  const handleAddCouncilMember = async (modelId) => {
    if (!currentConversationId) return;

    setIsAddingMember(true);
    try {
      // Call the API to get the new model's response
      const result = await api.addCouncilMember(currentConversationId, modelId);

      console.log("Add council member result:", result);

      // Append the new response to the current conversation's last assistant message
      setCurrentConversation((prev) => {
        if (!prev || !prev.messages || prev.messages.length === 0) return prev;

        const messages = [...prev.messages];
        const lastMessageIndex = messages.length - 1;
        const lastMessage = messages[lastMessageIndex];

        // Only update if the last message is from assistant and has stage1
        if (lastMessage.role === "assistant" && lastMessage.stage1) {
          messages[lastMessageIndex] = {
            ...lastMessage,
            stage1: [...lastMessage.stage1, result.response],
          };
        }

        return { ...prev, messages };
      });
    } catch (error) {
      console.error("Failed to add council member - Full error:", error);

      // Try to get more error details
      let errorMsg = "Failed to add council member. ";
      if (error.message) {
        errorMsg += error.message;
      }

      alert(errorMsg + "\n\nCheck browser console for details.");
    } finally {
      setIsAddingMember(false);

      // Recalculate similarities after adding a new member
      handleCalculateSimilarities();
    }
  };

  const handleAddHumanResponse = async (content) => {
    if (!currentConversationId) return;

    setIsAddingMember(true);
    try {
      // Call the API to add the human response
      const result = await api.addHumanResponse(currentConversationId, content);

      console.log("Add human response result:", result);

      // Append the new response to the current conversation's last assistant message
      setCurrentConversation((prev) => {
        if (!prev || !prev.messages || prev.messages.length === 0) return prev;

        const messages = [...prev.messages];
        const lastMessageIndex = messages.length - 1;
        const lastMessage = messages[lastMessageIndex];

        // Only update if the last message is from assistant and has stage1
        if (lastMessage.role === "assistant" && lastMessage.stage1) {
          messages[lastMessageIndex] = {
            ...lastMessage,
            stage1: [...lastMessage.stage1, result.response],
          };
        }

        return { ...prev, messages };
      });
    } catch (error) {
      console.error("Failed to add human response - Full error:", error);

      // Try to get more error details
      let errorMsg = "Failed to add human response. ";
      if (error.message) {
        errorMsg += error.message;
      }

      alert(errorMsg + "\n\nCheck browser console for details.");
    } finally {
      setIsAddingMember(false);

      // Recalculate similarities after adding human response
      handleCalculateSimilarities();
    }
  };

  const handleCalculateSimilarities = async (normalize = useNormalizedEmbeddings) => {
    if (!currentConversationId) return;

    try {
      const data = await api.calculateSimilarities(currentConversationId, normalize);
      setSimilarityData(data);
    } catch (error) {
      console.error("Failed to calculate similarities:", error);
      // Don't alert - this is a non-critical feature
    }
  };

  const handleToggleNormalization = async (normalize) => {
    setUseNormalizedEmbeddings(normalize);
    await handleCalculateSimilarities(normalize);
  };

  const handleRemoveResponse = async (model) => {
    if (!currentConversationId) return;

    try {
      // Call the API to remove the response
      await api.removeResponse(currentConversationId, model);

      // Update the local state by removing the response
      setCurrentConversation((prev) => {
        if (!prev || !prev.messages || prev.messages.length === 0) return prev;

        const messages = [...prev.messages];
        const lastMessageIndex = messages.length - 1;
        const lastMessage = messages[lastMessageIndex];

        // Only update if the last message is from assistant and has stage1
        if (lastMessage.role === "assistant" && lastMessage.stage1) {
          messages[lastMessageIndex] = {
            ...lastMessage,
            stage1: lastMessage.stage1.filter((r) => r.model !== model),
          };
        }

        return { ...prev, messages };
      });

      // Recalculate similarities after removing a response
      handleCalculateSimilarities();
    } catch (error) {
      console.error("Failed to remove response:", error);
      alert("Failed to remove response. Please try again.");
    }
  };

  const handleRunStage2 = async () => {
    if (!currentConversationId) return;

    setIsLoading(true);
    try {
      const result = await api.runStage2(currentConversationId);

      setCurrentConversation((prev) => {
        const messages = [...prev.messages];
        const lastMsg = messages[messages.length - 1];
        lastMsg.stage2 = result.stage2;
        lastMsg.metadata = result.metadata;
        // Update pendingStages: remove stage2, ensure stage3 is present
        if (lastMsg.pendingStages) {
          lastMsg.pendingStages = lastMsg.pendingStages.filter((s) => s !== "stage2");
          if (!lastMsg.pendingStages.includes("stage3")) {
            lastMsg.pendingStages.push("stage3");
          }
        } else {
          lastMsg.pendingStages = ["stage3"];
        }
        return { ...prev, messages };
      });
    } catch (error) {
      console.error("Failed to run stage 2:", error);
      alert("Failed to run Stage 2. Please try again.");
    } finally {
      setIsLoading(false);
    }
  };

  const handleRunStage3 = async () => {
    if (!currentConversationId) return;

    setIsLoading(true);
    try {
      const isFirstMessage = currentConversation.messages.length === 2; // user + assistant
      const result = await api.runStage3(currentConversationId, isFirstMessage ? chairModel : null);

      setCurrentConversation((prev) => {
        const messages = [...prev.messages];
        const lastMsg = messages[messages.length - 1];
        lastMsg.stage3 = result.stage3;
        if (lastMsg.pendingStages) {
          lastMsg.pendingStages = lastMsg.pendingStages.filter((s) => s !== "stage3");
        }
        return { ...prev, messages };
      });

      // Reload conversations to get updated message count
      loadConversations();
    } catch (error) {
      console.error("Failed to run stage 3:", error);
      alert("Failed to run Stage 3. Please try again.");
    } finally {
      setIsLoading(false);
    }
  };

  const handleSendMessage = async (content) => {
    if (!currentConversationId) return;

    setIsLoading(true);
    try {
      // Optimistically add user message to UI
      const userMessage = { role: "user", content };
      setCurrentConversation((prev) => ({
        ...prev,
        messages: [...prev.messages, userMessage],
      }));

      const isFirstMessage = currentConversation.messages.length === 0;

      // Manual mode: Only run Stage 1 initially
      if (automationMode === "manual") {
        // Create a partial assistant message for manual mode
        const assistantMessage = {
          role: "assistant",
          stage1: null,
          stage2: null,
          stage3: null,
          metadata: null,
          pendingStages: ["stage2", "stage3"],
          loading: {
            stage1: true,
            stage2: false,
            stage3: false,
          },
        };

        setCurrentConversation((prev) => ({
          ...prev,
          messages: [...prev.messages, assistantMessage],
        }));

        try {
          // Run Stage 1 only
          const result = await api.runStage1(
            currentConversationId,
            content,
            isFirstMessage ? councilModels : null,
            isFirstMessage ? chairModel : null
          );

          // Update with stage1 results
          setCurrentConversation((prev) => {
            const messages = [...prev.messages];
            const lastMsg = messages[messages.length - 1];
            lastMsg.stage1 = result.stage1;
            lastMsg.loading.stage1 = false;
            return { ...prev, messages };
          });

          // Auto-calculate similarities after stage1 completes
          handleCalculateSimilarities();

          // Reload conversations list
          loadConversations();
        } catch (error) {
          console.error("Failed to run stage 1:", error);
          // Remove optimistic messages on error
          setCurrentConversation((prev) => ({
            ...prev,
            messages: prev.messages.slice(0, -2),
          }));
        } finally {
          setIsLoading(false);
        }
        return;
      }

      // Auto mode: Create a partial assistant message that will be updated progressively
      const assistantMessage = {
        role: "assistant",
        stage1: null,
        stage2: null,
        stage3: null,
        metadata: null,
        pendingStages: ["stage2", "stage3"],
        loading: {
          stage1: false,
          stage2: false,
          stage3: false,
        },
      };

      // Add the partial assistant message
      setCurrentConversation((prev) => ({
        ...prev,
        messages: [...prev.messages, assistantMessage],
      }));

      // Send message with streaming (pass model selections only for first message)
      await api.sendMessageStream(
        currentConversationId,
        content,
        (eventType, event) => {
          switch (eventType) {
            case "stage1_start":
              setCurrentConversation((prev) => {
                const messages = [...prev.messages];
                const lastMsg = messages[messages.length - 1];
                lastMsg.loading.stage1 = true;
                return { ...prev, messages };
              });
              break;

            case "stage1_complete":
              setCurrentConversation((prev) => {
                const messages = [...prev.messages];
                const lastMsg = messages[messages.length - 1];
                lastMsg.stage1 = event.data;
                lastMsg.loading.stage1 = false;
                return { ...prev, messages };
              });
              break;

            case "stage2_start":
              setCurrentConversation((prev) => {
                const messages = [...prev.messages];
                const lastMsg = messages[messages.length - 1];
                lastMsg.loading.stage2 = true;
                return { ...prev, messages };
              });
              break;

            case "stage2_complete":
              setCurrentConversation((prev) => {
                const messages = [...prev.messages];
                const lastMsg = messages[messages.length - 1];
                lastMsg.stage2 = event.data;
                lastMsg.metadata = event.metadata;
                lastMsg.loading.stage2 = false;
                if (lastMsg.pendingStages) {
                  lastMsg.pendingStages = lastMsg.pendingStages.filter((s) => s !== "stage2");
                }
                return { ...prev, messages };
              });
              break;

            case "stage3_start":
              setCurrentConversation((prev) => {
                const messages = [...prev.messages];
                const lastMsg = messages[messages.length - 1];
                lastMsg.loading.stage3 = true;
                return { ...prev, messages };
              });
              break;

            case "stage3_complete":
              setCurrentConversation((prev) => {
                const messages = [...prev.messages];
                const lastMsg = messages[messages.length - 1];
                lastMsg.stage3 = event.data;
                lastMsg.loading.stage3 = false;
                if (lastMsg.pendingStages) {
                  lastMsg.pendingStages = lastMsg.pendingStages.filter((s) => s !== "stage3");
                }
                return { ...prev, messages };
              });
              break;

            case "title_complete":
              // Reload conversations to get updated title
              loadConversations();
              break;

            case "complete":
              // Stream complete, reload conversations list
              loadConversations();
              setIsLoading(false);
              break;

            case "error":
              console.error("Stream error:", event.message);
              setIsLoading(false);
              break;

            default:
              console.log("Unknown event type:", eventType);
          }
        },
        isFirstMessage ? councilModels : null,
        isFirstMessage ? chairModel : null
      );
    } catch (error) {
      console.error("Failed to send message:", error);
      // Remove optimistic messages on error
      setCurrentConversation((prev) => ({
        ...prev,
        messages: prev.messages.slice(0, -2),
      }));
      setIsLoading(false);
    }
  };

  return (
    <div className="app">
      <Sidebar
        conversations={conversations}
        currentConversationId={currentConversationId}
        onSelectConversation={handleSelectConversation}
        onNewConversation={handleNewConversation}
        onDeleteConversation={handleDeleteConversation}
        onConfigureModels={handleConfigureModels}
      />
      <ChatInterface
        conversation={currentConversation}
        onSendMessage={handleSendMessage}
        isLoading={isLoading}
        availableModels={availableModels}
        onAddCouncilMember={handleAddCouncilMember}
        onAddHumanResponse={handleAddHumanResponse}
        onRemoveResponse={handleRemoveResponse}
        isAddingMember={isAddingMember}
        onCalculateSimilarities={handleCalculateSimilarities}
        similarityData={similarityData}
        useNormalizedEmbeddings={useNormalizedEmbeddings}
        onToggleNormalization={handleToggleNormalization}
        automationMode={automationMode}
        onSetAutomationMode={setAutomationMode}
        onRunStage2={handleRunStage2}
        onRunStage3={handleRunStage3}
        councilModels={councilModels}
        onConfigureModels={handleConfigureModels}
        onUpdateConversation={setCurrentConversation}
      />
      <ModelConfigModal
        isOpen={isModalOpen}
        onClose={() => setIsModalOpen(false)}
        availableModels={availableModels}
        defaultCouncil={defaultCouncil}
        defaultchair={defaultchair}
        currentCouncil={councilModels}
        currentchair={chairModel}
        onSave={handleSaveModelConfig}
      />
    </div>
  );
}

export default App;
