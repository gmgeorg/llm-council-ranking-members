"""
Council package for LLM deliberation system.

This package provides a modular 3-stage council system:
- Stage 1: Collect individual responses
- Stage 2: Collect peer rankings (anonymized)
- Stage 3: chair synthesizes final answer

The aggregation logic is separate and can be swapped for alternative strategies.
"""

# Import run_full_council from the facade module
from typing import Any

from .aggregation import (
    AggregationMethod,
    AvgRanking,
    PlackettLuceRanking,
    RankingAggregator,
    RankingResult,
    get_aggregator,
)
from .stage1 import stage1_collect_responses
from .stage2 import stage2_collect_rankings
from .stage3 import stage3_synthesize_final
from .utils import generate_conversation_title, parse_ranking_from_text


async def run_full_council(
    user_query: str,
    aggregation_method: "AggregationMethod" = None,
    council_models: list[str] | None = None,
    chair_model: str | None = None,
) -> tuple[list, list, dict, dict]:
    """
    Run the complete 3-stage council process.

    Args:
        user_query: The user's question
        aggregation_method: The ranking aggregation method to use (default: PL_RANKING)
        council_models: Optional list of model IDs for council members
        chair_model: Optional chair model ID

    Returns:
        Tuple of (stage1_results, stage2_results, stage3_result, metadata)
    """
    if aggregation_method is None:
        aggregation_method = AggregationMethod.PL_RANKING

    # Stage 1: Collect individual responses
    stage1_results = await stage1_collect_responses(user_query, council_models)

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
        user_query, stage1_results, stage2_results, chair_model, aggregate_rankings
    )

    # Prepare metadata
    metadata = {"label_to_model": label_to_model, "aggregate_rankings": aggregate_rankings}

    return stage1_results, stage2_results, stage3_result, metadata


__all__ = [
    "stage1_collect_responses",
    "stage2_collect_rankings",
    "stage3_synthesize_final",
    "parse_ranking_from_text",
    "generate_conversation_title",
    "RankingAggregator",
    "RankingResult",
    "AvgRanking",
    "PlackettLuceRanking",
    "AggregationMethod",
    "get_aggregator",
    "run_full_council",
]
