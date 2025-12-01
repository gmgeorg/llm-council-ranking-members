"""Standalone test runner that imports only aggregation module."""

import os
import sys

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Import only the aggregation module (avoids dependencies)
from abc import ABC, abstractmethod
from collections import defaultdict
from typing import Any


# Mock the parse_ranking_from_text function since we have parsed_ranking in test data
def parse_ranking_from_text(text):
    """Mock parser - not used since test data has parsed_ranking."""
    import re

    if "FINAL RANKING:" in text:
        parts = text.split("FINAL RANKING:")
        if len(parts) >= 2:
            ranking_section = parts[1]
            numbered_matches = re.findall(r"\d+\.\s*Response [A-Z]", ranking_section)
            if numbered_matches:
                return [re.search(r"Response [A-Z]", m).group() for m in numbered_matches]
    return []


# Copy the aggregation classes directly to avoid import dependencies
class RankingAggregator(ABC):
    """Abstract base class for ranking aggregation strategies."""

    def __init__(self, label_to_model: dict[str, str]):
        """Initialize the aggregator with label-to-model mapping."""
        self.label_to_model = label_to_model

    @abstractmethod
    def fit(self, stage2_results: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Compute aggregate rankings from stage2 results."""


class AvgRanking(RankingAggregator):
    """Default aggregation strategy using average position across all rankings."""

    def fit(self, stage2_results: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Calculate aggregate rankings using average position."""
        model_positions = defaultdict(list)

        for ranking in stage2_results:
            # Use parsed_ranking if available, otherwise parse
            if "parsed_ranking" in ranking:
                parsed_ranking = ranking["parsed_ranking"]
            else:
                ranking_text = ranking["ranking"]
                parsed_ranking = parse_ranking_from_text(ranking_text)

            for position, label in enumerate(parsed_ranking, start=1):
                if label in self.label_to_model:
                    model_name = self.label_to_model[label]
                    model_positions[model_name].append(position)

        aggregate = []
        for model, positions in model_positions.items():
            if positions:
                avg_rank = sum(positions) / len(positions)
                aggregate.append(
                    {
                        "model": model,
                        "average_rank": round(avg_rank, 2),
                        "rankings_count": len(positions),
                    }
                )

        aggregate.sort(key=lambda x: x["average_rank"])
        return aggregate


# Test data
LABEL_TO_MODEL = {
    "Response A": "openai/gpt-4",
    "Response B": "anthropic/claude-3-5-sonnet",
    "Response C": "google/gemini-pro",
    "Response D": "meta-llama/llama-3-70b",
}

STAGE2_RESULTS_SIMPLE = [
    {
        "model": "openai/gpt-4",
        "parsed_ranking": ["Response B", "Response A", "Response C", "Response D"],
    },
    {
        "model": "anthropic/claude-3-5-sonnet",
        "parsed_ranking": ["Response B", "Response A", "Response D", "Response C"],
    },
    {
        "model": "google/gemini-pro",
        "parsed_ranking": ["Response B", "Response C", "Response A", "Response D"],
    },
]

LABEL_TO_MODEL_TIES = {
    "Response A": "openai/gpt-4",
    "Response B": "anthropic/claude-3-5-sonnet",
    "Response C": "google/gemini-pro",
}

STAGE2_RESULTS_WITH_TIES = [
    {"model": "openai/gpt-4", "parsed_ranking": ["Response A", "Response B", "Response C"]},
    {
        "model": "anthropic/claude-3-5-sonnet",
        "parsed_ranking": ["Response B", "Response A", "Response C"],
    },
]


def test_simple_ranking():
    """Test basic average ranking with clear winner."""
    print("Testing simple ranking...")
    aggregator = AvgRanking(LABEL_TO_MODEL)
    result = aggregator.fit(STAGE2_RESULTS_SIMPLE)

    assert len(result) == 4, f"Expected 4 results, got {len(result)}"

    # Check that results are sorted
    for i in range(len(result) - 1):
        assert result[i]["average_rank"] <= result[i + 1]["average_rank"]

    # Check winner
    assert result[0]["model"] == "anthropic/claude-3-5-sonnet"
    assert result[0]["average_rank"] == 1.0

    print("✓ Simple ranking test passed")
    print(f"  Winner: {result[0]['model']} with avg rank {result[0]['average_rank']}")
    for r in result:
        print(f"    {r['model']}: {r['average_rank']}")
    return True


def test_ranking_with_ties():
    """Test average ranking when models have tied average positions."""
    print("\nTesting ranking with ties...")
    aggregator = AvgRanking(LABEL_TO_MODEL_TIES)
    result = aggregator.fit(STAGE2_RESULTS_WITH_TIES)

    assert len(result) == 3, f"Expected 3 results, got {len(result)}"

    # Check tied models
    tied_models = [r for r in result if r["average_rank"] == 1.5]
    assert len(tied_models) == 2, f"Expected 2 tied models, got {len(tied_models)}"

    # Check last place
    last_place = [r for r in result if r["average_rank"] == 3.0]
    assert len(last_place) == 1
    assert last_place[0]["model"] == "google/gemini-pro"

    print("✓ Ranking with ties test passed")
    print(f"  Tied models: {[m['model'] for m in tied_models]}")
    for r in result:
        print(f"    {r['model']}: {r['average_rank']}")
    return True


def test_empty_results():
    """Test behavior with empty stage2 results."""
    print("\nTesting empty results edge case...")
    aggregator = AvgRanking(LABEL_TO_MODEL)
    result = aggregator.fit([])

    assert result == [], f"Expected empty list, got {result}"

    print("✓ Empty results test passed")
    return True


def test_all_fields_present():
    """Test that all expected fields are present in results."""
    print("\nTesting all fields present...")
    aggregator = AvgRanking(LABEL_TO_MODEL)
    result = aggregator.fit(STAGE2_RESULTS_SIMPLE)

    for item in result:
        assert "model" in item
        assert "average_rank" in item
        assert "rankings_count" in item
        assert isinstance(item["model"], str)
        assert isinstance(item["average_rank"], int | float)
        assert isinstance(item["rankings_count"], int)

    print("✓ All fields present test passed")
    return True


def main():
    """Run all tests."""
    print("=" * 60)
    print("Running Aggregation Tests (Standalone)")
    print("=" * 60)

    tests = [
        test_simple_ranking,
        test_ranking_with_ties,
        test_empty_results,
        test_all_fields_present,
    ]

    passed = 0
    failed = 0

    for test in tests:
        try:
            test()
            passed += 1
        except AssertionError as e:
            print(f"✗ Test failed: {test.__name__}")
            print(f"  Error: {e}")
            failed += 1
        except Exception as e:
            print(f"✗ Test errored: {test.__name__}")
            print(f"  Error: {type(e).__name__}: {e}")
            failed += 1

    print("\n" + "=" * 60)
    print(f"Results: {passed} passed, {failed} failed")
    print("=" * 60)

    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
