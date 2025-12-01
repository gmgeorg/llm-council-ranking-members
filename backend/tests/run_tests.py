"""Simple test runner that doesn't require pytest."""

import sys

from backend.council.aggregation import AvgRanking, calculate_aggregate_rankings
from backend.tests.test_data import (
    EXPECTED_AVG_RANKING,
    LABEL_TO_MODEL,
    LABEL_TO_MODEL_TIES,
    STAGE2_RESULTS_SIMPLE,
    STAGE2_RESULTS_WITH_TIES,
)


def test_simple_ranking():
    """Test basic average ranking with clear winner."""
    print("Testing simple ranking...")
    aggregator = AvgRanking(LABEL_TO_MODEL)
    result = aggregator.fit(STAGE2_RESULTS_SIMPLE)

    # Check that we got 4 results
    assert len(result) == 4, f"Expected 4 results, got {len(result)}"

    # Check that results are sorted by average_rank (ascending)
    for i in range(len(result) - 1):
        assert (
            result[i]["average_rank"] <= result[i + 1]["average_rank"]
        ), "Results not sorted by average_rank"

    # Check specific expected values
    assert (
        result[0]["model"] == EXPECTED_AVG_RANKING[0]["model"]
    ), f"Expected {EXPECTED_AVG_RANKING[0]['model']}, got {result[0]['model']}"
    assert (
        result[0]["average_rank"] == EXPECTED_AVG_RANKING[0]["average_rank"]
    ), f"Expected rank {EXPECTED_AVG_RANKING[0]['average_rank']}, got {result[0]['average_rank']}"

    print("✓ Simple ranking test passed")
    print(f"  Winner: {result[0]['model']} with avg rank {result[0]['average_rank']}")
    return True


def test_ranking_with_ties():
    """Test average ranking when models have tied average positions."""
    print("Testing ranking with ties...")
    aggregator = AvgRanking(LABEL_TO_MODEL_TIES)
    result = aggregator.fit(STAGE2_RESULTS_WITH_TIES)

    # Check that we got 3 results
    assert len(result) == 3, f"Expected 3 results, got {len(result)}"

    # Check that the two tied models both have average_rank of 1.5
    tied_models = [r for r in result if r["average_rank"] == 1.5]
    assert len(tied_models) == 2, f"Expected 2 tied models, got {len(tied_models)}"

    # Check that last place has average_rank of 3.0
    last_place = [r for r in result if r["average_rank"] == 3.0]
    assert len(last_place) == 1, "Expected 1 last place model"
    assert (
        last_place[0]["model"] == "google/gemini-pro"
    ), f"Expected gemini-pro in last, got {last_place[0]['model']}"

    print("✓ Ranking with ties test passed")
    print(f"  Tied models: {[m['model'] for m in tied_models]}")
    return True


def test_backward_compatibility():
    """Test backward compatibility of calculate_aggregate_rankings function."""
    print("Testing backward compatibility...")
    result = calculate_aggregate_rankings(STAGE2_RESULTS_SIMPLE, LABEL_TO_MODEL)

    # Should produce same results as using the class directly
    aggregator = AvgRanking(LABEL_TO_MODEL)
    expected = aggregator.fit(STAGE2_RESULTS_SIMPLE)

    assert len(result) == len(expected), "Function and class produce different lengths"

    for r, e in zip(result, expected, strict=False):
        assert r["model"] == e["model"], "Models don't match"
        assert r["average_rank"] == e["average_rank"], "Average ranks don't match"

    print("✓ Backward compatibility test passed")
    return True


def test_empty_results():
    """Test behavior with empty stage2 results."""
    print("Testing empty results edge case...")
    aggregator = AvgRanking(LABEL_TO_MODEL)
    result = aggregator.fit([])

    assert result == [], f"Expected empty list, got {result}"

    print("✓ Empty results test passed")
    return True


def test_all_fields_present():
    """Test that all expected fields are present in results."""
    print("Testing all fields present...")
    aggregator = AvgRanking(LABEL_TO_MODEL)
    result = aggregator.fit(STAGE2_RESULTS_SIMPLE)

    for item in result:
        assert "model" in item, "Missing 'model' field"
        assert "average_rank" in item, "Missing 'average_rank' field"
        assert "rankings_count" in item, "Missing 'rankings_count' field"
        assert isinstance(item["model"], str), "Model should be string"
        assert isinstance(item["average_rank"], int | float), "Average rank should be numeric"
        assert isinstance(item["rankings_count"], int), "Rankings count should be int"

    print("✓ All fields present test passed")
    return True


def main():
    """Run all tests."""
    print("=" * 60)
    print("Running Aggregation Tests")
    print("=" * 60)

    tests = [
        test_simple_ranking,
        test_ranking_with_ties,
        test_backward_compatibility,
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
            print(f"  Error: {e}")
            failed += 1
        print()

    print("=" * 60)
    print(f"Results: {passed} passed, {failed} failed")
    print("=" * 60)

    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
