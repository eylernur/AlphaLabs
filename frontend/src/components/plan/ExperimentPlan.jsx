import { useState, useEffect, useRef, Suspense, lazy } from 'react'
import ProtocolSection from './ProtocolSection'
import MaterialsTable from './MaterialsTable'
import BudgetBreakdown from './BudgetBreakdown'
import TimelineView from './TimelineView'
import ValidationSection from './ValidationSection'
import { exportToPDF } from '../../utils/exportPlan'

const ReviewModal = lazy(() =>
  import('../feedback/ReviewModal').catch(() => ({
    default: () => null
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
  const [localPlan, setLocalPlan] = useState(plan)
  const [correctedSections, setCorrectedSections] = useState(new Set())
  const correctedRef = useRef(new Set())

  // Only sync plan prop when no corrections have been applied yet.
  // Once the scientist edits the plan we own the local state — never overwrite it.
  useEffect(() => {
    if (correctedRef.current.size === 0) {
      setLocalPlan(plan)
    }
  }, [plan])

  if (!localPlan) return null

  const handleSectionUpdated = (section, updatedData) => {
    correctedRef.current.add(section)
    setLocalPlan(prev => ({ ...prev, [section]: updatedData }))
    setCorrectedSections(prev => new Set([...prev, section]))
  }

  const handleExport = () => {
    exportToPDF(localPlan, hypothesisText, experimentType)
  }

  return (
    <div className="rounded-xl border border-gray-200 bg-white overflow-hidden">
      <div className="flex border-b border-gray-200 overflow-x-auto">
        {TABS.map(tab => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id)}
            className={`px-5 py-3 text-sm font-medium whitespace-nowrap transition-colors border-b-2 -mb-px flex items-center gap-1.5 ${
              activeTab === tab.id
                ? 'border-gray-900 text-gray-900'
                : 'border-transparent text-gray-500 hover:text-gray-700'
            }`}
          >
            {tab.label}
            {correctedSections.has(tab.id) && (
              <span className="w-1.5 h-1.5 rounded-full bg-green-500 inline-block" />
            )}
          </button>
        ))}
      </div>

      <div className="p-6">
        {correctedSections.has(activeTab) && (
          <div className="mb-4 flex items-center gap-2 text-xs text-green-700 bg-green-50 border border-green-200 rounded-lg px-3 py-2">
            <span className="font-semibold">✓ Scientist correction applied</span>
          </div>
        )}
        {activeTab === 'protocol' && <ProtocolSection steps={localPlan.protocol} />}
        {activeTab === 'materials' && <MaterialsTable materials={localPlan.materials} />}
        {activeTab === 'budget' && <BudgetBreakdown budget={localPlan.budget} />}
        {activeTab === 'timeline' && <TimelineView timeline={localPlan.timeline} />}
        {activeTab === 'validation' && <ValidationSection validation={localPlan.validation} />}
      </div>

      <div className="px-6 py-4 border-t border-gray-100 bg-gray-50 flex justify-between items-center gap-3">
        <p className="text-xs text-gray-400 flex-1">
          AI-generated — verify critical parameters with domain expertise.
        </p>
        <button
          onClick={handleExport}
          className="text-sm font-medium text-gray-600 border border-gray-200 px-4 py-1.5 rounded-lg hover:bg-white transition-colors"
        >
          Export PDF
        </button>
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
            plan={localPlan}
            planId={planId}
            experimentType={experimentType}
            onClose={() => setShowReview(false)}
            onSectionUpdated={handleSectionUpdated}
          />
        </Suspense>
      )}
    </div>
  )
}
