"""Stage 3: chair synthesizes final response."""

from typing import Any

from ..config import CHAIR_MODEL
from ..openrouter import query_model


async def stage3_synthesize_final(
    user_query: str,
    stage1_results: list[dict[str, Any]],
    stage2_results: list[dict[str, Any]],
    chair_model: str | None = None,
    aggregate_rankings: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """
    Stage 3: chair synthesizes final response.

    Args:
        user_query: The original user query
        stage1_results: Individual model responses from Stage 1
        stage2_results: Rankings from Stage 2
        chair_model: Optional chair model ID (defaults to CHAIR_MODEL from config)
        aggregate_rankings: Plackett-Luce aggregate rankings with scores

    Returns:
        dict with 'model' and 'response' keys
    """
    chair = chair_model if chair_model is not None else CHAIR_MODEL

    # Build weighted ranking section if available
    weighted_ranking_text = ""
    if aggregate_rankings:
        weighted_parts = [
            "## AGGREGATE WEIGHTED RANKING (Plackett-Luce Scores)",
            "The council has collectively ranked the responses. You MUST weight your synthesis by these scores:",
            "",
        ]

        for idx, item in enumerate(aggregate_rankings, 1):
            score = item.get("score", 0.0)
            label = item.get("label", "Unknown")
            model = item.get("model", "Unknown")
            percentage = score * 100

            # Add score bar visualization
            bar_width = 20
            filled = int(score * bar_width)
            bar = "█" * filled + "░" * (bar_width - filled)

            weighted_parts.append(
                f"{idx}. {label} ({model})\n" f"   Score: {score:.3f} [{bar}] ({percentage:.1f}%)"
            )

        weighted_ranking_text = "\n".join(weighted_parts)

    # Build comprehensive context for chair
    stage1_text = "\n\n".join(
        [f"Model: {result['model']}\nResponse: {result['response']}" for result in stage1_results]
    )

    # Format stage2 results, highlighting human rankings
    stage2_parts = []
    human_ranking_found = False
    for result in stage2_results:
        if result.get("is_human", False):
            human_ranking_found = True
            stage2_parts.append(f"Human User ('You'):\n{result['ranking']}")
            if result.get("rationale"):
                stage2_parts.append(f"Rationale: {result['rationale']}")
        else:
            stage2_parts.append(f"Model: {result['model']}\nRanking: {result['ranking']}")

    stage2_text = "\n\n".join(stage2_parts)

    # Build chair prompt with weighted synthesis instructions
    chair_prompt = f"""You are the Chair of an LLM Council Ranking Members. Multiple AI models and potentially the user have provided responses to a user's question, and then ranked each other's responses.

Original Question: {user_query}

{weighted_ranking_text}

CRITICAL INSTRUCTION: You MUST use the Aggregate Weighted Ranking scores above to guide your synthesis.
The scores represent the collective judgment of the council (including human input if provided).

When synthesizing your answer:
1. Give PRIMARY weight to higher-scored responses - they should form the core of your answer
2. Use proportional influence: a response with 30% score should contribute roughly 3x more than one with 10%
3. Don't just copy the top response - synthesize insights from multiple responses weighted by their scores
4. Lower-scored responses can still contribute good ideas, but should have less influence
5. If scores are close (within 5%), treat those responses as roughly equal in weight{' - Pay special attention to the human user ranking and rationale if provided' if human_ranking_found else ''}

## Original Responses (for reference):
{stage1_text}

## Stage 2 Individual Rankings (for transparency):
{stage2_text}

Your task as chair is to synthesize all of this information into a single, comprehensive, accurate answer to the user's original question, following the weighted ranking scores as your primary guide.

Provide a clear, well-reasoned final answer that represents the council's collective wisdom:"""

    messages = [{"role": "user", "content": chair_prompt}]

    # Query the chair model
    response = await query_model(chair, messages)

    if response is None:
        # Fallback if chair fails
        return {"model": chair, "response": "Error: Unable to generate final synthesis."}

    return {"model": chair, "response": response.get("content", "")}
