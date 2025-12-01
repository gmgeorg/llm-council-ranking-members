"""Unit tests for ranking aggregation strategies."""

import pytest

from backend.council.aggregation import AvgRanking, RankingAggregator
from backend.tests.test_data import (
    EXPECTED_AVG_RANKING,
    LABEL_TO_MODEL,
    LABEL_TO_MODEL_TIES,
    STAGE2_RESULTS_SIMPLE,
    STAGE2_RESULTS_WITH_TIES,
)


class TestAvgRanking:
    """Test suite for the AvgRanking aggregation strategy."""

    def test_simple_ranking(self):
        """Test basic average ranking with clear winner."""
        aggregator = AvgRanking(LABEL_TO_MODEL)
        result = aggregator.get_ranking(STAGE2_RESULTS_SIMPLE)

        # Check that we got 4 results
        assert len(result) == 4

        # Check that results are sorted by rank (ascending)
        for i in range(len(result) - 1):
            assert result[i].rank <= result[i + 1].rank

        # Check specific expected values
        assert result[0].model == EXPECTED_AVG_RANKING[0]["model"]
        assert result[0].average_rank == EXPECTED_AVG_RANKING[0]["average_rank"]
        assert result[0].rankings_count == EXPECTED_AVG_RANKING[0]["rankings_count"]

        # Verify all expected models are present
        result_models = {r.model for r in result}
        expected_models = {e["model"] for e in EXPECTED_AVG_RANKING}
        assert result_models == expected_models

    def test_ranking_with_ties(self):
        """Test average ranking when models have tied average positions."""
        aggregator = AvgRanking(LABEL_TO_MODEL_TIES)
        result = aggregator.get_ranking(STAGE2_RESULTS_WITH_TIES)

        # Check that we got 3 results
        assert len(result) == 3

        # Check that the two tied models both have average_rank of 1.5
        tied_models = [r for r in result if r.average_rank == 1.5]
        assert len(tied_models) == 2

        # Check that last place has average_rank of 3.0
        last_place = [r for r in result if r.average_rank == 3.0]
        assert len(last_place) == 1
        assert last_place[0].model == "google/gemini-pro"

    def test_all_fields_present(self):
        """Test that all expected fields are present in results."""
        aggregator = AvgRanking(LABEL_TO_MODEL)
        result = aggregator.get_ranking(STAGE2_RESULTS_SIMPLE)

        for item in result:
            assert hasattr(item, "model")
            assert hasattr(item, "average_rank")
            assert hasattr(item, "rankings_count")
            assert hasattr(item, "rank")
            assert isinstance(item.model, str)
            assert isinstance(item.average_rank, int | float)
            assert isinstance(item.rankings_count, int)

    def test_rankings_count_accuracy(self):
        """Test that rankings_count accurately reflects number of votes."""
        aggregator = AvgRanking(LABEL_TO_MODEL)
        result = aggregator.get_ranking(STAGE2_RESULTS_SIMPLE)

        # All models should have been ranked by all 3 evaluators
        for item in result:
            assert item.rankings_count == 3

    def test_inheritance(self):
        """Test that AvgRanking properly inherits from RankingAggregator."""
        assert issubclass(AvgRanking, RankingAggregator)

    def test_label_to_model_in_init(self):
        """Test that label_to_model is properly stored in __init__."""
        aggregator = AvgRanking(LABEL_TO_MODEL)
        assert aggregator.label_to_model == LABEL_TO_MODEL


class TestEdgeCases:
    """Test edge cases and error handling."""

    def test_empty_results(self):
        """Test behavior with empty stage2 results."""
        aggregator = AvgRanking(LABEL_TO_MODEL)
        result = aggregator.get_ranking([])

        # Should return empty list
        assert result == []

    def test_partial_rankings(self):
        """Test when not all models rank all responses."""
        partial_results = [
            {
                "model": "model1",
                "ranking": """FINAL RANKING:
1. Response A
2. Response B""",
                "parsed_ranking": ["Response A", "Response B"],
            }
        ]

        label_to_model_partial = {
            "Response A": "openai/gpt-4",
            "Response B": "anthropic/claude-3-5-sonnet",
            "Response C": "google/gemini-pro",
        }

        aggregator = AvgRanking(label_to_model_partial)
        result = aggregator.get_ranking(partial_results)

        # Only A and B should appear in results (C was never ranked)
        assert len(result) == 2
        result_models = {r.model for r in result}
        assert result_models == {"openai/gpt-4", "anthropic/claude-3-5-sonnet"}


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
