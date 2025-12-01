"""Ranking aggregation logic - this module can be swapped for alternative strategies."""

from abc import ABC, abstractmethod
from collections import defaultdict
from dataclasses import dataclass
from enum import Enum
from typing import Any

import choix
import numpy as np

from .utils import parse_ranking_from_text


class AggregationMethod(Enum):
    """Enum for selecting different ranking aggregation methods."""

    AVG_RANKING = "avg_ranking"
    PL_RANKING = "pl_ranking"


@dataclass
class RankingResult:
    """
    Represents a single model's ranking result.

    All aggregation strategies must return a list of these.
    Provides type safety and validation for ranking outputs.
    """

    model: str
    rank: int  # Position in the ranking (1 = best)
    rankings_count: int  # How many times this model was ranked

    # Strategy-specific metrics (at least one required)
    average_rank: float | None = None  # For AvgRanking
    strength: float | None = None  # For PlackettLuce
    log_strength: float | None = None  # For PlackettLuce
    probability: float | None = None  # For PlackettLuce - probability of being best

    def __post_init__(self):
        """Validate the ranking result."""
        if self.rank < 1:
            raise ValueError(f"Rank must be >= 1, got {self.rank}")

        if self.rankings_count < 0:
            raise ValueError(f"rankings_count must be >= 0, got {self.rankings_count}")

        # At least one metric must be present
        if self.average_rank is None and self.strength is None:
            raise ValueError(
                "At least one ranking metric (average_rank or strength) must be provided"
            )

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        result = {"model": self.model, "rank": self.rank, "rankings_count": self.rankings_count}
        if self.average_rank is not None:
            result["average_rank"] = self.average_rank
        if self.strength is not None:
            result["strength"] = self.strength
        if self.log_strength is not None:
            result["log_strength"] = self.log_strength
        if self.probability is not None:
            result["probability"] = self.probability
        return result


class RankingAggregator(ABC):
    """
    Abstract base class for ranking aggregation strategies.

    Subclasses should implement the get_ranking() method to compute aggregate rankings
    from the raw stage2 results.
    """

    def __init__(self, label_to_model: dict[str, str]):
        """
        Initialize the aggregator with label-to-model mapping.

        Args:
            label_to_model: Mapping from anonymous labels (e.g., "Response A") to model names
        """
        self.label_to_model = label_to_model

    @abstractmethod
    def get_ranking(self, stage2_results: list[dict[str, Any]]) -> list[RankingResult]:
        """
        Compute aggregate rankings from stage2 results.

        Args:
            stage2_results: Rankings from each model in stage 2

        Returns:
            List of RankingResult instances, sorted best to worst (rank 1 first).
        """
        pass


class AvgRanking(RankingAggregator):
    """
    Default aggregation strategy using average position across all rankings.

    This is a simple, interpretable baseline that computes the mean rank
    position for each model across all peer evaluations.
    """

    def get_ranking(self, stage2_results: list[dict[str, Any]]) -> list[RankingResult]:
        """
        Calculate aggregate rankings using average position.

        Args:
            stage2_results: Rankings from each model

        Returns:
            List of RankingResult instances, sorted best to worst (lowest avg rank first)
        """
        # Track positions for each model
        model_positions = defaultdict(list)

        for ranking in stage2_results:
            ranking_text = ranking["ranking"]

            # Parse the ranking from the structured format
            parsed_ranking = parse_ranking_from_text(ranking_text)

            for position, label in enumerate(parsed_ranking, start=1):
                if label in self.label_to_model:
                    model_name = self.label_to_model[label]
                    model_positions[model_name].append(position)

        # Calculate average position for each model
        results = []
        for model, positions in model_positions.items():
            if positions:
                avg_rank = sum(positions) / len(positions)
                results.append(
                    {
                        "model": model,
                        "average_rank": round(avg_rank, 2),
                        "rankings_count": len(positions),
                    }
                )

        # Sort by average rank (lower is better)
        results.sort(key=lambda x: x["average_rank"])

        # Convert to RankingResult instances with rank numbers
        return [
            RankingResult(
                model=r["model"],
                rank=idx + 1,
                rankings_count=r["rankings_count"],
                average_rank=r["average_rank"],
            )
            for idx, r in enumerate(results)
        ]


class PlackettLuceRanking(RankingAggregator):
    """
    Plackett-Luce model-based ranking aggregation using the choix library.

    This method uses the Luce Spectral Ranking (LSR) algorithm to estimate
    strength parameters for each model from the partial rankings. This approach:

    1. Mitigates ordering bias in the rankings (unlike naive averaging)
    2. Provides strength estimates that represent true skill/quality
    3. Handles partial rankings naturally
    4. Based on solid statistical foundations (Plackett-Luce model)

    Requires: numpy, choix
    """

    def __init__(self, label_to_model: dict[str, str], alpha: float = 0.01):
        """
        Initialize the Plackett-Luce aggregator.

        Args:
            label_to_model: Mapping from anonymous labels to model names
            alpha: Regularization parameter (default: 0.01) for stability
        """
        super().__init__(label_to_model)
        self.alpha = alpha

    def get_ranking(self, stage2_results: list[dict[str, Any]]) -> list[RankingResult]:
        """
        Estimate model strengths using Plackett-Luce model.

        Args:
            stage2_results: Rankings from each model

        Returns:
            List of RankingResult instances, sorted best to worst (highest strength first)
        """
        # Create mapping from labels to indices
        unique_labels = sorted(self.label_to_model.keys())
        label_to_idx = {label: idx for idx, label in enumerate(unique_labels)}
        idx_to_label = {idx: label for label, idx in label_to_idx.items()}

        n_items = len(unique_labels)

        # Convert rankings to choix format: list of tuples of item indices
        # Each tuple represents a ranking (best to worst)
        ranking_data = []

        for ranking in stage2_results:
            # Parse the ranking
            if "parsed_ranking" in ranking:
                parsed_ranking = ranking["parsed_ranking"]
            else:
                ranking_text = ranking["ranking"]
                parsed_ranking = parse_ranking_from_text(ranking_text)

            # Convert labels to indices
            indices = []
            for label in parsed_ranking:
                if label in label_to_idx:
                    indices.append(label_to_idx[label])

            # Only add non-empty rankings
            if indices:
                ranking_data.append(tuple(indices))

        # Handle edge case: no valid rankings
        if not ranking_data:
            return []

        # Estimate parameters using Luce Spectral Ranking
        # Note: lsr_rankings returns log-strength parameters
        try:
            log_params = choix.ilsr_rankings(n_items=n_items, data=ranking_data, alpha=self.alpha)
        except Exception as e:
            # Fallback to uniform if estimation fails
            print(f"Warning: Plackett-Luce estimation failed: {e}")
            log_params = np.zeros(n_items)  # log(1) = 0

        # Calculate probabilities for each item being the best
        # choix.probabilities returns P(i > j) for all pairs, but we want P(i is best)
        # We can compute this from the strength parameters
        strengths = np.exp(log_params)
        total_strength = np.sum(strengths)
        probabilities = strengths / total_strength  # Normalize to get probabilities

        # Convert parameters to results
        # Note: lsr_rankings returns log-strength, so exp() gives actual strength
        results = []
        for idx, log_strength in enumerate(log_params):
            label = idx_to_label[idx]
            model_name = self.label_to_model[label]
            strength = np.exp(log_strength)  # Convert from log-strength to strength
            probability = probabilities[idx]
            results.append(
                {
                    "model": model_name,
                    "strength": round(float(strength), 4),
                    "log_strength": round(float(log_strength), 4),
                    "probability": round(float(probability), 4),
                    "rankings_count": sum(1 for r in ranking_data if idx in r),
                }
            )

        # Sort by strength (descending - higher is better)
        results.sort(key=lambda x: x["strength"], reverse=True)

        # Convert to RankingResult instances with rank numbers
        return [
            RankingResult(
                model=r["model"],
                rank=idx + 1,
                rankings_count=r["rankings_count"],
                strength=r["strength"],
                log_strength=r["log_strength"],
                probability=r["probability"],
            )
            for idx, r in enumerate(results)
        ]


def get_aggregator(
    method: AggregationMethod, label_to_model: dict[str, str], **kwargs
) -> RankingAggregator:
    """
    Factory function to get the appropriate aggregator based on the method.

    Args:
        method: The aggregation method to use
        label_to_model: Mapping from anonymous labels to model names
        **kwargs: Additional arguments to pass to the aggregator constructor
                  (e.g., alpha for PlackettLuceRanking)

    Returns:
        An instance of the appropriate RankingAggregator subclass

    Raises:
        ValueError: If an unknown aggregation method is provided

    Example:
        >>> aggregator = get_aggregator(
        ...     AggregationMethod.AVG_RANKING,
        ...     label_to_model={"Response A": "gpt-4", "Response B": "claude-3"},
        ... )
        >>> aggregator = get_aggregator(
        ...     AggregationMethod.PL_RANKING, label_to_model={"Response A": "gpt-4"}, alpha=0.01
        ... )
    """
    if method == AggregationMethod.AVG_RANKING:
        return AvgRanking(label_to_model)
    elif method == AggregationMethod.PL_RANKING:
        return PlackettLuceRanking(label_to_model, **kwargs)
    else:
        raise ValueError(f"Unknown aggregation method: {method}")
