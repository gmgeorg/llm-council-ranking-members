"""Toy data for testing aggregation algorithms."""

# Example label_to_model mapping
LABEL_TO_MODEL = {
    "Response A": "openai/gpt-4",
    "Response B": "anthropic/claude-3-5-sonnet",
    "Response C": "google/gemini-pro",
    "Response D": "meta-llama/llama-3-70b",
}

# Example stage2 results with rankings
# This simulates 3 models ranking 4 responses
STAGE2_RESULTS_SIMPLE = [
    {
        "model": "openai/gpt-4",
        "ranking": """Response A provides good coverage but lacks depth.
Response B is comprehensive and well-structured.
Response C offers unique insights but misses some key points.
Response D is accurate but somewhat superficial.

FINAL RANKING:
1. Response B
2. Response A
3. Response C
4. Response D""",
        "parsed_ranking": ["Response B", "Response A", "Response C", "Response D"],
    },
    {
        "model": "anthropic/claude-3-5-sonnet",
        "ranking": """Response A is solid with good examples.
Response B excels in clarity and completeness.
Response C shows creativity but lacks rigor.
Response D provides basics but nothing exceptional.

FINAL RANKING:
1. Response B
2. Response A
3. Response D
4. Response C""",
        "parsed_ranking": ["Response B", "Response A", "Response D", "Response C"],
    },
    {
        "model": "google/gemini-pro",
        "ranking": """Response A demonstrates strong understanding.
Response B is the most thorough and accurate.
Response C has interesting angles but incomplete.
Response D meets requirements but doesn't exceed them.

FINAL RANKING:
1. Response B
2. Response C
3. Response A
4. Response D""",
        "parsed_ranking": ["Response B", "Response C", "Response A", "Response D"],
    },
]

# Expected aggregate results for average ranking strategy
# Response B: avg = (1 + 1 + 1) / 3 = 1.0
# Response A: avg = (2 + 2 + 3) / 3 = 2.33
# Response C: avg = (3 + 4 + 2) / 3 = 3.0
# Response D: avg = (4 + 3 + 4) / 3 = 3.67
EXPECTED_AVG_RANKING = [
    {"model": "anthropic/claude-3-5-sonnet", "average_rank": 1.0, "rankings_count": 3},
    {"model": "openai/gpt-4", "average_rank": 2.33, "rankings_count": 3},
    {"model": "google/gemini-pro", "average_rank": 3.0, "rankings_count": 3},
    {"model": "meta-llama/llama-3-70b", "average_rank": 3.67, "rankings_count": 3},
]

# Edge case: Tie scenario
STAGE2_RESULTS_WITH_TIES = [
    {
        "model": "openai/gpt-4",
        "ranking": """FINAL RANKING:
1. Response A
2. Response B
3. Response C""",
        "parsed_ranking": ["Response A", "Response B", "Response C"],
    },
    {
        "model": "anthropic/claude-3-5-sonnet",
        "ranking": """FINAL RANKING:
1. Response B
2. Response A
3. Response C""",
        "parsed_ranking": ["Response B", "Response A", "Response C"],
    },
]

# 3 models for the tie case
LABEL_TO_MODEL_TIES = {
    "Response A": "openai/gpt-4",
    "Response B": "anthropic/claude-3-5-sonnet",
    "Response C": "google/gemini-pro",
}

# Expected: A and B both have avg 1.5, C has avg 3.0
EXPECTED_AVG_RANKING_TIES = [
    {"model": "openai/gpt-4", "average_rank": 1.5, "rankings_count": 2},
    {"model": "anthropic/claude-3-5-sonnet", "average_rank": 1.5, "rankings_count": 2},
    {"model": "google/gemini-pro", "average_rank": 3.0, "rankings_count": 2},
]
