from app.retrieval import (
    chunk_text,
    cosine_similarity,
    hash_embedding,
    keyword_similarity,
    token_counts,
)


def test_chunk_ids_can_be_stable_from_order() -> None:
    text = " ".join(f"word{i}" for i in range(180))
    first = chunk_text(text, size=80, overlap=15)
    second = chunk_text(text, size=80, overlap=15)
    assert first == second
    assert len(first) == 3
    assert first[0].split()[-15:] == first[1].split()[:15]


def test_similar_text_has_higher_vector_similarity() -> None:
    query = hash_embedding("students need better study planning")
    related = hash_embedding("study planning for university students")
    unrelated = hash_embedding("container image security scanner")
    assert cosine_similarity(query, related) > cosine_similarity(query, unrelated)


def test_keyword_score_rewards_query_coverage() -> None:
    text = "students repeatedly complain about finding compatible study groups"
    full = keyword_similarity("student study groups", token_counts(text), text)
    weak = keyword_similarity("kubernetes cluster", token_counts(text), text)
    assert full > weak
