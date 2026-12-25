# -*- coding: utf-8 -*-
"""
Генерація UML-діаграм для звіту MindSpark за допомогою matplotlib.
Створює 4 PNG: компонентна, діяльності, послідовності, ER.
DejaVu Sans підтримує кирилицю — окремі шрифти не потрібні.
"""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

plt.rcParams["font.family"] = "DejaVu Sans"

OUT = os.path.join(os.path.dirname(__file__), "img")
os.makedirs(OUT, exist_ok=True)

# Палітра
C_FRONT = "#dbeafe"; E_FRONT = "#2563eb"
C_BACK = "#ede9fe"; E_BACK = "#7c3aed"
C_DB = "#dcfce7"; E_DB = "#16a34a"
C_EXT = "#fef3c7"; E_EXT = "#d97706"
C_NEUT = "#f1f5f9"; E_NEUT = "#475569"


def box(ax, x, y, w, h, text, fc, ec, fs=10, bold=True):
    p = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.06",
                       linewidth=1.6, edgecolor=ec, facecolor=fc, zorder=2)
    ax.add_patch(p)
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center",
            fontsize=fs, fontweight="bold" if bold else "normal",
            color="#0f172a", zorder=3, wrap=True)


def arrow(ax, p1, p2, text="", style="-|>", color="#334155", fs=8, rad=0.0, ls="-"):
    a = FancyArrowPatch(p1, p2, arrowstyle=style, mutation_scale=14,
                        linewidth=1.4, color=color, zorder=1,
                        connectionstyle=f"arc3,rad={rad}", linestyle=ls)
    ax.add_patch(a)
    if text:
        mx, my = (p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2
        ax.text(mx, my + 0.12, text, ha="center", va="bottom", fontsize=fs,
                color="#334155", zorder=4,
                bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.85))


def setup(w=12, h=8):
    fig, ax = plt.subplots(figsize=(w, h), dpi=150)
    ax.set_xlim(0, 12); ax.set_ylim(0, 8)
    ax.axis("off")
    return fig, ax


# --------------------------------------------------------------------------- #
# 1. Компонентна діаграма
# --------------------------------------------------------------------------- #
def component():
    fig, ax = setup(12, 8)
    # Frontend
    box(ax, 0.4, 5.3, 3.4, 2.3, "", C_FRONT, E_FRONT)
    ax.text(2.1, 7.3, "Frontend (React SPA)", ha="center", fontsize=11, fontweight="bold", color=E_FRONT)
    for i, lbl in enumerate(["Сторінки: Dashboard,\nChat, Documents, Profile",
                              "Контексти: Auth /\nTheme / I18n",
                              "Axios API-клієнт\n(JWT interceptor)"]):
        box(ax, 0.6, 6.4 - i * 0.55, 3.0, 0.45, lbl, "#ffffff", E_FRONT, fs=7.5, bold=False)

    # Backend
    box(ax, 4.6, 4.9, 3.6, 2.7, "", C_BACK, E_BACK)
    ax.text(6.4, 7.3, "Backend (FastAPI)", ha="center", fontsize=11, fontweight="bold", color=E_BACK)
    for i, lbl in enumerate(["Роутери: auth, chat,\ndocuments, quizzes, users",
                              "Сервіси: chat, ai, rag,\nquiz, embedding, user",
                              "Security: JWT + bcrypt",
                              "AI-провайдери: cloud / local"]):
        box(ax, 4.8, 6.5 - i * 0.52, 3.2, 0.42, lbl, "#ffffff", E_BACK, fs=7.5, bold=False)

    # Database
    box(ax, 9.0, 5.6, 2.6, 1.5, "PostgreSQL 15\n+ pgvector\n\nтаблиці + векторні\nembeddings", C_DB, E_DB, fs=8.5)

    # OpenAI
    box(ax, 9.0, 3.0, 2.6, 1.5, "OpenAI API\n\nGPT (чат)\ntext-embedding-3", C_EXT, E_EXT, fs=8.5)

    # Local LLM (Ollama)
    box(ax, 9.0, 0.6, 2.6, 1.7, "Ollama (локально)\n\nQwen2.5-1.5B\n(open-weights,\nHugging Face)", "#d1fae5", "#059669", fs=8.5)

    # Browser/localStorage
    box(ax, 0.6, 3.4, 3.0, 1.0, "Браузер користувача\nlocalStorage: JWT,\nтема, мова", C_NEUT, E_NEUT, fs=8)

    arrow(ax, (3.8, 6.3), (4.6, 6.3), "HTTP / REST\n(JSON, Bearer JWT)", fs=8)
    arrow(ax, (8.2, 6.4), (9.0, 6.4), "SQL / pgvector", fs=8)
    arrow(ax, (8.2, 5.4), (9.0, 3.9), "embeddings\n+ chat", fs=8, rad=-0.2)
    arrow(ax, (7.2, 4.9), (9.0, 1.5), "OpenAI-сумісний\nAPI (офлайн)", fs=8, rad=0.25, color="#059669")
    arrow(ax, (2.1, 5.3), (2.1, 4.4), "", color=E_FRONT)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "component.png"), bbox_inches="tight")
    plt.close(fig)


# --------------------------------------------------------------------------- #
# 2. Діаграма діяльності
# --------------------------------------------------------------------------- #
def activity():
    fig, ax = setup(9, 11)
    ax.set_xlim(0, 9); ax.set_ylim(0, 11)
    CX = 3.0  # центр головної колонки

    def node(y, text, fc=C_FRONT, ec=E_FRONT, w=3.6, h=0.68, x=None):
        x = CX - w / 2 if x is None else x
        box(ax, x, y, w, h, text, fc, ec, fs=8.5)

    # старт
    ax.add_patch(plt.Circle((CX, 10.5), 0.16, color="#0f172a", zorder=3))
    node(9.55, "Відкриття застосунку")
    node(8.55, "Реєстрація / Вхід\n(видається JWT)", C_BACK, E_BACK)
    node(7.55, "Dashboard: список\nсесій + статистика")

    # розгалуження (ромб)
    ax.add_patch(plt.Polygon([(CX, 7.15), (CX + 1.35, 6.5), (CX, 5.85), (CX - 1.35, 6.5)],
                 closed=True, fc=C_EXT, ec=E_EXT, lw=1.6, zorder=2))
    ax.text(CX, 6.5, "Є власні\nматеріали?", ha="center", va="center", fontsize=8.5, fontweight="bold")

    # гілка "так" — права колонка (RAG)
    RX = 6.7
    box(ax, RX - 1.5, 4.9, 3.0, 0.72, "Завантажити документ\n(PDF/TXT/MD)", C_DB, E_DB, fs=8)
    box(ax, RX - 1.5, 3.8, 3.0, 0.72, "Індексація: чанкінг →\nembeddings → pgvector", C_DB, E_DB, fs=8)
    box(ax, RX - 1.5, 2.7, 3.0, 0.72, "Чат, прив'язаний\nдо документа (RAG)", C_BACK, E_BACK, fs=8)

    # гілка "ні" — головна колонка
    node(4.0, "Звичайний\nнавчальний чат", C_BACK, E_BACK)

    # злиття та фінал
    node(1.7, "Відповідь AI: пояснення\n+ цитати [n] на джерела")
    ax.add_patch(plt.Circle((CX, 0.7), 0.18, fc="white", ec="#0f172a", lw=2, zorder=3))
    ax.add_patch(plt.Circle((CX, 0.7), 0.09, color="#0f172a", zorder=4))

    # стрілки головної колонки
    arrow(ax, (CX, 10.34), (CX, 10.23))
    arrow(ax, (CX, 9.55), (CX, 9.23))
    arrow(ax, (CX, 8.55), (CX, 8.23))
    arrow(ax, (CX, 7.55), (CX, 7.15))
    arrow(ax, (CX, 5.85), (CX, 4.68))      # ні ↓
    ax.text(CX + 0.2, 5.35, "ні", fontsize=8.5, color=E_NEUT)
    arrow(ax, (CX, 4.0), (CX, 2.42))
    arrow(ax, (CX, 1.7), (CX, 0.88))

    # гілка "так" праворуч
    arrow(ax, (CX + 1.35, 6.5), (RX, 6.5))
    arrow(ax, (RX, 6.5), (RX, 5.62))
    ax.text(CX + 1.5, 6.65, "так", fontsize=8.5, color=E_DB)
    arrow(ax, (RX, 4.9), (RX, 4.52))
    arrow(ax, (RX, 3.8), (RX, 3.42))
    arrow(ax, (RX, 2.7), (CX + 1.8, 2.06), rad=0.15)   # назад до "Відповідь AI"
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "activity.png"), bbox_inches="tight")
    plt.close(fig)


# --------------------------------------------------------------------------- #
# 3. Діаграма послідовностей
# --------------------------------------------------------------------------- #
def sequence():
    fig, ax = setup(13, 8.5)
    ax.set_xlim(0, 13); ax.set_ylim(0, 8.5)
    actors = [
        ("user", "Користувач", 1.2, C_NEUT, E_NEUT),
        ("front", "Frontend\n(React)", 3.6, C_FRONT, E_FRONT),
        ("back", "Backend\n(FastAPI)", 6.2, C_BACK, E_BACK),
        ("rag", "RAG /\npgvector", 8.8, C_DB, E_DB),
        ("ai", "OpenAI", 11.3, C_EXT, E_EXT),
    ]
    xs = {}
    for key, name, x, fc, ec in actors:
        box(ax, x - 0.95, 7.5, 1.9, 0.7, name, fc, ec, fs=9)
        ax.plot([x, x], [0.6, 7.5], color="#cbd5e1", lw=1.2, ls="--", zorder=0)
        xs[key] = x

    steps = [
        ("user", "front", "вводить запитання", 7.0),
        ("front", "back", "POST /api/chat/message (+JWT)", 6.4),
        ("back", "back", "перевірка JWT, запис повідомлення", 5.8),
        ("back", "rag", "retrieve: embed запит + пошук", 5.0),
        ("rag", "ai", "embeddings (text-embedding-3)", 4.4),
        ("rag", "back", "топ-k чанків (cosine)", 3.7),
        ("back", "ai", "chat completion + джерела", 3.0),
        ("ai", "back", "відповідь з маркерами [n]", 2.4),
        ("back", "back", "санітизація цитат, запис у БД", 1.8),
        ("back", "front", "user + assistant повідомлення", 1.2),
        ("front", "user", "рендер Markdown + джерела", 0.7),
    ]
    for a, b, txt, y in steps:
        x1, x2 = xs[a], xs[b]
        if a == b:
            ax.add_patch(FancyArrowPatch((x1, y), (x1 + 1.0, y), arrowstyle="-",
                         lw=1.3, color="#334155"))
            ax.add_patch(FancyArrowPatch((x1 + 1.0, y), (x1 + 1.0, y - 0.18), arrowstyle="-",
                         lw=1.3, color="#334155"))
            ax.add_patch(FancyArrowPatch((x1 + 1.0, y - 0.18), (x1, y - 0.18),
                         arrowstyle="-|>", mutation_scale=12, lw=1.3, color="#334155"))
            ax.text(x1 + 1.1, y + 0.05, txt, fontsize=7.5, ha="left", color="#334155")
        else:
            arrow(ax, (x1, y), (x2, y), "", fs=7.5)
            mx = (x1 + x2) / 2
            ax.text(mx, y + 0.08, txt, ha="center", va="bottom", fontsize=7.5, color="#334155",
                    bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.9))
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "sequence.png"), bbox_inches="tight")
    plt.close(fig)


def quiz_sequence():
    fig, ax = setup(13, 8.5)
    ax.set_xlim(0, 13); ax.set_ylim(0, 8.5)
    actors = [
        ("user", "Користувач", 1.2, C_NEUT, E_NEUT),
        ("front", "Frontend\n(Quiz.jsx)", 3.6, C_FRONT, E_FRONT),
        ("back", "Backend\n(QuizService)", 6.2, C_BACK, E_BACK),
        ("db", "PostgreSQL", 8.8, C_DB, E_DB),
        ("ai", "LLM", 11.3, C_EXT, E_EXT),
    ]
    xs = {}
    for key, name, x, fc, ec in actors:
        box(ax, x - 0.95, 7.5, 1.9, 0.7, name, fc, ec, fs=9)
        ax.plot([x, x], [0.4, 7.5], color="#cbd5e1", lw=1.2, ls="--", zorder=0)
        xs[key] = x
    steps = [
        ("user", "front", "«Перевір себе»", 7.0),
        ("front", "back", "POST /api/quizzes/generate", 6.45),
        ("back", "db", "N чанків, рівномірно по документу", 5.9),
        ("back", "ai", "excerpts + JSON-схема питань", 5.3),
        ("ai", "back", "{questions: [...]}", 4.75),
        ("back", "back", "валідація, перемішування, (офлайн: cloze)", 4.2),
        ("back", "db", "Quiz + QuizQuestion (+ source)", 3.6),
        ("back", "front", "питання БЕЗ правильних відповідей", 3.05),
        ("user", "front", "обирає відповіді", 2.5),
        ("front", "back", "POST /api/quizzes/{id}/submit", 1.95),
        ("back", "db", "оцінювання на сервері, QuizAttempt", 1.4),
        ("back", "front", "бал, пояснення, джерело у конспекті", 0.85),
    ]
    for a, b, txt, y in steps:
        x1, x2 = xs[a], xs[b]
        if a == b:
            ax.add_patch(FancyArrowPatch((x1, y), (x1 + 1.0, y), arrowstyle="-", lw=1.3, color="#334155"))
            ax.add_patch(FancyArrowPatch((x1 + 1.0, y), (x1 + 1.0, y - 0.18), arrowstyle="-", lw=1.3, color="#334155"))
            ax.add_patch(FancyArrowPatch((x1 + 1.0, y - 0.18), (x1, y - 0.18),
                         arrowstyle="-|>", mutation_scale=12, lw=1.3, color="#334155"))
            ax.text(x1 + 1.1, y + 0.05, txt, fontsize=7.5, ha="left", color="#334155")
        else:
            arrow(ax, (x1, y), (x2, y), "", fs=7.5)
            ax.text((x1 + x2) / 2, y + 0.08, txt, ha="center", va="bottom", fontsize=7.5, color="#334155",
                    bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.9))
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "quiz_sequence.png"), bbox_inches="tight")
    plt.close(fig)


# --------------------------------------------------------------------------- #
# 4. ER-діаграма
# --------------------------------------------------------------------------- #
def er():
    fig, ax = setup(12, 12)
    ax.set_xlim(0, 12); ax.set_ylim(-3.6, 8.5)

    def entity(x, y, title, fields, fc, ec, w=3.0):
        h = 0.55 + 0.32 * len(fields)
        box(ax, x, y - h, w, h, "", fc, ec)
        ax.text(x + w / 2, y - 0.32, title, ha="center", va="center",
                fontsize=10, fontweight="bold", color=ec)
        ax.plot([x, x + w], [y - 0.55, y - 0.55], color=ec, lw=1.2)
        for i, f in enumerate(fields):
            ax.text(x + 0.15, y - 0.8 - i * 0.32, f, ha="left", va="center", fontsize=7.5,
                    color="#0f172a")
        return (x, y, w, h)

    entity(0.4, 8.0, "User", ["PK id", "email, username", "hashed_password", "full_name, role",
                              "created_at, last_login"], C_FRONT, E_FRONT)
    entity(4.5, 8.0, "ChatSession", ["PK id", "FK user_id", "title, subject", "FK document_id (опц.)",
                                     "is_active, message_count"], C_BACK, E_BACK)
    entity(8.6, 8.0, "ChatMessage", ["PK id", "FK session_id", "role, content", "tokens_used, model_used",
                                     "citations (JSON)"], C_BACK, E_BACK)
    entity(2.4, 3.4, "Document", ["PK id", "FK user_id", "title, filename", "subject, status",
                                  "char_count, chunk_count"], C_DB, E_DB)
    entity(7.2, 3.4, "DocumentChunk", ["PK id", "FK document_id", "FK user_id", "chunk_index, content",
                                       "page, embedding (vector)"], C_DB, E_DB)

    def rel(p1, p2, txt, rad=0.0):
        arrow(ax, p1, p2, txt, style="-|>", fs=8, rad=rad)

    rel((3.4, 7.0), (4.5, 7.0), "1 : N")
    rel((7.5, 7.0), (8.6, 7.0), "1 : N")
    rel((1.9, 5.85), (3.4, 3.42), "1 : N")          # User -> Document
    rel((6.0, 5.85), (4.7, 3.42), "0..1", rad=0.2)  # Session -> Document (grounding)
    rel((5.4, 2.3), (7.2, 2.3), "1 : N")            # Document -> Chunk

    # Модуль самоперевірки (тести)
    C_Q, E_Q = "#ffe4e6", "#e11d48"
    entity(0.4, 0.4, "Quiz", ["PK id", "FK user_id", "FK source_document_id", "title, subject",
                              "status, created_at"], C_Q, E_Q)
    entity(4.5, 0.4, "QuizQuestion", ["PK id", "FK quiz_id", "order_index, type", "prompt, choices (JSON)",
                                      "correct_choice", "explanation", "source (JSON, чанк)"], C_Q, E_Q)
    entity(8.6, 0.4, "QuizAttempt", ["PK id", "FK quiz_id", "FK user_id", "score (0..1)",
                                     "earned / total", "answers (JSON)"], C_Q, E_Q)
    rel((3.2, 1.25), (2.2, 0.4), "1 : N")             # Document -> Quiz
    rel((3.4, -0.6), (4.5, -0.6), "1 : N")            # Quiz -> Question
    rel((1.9, -1.75), (10.1, -2.07), "", rad=0.28)  # Quiz -> Attempt
    ax.text(6.0, -3.15, "1 : N", ha="center", fontsize=8, color="#334155",
            bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none"))
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "er.png"), bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    component()
    activity()
    sequence()
    er()
    quiz_sequence()
    print("diagrams written to", OUT)
