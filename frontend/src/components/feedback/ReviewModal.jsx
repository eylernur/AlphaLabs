import { useState, useEffect } from 'react'
import SectionAnnotator from './SectionAnnotator'
import { submitFeedback, applyCorrection } from '../../services/api'

const SECTIONS = [
  { id: 'protocol', label: 'Protocol' },
  { id: 'materials', label: 'Materials' },
  { id: 'budget', label: 'Budget' },
  { id: 'timeline', label: 'Timeline' },
  { id: 'validation', label: 'Validation' },
]

export default function ReviewModal({ plan, planId, experimentType, onClose, onSectionUpdated }) {
  const [activeSection, setActiveSection] = useState('protocol')
  const [correctedSections, setCorrectedSections] = useState(new Set())
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [toast, setToast] = useState(null)

  // Prevent body scroll while modal is open
  useEffect(() => {
    document.body.style.overflow = 'hidden'
    return () => { document.body.style.overflow = '' }
  }, [])

  const showToast = (message, type = 'success') => {
    setToast({ message, type })
    setTimeout(() => setToast(null), 3000)
  }

  const handleSubmit = async ({ section, correction, rating }) => {
    setIsSubmitting(true)
    try {
      // First patch the current plan. The backend returns the section content
      // *before* the correction as `original_content` — use that verbatim so
      // vague user references ("first paragraph") are anchored to actual JSON.
      const correctionResult = await applyCorrection(planId, section, correction)
      await submitFeedback({
        plan_id: planId,
        experiment_type: experimentType ?? 'other',
        section,
        original_content: correctionResult.original_content ?? '',
        correction,
        rating,
        annotations: correctionResult.annotations,
      })

      setCorrectedSections(prev => new Set([...prev, section]))
      onSectionUpdated?.(section, correctionResult.updated_data)
      showToast(`${section.charAt(0).toUpperCase() + section.slice(1)} updated in plan`)
    } catch (e) {
      showToast('Failed to apply correction — check connection', 'error')
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    // Backdrop
    <div
      className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4"
      onClick={(e) => { if (e.target === e.currentTarget) onClose() }}
    >
      {/* Modal panel */}
      <div className="bg-white rounded-2xl shadow-2xl w-full max-w-3xl max-h-[90vh] flex flex-col overflow-hidden">
        {/* Header */}
        <div className="px-6 py-4 border-b border-gray-200 flex items-center justify-between flex-shrink-0">
          <div>
            <h2 className="font-semibold text-gray-900">Scientist review</h2>
            <p className="text-xs text-gray-400 mt-0.5">
              Corrections update this plan immediately and improve future plans for {experimentType} experiments.
            </p>
          </div>
          <button
            onClick={onClose}
            className="text-gray-400 hover:text-gray-900 text-xl font-light w-8 h-8 flex items-center justify-center rounded-lg hover:bg-gray-100"
          >
            ✕
          </button>
        </div>

        {/* Section tabs */}
        <div className="flex border-b border-gray-200 flex-shrink-0 overflow-x-auto">
          {SECTIONS.map(s => (
            <button
              key={s.id}
              onClick={() => setActiveSection(s.id)}
              className={`px-5 py-3 text-sm font-medium whitespace-nowrap border-b-2 -mb-px transition-colors flex items-center gap-1.5 ${
                activeSection === s.id
                  ? 'border-gray-900 text-gray-900'
                  : 'border-transparent text-gray-500 hover:text-gray-700'
              }`}
            >
              {s.label}
              {correctedSections.has(s.id) && (
                <span className="text-xs text-green-600 font-bold">✓</span>
              )}
            </button>
          ))}
        </div>

        {/* Annotator — key resets local state on tab change (intentional) */}
        <div className="flex-1 overflow-y-auto p-6">
          <SectionAnnotator
            key={activeSection}
            section={activeSection}
            plan={plan}
            onSubmit={handleSubmit}
            isSubmitting={isSubmitting}
          />
        </div>

        {/* Footer */}
        <div className="px-6 py-4 border-t border-gray-100 bg-gray-50 flex items-center justify-between flex-shrink-0">
          <div className="text-xs text-gray-400">
            {correctedSections.size === 0
              ? 'No corrections saved yet'
              : `${correctedSections.size} section${correctedSections.size > 1 ? 's' : ''} corrected`}
          </div>
          <button
            onClick={onClose}
            className="px-4 py-2 text-sm font-medium text-gray-700 border border-gray-200 rounded-lg hover:bg-white transition-colors"
          >
            Done
          </button>
        </div>
      </div>

      {/* Toast notification */}
      {toast && (
        <div className={`fixed bottom-6 left-1/2 -translate-x-1/2 px-4 py-2.5 rounded-lg text-sm font-medium shadow-lg transition-all ${
          toast.type === 'error'
            ? 'bg-red-600 text-white'
            : 'bg-gray-900 text-white'
        }`}>
          {toast.type === 'success' ? '✓ ' : '✗ '}{toast.message}
        </div>
      )}
    </div>
  )
}
