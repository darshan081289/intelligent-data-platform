"""
NLP routes — sentiment analysis, named entity recognition,
keyword extraction, extractive summarization, language detection, translation.
"""

from typing import Optional
from pydantic import BaseModel
from fastapi import APIRouter, Depends

from auth.security import get_current_user_id
from services.nlp_service import NLPService

router = APIRouter()

# ---------------------------------------------------------------------------
# Request / Response models
# ---------------------------------------------------------------------------

class AnalyzeRequest(BaseModel):
    text: str

class SummarizeRequest(BaseModel):
    text: str
    sentences: int = 3

class TranslateRequest(BaseModel):
    text: str
    target_language: str = "French"

# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@router.post("/analyze")
async def analyze_text(
    body: AnalyzeRequest,
    _: str = Depends(get_current_user_id),
):
    """
    Analyse text and return:
    - Sentiment (label + confidence + polarity + subjectivity)
    - Named entities (ORG, LOC, DATE, MONEY, PERCENT)
    - Top-10 TF-IDF keywords
    - Detected language
    - Word + char counts
    """
    svc = NLPService()
    return svc.analyze(body.text)


@router.post("/summarize")
async def summarize_text(
    body: SummarizeRequest,
    _: str = Depends(get_current_user_id),
):
    """
    Extractive summarization — scores sentences by keyword relevance
    and returns the top N most informative sentences.
    """
    svc = NLPService()
    return svc.summarize(body.text, sentences=body.sentences)


@router.post("/translate")
async def translate_text(
    body: TranslateRequest,
    _: str = Depends(get_current_user_id),
):
    """
    Translate text to the target language using Google Translate (free tier).
    Supports: French, Spanish, German, Japanese, Arabic, Hindi, Portuguese,
    Chinese, Italian, Russian, Korean, Dutch.
    """
    svc = NLPService()
    return svc.translate(body.text, body.target_language)
