"""Stage 2: Collect rankings from council models with anonymization."""

from typing import Any

from ..openrouter import query_models_parallel
from .utils import parse_ranking_from_text


async def stage2_collect_rankings(
    user_query: str, stage1_results: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], dict[str, str]]:
    """
    Stage 2: Each model ranks the anonymized responses.

    Args:
        user_query: The original user query
        stage1_results: Results from Stage 1

    Returns:
        Tuple of (rankings list, label_to_model mapping)
    """
    # Create anonymized labels for responses (Response A, Response B, etc.)
    labels = [chr(65 + i) for i in range(len(stage1_results))]  # A, B, C, ...

    # Create mapping from label to model name
    label_to_model = {
        f"Response {label}": result["model"]
        for label, result in zip(labels, stage1_results, strict=False)
    }

    # Build the ranking prompt
    responses_text = "\n\n".join(
        [
            f"Response {label}:\n{result['response']}"
            for label, result in zip(labels, stage1_results, strict=False)
        ]
    )

    ranking_prompt = f"""You are evaluating different responses to the following question:

Question: {user_query}

Here are the responses from different models (anonymized):

{responses_text}

Your task:
1. First, evaluate each response individually. For each response, explain what it does well and what it does poorly.
2. Then, at the very end of your response, provide a final ranking.

IMPORTANT: Your final ranking MUST be formatted EXACTLY as follows:
- Start with the line "FINAL RANKING:" (all caps, with colon)
- Then list the responses from best to worst as a numbered list
- Each line should be: number, period, space, then ONLY the response label (e.g., "1. Response A")
- Do not add any other text or explanations in the ranking section

Example of the correct format for your ENTIRE response:

Response A provides good detail on X but misses Y...
Response B is accurate but lacks depth on Z...
Response C offers the most comprehensive answer...

FINAL RANKING:
1. Response C
2. Response A
3. Response B

Now provide your evaluation and ranking:"""

    messages = [{"role": "user", "content": ranking_prompt}]

    # Get rankings from the same models that participated in Stage 1
    stage1_models = [result["model"] for result in stage1_results]
    responses = await query_models_parallel(stage1_models, messages)

    # Format results
    stage2_results = []
    for model, response in responses.items():
        if response is not None:
            full_text = response.get("content", "")
            parsed = parse_ranking_from_text(full_text)
            stage2_results.append({"model": model, "ranking": full_text, "parsed_ranking": parsed})

    return stage2_results, label_to_model


def convert_pairwise_to_ranking(
    pairwise_comparisons: list[dict[str, str]], available_labels: list[str]
) -> list[str]:
    """
    Convert pairwise comparisons to a consistent ranking using topological sort.

    Args:
        pairwise_comparisons: List of dicts with 'better' and 'worse' keys
        available_labels: All available response labels

    Returns:
        Ordered list of response labels from best to worst

    Raises:
        ValueError: If pairwise comparisons contain cycles (contradictions)
    """
    # Build directed graph: edge from better -> worse
    from collections import defaultdict, deque

    # Track in-degree for each node
    in_degree = {label: 0 for label in available_labels}
    # Adjacency list
    graph = defaultdict(list)
    # Track which nodes are mentioned in comparisons
    mentioned = set()

    for comparison in pairwise_comparisons:
        better = comparison.better if isinstance(comparison, dict) else comparison.better
        worse = comparison.worse if isinstance(comparison, dict) else comparison.worse

        # Add edge: better -> worse (better comes before worse)
        if worse not in graph[better]:  # Avoid duplicate edges
            graph[better].append(worse)
            in_degree[worse] += 1

        mentioned.add(better)
        mentioned.add(worse)

    # Topological sort using Kahn's algorithm
    queue = deque([label for label in mentioned if in_degree[label] == 0])
    result = []

    while queue:
        # Sort to ensure deterministic ordering when there are ties
        current = queue.popleft()
        result.append(current)

        for neighbor in graph[current]:
            in_degree[neighbor] -= 1
            if in_degree[neighbor] == 0:
                queue.append(neighbor)

    # Check for cycles
    if len(result) != len(mentioned):
        raise ValueError(
            "Pairwise comparisons contain contradictions (cycles). "
            "Please check your rankings for conflicts like A>B, B>C, C>A."
        )

    # Return only the ranked items (not the items not mentioned in comparisons)
    return result
