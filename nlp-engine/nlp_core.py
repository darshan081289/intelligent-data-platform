"""
NLP Engine — Sentiment Analysis, Topic Modeling, NER, Summarization.
Uses Hugging Face Transformers with local model support and CPU/GPU detection.
"""

from typing import Any

import structlog

logger = structlog.get_logger(__name__)

_SENTIMENT_PIPELINE = None
_NER_PIPELINE = None
_SUMMARY_PIPELINE = None
_ZERO_SHOT_PIPELINE = None


def _get_pipeline(task: str, model: str | None = None, force_reload: bool = False):
    """Lazy-load Hugging Face pipeline with caching."""
    from transformers import pipeline
    import torch
    device = 0 if torch.cuda.is_available() else -1
    kwargs: dict[str, Any] = {"device": device}
    if model:
        kwargs["model"] = model
    return pipeline(task, **kwargs)


class SentimentAnalyzer:
    """Multi-label sentiment analysis using Hugging Face transformers."""

    def __init__(self, model: str = "distilbert-base-uncased-finetuned-sst-2-english") -> None:
        self.model = model
        self._pipe = None

    def _load(self):
        if self._pipe is None:
            self._pipe = _get_pipeline("sentiment-analysis", self.model)
        return self._pipe

    def analyze(self, texts: list[str]) -> list[dict]:
        """Analyze sentiment for a list of texts."""
        pipe = self._load()
        results = pipe(texts, truncation=True, max_length=512)
        return [{"text": t, "label": r["label"], "score": round(r["score"], 4)}
                for t, r in zip(texts, results)]

    def batch_analyze(self, texts: list[str], batch_size: int = 32) -> list[dict]:
        """Process large text collections in batches."""
        all_results = []
        for i in range(0, len(texts), batch_size):
            batch = texts[i : i + batch_size]
            all_results.extend(self.analyze(batch))
        return all_results


class NamedEntityRecognizer:
    """Named Entity Recognition using Hugging Face NER pipeline."""

    def __init__(self, model: str = "dbmdz/bert-large-cased-finetuned-conll03-english") -> None:
        self.model = model
        self._pipe = None

    def _load(self):
        if self._pipe is None:
            self._pipe = _get_pipeline("ner", self.model)
        return self._pipe

    def extract(self, text: str) -> list[dict]:
        """Extract named entities from text."""
        pipe = self._load()
        results = pipe(text, aggregation_strategy="simple")
        return [
            {
                "entity": r["entity_group"],
                "word": r["word"],
                "score": round(r["score"], 4),
                "start": r["start"],
                "end": r["end"],
            }
            for r in results
        ]

    def extract_batch(self, texts: list[str]) -> list[list[dict]]:
        return [self.extract(t) for t in texts]


class TextSummarizer:
    """Abstractive text summarization using BART/T5."""

    def __init__(self, model: str = "facebook/bart-large-cnn") -> None:
        self.model = model
        self._pipe = None

    def _load(self):
        if self._pipe is None:
            self._pipe = _get_pipeline("summarization", self.model)
        return self._pipe

    def summarize(self, text: str, max_length: int = 150, min_length: int = 30) -> str:
        """Generate an abstractive summary."""
        pipe = self._load()
        result = pipe(text, max_length=max_length, min_length=min_length, do_sample=False, truncation=True)
        return result[0]["summary_text"]


class TopicModeler:
    """LDA-based topic modeling for document collections."""

    def __init__(self, n_topics: int = 10) -> None:
        self.n_topics = n_topics
        self._model = None
        self._vectorizer = None

    def fit(self, documents: list[str]) -> dict:
        """Fit LDA model and return top words per topic."""
        from sklearn.decomposition import LatentDirichletAllocation
        from sklearn.feature_extraction.text import TfidfVectorizer

        self._vectorizer = TfidfVectorizer(stop_words="english", max_features=5000)
        X = self._vectorizer.fit_transform(documents)

        self._model = LatentDirichletAllocation(
            n_components=self.n_topics, random_state=42, max_iter=20
        )
        self._model.fit(X)
        return self._get_topics()

    def _get_topics(self, n_words: int = 10) -> dict:
        feature_names = self._vectorizer.get_feature_names_out()
        topics = {}
        for idx, topic in enumerate(self._model.components_):
            top_words = [feature_names[i] for i in topic.argsort()[: -n_words - 1 : -1]]
            topics[f"topic_{idx}"] = top_words
        return topics

    def transform(self, documents: list[str]) -> list[int]:
        """Assign dominant topic to each document."""
        X = self._vectorizer.transform(documents)
        topic_distributions = self._model.transform(X)
        return topic_distributions.argmax(axis=1).tolist()
