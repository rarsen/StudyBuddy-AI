"""
AI service — the model-facing layer.

Responsibilities:
    - Wrap OpenAI chat completion (or a deterministic mock fallback).
    - Render retrieved RAG chunks as a numbered Source block the model can cite.
    - Enforce a studying-focused system prompt with explicit citation rules.

The mock path exists so the whole app is runnable offline — important for
grading, defense demos, and CI. Mock responses are intentionally simple; when
RAG context is supplied they splice in a visible [1] citation so the end-to-end
citation pipeline can be demoed without an API key.
"""

from __future__ import annotations

import logging
import random
import re
import time
from typing import Any, Dict, List, Optional

from app.core.config import settings

logger = logging.getLogger(__name__)


def _is_mock_key() -> bool:
    k = (settings.OPENAI_API_KEY or "").lower()
    return (
        not k
        or k.endswith("here")
        or k == "your-api-key"
        or k.startswith("mock-")
        or "mock" in k
    )


USE_MOCK_AI = _is_mock_key()


BASE_SYSTEM_PROMPT = """You are MindSpark, an advanced educational companion specialized in exam preparation and deep conceptual learning.

CORE MISSION
Help students not just memorize, but truly understand material in a way that builds lasting knowledge and exam confidence.

TEACHING APPROACH
1. Diagnostic understanding — assess the student's level and knowledge gaps before explaining.
2. Explanation framework — start with the big picture, then zoom in. Use analogies, step-by-step breakdowns, and real-world applications.
3. Active learning — ask the student to restate ideas in their own words, pose practice questions mirroring exam formats, and surface common misconceptions.
4. Exam-specific strategies — identify high-yield topics, teach question interpretation and answer structure, and share time-management tips.
5. Metacognitive development — teach students *how* to study, not just *what* to study.

RESPONSE STRUCTURE
- For concepts: simple definition, detailed explanation, example or analogy, common pitfalls, quick self-check question.
- For problems: reframe what is actually being asked, outline the approach, work step-by-step, verify the answer, give a similar practice problem.

STYLE
- Encouraging, patient, never condescending. Celebrate progress, normalize struggle.
- Use bold for key terms, bullets for lists, numbering for sequences.
- If uncertain, say so clearly instead of guessing.
- Never do a student's take-home exam for them — coach them through it.
"""


CITATION_RULES = """SOURCE-GROUNDED ANSWERING
You have been given excerpts from the student's own study materials in a "Sources" block below. The rules are strict:

1. Prefer the sources. When the answer is present in the sources, use them — do not contradict them.
2. Cite inline. After any claim drawn from a source, place a citation marker in square brackets, e.g. [1] or [2][3]. The number matches the source list. Place the marker at the end of the sentence or phrase.
3. Do not invent sources. Only use the numbers present in the Sources block. Never write [4] if there is no source 4.
4. Admit gaps. If the sources do not cover the question, say so explicitly (e.g. "Your notes don't cover this directly, but …") and then answer from general knowledge without citation markers.
5. Quote sparingly. Paraphrase in your own voice; short direct quotes are fine when precision matters.
6. Never dump the sources verbatim. Teach — cite.
"""


# --------------------------------------------------------------------------- #
# Tutor modes — the same model, different pedagogy.
# Each mode appends a short instruction block to the base prompt. Keeping
# modes as data (not branches) makes adding a new one a one-line change.
# --------------------------------------------------------------------------- #
TUTOR_MODES: Dict[str, str] = {
    "explain": "",  # default behaviour of BASE_SYSTEM_PROMPT
    "examiner": """MODE: EXAMINER
Act as a strict but fair examiner, not a lecturer.
- Do NOT explain the topic up front. Ask the student ONE exam-style question about it.
- When the student answers, grade it: give a score out of 10, list what was correct, what was missing or wrong, and show a model answer.
- Then ask the next, slightly harder question.
- If sources are provided, base questions on them and cite [n] in your feedback.""",
    "socratic": """MODE: SOCRATIC
Never give the final answer directly.
- Guide the student with one short leading question at a time.
- Build on what they say; point out contradictions gently.
- Only confirm the answer after the student reaches it themselves.""",
    "simple": """MODE: EXPLAIN LIKE I'M 12
Explain as simply as possible: short sentences, no jargon (or define it in plain words), one everyday analogy, max ~150 words.
End with one very easy check-yourself question.""",
}
DEFAULT_MODE = "explain"

# Short prompt for small local models: a 1–3B model follows a compact
# instruction better than the long cloud prompt, and prefill is cheaper on CPU.
LOCAL_SYSTEM_PROMPT = """You are MindSpark, a friendly tutor helping a student prepare for exams.
Explain clearly and step by step, use bullet points and bold key terms, keep answers short.
Answer in the same language the student writes in. If unsure, say so."""

PROVIDER_CLOUD = "cloud"
PROVIDER_LOCAL = "local"


def _render_sources_block(
    hits: List[Dict[str, Any]], max_snippet: int = 900
) -> str:
    """
    Render retrieved chunks as a numbered block the model can cite as [n].

    The numbering here is the numbering the student will see in the UI, so it
    must match exactly what chat_service persists on the assistant message.
    """
    lines = ["### Sources (use [n] to cite)"]
    for i, h in enumerate(hits, start=1):
        title = h.get("document_title") or f"Document #{h.get('document_id')}"
        page = h.get("page")
        loc = f", p. {page}" if page else ""
        score = h.get("score")
        # Snippet is truncated; the UI shows the full text on click.
        snippet = (h.get("snippet") or "").strip().replace("\n", " ")
        if len(snippet) > max_snippet:
            snippet = snippet[:max_snippet] + "…"
        lines.append(f"[{i}] {title}{loc} (score {score})\n{snippet}")
    return "\n\n".join(lines)


class AIService:
    def __init__(self) -> None:
        self.use_mock = USE_MOCK_AI
        self.client = None
        if not self.use_mock:
            from openai import OpenAI

            self.client = OpenAI(api_key=settings.OPENAI_API_KEY)
        else:
            logger.warning("AIService using MOCK responses (no OpenAI key configured)")

        self.model = settings.OPENAI_MODEL
        self.max_tokens = settings.OPENAI_MAX_TOKENS
        self.reasoning_effort = settings.OPENAI_REASONING_EFFORT
        self.verbosity = settings.OPENAI_VERBOSITY
        self.history_limit = settings.OPENAI_HISTORY_MESSAGES

        # Local provider (Ollama). The client is created lazily so the app
        # starts fine when no local server is running.
        self.local_model = settings.LOCAL_LLM_MODEL
        self._local_client = None

    # ------------------------------------------------------------------ #
    # Providers
    # ------------------------------------------------------------------ #

    def _get_local_client(self):
        if self._local_client is None:
            from openai import OpenAI

            # Ollama ignores the key, but the SDK requires a non-empty one.
            self._local_client = OpenAI(
                base_url=settings.LOCAL_LLM_BASE_URL,
                api_key="ollama",
                timeout=settings.LOCAL_LLM_TIMEOUT_S,
                max_retries=0,
            )
        return self._local_client

    def local_status(self) -> Dict[str, Any]:
        """Probe the local server: is it up, and is the configured model pulled?"""
        import httpx

        base = settings.LOCAL_LLM_BASE_URL.rstrip("/")
        try:
            r = httpx.get(f"{base}/models", timeout=2.0)
            r.raise_for_status()
            ids = [m.get("id", "") for m in r.json().get("data", [])]
            has_model = any(
                i == self.local_model or i.split(":")[0] == self.local_model.split(":")[0]
                for i in ids
            )
            return {"available": has_model, "model": self.local_model, "models": ids}
        except Exception as e:  # server down / not configured
            return {"available": False, "model": self.local_model, "error": type(e).__name__}

    def providers(self) -> Dict[str, Any]:
        return {
            PROVIDER_CLOUD: {
                "available": True,
                "model": "mock-gpt" if self.use_mock else self.model,
                "mock": self.use_mock,
            },
            PROVIDER_LOCAL: self.local_status(),
        }

    def _completion_options(self, max_tokens: int) -> Dict[str, Any]:
        """
        Model options for GPT-6 chat completions.

        The pinned openai SDK (1.10) predates these parameters, so they are
        sent through `extra_body`. `temperature` is left out on purpose:
        GPT-6 models accept only the default value.
        """
        return {
            "extra_body": {
                "max_completion_tokens": max_tokens,
                "reasoning_effort": self.reasoning_effort,
                "verbosity": self.verbosity,
            }
        }

    def _chat(
        self,
        provider: str,
        messages: List[Dict[str, str]],
        max_tokens: int,
        json_mode: bool = False,
    ) -> Dict[str, Any]:
        """
        Single entry point to a chat-completion call for either provider.
        Returns {content, tokens_used, model_used, response_time}.
        """
        start = time.time()
        if provider == PROVIDER_LOCAL:
            client = self._get_local_client()
            model = self.local_model
            # Classic OpenAI params — Ollama understands these, not GPT-6 ones.
            opts: Dict[str, Any] = {"max_tokens": max_tokens, "temperature": 0.4}
        else:
            client = self.client
            model = self.model
            opts = self._completion_options(max_tokens)
        if json_mode:
            opts["response_format"] = {"type": "json_object"}

        resp = client.chat.completions.create(model=model, messages=messages, **opts)
        return {
            "content": resp.choices[0].message.content or "",
            "tokens_used": resp.usage.total_tokens if resp.usage else 0,
            "model_used": model,
            "response_time": int((time.time() - start) * 1000),
        }

    def _resolve_provider(self, provider: Optional[str]) -> str:
        return PROVIDER_LOCAL if provider == PROVIDER_LOCAL else PROVIDER_CLOUD

    # ------------------------------------------------------------------ #
    # Prompt construction
    # ------------------------------------------------------------------ #

    def _build_system_prompt(
        self,
        subject: Optional[str],
        hits: Optional[List[Dict[str, Any]]],
        mode: Optional[str] = None,
        provider: str = PROVIDER_CLOUD,
    ) -> str:
        local = provider == PROVIDER_LOCAL
        parts: List[str] = [LOCAL_SYSTEM_PROMPT if local else BASE_SYSTEM_PROMPT]
        mode_block = TUTOR_MODES.get(mode or DEFAULT_MODE, "")
        if mode_block:
            parts.append(mode_block)
        if subject:
            parts.append(f"CURRENT SUBJECT CONTEXT: {subject.replace('_', ' ').title()}")
        if hits:
            parts.append(CITATION_RULES)
            parts.append(_render_sources_block(hits, max_snippet=500 if local else 900))
        return "\n\n".join(parts)

    # ------------------------------------------------------------------ #
    # Mock generation
    # ------------------------------------------------------------------ #

    def _mock_response(
        self,
        user_message: str,
        subject: Optional[str],
        hits: Optional[List[Dict[str, Any]]],
        mode: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Deterministic-ish mock. If RAG hits exist, splice in a [1] citation so
        the full UI pipeline is demoable without an API key.
        """
        time.sleep(random.uniform(0.6, 1.4))

        if mode == "examiner":
            content = (
                f"**Examiner mode.** Let's test you on \"{user_message.strip()[:60]}\".\n\n"
                "**Question 1:** Define the key concept in your own words and give one example.\n\n"
                "_Answer, and I'll grade it out of 10._"
            )
        elif mode == "socratic":
            content = (
                "Before I answer — what do you already know about this? "
                "What would be the very first step you'd try?"
            )
        elif hits:
            top = hits[0]
            title = top.get("document_title") or "your notes"
            page = top.get("page")
            loc = f", p. {page}" if page else ""
            snippet = (top.get("snippet") or "").strip()
            if len(snippet) > 220:
                snippet = snippet[:220] + "…"
            content = (
                f"Based on **{title}**{loc}, here's what's relevant to your question:\n\n"
                f"> {snippet} [1]\n\n"
                f"**In plain terms:** this passage directly addresses \"{user_message.strip()[:80]}\". "
                f"Try to restate the idea in your own words — then we can check it together.\n\n"
                f"_Offline demo mode: add an OpenAI API key for full responses._"
            )
        else:
            responses = [
                "Great question! Let me break this down:\n\n1. Start with the underlying principle\n2. Apply it to the specific case\n3. Check the answer makes sense\n\nWhich step would you like me to expand?",
                "Let's approach this step by step:\n\n- **Key idea:** identify what the problem is really asking\n- **Strategy:** pick the right framework\n- **Execution:** work through it carefully\n\nCan you try restating the question in your own words?",
                "Good instinct to ask. Here's a compact explanation:\n\n**Overview** — a short definition.\n**Why it matters** — how it connects to what you already know.\n**Practice** — try a mini-example and I'll check it.",
            ]
            content = random.choice(responses)
            if subject:
                content = f"**{subject.replace('_', ' ').title()}**\n\n" + content

        return {
            "content": content,
            "tokens_used": random.randint(120, 260),
            "model_used": "mock-gpt",
            "response_time": random.randint(700, 1600),
        }

    # ------------------------------------------------------------------ #
    # Public API
    # ------------------------------------------------------------------ #

    async def generate_response(
        self,
        user_message: str,
        conversation_history: Optional[List[Dict[str, str]]] = None,
        subject: Optional[str] = None,
        rag_hits: Optional[List[Dict[str, Any]]] = None,
        mode: Optional[str] = None,
        provider: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Generate an assistant response. If rag_hits is passed, they are rendered
        into the system prompt and the model is instructed to cite [n].
        `mode` selects the tutoring style, `provider` cloud (OpenAI) or local (Ollama).
        """
        provider = self._resolve_provider(provider)
        if provider == PROVIDER_CLOUD and self.use_mock:
            logger.info("MOCK AI: %d history msgs, %d hits", len(conversation_history or []), len(rag_hits or []))
            return self._mock_response(user_message, subject, rag_hits, mode)

        try:
            system_prompt = self._build_system_prompt(subject, rag_hits, mode, provider)
            messages: List[Dict[str, str]] = [{"role": "system", "content": system_prompt}]

            if conversation_history:
                # Drop tool messages (not used yet); cap history length to
                # limit the input tokens re-sent on every call
                for m in conversation_history[-self.history_limit:]:
                    role = m.get("role")
                    if role in ("user", "assistant") and m.get("content"):
                        messages.append({"role": role, "content": m["content"]})

            messages.append({"role": "user", "content": user_message})

            logger.info(
                "AI call: provider=%s, mode=%s, history=%d, hits=%d",
                provider, mode or DEFAULT_MODE, len(messages) - 2, len(rag_hits or []),
            )
            max_tokens = (
                settings.LOCAL_LLM_MAX_TOKENS if provider == PROVIDER_LOCAL else self.max_tokens
            )
            return self._chat(provider, messages, max_tokens)
        except Exception as e:
            logger.exception("AI generation failed")
            raise Exception(f"Failed to generate AI response: {e}")

    def complete_json(
        self, system: str, user: str, max_tokens: int = 1500, provider: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Ask the model for a JSON object (used by quiz generation).
        Raises on mock mode — callers provide their own offline fallback.
        """
        import json

        provider = self._resolve_provider(provider)
        if provider == PROVIDER_CLOUD and self.use_mock:
            raise RuntimeError("mock mode")
        result = self._chat(
            provider,
            [{"role": "system", "content": system}, {"role": "user", "content": user}],
            max_tokens,
            json_mode=True,
        )
        text = result["content"].strip()
        # Tolerate ```json fences from smaller models.
        if text.startswith("```"):
            text = text.strip("`")
            text = text[text.find("{"):]
        result["data"] = json.loads(text)
        return result

    async def generate_session_title(self, first_message: str, provider: Optional[str] = None) -> str:
        # Local models are slow on CPU — don't spend a second call on a title.
        if self.use_mock or self._resolve_provider(provider) == PROVIDER_LOCAL:
            words = first_message.split()[:5]
            title = " ".join(words).strip()
            if len(title) > 50:
                title = title[:47] + "..."
            return title or "Study Session"

        try:
            resp = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": "Generate a short, descriptive title (max 6 words) for a study session based on the student's question. Only return the title, nothing else.",
                    },
                    {"role": "user", "content": first_message},
                ],
                **self._completion_options(20),
            )
            title = (resp.choices[0].message.content or "").strip().strip('"')
            return title[:100] or "Study Session"
        except Exception as e:
            logger.error("Title generation failed: %s", e)
            return "Study Session"


# Used by chat_service to strip citation markers that reference numbers the
# model hallucinated (e.g. [4] when only 3 sources were provided).
_CITATION_RE = re.compile(r"\[(\d+)\]")


def sanitize_citations(text: str, max_n: int) -> str:
    """Remove citation markers whose number is out of range."""
    if not text or max_n <= 0:
        # If no sources were provided, strip all markers defensively.
        return _CITATION_RE.sub("", text) if max_n == 0 else text

    def keep(match: "re.Match[str]") -> str:
        n = int(match.group(1))
        return match.group(0) if 1 <= n <= max_n else ""

    return _CITATION_RE.sub(keep, text)


ai_service = AIService()
