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
