from api import index


def test_emotion_transformer_uses_training_class_order(monkeypatch):
    def fake_infer(model_name, text):
        if model_name == "roberta_emotion":
            return [1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
        return [1.0, 0.0, 0.0, 0.0, 0.0, 0.0]

    monkeypatch.setattr(index, "_infer", fake_infer)

    probabilities = index._emotion_probs("Great food and lovely service")

    assert max(probabilities, key=probabilities.get) == "happy"
    assert probabilities["happy"] > probabilities["angry"]


def test_build_uses_fast_word_cues_without_extra_model_calls(monkeypatch):
    monkeypatch.setattr(index, "_load_models", lambda: None)
    monkeypatch.setattr(
        index,
        "_sentiment_probs",
        lambda text: {"negative": 0.05, "neutral": 0.1, "positive": 0.85},
    )
    monkeypatch.setattr(
        index,
        "_emotion_probs",
        lambda text: {
            "happy": 0.8,
            "sad": 0.02,
            "angry": 0.03,
            "fear": 0.02,
            "surprise": 0.08,
            "neutral": 0.05,
        },
    )

    result = index._build("Great food and delicious service")

    assert result["sentiment"]["label"] == "positive"
    assert result["emotion"]["label"] == "happy"
    assert result["word_importance"]["sentiment"]
    assert result["word_importance"]["emotion"]


def test_repeated_review_reuses_cached_prediction(monkeypatch):
    calls = {"sentiment": 0, "emotion": 0}
    monkeypatch.setattr(index, "_load_models", lambda: None)

    def fake_sentiment(text):
        calls["sentiment"] += 1
        return {"negative": 0.05, "neutral": 0.1, "positive": 0.85}

    def fake_emotion(text):
        calls["emotion"] += 1
        return {
            "happy": 0.8,
            "sad": 0.02,
            "angry": 0.03,
            "fear": 0.02,
            "surprise": 0.08,
            "neutral": 0.05,
        }

    monkeypatch.setattr(index, "_sentiment_probs", fake_sentiment)
    monkeypatch.setattr(index, "_emotion_probs", fake_emotion)
    index._build.cache_clear()
    try:
        first = index._build("Excellent product with friendly support")
        repeated = index._build("Excellent product with friendly support")
    finally:
        index._build.cache_clear()

    assert first == repeated
    assert calls == {"sentiment": 1, "emotion": 1}
