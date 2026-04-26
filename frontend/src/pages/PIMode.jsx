import { useState, useEffect } from 'react'
import BatchUpload from '../components/input/BatchUpload'
import ProgressPanel from '../components/dashboard/ProgressPanel'
import RankingTable from '../components/scoring/RankingTable'
import ConstraintControls from '../components/dashboard/ConstraintControls'
import RecommendationPanel from '../components/dashboard/RecommendationPanel'
import ExperimentPlan from '../components/plan/ExperimentPlan'
import NoveltyBadge from '../components/qc/NoveltyBadge'
import ScoreCard from '../components/scoring/ScoreCard'
import { usePipeline } from '../hooks/usePipeline'
import usePipelineStore from '../store/usePipelineStore'
import { getLibrary, getRecommendation, getRecommendationFromLibrary } from '../services/api'

// ── Library picker shown when user chooses "From Library" ─────────────────────
function LibraryPicker({ onRank }) {
  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(true)
  const [selected, setSelected] = useState(new Set())
  const [search, setSearch] = useState('')

  useEffect(() => {
    getLibrary()
      .then(d => setItems(d.items || []))
      .finally(() => setLoading(false))
  }, [])

  const toggle = (id) => {
    setSelected(prev => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id)
      else if (next.size < 10) next.add(id)
      return next
    })
  }

  const filtered = items.filter(i =>
    !search || i.raw_text.toLowerCase().includes(search.toLowerCase())
  )

  const handleRank = () => {
    const chosen = items.filter(i => selected.has(i.hypothesis_id))
    onRank(chosen)
  }

  return (
    <div className="rounded-xl border border-gray-200 bg-white overflow-hidden">
      <div className="px-5 py-4 border-b border-gray-100 flex items-center justify-between gap-4">
        <div>
          <h2 className="font-medium text-gray-900">Select from library</h2>
          <p className="text-xs text-gray-400 mt-0.5">
            Choose up to 10 completed experiments to rank and compare.
          </p>
        </div>
        <button
          onClick={handleRank}
          disabled={selected.size === 0}
          className="shrink-0 text-sm font-medium px-4 py-2 rounded-lg transition-colors disabled:bg-gray-100 disabled:text-gray-400 bg-gray-900 text-white hover:bg-gray-700 disabled:cursor-not-allowed"
        >
          Rank {selected.size > 0 ? `${selected.size} selected` : 'selected'} →
        </button>
      </div>

      <div className="px-5 py-3 border-b border-gray-100">
        <input
          type="text"
          value={search}
          onChange={e => setSearch(e.target.value)}
          placeholder="Search hypotheses…"
          className="w-full rounded-lg border border-gray-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-gray-900"
        />
      </div>

      {loading && (
        <div className="px-5 py-8 text-sm text-gray-400 flex items-center gap-2">
          <div className="w-4 h-4 rounded-full border-2 border-gray-200 border-t-gray-500 animate-spin" />
          Loading library…
        </div>
      )}

      {!loading && items.length === 0 && (
        <div className="px-5 py-8 text-center text-sm text-gray-400">
          No experiments in library yet.{' '}
          <a href="/" className="text-gray-700 underline underline-offset-2">
            Run your first hypothesis
          </a>
        </div>
      )}

      <div className="divide-y divide-gray-50 max-h-[480px] overflow-y-auto">
        {filtered.map(item => {
          const isSelected = selected.has(item.hypothesis_id)
          const isDisabled = !isSelected && selected.size >= 10
          return (
            <label
              key={item.hypothesis_id}
              className={`flex items-start gap-3 px-5 py-4 cursor-pointer transition-colors ${
                isSelected ? 'bg-gray-50' : isDisabled ? 'opacity-40' : 'hover:bg-gray-50'
              }`}
            >
              <input
                type="checkbox"
                checked={isSelected}
                disabled={isDisabled}
                onChange={() => toggle(item.hypothesis_id)}
                className="mt-1 w-4 h-4 accent-gray-900 flex-shrink-0"
              />
              <div className="flex-1 min-w-0">
                <p className="text-sm text-gray-900 leading-snug line-clamp-2">
                  {item.raw_text}
                </p>
                <div className="flex items-center gap-2 mt-1.5 flex-wrap">
                  {item.experiment_type && (
                    <span className="text-xs bg-gray-100 text-gray-500 px-2 py-0.5 rounded-full">
                      {item.experiment_type}
                    </span>
                  )}
                  {item.qc_result?.novelty_signal && (
                    <NoveltyBadge signal={item.qc_result.novelty_signal} />
                  )}
                  {item.score && (
                    <span className="text-xs text-gray-400">
                      Rank #{item.score.overall_rank}
                    </span>
                  )}
                  {item.plan?.budget?.total_estimate && (
                    <span className="text-xs text-gray-400 ml-auto">
                      {item.plan.budget.total_estimate}
                    </span>
                  )}
                </div>
              </div>
            </label>
          )
        })}
      </div>

      {selected.size === 10 && (
        <div className="px-5 py-2.5 bg-amber-50 border-t border-amber-100 text-xs text-amber-700">
          Maximum of 10 experiments selected.
        </div>
      )}
    </div>
  )
}

// ── Source selector shown before any mode is chosen ───────────────────────────
function SourceSelector({ onSelect }) {
  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
      <button
        onClick={() => onSelect('library')}
        className="rounded-xl border-2 border-gray-200 bg-white p-6 text-left hover:border-gray-400 transition-colors group"
      >
        <div className="text-2xl mb-3">📚</div>
        <h3 className="font-semibold text-gray-900 mb-1 group-hover:text-gray-700">
          From Library
        </h3>
        <p className="text-sm text-gray-500">
          Select from experiments you've already planned and scored. Skip the pipeline.
        </p>
      </button>

      <button
        onClick={() => onSelect('new')}
        className="rounded-xl border-2 border-gray-200 bg-white p-6 text-left hover:border-gray-400 transition-colors group"
      >
        <div className="text-2xl mb-3">🔬</div>
        <h3 className="font-semibold text-gray-900 mb-1 group-hover:text-gray-700">
          New Hypotheses
        </h3>
        <p className="text-sm text-gray-500">
          Submit up to 10 new hypotheses. The AI evaluates, plans, and ranks them.
        </p>
      </button>
    </div>
  )
}

// ── Main PIMode page ───────────────────────────────────────────────────────────
export default function PIMode() {
  const { submit, sessionStatus, hypothesisStatuses, results, isSubmitting, isLoadingResults, reset } = usePipeline()
  const { sessionId, nExperiments, budgetLimit, recommendation, setRecommendation, setNExperiments, setBudgetLimit, setResults, setSessionStatus } = usePipelineStore()

  const [source, setSource] = useState(null)        // null | 'library' | 'new'
  const [expandedPlanId, setExpandedPlanId] = useState(null)
  const [isRecommending, setIsRecommending] = useState(false)
  const [libraryIds, setLibraryIds] = useState([])  // for library-mode recommendations

  const handleReset = () => {
    reset()
    setSource(null)
    setLibraryIds([])
    setExpandedPlanId(null)
  }

  // Library mode: load selected items directly into results, skip pipeline
  const handleLibraryRank = (chosen) => {
    setResults(chosen)
    setSessionStatus('complete')
    setLibraryIds(chosen.map(c => c.hypothesis_id))
  }

  const handleGetRecommendation = async () => {
    setIsRecommending(true)
    try {
      let rec
      if (source === 'library') {
        rec = await getRecommendationFromLibrary(libraryIds, nExperiments, budgetLimit)
      } else {
        rec = await getRecommendation(sessionId, nExperiments, budgetLimit)
      }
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
    <div className="max-w-5xl mx-auto space-y-8">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold mb-1">PI Dashboard</h1>
          <p className="text-gray-500 text-sm">
            Evaluate, rank, and recommend the best experiments to run within your constraints.
          </p>
        </div>
        {(source || sessionStatus) && (
          <button onClick={handleReset} className="text-sm text-gray-400 hover:text-gray-600 shrink-0">
            Start over
          </button>
        )}
      </div>

      {/* Stage 0: Choose source */}
      {!source && !sessionStatus && (
        <SourceSelector onSelect={setSource} />
      )}

      {/* Library flow — picker */}
      {source === 'library' && !isComplete && (
        <LibraryPicker onRank={handleLibraryRank} />
      )}

      {/* New hypotheses flow — upload */}
      {source === 'new' && !sessionStatus && (
        <BatchUpload onSubmit={hypotheses => submit(hypotheses)} isLoading={isSubmitting} />
      )}

      {/* Progress panel (new hypotheses flow only) */}
      {source === 'new' && (isRunning || isLoadingResults) && (
        <ProgressPanel hypothesisStatuses={hypothesisStatuses} results={results} />
      )}

      {/* Results + ranking */}
      {isComplete && hasResults && (
        <div className="space-y-6">
          <h2 className="text-lg font-semibold">
            {results.length} experiment{results.length !== 1 ? 's' : ''} ranked
          </h2>

          <RankingTable
            results={results}
            recommendedIds={recommendation?.selected_ids ?? []}
            onSelectPlan={(hypothesisId) =>
              setExpandedPlanId(expandedPlanId === hypothesisId ? null : hypothesisId)
            }
            expandedId={expandedPlanId}
          />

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
            <RecommendationPanel recommendation={recommendation} results={results} />
          )}
        </div>
      )}
    </div>
  )
}
