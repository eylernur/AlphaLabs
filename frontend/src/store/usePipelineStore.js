import { create } from 'zustand'

const usePipelineStore = create((set) => ({
  sessionId: null,
  sessionStatus: null,
  mode: null,

  hypothesisStatuses: {},   // { hypothesisId: statusString }
  qcResults: {},            // { hypothesisId: qcResultObject } — populated from SSE
  planResults: {},          // { hypothesisId: planObject } — populated from SSE
  qualityWarnings: {},      // { hypothesisId: { quality, issues } } — from parser
  learningTraces: {},       // { hypothesisId: learning trace from planning stage }

  results: [],              // full results from GET /results (after completion)
  nExperiments: 3,
  budgetLimit: null,
  recommendation: null,

  isSubmitting: false,
  isLoadingResults: false,

  // Actions
  setSession: (sessionId, mode) =>
    set({ sessionId, mode, sessionStatus: 'running',
          hypothesisStatuses: {}, qcResults: {}, planResults: {}, qualityWarnings: {},
          learningTraces: {}, results: [], recommendation: null }),

  updateHypothesisStatus: (hypothesisId, status) =>
    set(s => ({ hypothesisStatuses: { ...s.hypothesisStatuses, [hypothesisId]: status } })),

  setQCResult: (hypothesisId, qcResult) =>
    set(s => ({ qcResults: { ...s.qcResults, [hypothesisId]: qcResult } })),

  setPlanResult: (hypothesisId, plan) =>
    set(s => ({ planResults: { ...s.planResults, [hypothesisId]: plan } })),

  setQualityWarning: (hypothesisId, data) =>
    set(s => ({ qualityWarnings: { ...s.qualityWarnings, [hypothesisId]: data } })),

  setLearningTrace: (hypothesisId, data) =>
    set(s => ({ learningTraces: { ...s.learningTraces, [hypothesisId]: data } })),

  setSessionStatus: (status) => set({ sessionStatus: status }),
  setResults: (results) => set({ results, isLoadingResults: false }),
  setRecommendation: (rec) => set({ recommendation: rec }),
  setNExperiments: (n) => set({ nExperiments: n }),
  setBudgetLimit: (b) => set({ budgetLimit: b }),
  setIsSubmitting: (v) => set({ isSubmitting: v }),
  setIsLoadingResults: (v) => set({ isLoadingResults: v }),

  reset: () => set({
    sessionId: null, sessionStatus: null, mode: null,
    hypothesisStatuses: {}, qcResults: {}, planResults: {}, qualityWarnings: {},
    learningTraces: {}, results: [], recommendation: null, isSubmitting: false, isLoadingResults: false,
  }),
}))

export default usePipelineStore
