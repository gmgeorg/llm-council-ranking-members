/**
 * API client for the LLM Council Ranking Members backend.
 */

const API_BASE = "http://localhost:8001";

export const api = {
  /**
   * Get available models and defaults.
   */
  async getAvailableModels() {
    const response = await fetch(`${API_BASE}/api/models`, {
      credentials: "include",
    });
    if (!response.ok) {
      throw new Error("Failed to fetch available models");
    }
    return response.json();
  },

  /**
   * list all conversations.
   */
  async listConversations() {
    const response = await fetch(`${API_BASE}/api/conversations`, {
      credentials: "include",
    });
    if (!response.ok) {
      throw new Error("Failed to list conversations");
    }
    return response.json();
  },

  /**
   * Create a new conversation.
   */
  async createConversation() {
    const response = await fetch(`${API_BASE}/api/conversations`, {
      method: "POST",
      credentials: "include",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({}),
    });
    if (!response.ok) {
      throw new Error("Failed to create conversation");
    }
    return response.json();
  },

  /**
   * Get a specific conversation.
   */
  async getConversation(conversationId) {
    const response = await fetch(`${API_BASE}/api/conversations/${conversationId}`, {
      credentials: "include",
    });
    if (!response.ok) {
      throw new Error("Failed to get conversation");
    }
    return response.json();
  },

  /**
   * Delete a conversation.
   */
  async deleteConversation(conversationId) {
    const response = await fetch(`${API_BASE}/api/conversations/${conversationId}`, {
      method: "DELETE",
      credentials: "include",
    });
    if (!response.ok) {
      throw new Error("Failed to delete conversation");
    }
    return response.json();
  },

  /**
   * Send a message in a conversation.
   */
  async sendMessage(conversationId, content) {
    const response = await fetch(`${API_BASE}/api/conversations/${conversationId}/message`, {
      method: "POST",
      credentials: "include",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ content }),
    });
    if (!response.ok) {
      throw new Error("Failed to send message");
    }
    return response.json();
  },

  /**
   * Send a message and receive streaming updates.
   * @param {string} conversationId - The conversation ID
   * @param {string} content - The message content
   * @param {function} onEvent - Callback function for each event: (eventType, data) => void
   * @param {Array<string>} councilModels - Optional array of council model IDs
   * @param {string} chairModel - Optional chair model ID
   * @returns {Promise<void>}
   */
  async sendMessageStream(
    conversationId,
    content,
    onEvent,
    councilModels = null,
    chairModel = null
  ) {
    const body = { content };
    if (councilModels) body.council_models = councilModels;
    if (chairModel) body.chair_model = chairModel;

    const response = await fetch(`${API_BASE}/api/conversations/${conversationId}/message/stream`, {
      method: "POST",
      credentials: "include",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(body),
    });

    if (!response.ok) {
      throw new Error("Failed to send message");
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      const chunk = decoder.decode(value);
      const lines = chunk.split("\n");

      for (const line of lines) {
        if (line.startsWith("data: ")) {
          const data = line.slice(6);
          try {
            const event = JSON.parse(data);
            onEvent(event.type, event);
          } catch (e) {
            console.error("Failed to parse SSE event:", e);
          }
        }
      }
    }
  },

  /**
   * Calculate Plackett-Luce rankings for the most recent message.
   */
  async calculatePlRankings(conversationId) {
    const response = await fetch(
      `${API_BASE}/api/conversations/${conversationId}/calculate-pl-rankings`,
      {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
        },
      }
    );
    if (!response.ok) {
      throw new Error("Failed to calculate PL rankings");
    }
    return response.json();
  },

  /**
   * Add a new council member's response to the most recent message.
   * @param {string} conversationId - The conversation ID
   * @param {string} modelId - The model to query
   * @returns {Promise<{response: {model: string, content: string}}>}
   */
  async addCouncilMember(conversationId, modelId) {
    const response = await fetch(
      `${API_BASE}/api/conversations/${conversationId}/add-council-member`,
      {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ model: modelId }),
      }
    );
    if (!response.ok) {
      // Try to get the error message from the response
      let errorMessage = "Failed to add council member";
      try {
        const errorData = await response.json();
        if (errorData.detail) {
          errorMessage = errorData.detail;
        }
      } catch {
        // If parsing fails, use default message
      }
      throw new Error(errorMessage);
    }
    return response.json();
  },

  /**
   * Add a human response to the most recent message.
   * @param {string} conversationId - The conversation ID
   * @param {string} content - The human's response text
   * @returns {Promise<{response: {model: string, response: string}}>}
   */
  async addHumanResponse(conversationId, content) {
    const response = await fetch(
      `${API_BASE}/api/conversations/${conversationId}/add-human-response`,
      {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ content }),
      }
    );
    if (!response.ok) {
      // Try to get the error message from the response
      let errorMessage = "Failed to add human response";
      try {
        const errorData = await response.json();
        if (errorData.detail) {
          errorMessage = errorData.detail;
        }
      } catch {
        // If parsing fails, use default message
      }
      throw new Error(errorMessage);
    }
    return response.json();
  },

  /**
   * Remove a response from the most recent message.
   * @param {string} conversationId - The conversation ID
   * @param {string} model - The model identifier to remove (e.g., "openai/gpt-4" or "human")
   * @returns {Promise<{success: boolean, removed_model: string, remaining_count: number}>}
   */
  async removeResponse(conversationId, model) {
    const response = await fetch(
      `${API_BASE}/api/conversations/${conversationId}/remove-response`,
      {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ model }),
      }
    );
    if (!response.ok) {
      // Try to get the error message from the response
      let errorMessage = "Failed to remove response";
      try {
        const errorData = await response.json();
        if (errorData.detail) {
          errorMessage = errorData.detail;
        }
      } catch {
        // If parsing fails, use default message
      }
      throw new Error(errorMessage);
    }
    return response.json();
  },

  /**
   * Calculate response similarities for the most recent message.
   * @param {string} conversationId - The conversation ID
   * @param {boolean} normalize - Whether to apply projection normalization (default: true)
   * @returns {Promise<{models: string[], similarities: Array, matrix: number[][]}>}
   */
  async calculateSimilarities(conversationId, normalize = true) {
    const response = await fetch(
      `${API_BASE}/api/conversations/${conversationId}/calculate-similarities`,
      {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ normalize }),
      }
    );
    if (!response.ok) {
      throw new Error("Failed to calculate similarities");
    }
    return response.json();
  },

  /**
   * Run Stage 1 only (manual mode).
   * @param {string} conversationId - The conversation ID
   * @param {string} content - The user message content
   * @param {Array<string>} councilModels - Optional array of council model IDs
   * @param {string} chairModel - Optional chair model ID
   * @returns {Promise<{stage1: Array}>}
   */
  async runStage1(conversationId, content, councilModels = null, chairModel = null) {
    const body = { content };
    if (councilModels) body.council_models = councilModels;
    if (chairModel) body.chair_model = chairModel;

    const response = await fetch(`${API_BASE}/api/conversations/${conversationId}/run-stage1`, {
      method: "POST",
      credentials: "include",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(body),
    });
    if (!response.ok) {
      throw new Error("Failed to run stage 1");
    }
    return response.json();
  },

  /**
   * Run Stage 2 only (manual mode).
   * @param {string} conversationId - The conversation ID
   * @returns {Promise<{stage2: Array, metadata: Object}>}
   */
  async runStage2(conversationId) {
    const response = await fetch(`${API_BASE}/api/conversations/${conversationId}/run-stage2`, {
      method: "POST",
      credentials: "include",
      headers: {
        "Content-Type": "application/json",
      },
    });
    if (!response.ok) {
      throw new Error("Failed to run stage 2");
    }
    return response.json();
  },

  /**
   * Run Stage 3 only (manual mode).
   * @param {string} conversationId - The conversation ID
   * @param {string} chairModel - Optional chair model ID
   * @returns {Promise<{stage3: Object}>}
   */
  async runStage3(conversationId, chairModel = null) {
    const body = {};
    if (chairModel) body.chair_model = chairModel;

    const response = await fetch(`${API_BASE}/api/conversations/${conversationId}/run-stage3`, {
      method: "POST",
      credentials: "include",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(body),
    });
    if (!response.ok) {
      throw new Error("Failed to run stage 3");
    }
    return response.json();
  },

  /**
   * Submit human ranking for Stage 2.
   * @param {string} conversationId - The conversation ID
   * @param {Object} rankingData - The ranking data
   * @param {string} rankingData.ranking_type - "full_ranking" or "pairwise_comparisons"
   * @param {Array<string>} rankingData.full_ranking - Optional full ranking array
   * @param {Array<{better: string, worse: string}>} rankingData.pairwise_comparisons - Optional pairwise comparisons
   * @param {string} rankingData.rationale - Optional rationale text
   * @returns {Promise<{stage2: Array, metadata: Object}>}
   */
  async submitHumanRanking(conversationId, rankingData) {
    const response = await fetch(
      `${API_BASE}/api/conversations/${conversationId}/submit-human-ranking`,
      {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(rankingData),
      }
    );
    if (!response.ok) {
      // Try to get the error message from the response
      let errorMessage = "Failed to submit human ranking";
      try {
        const errorData = await response.json();
        if (errorData.detail) {
          errorMessage = errorData.detail;
        }
      } catch {
        // If parsing fails, use default message
      }
      throw new Error(errorMessage);
    }
    return response.json();
  },

  async deleteHumanRanking(conversationId) {
    const response = await fetch(
      `${API_BASE}/api/conversations/${conversationId}/delete-human-ranking`,
      {
        method: "DELETE",
      }
    );

    if (!response.ok) {
      let errorMessage = "Failed to delete human ranking";
      try {
        const errorData = await response.json();
        if (errorData.detail) {
          errorMessage = errorData.detail;
        }
      } catch {
        // If parsing fails, use default message
      }
      throw new Error(errorMessage);
    }
    return response.json();
  },
};
