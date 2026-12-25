"""
Quiz service — "Test yourself" quizzes generated from a student's document.

Pipeline:
    1. Pick N chunks spread evenly across the document (so the quiz covers
       the whole text, not just the first pages).
    2. Ask the LLM for multiple-choice questions in strict JSON, each tied to
       the excerpt it was built from (provenance → the UI can show the source
       passage and page after grading).
    3. Validate the JSON defensively (small/local models make mistakes) and
       persist Quiz + QuizQuestion rows.
    4. Grading happens server-side: correct answers are never sent to the
       client before submission, so the quiz can't be "solved" from DevTools.

Offline fallback (no API key): deterministic cloze questions — a key word is
blanked out of a sentence and the distractors are other key words from the
same document. Less clever than an LLM, but the whole feature stays demoable.
"""

from __future__ import annotations

import logging
import random
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import (
    Document,
    DocumentChunk,
    DocumentStatus,
    QuestionType,
    Quiz,
    QuizAttempt,
    QuizQuestion,
    QuizStatus,
    User,
)
from app.services.ai_service import ai_service

logger = logging.getLogger(__name__)

LANG_NAMES = {"uk": "Ukrainian", "en": "English"}

QUIZ_SYSTEM_PROMPT = """You are an exam author. Write multiple-choice questions that test UNDERSTANDING of the excerpts (not trivia like page numbers).
Rules:
- Exactly {n} questions, each based on ONE excerpt; use different excerpts where possible.
- 4 options per question, exactly one correct. Distractors must be plausible.
- Short explanation (1–2 sentences) of why the correct option is right.
- Write questions, options and explanations in {lang}.
Return ONLY JSON:
{{"questions":[{{"question":"...","options":["...","...","...","..."],"correct_index":0,"explanation":"...","excerpt":1}}]}}
"excerpt" is the number of the excerpt the question is based on."""


class QuizService:
    # ------------------------------------------------------------------ #
    # Helpers
    # ------------------------------------------------------------------ #

    @staticmethod
    def _get_ready_document(db: Session, user: User, document_id: int) -> Document:
        doc = (
            db.query(Document)
            .filter(Document.id == document_id, Document.user_id == user.id)
            .first()
        )
        if not doc:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found")
        if doc.status != DocumentStatus.READY:
            raise HTTPException(status.HTTP_409_CONFLICT, "Document is not indexed yet")
        return doc

    @staticmethod
    def _spread_chunks(db: Session, doc: Document, n: int) -> List[DocumentChunk]:
        chunks = (
            db.query(DocumentChunk)
            .filter(DocumentChunk.document_id == doc.id)
            .order_by(DocumentChunk.chunk_index)
            .all()
        )
        # Skip near-empty chunks (title pages, tables of contents).
        chunks = [c for c in chunks if len((c.content or "").strip()) > 120] or chunks
        if len(chunks) <= n:
            return chunks
        step = len(chunks) / n
        return [chunks[int(i * step)] for i in range(n)]

    @staticmethod
    def _source_of(chunk: DocumentChunk, doc: Document) -> Dict[str, Any]:
        snippet = (chunk.content or "").strip()
        return {
            "chunk_id": chunk.id,
            "document_id": doc.id,
            "document_title": doc.title,
            "page": chunk.page,
            "snippet": snippet[:600] + ("…" if len(snippet) > 600 else ""),
        }

    @staticmethod
    def _validate(raw: Dict[str, Any], n_excerpts: int) -> List[Dict[str, Any]]:
        """Keep only well-formed questions; normalise types."""
        out: List[Dict[str, Any]] = []
        for q in (raw or {}).get("questions", []) or []:
            try:
                question = str(q["question"]).strip()
                options = [str(o).strip() for o in q["options"]][:4]
                correct = int(q["correct_index"])
                excerpt = int(q.get("excerpt", 1))
            except (KeyError, TypeError, ValueError):
                continue
            if not question or len(options) < 3 or not (0 <= correct < len(options)):
                continue
            if len(set(o.lower() for o in options)) < len(options):
                continue  # duplicate options
            # LLMs put the right answer first far too often — shuffle so the
            # position of the correct option carries no signal.
            answer = options[correct]
            random.shuffle(options)
            correct = options.index(answer)
            out.append(
                {
                    "question": question,
                    "options": options,
                    "correct_index": correct,
                    "explanation": str(q.get("explanation", "")).strip(),
                    "excerpt": min(max(excerpt, 1), n_excerpts),
                }
            )
        return out

    # ------------------------------------------------------------------ #
    # Generators
    # ------------------------------------------------------------------ #

    @staticmethod
    def _llm_questions(
        chunks: List[DocumentChunk], n: int, lang: str, provider: Optional[str]
    ) -> List[Dict[str, Any]]:
        excerpts = "\n\n".join(
            f"[Excerpt {i}]\n{(c.content or '').strip()[:1200]}"
            for i, c in enumerate(chunks, start=1)
        )
        system = QUIZ_SYSTEM_PROMPT.format(n=n, lang=LANG_NAMES.get(lang, "English"))
        result = ai_service.complete_json(system, excerpts, max_tokens=1800, provider=provider)
        return QuizService._validate(result["data"], len(chunks))

    _WORD_RE = re.compile(r"[A-Za-zА-Яа-яІіЇїЄєҐґ'’-]{6,}")

    @staticmethod
    def _cloze_questions(chunks: List[DocumentChunk], n: int, lang: str) -> List[Dict[str, Any]]:
        """Offline fallback: fill-in-the-blank questions built from the text itself."""
        rng = random.Random(sum(c.id for c in chunks))  # stable per document
        vocab = sorted({w for c in chunks for w in QuizService._WORD_RE.findall(c.content or "")})
        prompt_tpl = (
            "Яке слово пропущено у фрагменті?\n«{s}»" if lang == "uk"
            else "Which word is missing from the passage?\n“{s}”"
        )
        expl_tpl = (
            "У конспекті сказано: «{s}»" if lang == "uk" else "Your notes say: “{s}”"
        )
        out: List[Dict[str, Any]] = []
        for idx, c in enumerate(chunks, start=1):
            sentences = [
                s.strip() for s in re.split(r"(?<=[.!?])\s+", c.content or "")
                if 50 <= len(s.strip()) <= 260
            ]
            rng.shuffle(sentences)
            for sent in sentences:
                words = QuizService._WORD_RE.findall(sent)
                if not words:
                    continue
                answer = max(words, key=len)
                distractors = [w for w in vocab if w.lower() != answer.lower()]
                if len(distractors) < 3:
                    continue
                options = rng.sample(distractors, 3) + [answer]
                rng.shuffle(options)
                out.append(
                    {
                        "question": prompt_tpl.format(s=sent.replace(answer, "_____", 1)),
                        "options": options,
                        "correct_index": options.index(answer),
                        "explanation": expl_tpl.format(s=sent),
                        "excerpt": idx,
                    }
                )
                break
            if len(out) >= n:
                break
        return out

    # ------------------------------------------------------------------ #
    # Public API
    # ------------------------------------------------------------------ #

    def generate(
        self,
        db: Session,
        user: User,
        document_id: int,
        n: Optional[int] = None,
        lang: str = "uk",
        provider: Optional[str] = None,
    ) -> Quiz:
        n = max(3, min(n or settings.QUIZ_QUESTIONS, 10))
        doc = self._get_ready_document(db, user, document_id)
        chunks = self._spread_chunks(db, doc, n)
        if not chunks:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Document has no text")

        generator = "llm"
        try:
            questions = self._llm_questions(chunks, n, lang, provider)
        except Exception as e:
            logger.warning("LLM quiz generation unavailable (%s) — using cloze fallback", e)
            questions = []
        if len(questions) < 2:
            questions = self._cloze_questions(chunks, n, lang)
            generator = "offline"
        if not questions:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                "Could not build questions from this document",
            )

        quiz = Quiz(
            user_id=user.id,
            title=doc.title[:240],
            subject=doc.subject,
            status=QuizStatus.READY,
            source_document_id=doc.id,
        )
        db.add(quiz)
        db.flush()
        for i, q in enumerate(questions[:n]):
            chunk = chunks[q["excerpt"] - 1]
            db.add(
                QuizQuestion(
                    quiz_id=quiz.id,
                    order_index=i,
                    type=QuestionType.MCQ,
                    prompt=q["question"],
                    choices=q["options"],
                    correct_choice=q["correct_index"],
                    explanation=q["explanation"],
                    topic=generator,
                    source=self._source_of(chunk, doc),
                )
            )
        db.commit()
        db.refresh(quiz)
        return quiz

    def get(self, db: Session, user: User, quiz_id: int) -> Quiz:
        quiz = db.query(Quiz).filter(Quiz.id == quiz_id, Quiz.user_id == user.id).first()
        if not quiz:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Quiz not found")
        return quiz

    def submit(self, db: Session, user: User, quiz_id: int, answers: List[Optional[int]]) -> Dict[str, Any]:
        quiz = self.get(db, user, quiz_id)
        results = []
        earned = 0
        for i, q in enumerate(quiz.questions):
            given = answers[i] if i < len(answers) else None
            correct = given is not None and given == q.correct_choice
            earned += 1 if correct else 0
            results.append(
                {
                    "question_id": q.id,
                    "given": given,
                    "correct_index": q.correct_choice,
                    "correct": correct,
                    "explanation": q.explanation,
                    "source": q.source,
                }
            )
        total = len(quiz.questions) or 1
        attempt = QuizAttempt(
            quiz_id=quiz.id,
            user_id=user.id,
            score=earned / total,
            total_points=float(total),
            earned_points=float(earned),
            answers=[{"question_id": r["question_id"], "answer": r["given"], "correct": r["correct"]} for r in results],
            completed_at=datetime.now(timezone.utc),
        )
        db.add(attempt)
        db.commit()
        return {
            "quiz_id": quiz.id,
            "score": earned / total,
            "earned": earned,
            "total": total,
            "results": results,
        }

    def history(self, db: Session, user: User, document_id: Optional[int] = None) -> List[Dict[str, Any]]:
        q = db.query(QuizAttempt, Quiz).join(Quiz, Quiz.id == QuizAttempt.quiz_id).filter(
            QuizAttempt.user_id == user.id
        )
        if document_id:
            q = q.filter(Quiz.source_document_id == document_id)
        rows = q.order_by(QuizAttempt.completed_at.desc()).limit(20).all()
        return [
            {
                "quiz_id": quiz.id,
                "title": quiz.title,
                "document_id": quiz.source_document_id,
                "score": a.score,
                "earned": a.earned_points,
                "total": a.total_points,
                "completed_at": a.completed_at,
            }
            for a, quiz in rows
        ]


quiz_service = QuizService()
