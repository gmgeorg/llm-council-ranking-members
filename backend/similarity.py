"""Response similarity calculation using fastembed."""

from typing import Any

import numpy as np
from fastembed import TextEmbedding

# Initialize the embedding model (singleton pattern for performance)
_EMBEDDING_MODEL = None
_EMBEDDING_MODEL_NAME = "jinaai/jina-embeddings-v2-base-en"


def get_embedding_model() -> TextEmbedding:
    """Get or initialize the embedding model."""
    global _EMBEDDING_MODEL
    if _EMBEDDING_MODEL is None:
        # Using BAAI/bge-small-en-v1.5 - fast and good quality
        _EMBEDDING_MODEL = TextEmbedding(model_name=_EMBEDDING_MODEL_NAME)
    return _EMBEDDING_MODEL


def project_and_normalize_embeddings(embeddings: list[np.ndarray]) -> list[np.ndarray]:
    """
    Adjusts embeddings by projecting them onto the orthogonal subspace of the
    average embedding vector, then re-normalizes the result.

    It projects the mean embedding of the embedding space cone, onto the plane orthogonal to the main (mean)
    direction of the embeddings. This is to make cosine similarity more focused on the differences between
    embeddings rather than shared directions.
    See "All-but-the-Top: Simple and Effective Postprocessing for Word Representations"
    (https://arxiv.org/abs/1702.01417).
    """
    if not embeddings:
        return []

    # Convert list of arrays to a single 2D NumPy matrix
    e_matrix = np.stack(embeddings)

    # 1. Calculate the Mean Vector (mu) and the Unit Mean Vector (mu_hat)
    mu = np.mean(e_matrix, axis=0)
    norm_mu = np.linalg.norm(mu)

    if norm_mu == 0:
        return embeddings

    mu_hat = mu / norm_mu

    # 2. Calculate the Orthogonal Component (E_adjusted)
    # Formula: e' = e - (e . mu_hat) * mu_hat

    # Calculate dot product (e . mu_hat) for all embeddings
    dot_products = e_matrix.dot(mu_hat)

    # Calculate the parallel component: (e . mu_hat) * mu_hat
    parallel_component = np.outer(dot_products, mu_hat)

    # Subtract the parallel component from the original embeddings
    e_adjusted = e_matrix - parallel_component

    # 3. Final L2-Normalization of the adjusted vectors
    norms_adjusted = np.linalg.norm(e_adjusted, axis=1, keepdims=True)

    # Prevent division by zero
    norms_adjusted[norms_adjusted == 0] = 1.0

    e_normalized_projected = e_adjusted / norms_adjusted

    # Convert the resulting matrix back to a list of arrays
    return list(e_normalized_projected)


def cosine_similarity(vec1: np.ndarray, vec2: np.ndarray) -> float:
    """Calculate cosine similarity between two vectors."""
    dot_product = np.dot(vec1, vec2)
    norm1 = np.linalg.norm(vec1)
    norm2 = np.linalg.norm(vec2)

    if norm1 == 0 or norm2 == 0:
        return 0.0

    return float(dot_product / (norm1 * norm2))


def calculate_response_similarities(
    responses: list[dict[str, str]], normalize: bool = True
) -> dict[str, Any]:
    """
    Calculate pairwise cosine similarities between response texts.

    Args:
        responses: List of dicts with 'model' and 'response' keys
        normalize: If True, apply projection normalization to embeddings (default: True)

    Returns:
        Dict with:
        - models: List of model names
        - similarities: List of {model1, model2, similarity} dicts
        - matrix: 2D list representing the similarity matrix
    """
    if not responses or len(responses) < 2:
        return {"models": [], "similarities": [], "matrix": []}

    # Extract texts and models
    texts = [r["response"] for r in responses]
    models = [r["model"] for r in responses]

    # Generate embeddings
    embedding_model = get_embedding_model()
    embeddings_generator = embedding_model.embed(texts)
    embeddings = list(embeddings_generator)

    # Apply normalization if requested
    if normalize:
        embeddings = project_and_normalize_embeddings(embeddings)

    # Calculate pairwise similarities
    n = len(embeddings)
    similarity_matrix = [[0.0] * n for _ in range(n)]
    similarities = []

    for i in range(n):
        for j in range(n):
            if i == j:
                similarity_matrix[i][j] = 1.0
            elif i < j:  # Only calculate upper triangle, mirror for lower
                sim = cosine_similarity(embeddings[i], embeddings[j])
                similarity_matrix[i][j] = sim
                similarity_matrix[j][i] = sim

                similarities.append({"model1": models[i], "model2": models[j], "similarity": sim})

    return {"models": models, "similarities": similarities, "matrix": similarity_matrix}
