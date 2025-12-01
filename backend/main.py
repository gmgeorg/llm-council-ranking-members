"""FastAPI backend for LLM Council Ranking Members."""

import asyncio
import json
import uuid
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from . import storage
from .config import AVAILABLE_MODELS, CHAIR_MODEL, COUNCIL_MODELS
from .council import (
    generate_conversation_title,
    run_full_council,
    stage1_collect_responses,
    stage2_collect_rankings,
    stage3_synthesize_final,
)
from .council.aggregation import AggregationMethod, get_aggregator
from .openrouter import query_model
from .similarity import calculate_response_similarities

app = FastAPI(title="LLM Council Ranking Members API")

# Enable CORS for local development
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:5174",
        "http://localhost:5175",
        "http://localhost:5176",
        "http://localhost:5177",
        "http://localhost:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],
)


class CreateConversationRequest(BaseModel):
    """Request to create a new conversation."""

    pass


class SendMessageRequest(BaseModel):
    """Request to send a message in a conversation."""

    content: str
    council_models: list[str] | None = None
    chair_model: str | None = None


class AddCouncilMemberRequest(BaseModel):
    """Request to add a council member response to an existing message."""

    model: str


class AddHumanResponseRequest(BaseModel):
    """Request to add a human response to an existing message."""

    content: str


class RemoveResponseRequest(BaseModel):
    """Request to remove a response from stage1."""

    model: str


class RunStageRequest(BaseModel):
    """Request to run a specific stage with optional model selections."""

    council_models: list[str] | None = None
    chair_model: str | None = None
    content: str | None = None  # User message content for stage1


class PairwiseComparison(BaseModel):
    """A single pairwise comparison between two responses."""

    better: str  # e.g., "Response A"
    worse: str  # e.g., "Response B"


class HumanRankingInput(BaseModel):
    """Request to submit human ranking for Stage 2."""

    ranking_type: str  # "full_ranking" | "pairwise_comparisons"
    full_ranking: list[str] | None = None  # ["Response A", "Response B", ...]
    pairwise_comparisons: list[PairwiseComparison] | None = None  # [{"better": "A", "worse": "B"}]
    rationale: str | None = None  # Optional free-text reasoning


class ConversationMetadata(BaseModel):
    """Conversation metadata for list view."""

    id: str
    created_at: str
    title: str
    message_count: int


class Conversation(BaseModel):
    """Full conversation with all messages."""

    id: str
    created_at: str
    title: str
    messages: list[dict[str, Any]]


@app.get("/")
async def root():
    """Health check endpoint."""
    return {"status": "ok", "service": "LLM Council Ranking Members API"}


@app.get("/api/models")
async def get_available_models():
    """Get list of available models and default selections."""
    return {
        "available_models": AVAILABLE_MODELS,
        "default_council": COUNCIL_MODELS,
        "default_chair": CHAIR_MODEL,
    }


@app.get("/api/conversations", response_model=list[ConversationMetadata])
async def list_conversations():
    """List all conversations (metadata only)."""
    return storage.list_conversations()


@app.post("/api/conversations", response_model=Conversation)
async def create_conversation(request: CreateConversationRequest):
    """Create a new conversation."""
    conversation_id = str(uuid.uuid4())
    conversation = storage.create_conversation(conversation_id)
    return conversation


@app.get("/api/conversations/{conversation_id}", response_model=Conversation)
async def get_conversation(conversation_id: str):
    """Get a specific conversation with all its messages."""
    conversation = storage.get_conversation(conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conversation


@app.delete("/api/conversations/{conversation_id}")
async def delete_conversation(conversation_id: str):
    """Delete a conversation."""
    deleted = storage.delete_conversation(conversation_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return {"status": "deleted", "id": conversation_id}


@app.post("/api/conversations/{conversation_id}/message")
async def send_message(conversation_id: str, request: SendMessageRequest):
    """
    Send a message and run the 3-stage council process.
    Returns the complete response with all stages.
    """
    # Check if conversation exists
    conversation = storage.get_conversation(conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    # Check if this is the first message
    is_first_message = len(conversation["messages"]) == 0

    # Add user message
    storage.add_user_message(conversation_id, request.content)

    # If this is the first message, generate a title
    if is_first_message:
        title = await generate_conversation_title(request.content)
        storage.update_conversation_title(conversation_id, title)

    # Run the 3-stage council process
    stage1_results, stage2_results, stage3_result, metadata = await run_full_council(
        request.content, council_models=request.council_models, chair_model=request.chair_model
    )

    # Add assistant message with all stages
    storage.add_assistant_message(conversation_id, stage1_results, stage2_results, stage3_result)

    # Return the complete response with metadata
    return {
        "stage1": stage1_results,
        "stage2": stage2_results,
        "stage3": stage3_result,
        "metadata": metadata,
    }


@app.post("/api/conversations/{conversation_id}/message/stream")
async def send_message_stream(conversation_id: str, request: SendMessageRequest):
    """
    Send a message and stream the 3-stage council process.
    Returns Server-Sent Events as each stage completes.
    """
    # Check if conversation exists
    conversation = storage.get_conversation(conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    # Check if this is the first message
    is_first_message = len(conversation["messages"]) == 0

    async def event_generator():
        try:
            # Add user message
            storage.add_user_message(conversation_id, request.content)

            # Start title generation in parallel (don't await yet)
            title_task = None
            if is_first_message:
                title_task = asyncio.create_task(generate_conversation_title(request.content))

            # Stage 1: Collect responses
            yield f"data: {json.dumps({'type': 'stage1_start'})}\n\n"
            stage1_results = await stage1_collect_responses(request.content, request.council_models)
            yield f"data: {json.dumps({'type': 'stage1_complete', 'data': stage1_results})}\n\n"

            # Stage 2: Collect rankings
            yield f"data: {json.dumps({'type': 'stage2_start'})}\n\n"
            stage2_results, label_to_model = await stage2_collect_rankings(
                request.content, stage1_results
            )
            aggregator = get_aggregator(AggregationMethod.PL_RANKING, label_to_model)
            ranking_results = aggregator.get_ranking(stage2_results)
            aggregate_rankings = [r.to_dict() for r in ranking_results]
            yield f"data: {json.dumps({'type': 'stage2_complete', 'data': stage2_results, 'metadata': {'label_to_model': label_to_model, 'aggregate_rankings': aggregate_rankings}})}\n\n"

            # Stage 3: Synthesize final answer
            yield f"data: {json.dumps({'type': 'stage3_start'})}\n\n"
            stage3_result = await stage3_synthesize_final(
                request.content,
                stage1_results,
                stage2_results,
                request.chair_model,
                aggregate_rankings,
            )
            yield f"data: {json.dumps({'type': 'stage3_complete', 'data': stage3_result})}\n\n"

            # Wait for title generation if it was started
            if title_task:
                title = await title_task
                storage.update_conversation_title(conversation_id, title)
                yield f"data: {json.dumps({'type': 'title_complete', 'data': {'title': title}})}\n\n"

            # Save complete assistant message
            storage.add_assistant_message(
                conversation_id, stage1_results, stage2_results, stage3_result
            )

            # Send completion event
            yield f"data: {json.dumps({'type': 'complete'})}\n\n"

        except Exception as e:
            # Send error event
            yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        },
    )


@app.post("/api/conversations/{conversation_id}/add-council-member")
async def add_council_member(conversation_id: str, request: AddCouncilMemberRequest):
    """
    Add a new council member's response to the most recent message.
    Only queries the new model with the original user query.
    Does not re-trigger stage2 or stage3.
    """
    # Get the conversation
    conversation = storage.get_conversation(conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    # Find the most recent user message and assistant response
    messages = conversation["messages"]
    if len(messages) < 2:
        raise HTTPException(
            status_code=400, detail="Need at least one user message and assistant response"
        )

    # Find the last user message
    user_messages = [msg for msg in messages if msg["role"] == "user"]
    if not user_messages:
        raise HTTPException(status_code=400, detail="No user messages found")

    last_user_message = user_messages[-1]["content"]

    # Query the new model
    response = await query_model(request.model, [{"role": "user", "content": last_user_message}])

    if response is None:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to query model {request.model}. The model may not be available on OpenRouter or the API key is invalid. Check backend logs for details.",
        )

    # Create the new stage1 response object (matching stage1 format)
    new_response = {"model": request.model, "response": response.get("content", "")}

    # Update the conversation storage to include the new response
    # Find the last assistant message and append to its stage1
    assistant_messages = [i for i, msg in enumerate(messages) if msg["role"] == "assistant"]
    if assistant_messages:
        last_assistant_idx = assistant_messages[-1]
        last_assistant_msg = messages[last_assistant_idx]

        # Append to stage1
        updated_stage1 = last_assistant_msg.get("stage1", []) + [new_response]

        # Update the message in storage
        storage.update_assistant_stage1(conversation_id, last_assistant_idx, updated_stage1)

    # Return the new response (frontend will handle appending to state)
    return {"response": new_response}


class CalculateSimilaritiesRequest(BaseModel):
    """Request to calculate similarities with optional normalization."""

    normalize: bool = True


@app.post("/api/conversations/{conversation_id}/add-human-response")
async def add_human_response(conversation_id: str, request: AddHumanResponseRequest):
    """
    Add a human response to the most recent message.
    Creates a response with model="human" and the user's content.
    Does not re-trigger stage2 or stage3.
    """
    # Get the conversation
    conversation = storage.get_conversation(conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    # Find the most recent user message and assistant response
    messages = conversation["messages"]
    if len(messages) < 2:
        raise HTTPException(
            status_code=400, detail="Need at least one user message and assistant response"
        )

    # Validate that content is not empty
    if not request.content or not request.content.strip():
        raise HTTPException(status_code=400, detail="Human response content cannot be empty")

    # Create the new stage1 response object (matching stage1 format)
    new_response = {"model": "human", "response": request.content}

    # Update the conversation storage to include the new response
    # Find the last assistant message and append to its stage1
    assistant_messages = [i for i, msg in enumerate(messages) if msg["role"] == "assistant"]
    if assistant_messages:
        last_assistant_idx = assistant_messages[-1]
        last_assistant_msg = messages[last_assistant_idx]

        # Append to stage1
        updated_stage1 = last_assistant_msg.get("stage1", []) + [new_response]

        # Update the message in storage
        storage.update_assistant_stage1(conversation_id, last_assistant_idx, updated_stage1)

    # Return the new response (frontend will handle appending to state)
    return {"response": new_response}


@app.post("/api/conversations/{conversation_id}/remove-response")
async def remove_response(conversation_id: str, request: RemoveResponseRequest):
    """
    Remove a response from stage1 of the most recent message.
    Removes the first response matching the specified model.
    """
    # Get the conversation
    conversation = storage.get_conversation(conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    # Find the most recent assistant message
    messages = conversation["messages"]
    assistant_messages = [i for i, msg in enumerate(messages) if msg["role"] == "assistant"]

    if not assistant_messages:
        raise HTTPException(status_code=400, detail="No assistant messages found")

    last_assistant_idx = assistant_messages[-1]
    last_assistant_msg = messages[last_assistant_idx]

    # Get current stage1 responses
    current_stage1 = last_assistant_msg.get("stage1", [])

    # Find and remove the response with the matching model
    updated_stage1 = [r for r in current_stage1 if r.get("model") != request.model]

    # Check if any response was removed
    if len(updated_stage1) == len(current_stage1):
        raise HTTPException(status_code=404, detail=f"No response found for model {request.model}")

    # Update the message in storage
    storage.update_assistant_stage1(conversation_id, last_assistant_idx, updated_stage1)

    # Return success
    return {"success": True, "removed_model": request.model, "remaining_count": len(updated_stage1)}


@app.post("/api/conversations/{conversation_id}/calculate-similarities")
async def calculate_similarities(conversation_id: str, request: CalculateSimilaritiesRequest):
    """
    Calculate pairwise cosine similarities between stage1 responses.
    Uses fastembed to generate embeddings and compute similarities.

    Args:
        normalize: If True, apply projection normalization to embeddings (default: True)
    """
    # Get the conversation
    conversation = storage.get_conversation(conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    # Find the most recent assistant message with stage1 results
    assistant_messages = [msg for msg in conversation["messages"] if msg["role"] == "assistant"]
    if not assistant_messages:
        raise HTTPException(status_code=400, detail="No assistant messages found")

    last_message = assistant_messages[-1]
    stage1_results = last_message.get("stage1", [])

    if not stage1_results or len(stage1_results) < 2:
        raise HTTPException(
            status_code=400, detail="Need at least 2 responses to calculate similarities"
        )

    # Calculate similarities with optional normalization
    similarity_data = calculate_response_similarities(stage1_results, normalize=request.normalize)

    return similarity_data


@app.post("/api/conversations/{conversation_id}/calculate-pl-rankings")
async def calculate_pl_rankings(conversation_id: str):
    """
    Calculate Plackett-Luce rankings for the most recent assistant message.
    Reads stage2 results from the conversation and applies PL ranking.
    """
    # Get the conversation
    conversation = storage.get_conversation(conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    # Find the most recent assistant message with stage2 results
    assistant_messages = [msg for msg in conversation["messages"] if msg["role"] == "assistant"]
    if not assistant_messages:
        raise HTTPException(status_code=400, detail="No assistant messages found")

    last_message = assistant_messages[-1]
    stage2_results = last_message.get("stage2", [])

    if not stage2_results:
        raise HTTPException(status_code=400, detail="No stage2 results found in the last message")

    # Extract label_to_model mapping from stage2 results
    # We need to reconstruct this from the stage1 results
    # Get stage1 results to reconstruct the mapping
    stage1_results = last_message.get("stage1", [])
    if not stage1_results:
        raise HTTPException(status_code=400, detail="No stage1 results found")

    # Create label mapping (same logic as in stage2_collect_rankings)
    labels = ["A", "B", "C", "D", "E", "F", "G", "H", "I", "J", "K", "L", "M", "N", "O", "P"]
    label_to_model = {}
    for idx, response in enumerate(stage1_results):
        if idx < len(labels):
            label = f"Response {labels[idx]}"
            label_to_model[label] = response["model"]

    # Calculate PL rankings
    aggregator = get_aggregator(AggregationMethod.PL_RANKING, label_to_model)
    ranking_results = aggregator.get_ranking(stage2_results)

    # Convert to dicts for JSON serialization
    pl_rankings = [r.to_dict() for r in ranking_results]

    return {"pl_rankings": pl_rankings, "label_to_model": label_to_model}


@app.post("/api/conversations/{conversation_id}/run-stage1")
async def run_stage1(conversation_id: str, request: RunStageRequest):
    """
    Execute Stage 1 only and return results.
    Used for manual stage execution mode.
    """
    # Get the conversation
    conversation = storage.get_conversation(conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    # Check if this is the first message
    is_first_message = len(conversation["messages"]) == 0

    # If content is provided, add it as a user message
    if request.content:
        storage.add_user_message(conversation_id, request.content)
        user_message_content = request.content

        # If this is the first message, generate a title
        if is_first_message:
            title = await generate_conversation_title(request.content)
            storage.update_conversation_title(conversation_id, title)
    else:
        # Find the most recent user message
        user_messages = [msg for msg in conversation["messages"] if msg["role"] == "user"]
        if not user_messages:
            raise HTTPException(status_code=400, detail="No user messages found")
        user_message_content = user_messages[-1]["content"]

    # Run Stage 1
    stage1_results = await stage1_collect_responses(user_message_content, request.council_models)

    # Create an assistant message with only stage1
    conversation = storage.get_conversation(conversation_id)  # Refresh after add_user_message
    conversation["messages"].append(
        {"role": "assistant", "stage1": stage1_results, "stage2": None, "stage3": None}
    )
    storage.save_conversation(conversation)

    # Return stage1 results
    return {"stage1": stage1_results}


@app.post("/api/conversations/{conversation_id}/run-stage2")
async def run_stage2(conversation_id: str):
    """
    Execute Stage 2 using existing Stage 1 results.
    Used for manual stage execution mode.
    """
    # Get the conversation
    conversation = storage.get_conversation(conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    # Find the most recent assistant message with stage1 results
    assistant_messages = [
        (i, msg) for i, msg in enumerate(conversation["messages"]) if msg["role"] == "assistant"
    ]
    if not assistant_messages:
        raise HTTPException(status_code=400, detail="No assistant messages found")

    last_assistant_idx, last_assistant_msg = assistant_messages[-1]
    stage1_results = last_assistant_msg.get("stage1", [])

    if not stage1_results:
        raise HTTPException(status_code=400, detail="No stage1 results found in the last message")

    # Find the corresponding user message
    user_messages = [msg for msg in conversation["messages"] if msg["role"] == "user"]
    if not user_messages:
        raise HTTPException(status_code=400, detail="No user messages found")

    last_user_message = user_messages[-1]["content"]

    # Run Stage 2
    stage2_results, label_to_model = await stage2_collect_rankings(
        last_user_message, stage1_results
    )

    # Calculate aggregate rankings
    aggregator = get_aggregator(AggregationMethod.PL_RANKING, label_to_model)
    ranking_results = aggregator.get_ranking(stage2_results)
    aggregate_rankings = [r.to_dict() for r in ranking_results]

    # Update the assistant message with stage2
    storage.update_assistant_stage2(conversation_id, last_assistant_idx, stage2_results)

    # Return stage2 results with metadata
    return {
        "stage2": stage2_results,
        "metadata": {"label_to_model": label_to_model, "aggregate_rankings": aggregate_rankings},
    }


@app.post("/api/conversations/{conversation_id}/run-stage3")
async def run_stage3(conversation_id: str, request: RunStageRequest):
    """
    Execute Stage 3 using existing Stage 1 and 2 results.
    Used for manual stage execution mode.
    """
    # Get the conversation
    conversation = storage.get_conversation(conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    # Find the most recent assistant message with stage1 and stage2 results
    assistant_messages = [
        (i, msg) for i, msg in enumerate(conversation["messages"]) if msg["role"] == "assistant"
    ]
    if not assistant_messages:
        raise HTTPException(status_code=400, detail="No assistant messages found")

    last_assistant_idx, last_assistant_msg = assistant_messages[-1]
    stage1_results = last_assistant_msg.get("stage1", [])
    stage2_results = last_assistant_msg.get("stage2", [])

    if not stage1_results or not stage2_results:
        raise HTTPException(
            status_code=400, detail="Missing stage1 or stage2 results in the last message"
        )

    # Find the corresponding user message
    user_messages = [msg for msg in conversation["messages"] if msg["role"] == "user"]
    if not user_messages:
        raise HTTPException(status_code=400, detail="No user messages found")

    last_user_message = user_messages[-1]["content"]

    # Recalculate aggregate rankings for stage3
    # Reconstruct label_to_model mapping
    labels = ["A", "B", "C", "D", "E", "F", "G", "H", "I", "J", "K", "L", "M", "N", "O", "P"]
    label_to_model = {}
    for idx, response in enumerate(stage1_results):
        if idx < len(labels):
            label = f"Response {labels[idx]}"
            label_to_model[label] = response["model"]

    aggregator = get_aggregator(AggregationMethod.PL_RANKING, label_to_model)
    ranking_results = aggregator.get_ranking(stage2_results)
    aggregate_rankings = [r.to_dict() for r in ranking_results]

    # Run Stage 3
    stage3_result = await stage3_synthesize_final(
        last_user_message, stage1_results, stage2_results, request.chair_model, aggregate_rankings
    )

    # Update the assistant message with stage3
    storage.update_assistant_stage3(conversation_id, last_assistant_idx, stage3_result)

    # Return stage3 results
    return {"stage3": stage3_result}


@app.post("/api/conversations/{conversation_id}/submit-human-ranking")
async def submit_human_ranking(conversation_id: str, ranking_input: HumanRankingInput):
    """
    Submit human ranking for Stage 2.

    Accepts:
    - Full ranking: ["Response A", "Response B", "Response C"]
    - Pairwise comparisons: [{"better": "Response A", "worse": "Response B"}]
    - Optional rationale for the ranking

    The human ranking will be added to stage2 results and PL rankings will be recalculated.
    """
    # Get the conversation
    conversation = storage.get_conversation(conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    # Find the most recent assistant message with stage2 results
    assistant_messages = [
        (i, msg) for i, msg in enumerate(conversation["messages"]) if msg["role"] == "assistant"
    ]
    if not assistant_messages:
        raise HTTPException(status_code=400, detail="No assistant messages found")

    last_assistant_idx, last_assistant_msg = assistant_messages[-1]
    stage1_results = last_assistant_msg.get("stage1", [])
    stage2_results = last_assistant_msg.get("stage2", [])

    if not stage1_results:
        raise HTTPException(
            status_code=400, detail="No stage1 results found. Cannot rank without responses."
        )

    # Validate ranking type
    if ranking_input.ranking_type not in ["full_ranking", "pairwise_comparisons"]:
        raise HTTPException(
            status_code=400, detail="ranking_type must be 'full_ranking' or 'pairwise_comparisons'"
        )

    # Validate that at least one ranking is provided
    if ranking_input.ranking_type == "full_ranking" and not ranking_input.full_ranking:
        raise HTTPException(
            status_code=400,
            detail="full_ranking must be provided when ranking_type is 'full_ranking'",
        )

    if (
        ranking_input.ranking_type == "pairwise_comparisons"
        and not ranking_input.pairwise_comparisons
    ):
        raise HTTPException(
            status_code=400,
            detail="pairwise_comparisons must be provided when ranking_type is 'pairwise_comparisons'",
        )

    # Get available response labels from stage1
    labels = ["A", "B", "C", "D", "E", "F", "G", "H", "I", "J", "K", "L", "M", "N", "O", "P"]
    available_labels = [f"Response {labels[i]}" for i in range(len(stage1_results))]

    # Validate response labels
    if ranking_input.ranking_type == "full_ranking":
        for label in ranking_input.full_ranking:
            if label not in available_labels:
                raise HTTPException(
                    status_code=400,
                    detail=f"Invalid response label: {label}. Available: {available_labels}",
                )
    else:
        for comparison in ranking_input.pairwise_comparisons:
            if comparison.better not in available_labels:
                raise HTTPException(
                    status_code=400,
                    detail=f"Invalid response label: {comparison.better}. Available: {available_labels}",
                )
            if comparison.worse not in available_labels:
                raise HTTPException(
                    status_code=400,
                    detail=f"Invalid response label: {comparison.worse}. Available: {available_labels}",
                )

    # Build the human ranking entry
    # Format the ranking text in a similar way to model rankings
    if ranking_input.ranking_type == "full_ranking":
        ranking_text_lines = []
        if ranking_input.rationale:
            ranking_text_lines.append(ranking_input.rationale)
            ranking_text_lines.append("")
        ranking_text_lines.append("FINAL RANKING:")
        for i, label in enumerate(ranking_input.full_ranking, 1):
            ranking_text_lines.append(f"{i}. {label}")
        ranking_text = "\n".join(ranking_text_lines)
        parsed_ranking = ranking_input.full_ranking
    else:
        # For pairwise comparisons, we need to build a consistent ranking
        # Import the helper function from stage2.py
        from .council.stage2 import convert_pairwise_to_ranking

        parsed_ranking = convert_pairwise_to_ranking(
            ranking_input.pairwise_comparisons, available_labels
        )

        ranking_text_lines = []
        if ranking_input.rationale:
            ranking_text_lines.append(ranking_input.rationale)
            ranking_text_lines.append("")
        ranking_text_lines.append("Pairwise Comparisons:")
        for comparison in ranking_input.pairwise_comparisons:
            ranking_text_lines.append(f"- {comparison.better} > {comparison.worse}")
        ranking_text_lines.append("")
        ranking_text_lines.append("FINAL RANKING:")
        for i, label in enumerate(parsed_ranking, 1):
            ranking_text_lines.append(f"{i}. {label}")
        ranking_text = "\n".join(ranking_text_lines)

    # Create human ranking entry
    human_ranking = {
        "model": "human",
        "ranking": ranking_text,
        "parsed_ranking": parsed_ranking,
        "is_human": True,
    }

    # Add rationale separately if provided
    if ranking_input.rationale:
        human_ranking["rationale"] = ranking_input.rationale

    # Remove existing human ranking if present
    if stage2_results is None:
        stage2_results = []
    else:
        stage2_results = [r for r in stage2_results if not r.get("is_human", False)]

    # Add human ranking
    stage2_results.append(human_ranking)

    # Update storage
    storage.update_assistant_stage2(conversation_id, last_assistant_idx, stage2_results)

    # Recalculate PL rankings
    # Reconstruct label_to_model mapping
    label_to_model = {}
    for idx, response in enumerate(stage1_results):
        if idx < len(labels):
            label = f"Response {labels[idx]}"
            label_to_model[label] = response["model"]

    aggregator = get_aggregator(AggregationMethod.PL_RANKING, label_to_model)
    ranking_results = aggregator.get_ranking(stage2_results)
    aggregate_rankings = [r.to_dict() for r in ranking_results]

    # Return updated stage2 results with metadata
    return {
        "stage2": stage2_results,
        "metadata": {"label_to_model": label_to_model, "aggregate_rankings": aggregate_rankings},
    }


@app.delete("/api/conversations/{conversation_id}/delete-human-ranking")
async def delete_human_ranking(conversation_id: str):
    """
    Delete human ranking from Stage 2.

    Removes the human ranking entry from stage2_results and recalculates PL rankings.
    """
    conversation = storage.get_conversation(conversation_id)
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")

    # Find the last assistant message with stage2 results
    messages = conversation.get("messages", [])
    assistant_messages = [msg for msg in messages if msg["role"] == "assistant"]
    if not assistant_messages:
        raise HTTPException(status_code=404, detail="No assistant messages found")

    last_assistant_idx = len(messages) - 1 - list(reversed(messages)).index(assistant_messages[-1])
    last_assistant_msg = assistant_messages[-1]

    stage1_results = last_assistant_msg.get("stage1", [])
    stage2_results = last_assistant_msg.get("stage2", [])

    if not stage1_results or not stage2_results:
        raise HTTPException(status_code=400, detail="Missing stage1 or stage2 results")

    # Check if human ranking exists
    has_human_ranking = any(r.get("is_human", False) for r in stage2_results)
    if not has_human_ranking:
        raise HTTPException(status_code=404, detail="No human ranking found to delete")

    # Remove human ranking
    stage2_results = [r for r in stage2_results if not r.get("is_human", False)]

    # Update storage
    storage.update_assistant_stage2(conversation_id, last_assistant_idx, stage2_results)

    # Recalculate PL rankings
    labels = ["A", "B", "C", "D", "E", "F", "G", "H", "I", "J", "K", "L", "M", "N", "O", "P"]
    label_to_model = {}
    for idx, response in enumerate(stage1_results):
        if idx < len(labels):
            label = f"Response {labels[idx]}"
            label_to_model[label] = response["model"]

    aggregator = get_aggregator(AggregationMethod.PL_RANKING, label_to_model)
    ranking_results = aggregator.get_ranking(stage2_results)
    aggregate_rankings = [r.to_dict() for r in ranking_results]

    # Return updated stage2 results with metadata
    return {
        "stage2": stage2_results,
        "metadata": {"label_to_model": label_to_model, "aggregate_rankings": aggregate_rankings},
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8001)
