import axios from 'axios'

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE || '/api',
  headers: { 'Content-Type': 'application/json' },
})

export const createSession = (hypotheses) =>
  api.post('/sessions', { hypotheses }).then(r => r.data)

export const triggerPipeline = (sessionId) =>
  api.post('/pipeline/run', { session_id: sessionId }).then(r => r.data)

export const getSession = (sessionId) =>
  api.get(`/sessions/${sessionId}`).then(r => r.data)

export const getResults = (sessionId) =>
  api.get(`/pipeline/${sessionId}/results`).then(r => r.data)

export const submitFeedback = (data) =>
  api.post('/feedback', data).then(r => r.data)

export const getRecommendation = (sessionId, nExperiments, budgetLimit) =>
  api.post('/recommendations', {
    session_id: sessionId, n_experiments: nExperiments, budget_limit: budgetLimit,
  }).then(r => r.data)

export const applyCorrection = (planId, section, correction) =>
  api.post(`/plans/${planId}/apply-correction`, { section, correction }).then(r => r.data)

export const getLibrary = () =>
  api.get('/library').then(r => r.data)

export const getRecommendationFromLibrary = (hypothesisIds, nExperiments, budgetLimit) =>
  api.post('/recommendations/from-library', {
    hypothesis_ids: hypothesisIds,
    n_experiments: nExperiments,
    budget_limit: budgetLimit,
  }).then(r => r.data)
