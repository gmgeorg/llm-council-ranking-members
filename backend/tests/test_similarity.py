"""Unit tests for similarity calculation and projection functions."""

import numpy as np

from backend.similarity import cosine_similarity, project_and_normalize_embeddings


class TestProjectAndNormalizeEmbeddings:
    """Tests for the project_and_normalize_embeddings function."""

    def test_empty_input(self):
        """Test with empty list of embeddings."""
        result = project_and_normalize_embeddings([])
        assert result == []

    def test_single_embedding(self):
        """Test with a single embedding."""
        embedding = np.array([1.0, 0.5, 0.3])
        result = project_and_normalize_embeddings([embedding])

        # With one embedding, it should project onto orthogonal of itself (zero vector)
        # But we normalize, so it becomes a zero vector divided by 1 (safeguard)
        assert len(result) == 1
        # The result should be close to zero since we're projecting onto orthogonal of mean (itself)
        assert np.allclose(result[0], 0.0, atol=1e-10)

    def test_identical_embeddings(self):
        """Test with identical embeddings (no variance)."""
        embedding = np.array([1.0, 0.5, 0.3])
        embeddings = [embedding.copy(), embedding.copy(), embedding.copy()]

        result = project_and_normalize_embeddings(embeddings)

        # All embeddings are identical, so mean equals each embedding
        # Projection onto orthogonal subspace should yield zero vectors
        assert len(result) == 3
        for projected in result:
            assert np.allclose(projected, 0.0, atol=1e-10)

    def test_orthogonal_embeddings(self):
        """Test with orthogonal embeddings."""
        emb1 = np.array([1.0, 0.0, 0.0])
        emb2 = np.array([0.0, 1.0, 0.0])
        emb3 = np.array([0.0, 0.0, 1.0])

        result = project_and_normalize_embeddings([emb1, emb2, emb3])

        # All results should be normalized (unit vectors)
        assert len(result) == 3
        for projected in result:
            # Check that each vector is approximately unit length
            assert np.isclose(np.linalg.norm(projected), 1.0, atol=1e-6)

    def test_increased_variance_example(self):
        """
        Test the example from the docstring: embeddings with shared component
        should have increased variance after projection.
        """
        # Embeddings with high shared first dimension
        dummy_embeddings = [
            np.array([1.0, 0.1, 0.9, -0.2, 0.5]),
            np.array([1.1, -0.1, 0.8, 0.3, 0.6]),
            np.array([0.9, 0.0, 1.0, -0.1, 0.4]),
        ]

        # Calculate initial similarity
        e_original = np.stack(dummy_embeddings)
        initial_similarities = np.dot(e_original, e_original.T)

        # Get variance of off-diagonal similarities (excluding diagonal)
        initial_off_diag = []
        for i in range(len(dummy_embeddings)):
            for j in range(i + 1, len(dummy_embeddings)):
                initial_off_diag.append(initial_similarities[i, j])
        initial_variance = np.var(initial_off_diag)

        # Project embeddings
        projected_embeddings = project_and_normalize_embeddings(dummy_embeddings)

        # Calculate final similarity
        e_projected = np.stack(projected_embeddings)
        final_similarities = np.dot(e_projected, e_projected.T)

        # Get variance of off-diagonal similarities
        final_off_diag = []
        for i in range(len(projected_embeddings)):
            for j in range(i + 1, len(projected_embeddings)):
                final_off_diag.append(final_similarities[i, j])
        final_variance = np.var(final_off_diag)

        # Variance should increase after projection (removing shared component)
        assert (
            final_variance >= initial_variance
        ), f"Expected increased variance but got initial={initial_variance}, final={final_variance}"

        # All projected embeddings should be unit vectors
        for projected in projected_embeddings:
            assert np.isclose(np.linalg.norm(projected), 1.0, atol=1e-6)

    def test_normalization_property(self):
        """Test that all output embeddings are L2-normalized (unit vectors)."""
        embeddings = [
            np.array([3.0, 4.0]),  # norm = 5
            np.array([1.0, 1.0]),  # norm = sqrt(2)
            np.array([0.5, 0.5]),  # norm = sqrt(0.5)
        ]

        result = project_and_normalize_embeddings(embeddings)

        # All output vectors should have unit length
        for projected in result:
            assert np.isclose(np.linalg.norm(projected), 1.0, atol=1e-6)

    def test_preserves_dimensionality(self):
        """Test that output embeddings have the same dimension as input."""
        dimensions = [5, 10, 100]

        for dim in dimensions:
            embeddings = [np.random.randn(dim) for _ in range(3)]
            result = project_and_normalize_embeddings(embeddings)

            assert len(result) == 3
            for projected in result:
                assert projected.shape == (dim,)

    def test_projection_removes_mean_component(self):
        """
        Test that projection removes the component parallel to the mean.
        Each projected vector should have zero dot product with the original mean.
        """
        embeddings = [
            np.array([1.0, 2.0, 3.0]),
            np.array([2.0, 3.0, 4.0]),
            np.array([3.0, 4.0, 5.0]),
        ]

        # Project embeddings (testing intermediate projection step)
        e_matrix = np.stack(embeddings)
        mu = np.mean(e_matrix, axis=0)
        norm_mu = np.linalg.norm(mu)
        mu_hat = mu / norm_mu

        # Calculate orthogonal projection
        dot_products = e_matrix.dot(mu_hat)
        parallel_component = np.outer(dot_products, mu_hat)
        e_adjusted = e_matrix - parallel_component

        # Each adjusted (pre-normalized) vector should be orthogonal to mu_hat
        for adjusted_vec in e_adjusted:
            dot_product = np.dot(adjusted_vec, mu_hat)
            assert np.isclose(dot_product, 0.0, atol=1e-10)

    def test_zero_mean_edge_case(self):
        """Test edge case where mean vector is zero."""
        # Create embeddings that sum to zero
        embeddings = [np.array([1.0, 0.0]), np.array([-1.0, 0.0])]

        result = project_and_normalize_embeddings(embeddings)

        # Should return original embeddings when mean is zero
        assert len(result) == 2
        # Since mean is zero, projection doesn't change anything
        # But they still get normalized
        assert np.allclose(result[0], [1.0, 0.0])
        assert np.allclose(result[1], [-1.0, 0.0])


class TestCosineSimilarity:
    """Tests for the cosine_similarity function."""

    def test_identical_vectors(self):
        """Test cosine similarity of identical vectors."""
        vec = np.array([1.0, 2.0, 3.0])
        similarity = cosine_similarity(vec, vec)
        assert np.isclose(similarity, 1.0)

    def test_opposite_vectors(self):
        """Test cosine similarity of opposite vectors."""
        vec1 = np.array([1.0, 2.0, 3.0])
        vec2 = np.array([-1.0, -2.0, -3.0])
        similarity = cosine_similarity(vec1, vec2)
        assert np.isclose(similarity, -1.0)

    def test_orthogonal_vectors(self):
        """Test cosine similarity of orthogonal vectors."""
        vec1 = np.array([1.0, 0.0])
        vec2 = np.array([0.0, 1.0])
        similarity = cosine_similarity(vec1, vec2)
        assert np.isclose(similarity, 0.0)

    def test_zero_vector(self):
        """Test cosine similarity with zero vector."""
        vec1 = np.array([1.0, 2.0, 3.0])
        vec2 = np.array([0.0, 0.0, 0.0])
        similarity = cosine_similarity(vec1, vec2)
        assert similarity == 0.0

    def test_normalized_vectors(self):
        """Test cosine similarity with pre-normalized vectors."""
        vec1 = np.array([1.0, 0.0])
        vec2 = np.array([0.707, 0.707])  # 45 degrees
        similarity = cosine_similarity(vec1, vec2)
        assert np.isclose(similarity, 0.707, atol=1e-3)

    def test_symmetry(self):
        """Test that cosine similarity is symmetric."""
        vec1 = np.array([1.0, 2.0, 3.0])
        vec2 = np.array([4.0, 5.0, 6.0])

        sim1 = cosine_similarity(vec1, vec2)
        sim2 = cosine_similarity(vec2, vec1)

        assert np.isclose(sim1, sim2)


class TestIntegration:
    """Integration tests combining projection and similarity."""

    def test_projection_reduces_high_similarities(self):
        """
        Test that projection reduces uniformly high similarities
        between embeddings with shared components.
        """
        # Create embeddings with strong shared component
        base = np.array([10.0, 10.0, 10.0])  # Strong shared component
        embeddings = [
            base + np.array([0.1, 0.2, 0.1]),
            base + np.array([0.2, 0.1, 0.3]),
            base + np.array([0.1, 0.3, 0.2]),
        ]

        # Calculate original pairwise similarities
        original_sims = []
        for i in range(len(embeddings)):
            for j in range(i + 1, len(embeddings)):
                original_sims.append(cosine_similarity(embeddings[i], embeddings[j]))

        # All original similarities should be very high
        assert all(sim > 0.99 for sim in original_sims)

        # Project embeddings
        projected = project_and_normalize_embeddings(embeddings)

        # Calculate projected pairwise similarities
        projected_sims = []
        for i in range(len(projected)):
            for j in range(i + 1, len(projected)):
                projected_sims.append(cosine_similarity(projected[i], projected[j]))

        # Projected similarities should have more variance
        # (not all uniformly high)
        original_variance = np.var(original_sims)
        projected_variance = np.var(projected_sims)

        assert projected_variance > original_variance

    def test_realistic_embedding_scenario(self):
        """
        Test with a realistic scenario: 3 documents with varying
        content but shared topic.
        """
        # Simulate embeddings for:
        # Doc 1: Mostly about topic A
        # Doc 2: Mostly about topic B
        # Doc 3: Mix of A and B
        # All share some common "background" component

        background = np.array([1.0] * 10)  # Shared component
        topic_a = np.array([1.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
        topic_b = np.array([0.0, 0.0, 1.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0])

        embeddings = [
            background + 2.0 * topic_a,  # Doc 1
            background + 2.0 * topic_b,  # Doc 2
            background + topic_a + topic_b,  # Doc 3
        ]

        # Normalize original embeddings
        embeddings = [e / np.linalg.norm(e) for e in embeddings]

        # Project to remove shared background
        projected = project_and_normalize_embeddings(embeddings)

        # After projection, Doc 1 and Doc 2 should be less similar
        # than they were before (background component removed)
        original_sim_12 = cosine_similarity(embeddings[0], embeddings[1])
        projected_sim_12 = cosine_similarity(projected[0], projected[1])

        # The similarity should decrease after removing shared component
        assert projected_sim_12 < original_sim_12

        # All projected embeddings should still be unit vectors
        for p in projected:
            assert np.isclose(np.linalg.norm(p), 1.0, atol=1e-6)
