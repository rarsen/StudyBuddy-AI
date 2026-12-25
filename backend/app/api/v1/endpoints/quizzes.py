"""Self-check quiz endpoints: generate from a document, take, grade."""

from typing import List, Optional

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.models import Quiz, User
from app.db.session import get_db
from app.schemas.quiz import (
    QuizGenerateRequest,
    QuizHistoryItem,
    QuizPublic,
    QuizQuestionPublic,
    QuizResult,
    QuizSubmitRequest,
)
from app.services.quiz_service import quiz_service

router = APIRouter()


def _public(quiz: Quiz) -> QuizPublic:
    generator = quiz.questions[0].topic if quiz.questions else "llm"
    return QuizPublic(
        id=quiz.id,
        title=quiz.title,
        source_document_id=quiz.source_document_id,
        generator=generator or "llm",
        questions=[QuizQuestionPublic.model_validate(q) for q in quiz.questions],
        created_at=quiz.created_at,
    )


@router.post(
    "/generate",
    response_model=QuizPublic,
    status_code=status.HTTP_201_CREATED,
    summary="Generate a multiple-choice quiz from one of the user's documents",
)
def generate_quiz(
    payload: QuizGenerateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    quiz = quiz_service.generate(
        db,
        current_user,
        payload.document_id,
        n=payload.num_questions,
        lang=payload.lang,
        provider=payload.provider,
    )
    return _public(quiz)


@router.get("/history", response_model=List[QuizHistoryItem], summary="Recent quiz results")
def quiz_history(
    document_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return quiz_service.history(db, current_user, document_id)


@router.get("/{quiz_id}", response_model=QuizPublic, summary="Get a quiz (without answers)")
def get_quiz(
    quiz_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return _public(quiz_service.get(db, current_user, quiz_id))


@router.post(
    "/{quiz_id}/submit",
    response_model=QuizResult,
    summary="Submit answers; graded server-side, attempt is saved",
)
def submit_quiz(
    quiz_id: int,
    payload: QuizSubmitRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return quiz_service.submit(db, current_user, quiz_id, payload.answers)
