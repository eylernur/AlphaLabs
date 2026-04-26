# 06 — Frontend: Plan Display + Single Mode

---

## `src/pages/SingleMode.jsx`

```jsx
import { useState } from 'react'
import HypothesisInput from '../components/input/HypothesisInput'
import QCResult from '../components/qc/QCResult'
import ExperimentPlan from '../components/plan/ExperimentPlan'
import { usePipeline } from '../hooks/usePipeline'
import { statusLabel, statusColor } from '../utils/formatters'

export default function SingleMode() {
  const {
    submit, sessionStatus, hypothesisStatuses, qcResults, planResults,
    qualityWarnings, results, isSubmitting, isLoadingResults, reset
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
          onReset={reset}
          hasResult={!!plan || !!finalResult}
        />
      </section>

      {/* Quality warning — shown after parsing if hypothesis is weak */}
      {quality && quality.hypothesis_quality < 0.7 && (
        <div className="rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800">
          <p className="font-medium mb-1">
            Hypothesis quality: {Math.round(quality.hypothesis_quality * 100)}%
          </p>
          {quality.quality_issues?.length > 0 && (
            <ul className="space-y-0.5 text-amber-700">
              {quality.quality_issues.map((issue, i) => (
                <li key={i} className="flex gap-2"><span>•</span><span>{issue}</span></li>
              ))}
            </ul>
          )}
          <p className="text-xs text-amber-600 mt-2">
            The plan will still be generated, but results may be less precise.
          </p>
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
```

---

## `src/components/plan/ExperimentPlan.jsx` — lazy ReviewModal

```jsx
import { useState, Suspense, lazy } from 'react'
import ProtocolSection from './ProtocolSection'
import MaterialsTable from './MaterialsTable'
import BudgetBreakdown from './BudgetBreakdown'
import TimelineView from './TimelineView'
import ValidationSection from './ValidationSection'

// Lazy import — spec 08 may not be built yet. Fails gracefully.
const ReviewModal = lazy(() =>
  import('../feedback/ReviewModal').catch(() => ({
    default: () => null  // render nothing if feedback module doesn't exist yet
  }))
)

const TABS = [
  { id: 'protocol', label: 'Protocol' },
  { id: 'materials', label: 'Materials' },
  { id: 'budget', label: 'Budget' },
  { id: 'timeline', label: 'Timeline' },
  { id: 'validation', label: 'Validation' },
]

export default function ExperimentPlan({ plan, planId, hypothesisText, experimentType }) {
  const [activeTab, setActiveTab] = useState('protocol')
  const [showReview, setShowReview] = useState(false)

  if (!plan) return null

  return (
    <div className="rounded-xl border border-gray-200 bg-white overflow-hidden">
      <div className="flex border-b border-gray-200 overflow-x-auto">
        {TABS.map(tab => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id)}
            className={`px-5 py-3 text-sm font-medium whitespace-nowrap transition-colors border-b-2 -mb-px ${
              activeTab === tab.id
                ? 'border-gray-900 text-gray-900'
                : 'border-transparent text-gray-500 hover:text-gray-700'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      <div className="p-6">
        {activeTab === 'protocol' && <ProtocolSection steps={plan.protocol} />}
        {activeTab === 'materials' && <MaterialsTable materials={plan.materials} />}
        {activeTab === 'budget' && <BudgetBreakdown budget={plan.budget} />}
        {activeTab === 'timeline' && <TimelineView timeline={plan.timeline} />}
        {activeTab === 'validation' && <ValidationSection validation={plan.validation} />}
      </div>

      <div className="px-6 py-4 border-t border-gray-100 bg-gray-50 flex justify-between items-center">
        <p className="text-xs text-gray-400">
          AI-generated — verify critical parameters with domain expertise.
        </p>
        {planId && (
          <button
            onClick={() => setShowReview(true)}
            className="text-sm font-medium text-gray-700 border border-gray-200 px-4 py-1.5 rounded-lg hover:bg-white transition-colors"
          >
            Review & correct
          </button>
        )}
      </div>

      {showReview && planId && (
        <Suspense fallback={null}>
          <ReviewModal
            plan={plan}
            planId={planId}
            experimentType={experimentType}
            onClose={() => setShowReview(false)}
          />
        </Suspense>
      )}
    </div>
  )
}
```

---

## All plan sub-components

`ProtocolSection`, `MaterialsTable`, `BudgetBreakdown`, `TimelineView`, `ValidationSection`, `NoveltyBadge`, `QCResult` — all **unchanged from v1**. Refer to v1 spec.

---

## Do Not

- Do not render `ExperimentPlan` only after `results[]` is populated — render from `planResults[hypothesisId]` as soon as SSE `plan_done` arrives.
- Do not import `ReviewModal` directly — use `React.lazy` with a `.catch()` fallback so the build doesn't break if spec 08 isn't implemented yet.
- Do not hide the quality warning after QC loads — it stays visible for the entire session.
- Do not show the "Review & correct" button if `planId` is null — it won't be available until the full results are fetched after pipeline completion.
