import { useState } from 'react'
import HypothesisInput from '../components/input/HypothesisInput'
import QCResult from '../components/qc/QCResult'
import ExperimentPlan from '../components/plan/ExperimentPlan'
import ScoreCard from '../components/scoring/ScoreCard'
import { usePipeline } from '../hooks/usePipeline'
import { statusLabel, statusColor } from '../utils/formatters'

export default function SingleMode() {
  const {
    submit, sessionStatus, hypothesisStatuses, qcResults, planResults,
    qualityWarnings, learningTraces, results, isSubmitting, isLoadingResults, reset
  } = usePipeline()
  const [hypothesis, setHypothesis] = useState('')

  const handleSubmit = async () => {
    if (!hypothesis.trim()) return
    await submit([hypothesis.trim()])
  }

  // In single mode there is one hypothesis
  const hypothesisId = Object.keys(hypothesisStatuses)[0]
  const currentStatus = hypothesisId ? hypothesisStatuses[hypothesisId] : null
  const isActive = currentStatus && currentStatus !== 'complete' && currentStatus !== 'failed'

  // Progressive data from SSE
  const qcResult = hypothesisId ? qcResults[hypothesisId] : null
  const plan = hypothesisId ? planResults[hypothesisId] : null
  const quality = hypothesisId ? qualityWarnings[hypothesisId] : null
  const learningTrace = hypothesisId ? learningTraces[hypothesisId] : null

  // Final results (for score data + plan_id, available after completion)
  const finalResult = results[0] ?? null

  return (
    <div className="max-w-3xl mx-auto space-y-8">
      <section>
        <h1 className="text-2xl font-semibold mb-1">AI Scientist</h1>
        <p className="text-gray-500 text-sm mb-6">
          Enter a scientific hypothesis. The tool checks the literature, then generates a complete experiment plan.
        </p>
        <HypothesisInput
          value={hypothesis}
          onChange={setHypothesis}
          onSubmit={handleSubmit}
          isLoading={isSubmitting || isActive}
          isDone={sessionStatus === 'complete'}
          onReset={reset}
          hasResult={!!plan || !!finalResult}
        />
      </section>

      {/* Hypothesis quality — always shown after parsing */}
      {quality && (
        <div className={`rounded-lg border p-4 text-sm ${
          quality.hypothesis_quality >= 0.7
            ? 'border-green-200 bg-green-50 text-green-800'
            : quality.hypothesis_quality >= 0.5
            ? 'border-amber-200 bg-amber-50 text-amber-800'
            : 'border-red-200 bg-red-50 text-red-800'
        }`}>
          <p className="font-medium mb-1">
            Hypothesis quality: {Math.round(quality.hypothesis_quality * 100)}%
          </p>
          {quality.quality_issues?.length > 0 ? (
            <ul className="space-y-0.5 mt-1">
              {quality.quality_issues.map((issue, i) => (
                <li key={i} className="flex gap-2"><span>•</span><span>{issue}</span></li>
              ))}
            </ul>
          ) : (
            <p className="opacity-80">No issues detected — hypothesis is well-formed.</p>
          )}
          {quality.hypothesis_quality < 0.7 && (
            <p className="text-xs opacity-70 mt-2">
              The plan will still be generated, but results may be less precise.
            </p>
          )}
        </div>
      )}

      {/* Progress indicator */}
      {isActive && (
        <div className="flex items-center gap-3 text-sm">
          <span className="inline-block w-2 h-2 rounded-full bg-blue-500 animate-pulse" />
          <span className={statusColor(currentStatus)}>{statusLabel(currentStatus)}</span>
        </div>
      )}

      {/* QC Result — appears from SSE while planner is still running */}
      {qcResult && (
        <section>
          <h2 className="text-sm font-medium text-gray-500 uppercase tracking-wide mb-3">Literature check</h2>
          <QCResult qcResult={qcResult} />
        </section>
      )}

      {/* Learning trace — proves prior feedback was used for this generation */}
      {learningTrace?.learning_applied && (
        <section>
          <h2 className="text-sm font-medium text-gray-500 uppercase tracking-wide mb-3">Learning applied</h2>
          <div className="rounded-xl border border-blue-200 bg-blue-50 p-4 text-sm text-blue-900 space-y-3">
            <div className="flex items-center justify-between gap-3">
              <p className="font-medium">
                {learningTrace.domain_rules_count} domain rule{learningTrace.domain_rules_count !== 1 ? 's' : ''} · {learningTrace.relevant_feedback_count} similar correction{learningTrace.relevant_feedback_count !== 1 ? 's' : ''}
              </p>
              {learningTrace.experiment_type && (
                <span className="text-xs bg-white/70 border border-blue-100 px-2 py-0.5 rounded-full">
                  {learningTrace.experiment_type}
                </span>
              )}
            </div>

            {learningTrace.domain_rules?.length > 0 && (
              <ul className="space-y-1 text-blue-800">
                {learningTrace.domain_rules.slice(0, 3).map((rule, i) => (
                  <li key={i} className="flex gap-2">
                    <span>•</span>
                    <span>{rule}</span>
                  </li>
                ))}
              </ul>
            )}

            {learningTrace.relevant_feedback?.length > 0 && (
              <div className="space-y-2">
                {learningTrace.relevant_feedback.slice(0, 2).map((fb, i) => (
                  <div key={i} className="rounded-lg bg-white/70 border border-blue-100 p-3">
                    <p className="text-xs uppercase tracking-wide text-blue-500 font-semibold mb-1">
                      {fb.section} · {fb.category || 'correction'} · similarity {fb.similarity}
                    </p>
                    <p className="text-blue-900">{fb.summary}</p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </section>
      )}

      {/* Plan — appears from SSE when plan_done fires, before scoring finishes */}
      {(plan || finalResult?.plan) && (
        <section>
          <h2 className="text-sm font-medium text-gray-500 uppercase tracking-wide mb-3">Experiment plan</h2>
          <ExperimentPlan
            plan={plan || finalResult.plan}
            planId={finalResult?.plan?.plan_id}
            hypothesisText={hypothesis}
            experimentType={quality?.experiment_type || finalResult?.experiment_type}
          />
        </section>
      )}

      {/* Score — shown as soon as final results arrive */}
      {finalResult?.score && (
        <section>
          <h2 className="text-sm font-medium text-gray-500 uppercase tracking-wide mb-3">Experiment score</h2>
          <div className="rounded-xl border border-gray-200 bg-white p-5 space-y-4">
            <ScoreCard score={finalResult.score} />
            {finalResult.score.recommendation_summary && (
              <p className="text-sm text-gray-600 border-t border-gray-100 pt-3 leading-relaxed">
                {finalResult.score.recommendation_summary}
              </p>
            )}
          </div>
        </section>
      )}

      {currentStatus === 'failed' && (
        <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">
          Pipeline failed. Check the backend logs and try again.
        </div>
      )}

      {isLoadingResults && (
        <div className="text-sm text-gray-400 animate-pulse">Loading scores…</div>
      )}
    </div>
  )
}
