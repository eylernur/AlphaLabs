import { useState, Suspense, lazy } from 'react'
import NoveltyBadge from '../qc/NoveltyBadge'
import ScoreCard from '../scoring/ScoreCard'
import ExperimentPlan from '../plan/ExperimentPlan'

const ReviewModal = lazy(() =>
  import('../feedback/ReviewModal').catch(() => ({ default: () => null }))
)

export default function ExperimentCard({ item, selectable, selected, onToggleSelect }) {
  const [expanded, setExpanded] = useState(false)
  const [showReview, setShowReview] = useState(false)

  const date = new Date(item.created_at).toLocaleDateString('en-US', {
    month: 'short', day: 'numeric', year: 'numeric',
  })

  return (
    <div className={`rounded-xl border bg-white overflow-hidden transition-colors ${
      selected ? 'border-gray-900 ring-1 ring-gray-900' : 'border-gray-200'
    }`}>
      <div className="p-5 space-y-3">
        {/* Top row */}
        <div className="flex items-start gap-3">
          {selectable && (
            <input
              type="checkbox"
              checked={selected}
              onChange={onToggleSelect}
              className="mt-1 w-4 h-4 rounded accent-gray-900 flex-shrink-0 cursor-pointer"
            />
          )}
          <div className="flex-1 min-w-0">
            <p className="text-sm font-medium text-gray-900 leading-snug line-clamp-3">
              {item.raw_text}
            </p>
            <div className="flex items-center gap-2 mt-2 flex-wrap">
              {item.experiment_type && (
                <span className="text-xs bg-gray-100 text-gray-600 px-2 py-0.5 rounded-full">
                  {item.experiment_type}
                </span>
              )}
              {item.qc_result?.novelty_signal && (
                <NoveltyBadge signal={item.qc_result.novelty_signal} />
              )}
              <span className="text-xs text-gray-400 ml-auto">{date}</span>
            </div>
          </div>
        </div>

        {/* Score bars */}
        {item.score && (
          <div className="pt-1">
            <ScoreCard score={item.score} />
            {item.score.recommendation_summary && (
              <p className="text-xs text-gray-400 mt-2 line-clamp-2">
                {item.score.recommendation_summary}
              </p>
            )}
          </div>
        )}

        {/* Budget */}
        {item.plan?.budget?.total_estimate && (
          <div className="flex items-center justify-between pt-1 border-t border-gray-50 text-xs">
            <span className="text-gray-400">Estimated budget</span>
            <span className="font-medium text-gray-700">{item.plan.budget.total_estimate}</span>
          </div>
        )}
      </div>

      {/* Actions */}
      <div className="px-5 py-3 border-t border-gray-100 bg-gray-50 flex gap-2">
        {item.plan && (
          <button
            onClick={() => setExpanded(v => !v)}
            className="text-xs font-medium text-gray-600 border border-gray-200 px-3 py-1.5 rounded-lg hover:bg-white transition-colors"
          >
            {expanded ? 'Hide plan' : 'View plan'}
          </button>
        )}
        {item.plan?.plan_id && (
          <button
            onClick={() => setShowReview(true)}
            className="text-xs font-medium text-gray-700 border border-gray-200 px-3 py-1.5 rounded-lg hover:bg-white transition-colors"
          >
            Edit / correct
          </button>
        )}
      </div>

      {/* Expanded plan */}
      {expanded && item.plan && (
        <div className="border-t border-gray-100">
          <ExperimentPlan
            plan={item.plan}
            planId={item.plan.plan_id}
            hypothesisText={item.raw_text}
            experimentType={item.experiment_type}
          />
        </div>
      )}

      {showReview && item.plan?.plan_id && (
        <Suspense fallback={null}>
          <ReviewModal
            plan={item.plan}
            planId={item.plan.plan_id}
            experimentType={item.experiment_type}
            onClose={() => setShowReview(false)}
          />
        </Suspense>
      )}
    </div>
  )
}
