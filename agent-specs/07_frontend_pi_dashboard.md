# 07 — Frontend: PI Dashboard

## Purpose
The PI batch mode view. A PI uploads up to 10 hypotheses, watches them process in parallel, sees a ranked scoring table, sets budget and experiment count constraints, and receives a recommended subset. This is the differentiating feature of the product — make it visually compelling.

---

## Files to Create

```
frontend/src/
├── pages/
│   └── PIMode.jsx
└── components/
    ├── input/
    │   └── BatchUpload.jsx
    ├── scoring/
    │   ├── ScoreCard.jsx
    │   └── RankingTable.jsx
    └── dashboard/
        ├── ProgressPanel.jsx
        ├── ConstraintControls.jsx
        └── RecommendationPanel.jsx
```

---

## `src/pages/PIMode.jsx`

Page-level orchestration for the PI workflow. Four visible stages: (1) upload, (2) progress panel while running, (3) ranked results + constraint controls, (4) recommendation panel.

```jsx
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
```

---

## `src/components/input/BatchUpload.jsx`

Textarea for pasting multiple hypotheses (one per line) or plain text entry. Shows a line count. Validates 1–10 hypotheses on submit.

```jsx
import { useState } from 'react'
import clsx from 'clsx'

const EXAMPLE = `Supplementing C57BL/6 mice with Lactobacillus rhamnosus GG for 4 weeks will reduce intestinal permeability by at least 30% compared to controls.
Replacing sucrose with trehalose as a cryoprotectant will increase post-thaw viability of HeLa cells by at least 15 percentage points.
A paper-based electrochemical biosensor functionalized with anti-CRP antibodies will detect C-reactive protein below 0.5 mg/L within 10 minutes.`

export default function BatchUpload({ onSubmit, isLoading }) {
  const [text, setText] = useState('')

  const lines = text
    .split('\n')
    .map(l => l.trim())
    .filter(l => l.length > 0)

  const isValid = lines.length >= 1 && lines.length <= 10
  const overLimit = lines.length > 10

  const handleSubmit = () => {
    if (isValid) onSubmit(lines)
  }

  const loadExample = () => setText(EXAMPLE)

  return (
    <div className="rounded-xl border border-gray-200 bg-white p-6 space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="font-medium text-gray-900">Enter hypotheses</h2>
          <p className="text-xs text-gray-400">One hypothesis per line · 1–10 allowed</p>
        </div>
        <button
          onClick={loadExample}
          className="text-xs text-blue-600 hover:underline"
        >
          Load examples
        </button>
      </div>

      <textarea
        value={text}
        onChange={e => setText(e.target.value)}
        disabled={isLoading}
        rows={10}
        placeholder="Paste one hypothesis per line…"
        className={clsx(
          'w-full rounded-lg border p-4 text-sm leading-relaxed font-mono resize-none',
          'focus:outline-none focus:ring-2 focus:ring-gray-900',
          isLoading ? 'bg-gray-50 border-gray-200 cursor-not-allowed' : 'border-gray-200'
        )}
      />

      <div className="flex items-center justify-between">
        <div className="text-sm">
          {text.trim() === '' ? (
            <span className="text-gray-400">No hypotheses entered</span>
          ) : overLimit ? (
            <span className="text-red-500 font-medium">{lines.length} hypotheses — maximum is 10</span>
          ) : (
            <span className="text-gray-600">
              <strong className="text-gray-900">{lines.length}</strong> hypothesis{lines.length !== 1 ? 'es' : ''} ready
            </span>
          )}
        </div>
        <button
          onClick={handleSubmit}
          disabled={!isValid || isLoading}
          className={clsx(
            'px-6 py-2 text-sm font-medium rounded-lg transition-colors',
            !isValid || isLoading
              ? 'bg-gray-100 text-gray-400 cursor-not-allowed'
              : 'bg-gray-900 text-white hover:bg-gray-700'
          )}
        >
          {isLoading ? 'Submitting…' : `Run pipeline →`}
        </button>
      </div>
    </div>
  )
}
```

---

## `src/components/dashboard/ProgressPanel.jsx`

Shows real-time status for each hypothesis as it moves through the pipeline. Uses status labels and colors from `formatters.js`.

```jsx
import { statusLabel, statusColor } from '../../utils/formatters'

const STAGES = ['parsing', 'qc_running', 'qc_done', 'planning', 'plan_done', 'scoring', 'complete']

function StageBar({ status }) {
  const idx = STAGES.indexOf(status)
  const total = STAGES.length - 1
  const pct = idx === -1 ? 0 : Math.round((idx / total) * 100)

  return (
    <div className="h-1.5 bg-gray-100 rounded-full overflow-hidden">
      <div
        className={`h-full rounded-full transition-all duration-500 ${
          status === 'complete' ? 'bg-green-500' :
          status === 'failed' ? 'bg-red-400' : 'bg-blue-500'
        }`}
        style={{ width: `${status === 'failed' ? 100 : pct}%` }}
      />
    </div>
  )
}

export default function ProgressPanel({ hypothesisStatuses, results }) {
  const entries = Object.entries(hypothesisStatuses)

  if (entries.length === 0) {
    return (
      <div className="text-sm text-gray-400 animate-pulse">Starting pipeline…</div>
    )
  }

  return (
    <div className="rounded-xl border border-gray-200 bg-white divide-y divide-gray-100">
      <div className="px-5 py-3 text-xs font-medium text-gray-500 uppercase tracking-wide">
        Pipeline progress
      </div>
      {entries.map(([hypothesisId, status]) => {
        // Find matching raw text from results if available
        const resultEntry = results.find(r => r.hypothesis_id === hypothesisId)
        const label = resultEntry?.raw_text
          ? resultEntry.raw_text.slice(0, 80) + (resultEntry.raw_text.length > 80 ? '…' : '')
          : hypothesisId.slice(0, 8) + '…'

        return (
          <div key={hypothesisId} className="px-5 py-3 space-y-2">
            <div className="flex items-center justify-between gap-4">
              <p className="text-sm text-gray-700 truncate flex-1">{label}</p>
              <span className={`text-xs font-medium whitespace-nowrap ${statusColor(status)}`}>
                {statusLabel(status)}
              </span>
            </div>
            <StageBar status={status} />
          </div>
        )
      })}
    </div>
  )
}
```

---

## `src/components/scoring/ScoreCard.jsx`

Four score bars for a single hypothesis. Used inside the ranking table for quick visual comparison.

```jsx
const AXES = [
  { key: 'novelty_score', label: 'Novelty', color: 'bg-violet-500' },
  { key: 'evidence_score', label: 'Evidence', color: 'bg-blue-500' },
  { key: 'cost_score', label: 'Cost efficiency', color: 'bg-green-500' },
  { key: 'risk_score', label: 'Low risk', color: 'bg-amber-500' },
]

export default function ScoreCard({ score }) {
  if (!score) return null

  return (
    <div className="space-y-2">
      {AXES.map(({ key, label, color }) => {
        const val = score[key] ?? 0
        const pct = Math.round((val / 10) * 100)
        return (
          <div key={key} className="flex items-center gap-2 text-xs">
            <span className="w-24 shrink-0 text-gray-500">{label}</span>
            <div className="flex-1 h-1.5 bg-gray-100 rounded-full overflow-hidden">
              <div className={`h-full rounded-full ${color}`} style={{ width: `${pct}%` }} />
            </div>
            <span className="w-6 text-right font-medium text-gray-700">{val.toFixed(1)}</span>
          </div>
        )
      })}
    </div>
  )
}
```

---

## `src/components/scoring/RankingTable.jsx`

Sortable table of all ranked hypotheses. Each row shows: rank, truncated hypothesis, novelty badge, score card, and a "View plan" toggle. Recommended hypotheses have a highlighted row.

```jsx
import { useState } from 'react'
import ScoreCard from './ScoreCard'
import NoveltyBadge from '../qc/NoveltyBadge'
import clsx from 'clsx'

export default function RankingTable({ results, recommendedIds = [], onSelectPlan, expandedId }) {
  const [sortKey, setSortKey] = useState('overall_rank')
  const [sortAsc, setSortAsc] = useState(true)

  const toggleSort = (key) => {
    if (sortKey === key) setSortAsc(a => !a)
    else { setSortKey(key); setSortAsc(true) }
  }

  const sorted = [...results].sort((a, b) => {
    const aVal = a.score?.[sortKey] ?? a[sortKey] ?? 9999
    const bVal = b.score?.[sortKey] ?? b[sortKey] ?? 9999
    return sortAsc ? aVal - bVal : bVal - aVal
  })

  const SortHeader = ({ label, field }) => (
    <th
      className="pb-2 text-left text-xs font-medium text-gray-500 cursor-pointer hover:text-gray-900 select-none"
      onClick={() => toggleSort(field)}
    >
      {label} {sortKey === field ? (sortAsc ? '↑' : '↓') : ''}
    </th>
  )

  return (
    <div className="rounded-xl border border-gray-200 bg-white overflow-hidden">
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="border-b border-gray-200">
            <tr>
              <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 w-12">#</th>
              <th className="px-4 py-3 text-left text-xs font-medium text-gray-500">Hypothesis</th>
              <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 hidden md:table-cell">Novelty</th>
              <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 hidden lg:table-cell w-56">Scores</th>
              <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 hidden md:table-cell">Budget</th>
              <th className="px-4 py-3" />
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-100">
            {sorted.map((r) => {
              const isRecommended = recommendedIds.includes(r.hypothesis_id)
              const isExpanded = expandedId === r.hypothesis_id

              return (
                <tr
                  key={r.hypothesis_id}
                  className={clsx(
                    'transition-colors',
                    isRecommended ? 'bg-green-50' : 'hover:bg-gray-50'
                  )}
                >
                  <td className="px-4 py-4">
                    <div className="flex items-center gap-1">
                      <span className={clsx(
                        'text-lg font-bold',
                        r.score?.overall_rank === 1 ? 'text-amber-500' : 'text-gray-400'
                      )}>
                        {r.score?.overall_rank ?? '—'}
                      </span>
                      {isRecommended && (
                        <span className="text-xs bg-green-100 text-green-700 px-1.5 py-0.5 rounded font-medium">
                          ✓
                        </span>
                      )}
                    </div>
                  </td>

                  <td className="px-4 py-4 max-w-xs">
                    <p className="text-gray-900 text-sm leading-snug line-clamp-3">
                      {r.raw_text}
                    </p>
                    {r.score?.recommendation_summary && (
                      <p className="text-xs text-gray-400 mt-1 line-clamp-2">
                        {r.score.recommendation_summary}
                      </p>
                    )}
                  </td>

                  <td className="px-4 py-4 hidden md:table-cell">
                    {r.qc_result?.novelty_signal && (
                      <NoveltyBadge signal={r.qc_result.novelty_signal} />
                    )}
                  </td>

                  <td className="px-4 py-4 hidden lg:table-cell w-56">
                    <ScoreCard score={r.score} />
                  </td>

                  <td className="px-4 py-4 hidden md:table-cell text-sm text-gray-600">
                    {r.plan?.budget?.total_estimate ?? '—'}
                  </td>

                  <td className="px-4 py-4">
                    <button
                      onClick={() => onSelectPlan(r.hypothesis_id)}
                      className="text-xs font-medium text-gray-500 hover:text-gray-900 border border-gray-200 px-2.5 py-1 rounded-md hover:bg-white transition-colors"
                    >
                      {isExpanded ? 'Close' : 'View plan'}
                    </button>
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </div>
  )
}
```

---

## `src/components/dashboard/ConstraintControls.jsx`

```jsx
import clsx from 'clsx'

export default function ConstraintControls({
  maxN,
  nExperiments,
  budgetLimit,
  onNChange,
  onBudgetChange,
  onGetRecommendation,
  isLoading,
}) {
  return (
    <div className="rounded-xl border border-gray-200 bg-white p-6 space-y-5">
      <div>
        <h2 className="font-medium text-gray-900 mb-1">PI constraints</h2>
        <p className="text-sm text-gray-500">Set your limits, then get an AI-powered recommendation.</p>
      </div>

      <div className="grid grid-cols-2 gap-6">
        {/* N experiments */}
        <div className="space-y-2">
          <label className="text-sm font-medium text-gray-700">
            Experiments to run: <strong>{nExperiments}</strong>
          </label>
          <input
            type="range"
            min={1}
            max={maxN}
            value={nExperiments}
            onChange={e => onNChange(Number(e.target.value))}
            className="w-full accent-gray-900"
          />
          <div className="flex justify-between text-xs text-gray-400">
            <span>1</span>
            <span>{maxN}</span>
          </div>
        </div>

        {/* Budget */}
        <div className="space-y-2">
          <label className="text-sm font-medium text-gray-700">Budget limit (USD)</label>
          <div className="flex gap-2 items-center">
            <span className="text-gray-400 text-sm">$</span>
            <input
              type="number"
              min={0}
              step={1000}
              value={budgetLimit ?? ''}
              onChange={e => onBudgetChange(e.target.value ? Number(e.target.value) : null)}
              placeholder="No limit"
              className="flex-1 rounded-lg border border-gray-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-gray-900"
            />
          </div>
        </div>
      </div>

      <button
        onClick={onGetRecommendation}
        disabled={isLoading}
        className={clsx(
          'w-full py-2.5 rounded-lg text-sm font-medium transition-colors',
          isLoading
            ? 'bg-gray-100 text-gray-400 cursor-not-allowed'
            : 'bg-gray-900 text-white hover:bg-gray-700'
        )}
      >
        {isLoading ? 'Generating recommendation…' : 'Get AI recommendation →'}
      </button>
    </div>
  )
}
```

---

## `src/components/dashboard/RecommendationPanel.jsx`

```jsx
import { formatCurrency } from '../../utils/formatters'

export default function RecommendationPanel({ recommendation, results }) {
  const { selected_ids, rationale, total_estimated_cost, portfolio_balance } = recommendation

  const selected = results.filter(r => selected_ids.includes(r.hypothesis_id))

  return (
    <div className="rounded-xl border-2 border-green-200 bg-green-50 p-6 space-y-4">
      <div className="flex items-start gap-3">
        <span className="text-2xl">🎯</span>
        <div>
          <h2 className="font-semibold text-gray-900">AI recommendation</h2>
          <p className="text-sm text-gray-600 mt-1 leading-relaxed">{rationale}</p>
        </div>
      </div>

      {/* Selected experiments */}
      <div className="space-y-2">
        {selected.map((r, i) => (
          <div key={r.hypothesis_id} className="flex gap-3 bg-white rounded-lg p-3 border border-green-100">
            <span className="text-green-600 font-bold text-sm w-5 shrink-0">{i + 1}</span>
            <div className="flex-1 min-w-0">
              <p className="text-sm text-gray-800 leading-snug line-clamp-2">{r.raw_text}</p>
              <p className="text-xs text-gray-400 mt-0.5">{r.experiment_type} · {r.plan?.budget?.total_estimate}</p>
            </div>
          </div>
        ))}
      </div>

      <div className="flex gap-6 pt-2 border-t border-green-200 text-sm">
        <div>
          <p className="text-xs text-gray-400">Total estimated cost</p>
          <p className="font-semibold text-gray-900">{total_estimated_cost}</p>
        </div>
        <div className="flex-1">
          <p className="text-xs text-gray-400">Portfolio balance</p>
          <p className="text-gray-700">{portfolio_balance}</p>
        </div>
      </div>
    </div>
  )
}
```

---

## Do Not

- Do not re-submit the batch if the user edits the textarea after the pipeline starts — `PIMode` hides the upload form once `sessionStatus` is set.
- Do not sort `results` in the store — sorting is local state in `RankingTable` only.
- Do not call `getRecommendation` automatically on pipeline completion — wait for the PI to click the button.
- Do not disable the `ConstraintControls` after a recommendation is fetched — the PI should be able to change constraints and re-run.
- Do not collapse the expanded plan view when `results` re-renders — the expanded plan ID is local state in `PIMode`, unaffected by store updates.
