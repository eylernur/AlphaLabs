import { useState } from 'react'
import BatchUpload from '../components/input/BatchUpload'
import ProgressPanel from '../components/dashboard/ProgressPanel'
import RankingTable from '../components/scoring/RankingTable'
import ConstraintControls from '../components/dashboard/ConstraintControls'
import RecommendationPanel from '../components/dashboard/RecommendationPanel'
import ExperimentPlan from '../components/plan/ExperimentPlan'
import { usePipeline } from '../hooks/usePipeline'
import usePipelineStore from '../store/usePipelineStore'
import { getRecommendation } from '../services/api'

export default function PIMode() {
  const { submit, sessionStatus, hypothesisStatuses, results, isSubmitting, isLoadingResults, reset } = usePipeline()
  const { sessionId, nExperiments, budgetLimit, recommendation, setRecommendation, setNExperiments, setBudgetLimit } = usePipelineStore()
  const [expandedPlanId, setExpandedPlanId] = useState(null)
  const [isRecommending, setIsRecommending] = useState(false)

  const handleSubmit = async (hypotheses) => {
    await submit(hypotheses)
  }

  const handleGetRecommendation = async () => {
    if (!sessionId) return
    setIsRecommending(true)
    try {
      const rec = await getRecommendation(sessionId, nExperiments, budgetLimit)
      setRecommendation(rec)
    } catch (e) {
      console.error('Recommendation failed', e)
    } finally {
      setIsRecommending(false)
    }
  }

  const isRunning = sessionStatus === 'running'
  const isComplete = sessionStatus === 'complete'
  const hasResults = results.length > 0

  return (
    <div className="space-y-8">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-semibold mb-1">PI Dashboard</h1>
        <p className="text-gray-500 text-sm">
          Upload up to 10 hypotheses. The AI will evaluate each one and recommend the best experiments to run within your constraints.
        </p>
      </div>

      {/* Stage 1: Upload (show until running) */}
      {!sessionStatus && (
        <BatchUpload onSubmit={handleSubmit} isLoading={isSubmitting} />
      )}

      {/* Stage 2: Progress panel (show while running) */}
      {(isRunning || isLoadingResults) && (
        <ProgressPanel
          hypothesisStatuses={hypothesisStatuses}
          results={results}
        />
      )}

      {/* Stage 3: Results + ranking (show once complete) */}
      {isComplete && hasResults && (
        <div className="space-y-6">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-semibold">
              {results.length} hypotheses ranked
            </h2>
            <button
              onClick={reset}
              className="text-sm text-gray-400 hover:text-gray-600"
            >
              Start over
            </button>
          </div>

          <RankingTable
            results={results}
            recommendedIds={recommendation?.selected_ids ?? []}
            onSelectPlan={(hypothesisId) =>
              setExpandedPlanId(expandedPlanId === hypothesisId ? null : hypothesisId)
            }
            expandedId={expandedPlanId}
          />

          {/* Expanded plan view */}
          {expandedPlanId && (() => {
            const r = results.find(x => x.hypothesis_id === expandedPlanId)
            return r?.plan ? (
              <div className="mt-4">
                <ExperimentPlan
                  plan={r.plan}
                  planId={r.plan.plan_id}
                  hypothesisText={r.raw_text}
                  experimentType={r.experiment_type}
                />
              </div>
            ) : null
          })()}

          {/* Stage 4: Constraint controls + recommendation */}
          <ConstraintControls
            maxN={results.length}
            nExperiments={nExperiments}
            budgetLimit={budgetLimit}
            onNChange={setNExperiments}
            onBudgetChange={setBudgetLimit}
            onGetRecommendation={handleGetRecommendation}
            isLoading={isRecommending}
          />

          {recommendation && (
            <RecommendationPanel
              recommendation={recommendation}
              results={results}
            />
          )}
        </div>
      )}
    </div>
  )
}
