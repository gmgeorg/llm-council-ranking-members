"""Test PlackettLuceRanking aggregation strategy."""

import sys

import numpy as np

from backend.council.aggregation import AvgRanking, PlackettLuceRanking
from backend.tests.test_data import LABEL_TO_MODEL, STAGE2_RESULTS_SIMPLE


def test_plackett_luce_basic():
    """Test basic Plackett-Luce ranking."""
    print("Testing Plackett-Luce ranking...")

    aggregator = PlackettLuceRanking(LABEL_TO_MODEL, alpha=0.01)
    result = aggregator.get_ranking(STAGE2_RESULTS_SIMPLE)

    # Check that we got 4 results
    assert len(result) == 4, f"Expected 4 results, got {len(result)}"

    # Check that all required fields are present
    for item in result:
        assert hasattr(item, "model"), "Missing 'model' field"
        assert hasattr(item, "strength"), "Missing 'strength' field"
        assert hasattr(item, "log_strength"), "Missing 'log_strength' field"
        assert hasattr(item, "rank"), "Missing 'rank' field"
        assert hasattr(item, "rankings_count"), "Missing 'rankings_count' field"

    # Check that ranks are sequential 1, 2, 3, 4
    ranks = [item.rank for item in result]
    assert ranks == [1, 2, 3, 4], f"Expected ranks [1,2,3,4], got {ranks}"

    # Check that results are sorted by strength (descending)
    for i in range(len(result) - 1):
        assert (
            result[i].strength >= result[i + 1].strength
        ), "Results not sorted by strength (descending)"

    # The model that was ranked #1 by all should have highest strength
    # In our test data, Response B (claude-3-5-sonnet) is ranked #1 by all 3
    assert (
        result[0].model == "anthropic/claude-3-5-sonnet"
    ), f"Expected claude-3-5-sonnet to win, got {result[0].model}"

    print("✓ Plackett-Luce basic test passed")
    print(f"  Winner: {result[0].model} (strength: {result[0].strength})")
    for r in result:
        print(f"    Rank {r.rank}: {r.model} (strength: {r.strength:.4f})")

    return True


def test_plackett_luce_vs_average():
    """Compare Plackett-Luce results with average ranking."""
    print("\nComparing Plackett-Luce vs Average Ranking...")

    pl_aggregator = PlackettLuceRanking(LABEL_TO_MODEL, alpha=0.01)
    avg_aggregator = AvgRanking(LABEL_TO_MODEL)

    pl_result = pl_aggregator.get_ranking(STAGE2_RESULTS_SIMPLE)
    avg_result = avg_aggregator.get_ranking(STAGE2_RESULTS_SIMPLE)

    # Both should identify the same winner (claude-3-5-sonnet)
    assert pl_result[0].model == avg_result[0].model, "Different winners between PL and Average"

    print("✓ Comparison test passed")
    print(f"  Both methods agree on winner: {pl_result[0].model}")

    # Show differences in rankings
    print("\n  Plackett-Luce rankings:")
    for r in pl_result:
        print(f"    {r.rank}. {r.model} (strength: {r.strength:.4f})")

    print("\n  Average rankings:")
    for r in avg_result:
        print(f"    {r.rank}. {r.model} (avg_rank: {r.average_rank})")

    return True


def test_plackett_luce_strength_properties():
    """Test that strength values have expected properties."""
    print("\nTesting strength value properties...")

    aggregator = PlackettLuceRanking(LABEL_TO_MODEL, alpha=0.01)
    result = aggregator.get_ranking(STAGE2_RESULTS_SIMPLE)

    # All strengths should be positive
    for item in result:
        assert item.strength > 0, f"Strength should be positive, got {item.strength}"

    # Log-strength should be well-defined (not infinite)
    for item in result:
        assert np.isfinite(
            item.log_strength
        ), f"Log-strength should be finite, got {item.log_strength}"

    print("✓ Strength properties test passed")
    print(f"  All {len(result)} models have positive, finite strength values")

    return True


def test_empty_results():
    """Test PlackettLuce behavior with empty results."""
    print("\nTesting empty results edge case...")

    aggregator = PlackettLuceRanking(LABEL_TO_MODEL, alpha=0.01)
    result = aggregator.get_ranking([])

    assert result == [], f"Expected empty list, got {result}"

    print("✓ Empty results test passed")
    return True


def main():
    """Run all PlackettLuce tests."""
    print("=" * 60)
    print("Running Plackett-Luce Tests")
    print("=" * 60)

    tests = [
        test_plackett_luce_basic,
        test_plackett_luce_vs_average,
        test_plackett_luce_strength_properties,
        test_empty_results,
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
            import traceback

            traceback.print_exc()
            failed += 1

    print("\n" + "=" * 60)
    print(f"Results: {passed} passed, {failed} failed")
    print("=" * 60)

    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
