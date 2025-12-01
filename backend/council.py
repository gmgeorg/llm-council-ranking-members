"""3-stage LLM Council Ranking Members orchestration.

This module now serves as a facade for the modularized council package.
All functionality has been moved to backend/council/ submodules for better organization.
"""

# Import all functions from the council package
from .council import (
    generate_conversation_title,
    parse_ranking_from_text,
    stage1_collect_responses,
    stage2_collect_rankings,
    stage3_synthesize_final,
)
from .council.aggregation import AggregationMethod, get_aggregator

# Re-export for backward compatibility
__all__ = [
    "stage1_collect_responses",
    "stage2_collect_rankings",
    "stage3_synthesize_final",
    "parse_ranking_from_text",
    "generate_conversation_title",
    "run_full_council",
]


async def run_full_council(
    user_query: str, aggregation_method: AggregationMethod = AggregationMethod.PL_RANKING
) -> tuple[list, list, dict, dict]:
    """
    Run the complete 3-stage council process.

    Args:
        user_query: The user's question
        aggregation_method: The ranking aggregation method to use (default: PL_RANKING)

    Returns:
        Tuple of (stage1_results, stage2_results, stage3_result, metadata)
    """
    # Stage 1: Collect individual responses
    stage1_results = await stage1_collect_responses(user_query)

    # If no models responded successfully, return error
    if not stage1_results:
        return (
            [],
            [],
            {"model": "error", "response": "All models failed to respond. Please try again."},
            {},
        )

    # Stage 2: Collect rankings
    stage2_results, label_to_model = await stage2_collect_rankings(user_query, stage1_results)

    # Calculate aggregate rankings using the selected aggregation method
    aggregator = get_aggregator(aggregation_method, label_to_model)
    ranking_results = aggregator.get_ranking(stage2_results)

    # Convert to dicts for JSON serialization
    aggregate_rankings = [r.to_dict() for r in ranking_results]

    # Stage 3: Synthesize final answer
    stage3_result = await stage3_synthesize_final(
        user_query,
        stage1_results,
        stage2_results,
        None,  # chair_model (uses default)
        aggregate_rankings,
    )

    # Prepare metadata
    metadata = {"label_to_model": label_to_model, "aggregate_rankings": aggregate_rankings}

    return stage1_results, stage2_results, stage3_result, metadata
