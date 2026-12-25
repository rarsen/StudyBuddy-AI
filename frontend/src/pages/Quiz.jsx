import { useCallback, useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import Layout from '../components/Layout'
import { useI18n } from '../context/I18nContext'
import { documentsService } from '../services/documents'
import { quizzesService } from '../services/quizzes'
import { chatService } from '../services/chat'

const LETTERS = ['A', 'B', 'C', 'D']

function ScoreRing({ score }) {
  const pct = Math.round(score * 100)
  const r = 42
  const c = 2 * Math.PI * r
  const color = pct >= 80 ? '#10b981' : pct >= 50 ? '#f59e0b' : '#f43f5e'
  return (
    <svg width="112" height="112" viewBox="0 0 112 112" className="flex-shrink-0">
      <circle cx="56" cy="56" r={r} fill="none" stroke="currentColor" strokeWidth="10" className="text-ink-100 dark:text-ink-800" />
      <circle
        cx="56" cy="56" r={r} fill="none" stroke={color} strokeWidth="10" strokeLinecap="round"
        strokeDasharray={c} strokeDashoffset={c * (1 - score)} transform="rotate(-90 56 56)"
        style={{ transition: 'stroke-dashoffset 0.8s ease' }}
      />
      <text x="56" y="62" textAnchor="middle" className="fill-ink-900 dark:fill-ink-100" style={{ font: '700 22px system-ui' }}>
        {pct}%
      </text>
    </svg>
  )
}

function Quiz() {
  const { documentId } = useParams()
  const { t, lang } = useI18n()
  const navigate = useNavigate()

  const [doc, setDoc] = useState(null)
  const [quiz, setQuiz] = useState(null)
  const [answers, setAnswers] = useState([])
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(true)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')
  const [history, setHistory] = useState([])

  const generate = useCallback(async () => {
    setLoading(true)
    setError('')
    setResult(null)
    setQuiz(null)
    try {
      const q = await quizzesService.generate(Number(documentId), { lang })
      setQuiz(q)
      setAnswers(Array(q.questions.length).fill(null))
    } catch (err) {
      setError(err.response?.data?.detail || t('quiz.failed'))
    } finally {
      setLoading(false)
    }
  }, [documentId, lang, t])

  useEffect(() => {
    documentsService.get(documentId).then(setDoc).catch(() => setDoc(null))
    quizzesService.history(documentId).then(setHistory).catch(() => setHistory([]))
    generate()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [documentId])

  const submit = async () => {
    setSubmitting(true)
    try {
      const r = await quizzesService.submit(quiz.id, answers)
      setResult(r)
      quizzesService.history(documentId).then(setHistory).catch(() => {})
      window.scrollTo({ top: 0, behavior: 'smooth' })
    } catch (err) {
      setError(err.response?.data?.detail || t('quiz.failed'))
    } finally {
      setSubmitting(false)
    }
  }

  const discuss = async () => {
    try {
      const session = await chatService.createSession({
        title: t('documents.chatTitlePrefix', { title: doc?.title || '' }).slice(0, 80),
        subject: doc?.subject,
        document_id: Number(documentId),
      })
      navigate(`/chat/${session.id}`)
    } catch {
      navigate('/documents')
    }
  }

  const answered = answers.filter((a) => a !== null).length
  const verdict = result ? (result.score >= 0.8 ? 'great' : result.score >= 0.5 ? 'good' : 'weak') : null

  return (
    <Layout>
      <div className="max-w-3xl mx-auto px-4 sm:px-6 py-10">
        <button
          onClick={() => navigate('/documents')}
          className="text-sm text-ink-500 dark:text-ink-400 hover:text-primary-700 dark:hover:text-primary-300 mb-4 inline-flex items-center gap-1"
        >
          ← {t('quiz.backToDocs')}
        </button>
        <h1 className="font-display text-3xl font-extrabold text-ink-900 dark:text-ink-100">{t('quiz.heading')}</h1>
        {doc && <p className="text-ink-600 dark:text-ink-300 mt-1">{doc.title}</p>}

        {quiz && (
          <span className="chip border mt-3 bg-primary-50 text-primary-700 border-primary-200 dark:bg-primary-500/10 dark:text-primary-300 dark:border-primary-500/20">
            {quiz.generator === 'offline' ? t('quiz.offlineBadge') : t('quiz.aiBadge')}
          </span>
        )}

        {error && (
          <div className="mt-6 rounded-xl border border-rose-200 dark:border-rose-500/30 bg-rose-50 dark:bg-rose-500/10 text-rose-700 dark:text-rose-300 px-4 py-3 text-sm">
            {error}
          </div>
        )}

        {loading && (
          <div className="mt-10 rounded-2xl bg-white dark:bg-ink-900 border border-ink-100 dark:border-ink-800 p-10 text-center shadow-soft">
            <div className="relative w-12 h-12 mx-auto">
              <div className="absolute inset-0 rounded-full border-4 border-primary-100 dark:border-ink-800" />
              <div className="absolute inset-0 rounded-full border-4 border-transparent border-t-primary-600 animate-spin" />
            </div>
            <p className="mt-4 font-medium text-ink-800 dark:text-ink-100">{t('quiz.generating')}</p>
            <p className="mt-1 text-sm text-ink-500 dark:text-ink-400">{t('quiz.generatingHint')}</p>
          </div>
        )}

        {result && (
          <div className="mt-6 rounded-2xl bg-white dark:bg-ink-900 border border-ink-100 dark:border-ink-800 p-6 shadow-soft flex items-center gap-6 animate-fade-in">
            <ScoreRing score={result.score} />
            <div className="min-w-0">
              <div className="text-sm text-ink-500 dark:text-ink-400">{t('quiz.score')}</div>
              <div className="font-display text-2xl font-bold text-ink-900 dark:text-ink-100">
                {result.earned} / {result.total}
              </div>
              <p className="mt-1 text-ink-700 dark:text-ink-200">{t(`quiz.${verdict}`)}</p>
              <div className="mt-3 flex flex-wrap gap-2">
                <button onClick={generate} className="btn btn-primary text-sm px-4 py-2">{t('quiz.retry')}</button>
                <button onClick={discuss} className="btn btn-secondary text-sm px-4 py-2">{t('documents.chatAbout')}</button>
              </div>
            </div>
          </div>
        )}

        {quiz && (
          <div className="mt-6 space-y-5">
            {quiz.questions.map((q, qi) => {
              const r = result?.results?.[qi]
              return (
                <div key={q.id} className="rounded-2xl bg-white dark:bg-ink-900 border border-ink-100 dark:border-ink-800 p-5 shadow-soft">
                  <div className="flex items-center justify-between gap-3">
                    <div className="text-xs font-semibold uppercase tracking-wide text-primary-600 dark:text-primary-400">
                      {t('quiz.question', { n: qi + 1, total: quiz.questions.length })}
                    </div>
                    {r && (
                      <span className={`chip border ${
                        r.correct
                          ? 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-500/10 dark:text-emerald-300 dark:border-emerald-500/30'
                          : 'bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-500/10 dark:text-rose-300 dark:border-rose-500/30'
                      }`}>
                        {r.correct ? t('quiz.correct') : r.given === null ? t('quiz.skipped') : t('quiz.wrong')}
                      </span>
                    )}
                  </div>
                  <p className="mt-2 font-medium text-ink-900 dark:text-ink-100 whitespace-pre-line">{q.prompt}</p>
                  <div className="mt-4 grid gap-2">
                    {q.choices.map((choice, ci) => {
                      const picked = answers[qi] === ci
                      let style = picked
                        ? 'border-primary-400 bg-primary-50 dark:bg-primary-500/10 dark:border-primary-500'
                        : 'border-ink-200 dark:border-ink-700 hover:border-primary-300 dark:hover:border-primary-500'
                      if (r) {
                        if (ci === r.correct_index) style = 'border-emerald-400 bg-emerald-50 dark:bg-emerald-500/10 dark:border-emerald-500'
                        else if (picked) style = 'border-rose-400 bg-rose-50 dark:bg-rose-500/10 dark:border-rose-500'
                        else style = 'border-ink-100 dark:border-ink-800 opacity-60'
                      }
                      return (
                        <button
                          key={ci}
                          disabled={!!result}
                          onClick={() => setAnswers((a) => a.map((v, i) => (i === qi ? ci : v)))}
                          className={`text-left rounded-xl border px-4 py-3 flex gap-3 items-start transition-all ${style}`}
                        >
                          <span className="flex-shrink-0 w-6 h-6 rounded-lg bg-ink-100 dark:bg-ink-800 text-ink-600 dark:text-ink-300 text-xs font-bold flex items-center justify-center">
                            {LETTERS[ci]}
                          </span>
                          <span className="text-sm text-ink-800 dark:text-ink-100">{choice}</span>
                        </button>
                      )
                    })}
                  </div>
                  {r && (r.explanation || r.source) && (
                    <div className="mt-4 rounded-xl bg-ink-50 dark:bg-ink-800/60 p-4 text-sm space-y-2">
                      {r.explanation && (
                        <p className="text-ink-700 dark:text-ink-200">
                          <span className="font-semibold">{t('quiz.explanation')}: </span>{r.explanation}
                        </p>
                      )}
                      {r.source && (
                        <details className="text-ink-600 dark:text-ink-300">
                          <summary className="cursor-pointer font-medium text-primary-700 dark:text-primary-300">
                            📄 {t('quiz.source')}{r.source.page ? ` · ${t('quiz.page', { page: r.source.page })}` : ''}
                          </summary>
                          <p className="mt-2 italic whitespace-pre-line">{r.source.snippet}</p>
                        </details>
                      )}
                    </div>
                  )}
                </div>
              )
            })}

            {!result && (
              <div className="flex items-center justify-between gap-3 sticky bottom-4 rounded-2xl bg-white/90 dark:bg-ink-900/90 backdrop-blur-md border border-ink-100 dark:border-ink-800 p-4 shadow-soft">
                <span className="text-sm text-ink-500 dark:text-ink-400">
                  {answered} / {quiz.questions.length}
                </span>
                <button
                  onClick={submit}
                  disabled={submitting || answered < quiz.questions.length}
                  title={answered < quiz.questions.length ? t('quiz.answerAll') : ''}
                  className="btn btn-primary px-5 py-2.5 disabled:opacity-40"
                >
                  {t('quiz.submit')}
                </button>
              </div>
            )}
          </div>
        )}

        {history.length > 0 && (
          <div className="mt-10">
            <h2 className="font-display text-lg font-bold text-ink-900 dark:text-ink-100 mb-3">{t('quiz.history')}</h2>
            <div className="flex flex-wrap gap-2">
              {history.slice(0, 10).map((h, i) => (
                <span key={i} className="chip border bg-white dark:bg-ink-900 border-ink-200 dark:border-ink-700 text-ink-700 dark:text-ink-200">
                  {Math.round(h.score * 100)}% · {h.earned}/{h.total}
                </span>
              ))}
            </div>
          </div>
        )}
      </div>
    </Layout>
  )
}

export default Quiz
