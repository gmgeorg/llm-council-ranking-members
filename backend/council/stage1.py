"""Stage 1: Collect individual responses from all council models."""

from typing import Any

from ..config import COUNCIL_MODELS
from ..openrouter import query_models_parallel


async def stage1_collect_responses(
    user_query: str, council_models: list[str] | None = None
) -> list[dict[str, Any]]:
    """
    Stage 1: Collect individual responses from all council models.

    Args:
        user_query: The user's question
        council_models: Optional list of model IDs to use (defaults to COUNCIL_MODELS from config)

    Returns:
        list of dicts with 'model' and 'response' keys
    """
    models = council_models if council_models is not None else COUNCIL_MODELS
    messages = [{"role": "user", "content": user_query}]

    # Query all models in parallel
    responses = await query_models_parallel(models, messages)

    # Format results
    stage1_results = []
    for model, response in responses.items():
        if response is not None:  # Only include successful responses
            stage1_results.append({"model": model, "response": response.get("content", "")})

    return stage1_results
