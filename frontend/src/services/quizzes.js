import api from './api'

export const quizzesService = {
  async generate(documentId, { lang = 'uk', numQuestions, provider = 'cloud' } = {}) {
    const { data } = await api.post('/quizzes/generate', {
      document_id: documentId,
      lang,
      num_questions: numQuestions,
      provider,
    })
    return data
  },

  async submit(quizId, answers) {
    const { data } = await api.post(`/quizzes/${quizId}/submit`, { answers })
    return data
  },

  async history(documentId) {
    const { data } = await api.get('/quizzes/history', {
      params: documentId ? { document_id: documentId } : {},
    })
    return data
  },
}
