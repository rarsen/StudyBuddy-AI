"""Pydantic schemas for self-check quizzes."""

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class QuizGenerateRequest(BaseModel):
    document_id: int
    num_questions: Optional[int] = Field(None, ge=3, le=10)
    lang: Literal["uk", "en"] = "uk"
    provider: Literal["cloud", "local"] = "cloud"


class QuizQuestionPublic(BaseModel):
    """A question as shown BEFORE submission — no correct answer included."""
    id: int
    order_index: int
    prompt: str
    choices: List[str]

    model_config = ConfigDict(from_attributes=True)


class QuizPublic(BaseModel):
    id: int
    title: str
    source_document_id: Optional[int] = None
    generator: str = "llm"  # "llm" or "offline" (cloze fallback)
    questions: List[QuizQuestionPublic]
    created_at: datetime


class QuizSubmitRequest(BaseModel):
    # One entry per question, in order; null = skipped.
    answers: List[Optional[int]]


class QuestionResult(BaseModel):
    question_id: int
    given: Optional[int] = None
    correct_index: int
    correct: bool
    explanation: Optional[str] = None
    source: Optional[Dict[str, Any]] = None


class QuizResult(BaseModel):
    quiz_id: int
    score: float
    earned: int
    total: int
    results: List[QuestionResult]


class QuizHistoryItem(BaseModel):
    quiz_id: int
    title: str
    document_id: Optional[int] = None
    score: float
    earned: float
    total: float
    completed_at: Optional[datetime] = None
