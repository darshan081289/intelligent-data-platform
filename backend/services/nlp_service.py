"""
NLP Service — sentiment analysis, entity extraction, keyword extraction,
language detection, extractive summarization, and translation.

Uses only pure-Python / lightweight libraries compatible with Python 3.13:
  textblob    — sentiment + tokenization
  langdetect  — language detection
  deep-translator — free translation
  sklearn     — TF-IDF keyword extraction
"""

from __future__ import annotations

import re
import string
from collections import Counter
from typing import Any

import structlog

logger = structlog.get_logger(__name__)

# ---------------------------------------------------------------------------
# Sentiment lexicons (extended AFINN-style for quick boot, no corpus needed)
# ---------------------------------------------------------------------------
_POS_WORDS = {
    "good", "great", "excellent", "amazing", "wonderful", "fantastic",
    "outstanding", "superb", "brilliant", "happy", "love", "best", "perfect",
    "positive", "nice", "awesome", "success", "win", "profit", "growth",
    "effective", "efficient", "innovative", "reliable", "strong", "trusted",
    "beneficial", "impressive", "remarkable", "quality", "superior",
}
_NEG_WORDS = {
    "bad", "terrible", "horrible", "awful", "hate", "worst", "poor",
    "negative", "fail", "loss", "decline", "problem", "issue", "risk",
    "weak", "slow", "broken", "error", "crash", "bug", "delay", "threat",
    "danger", "harmful", "inefficient", "unreliable", "inferior", "costly",
    "disappointing", "frustrating", "inadequate", "flawed",
}

# ---------------------------------------------------------------------------
# Simple named-entity pattern matching (no external model required)
# ---------------------------------------------------------------------------
_ORG_SUFFIXES = re.compile(
    r'\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*\s+(?:Inc|Corp|Ltd|LLC|GmbH|AG|SA|PLC|Co|Group|Technologies|Solutions|Services|Labs|Systems|Ventures)\.?)\b'
)
_LOC_PATTERNS = re.compile(
    r'\b(New York|Los Angeles|San Francisco|London|Paris|Tokyo|Berlin|Mumbai|Beijing|Toronto|Sydney|Dubai|Singapore|Chicago|Boston|Seattle|Austin|Denver|Atlanta)\b'
)
_DATE_PATTERNS = re.compile(
    r'\b(?:January|February|March|April|May|June|July|August|September|October|November|December)'
    r'\s+\d{1,2}(?:,\s*\d{4})?|\b\d{1,2}/\d{1,2}/\d{2,4}\b|\b\d{4}-\d{2}-\d{2}\b'
)
_MONEY_PATTERNS = re.compile(r'\$[\d,]+(?:\.\d+)?(?:\s*(?:million|billion|M|B|K))?\b', re.IGNORECASE)
_PERCENT_PATTERNS = re.compile(r'\b\d+(?:\.\d+)?%')


def _extract_entities(text: str) -> list[dict]:
    entities: list[dict] = []
    for m in _ORG_SUFFIXES.finditer(text):
        entities.append({"text": m.group(1).strip(), "label": "ORG", "start": m.start(), "end": m.end()})
    for m in _LOC_PATTERNS.finditer(text):
        entities.append({"text": m.group(1), "label": "LOC", "start": m.start(), "end": m.end()})
    for m in _DATE_PATTERNS.finditer(text):
        entities.append({"text": m.group(), "label": "DATE", "start": m.start(), "end": m.end()})
    for m in _MONEY_PATTERNS.finditer(text):
        entities.append({"text": m.group(), "label": "MONEY", "start": m.start(), "end": m.end()})
    for m in _PERCENT_PATTERNS.finditer(text):
        entities.append({"text": m.group(), "label": "PERCENT", "start": m.start(), "end": m.end()})
    # Deduplicate by span
    seen: set[tuple[int, int]] = set()
    unique: list[dict] = []
    for e in sorted(entities, key=lambda x: x["start"]):
        span = (e["start"], e["end"])
        if span not in seen:
            seen.add(span)
            unique.append(e)
    return unique


def _lexicon_sentiment(text: str) -> dict:
    """Fast lexicon-based sentiment without external corpus download."""
    tokens = re.findall(r"[a-z]+", text.lower())
    pos = sum(1 for t in tokens if t in _POS_WORDS)
    neg = sum(1 for t in tokens if t in _NEG_WORDS)
    total = pos + neg or 1
    score = (pos - neg) / total  # -1 … +1
    polarity = score
    if polarity > 0.15:
        label = "positive"
    elif polarity < -0.15:
        label = "negative"
    else:
        label = "neutral"
    confidence = min(0.50 + abs(polarity) * 0.45, 0.99)
    return {"label": label, "score": round(confidence, 4), "polarity": round(polarity, 4)}


def _textblob_sentiment(text: str) -> dict:
    try:
        from textblob import TextBlob
        tb = TextBlob(text)
        polarity = tb.sentiment.polarity  # -1 … +1
        subjectivity = tb.sentiment.subjectivity  # 0 … 1
        if polarity > 0.1:
            label = "positive"
        elif polarity < -0.1:
            label = "negative"
        else:
            label = "neutral"
        # Map polarity to 0–1 confidence
        confidence = min(0.5 + abs(polarity) * 0.45, 0.99)
        return {
            "label": label,
            "score": round(confidence, 4),
            "polarity": round(polarity, 4),
            "subjectivity": round(subjectivity, 4),
        }
    except Exception:
        return _lexicon_sentiment(text)


def _extract_keywords(text: str, top_n: int = 10) -> list[str]:
    """Extract top-N keywords using TF-IDF on sentences."""
    try:
        from sklearn.feature_extraction.text import TfidfVectorizer
        sentences = re.split(r"[.!?]\s+", text)
        if len(sentences) < 2:
            # Single sentence — fall back to frequency
            raise ValueError("too short")
        vec = TfidfVectorizer(
            stop_words="english", max_features=200, ngram_range=(1, 2), min_df=1
        )
        vec.fit_transform(sentences)
        scores = zip(vec.get_feature_names_out(), vec.idf_)
        ranked = sorted(scores, key=lambda x: x[1])  # lower idf = more common = more important
        return [w for w, _ in ranked[:top_n]]
    except Exception:
        # Fallback: word frequency without stopwords
        _STOP = {
            "the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for",
            "of", "with", "by", "from", "is", "are", "was", "were", "be", "been",
            "have", "has", "had", "do", "does", "did", "will", "would", "could",
            "should", "may", "might", "this", "that", "these", "those", "it", "its",
        }
        tokens = [w.lower().strip(string.punctuation) for w in text.split()]
        tokens = [t for t in tokens if len(t) > 3 and t not in _STOP]
        counts = Counter(tokens)
        return [w for w, _ in counts.most_common(top_n)]


def _detect_language(text: str) -> str:
    try:
        from langdetect import detect
        return detect(text)
    except Exception:
        return "en"


def _extractive_summary(text: str, sentences: int = 3) -> str:
    """Score sentences by keyword overlap — extractive summarization."""
    sent_list = re.split(r"(?<=[.!?])\s+", text.strip())
    sent_list = [s.strip() for s in sent_list if len(s.split()) > 2]
    if len(sent_list) <= sentences:
        return text.strip()

    keywords = set(_extract_keywords(text, top_n=15))
    scores: list[tuple[float, int, str]] = []
    for idx, sent in enumerate(sent_list):
        tokens = set(re.findall(r"[a-z]+", sent.lower()))
        overlap = len(tokens & keywords)
        # Slight position bonus for first / last sentence
        pos_bonus = 0.3 if idx == 0 else (0.1 if idx == len(sent_list) - 1 else 0)
        scores.append((overlap + pos_bonus, idx, sent))

    top = sorted(scores, reverse=True)[:sentences]
    # Re-order by original position
    top_sorted = sorted(top, key=lambda x: x[1])
    return " ".join(s for _, _, s in top_sorted)


def _translate_text(text: str, target_lang: str) -> str:
    """Translate using deep-translator (Google Translate free endpoint)."""
    lang_map = {
        "french": "fr", "spanish": "es", "german": "de", "japanese": "ja",
        "arabic": "ar", "hindi": "hi", "portuguese": "pt", "chinese": "zh-CN",
        "italian": "it", "russian": "ru", "korean": "ko", "dutch": "nl",
    }
    code = lang_map.get(target_lang.lower(), target_lang.lower()[:2])
    try:
        from deep_translator import GoogleTranslator
        # Deep-translator has a 5000 char limit per call
        chunks = [text[i: i + 4500] for i in range(0, len(text), 4500)]
        translated = " ".join(
            GoogleTranslator(source="auto", target=code).translate(chunk)
            for chunk in chunks
        )
        # Fix potential double-encoding (Latin-1 bytes returned as if UTF-8)
        try:
            translated = translated.encode("latin-1").decode("utf-8")
        except (UnicodeDecodeError, UnicodeEncodeError):
            pass
        return translated
    except Exception as exc:
        logger.warning("Translation failed", error=str(exc))
        return f"[Translation unavailable: {exc}]"


# ---------------------------------------------------------------------------
# Public service class
# ---------------------------------------------------------------------------
class NLPService:
    """Unified NLP service: sentiment, NER, keywords, language, summary, translation."""

    def analyze(self, text: str) -> dict:
        """Full text analysis — returns sentiment, entities, keywords, language."""
        if not text or not text.strip():
            return {"error": "Empty text"}
        sentiment = _textblob_sentiment(text)
        entities = _extract_entities(text)
        keywords = _extract_keywords(text, top_n=10)
        language = _detect_language(text)
        return {
            "task": "analyze",
            "sentiment": sentiment,
            "entities": entities,
            "keywords": keywords,
            "language": language,
            "char_count": len(text),
            "word_count": len(text.split()),
        }

    def summarize(self, text: str, sentences: int = 3) -> dict:
        """Extractive summarization."""
        if not text or not text.strip():
            return {"error": "Empty text"}
        summary = _extractive_summary(text, sentences=sentences)
        reduction = round((1 - len(summary) / max(len(text), 1)) * 100, 1)
        return {
            "task": "summarize",
            "summary": summary,
            "original_length": len(text),
            "summary_length": len(summary),
            "reduction_pct": reduction,
        }

    def translate(self, text: str, target_language: str) -> dict:
        """Translate text to the target language."""
        if not text or not text.strip():
            return {"error": "Empty text"}
        source_lang = _detect_language(text)
        translated = _translate_text(text, target_language)
        return {
            "task": "translate",
            "translation": translated,
            "source_language": source_lang,
            "target_language": target_language,
        }
