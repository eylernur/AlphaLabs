# 08 — Frontend: Scientist Review + Feedback

## Purpose
The stretch goal learning loop. A scientist can open a review modal on any experiment plan, rate and correct individual sections, and submit feedback. That feedback is stored and automatically injected into future plan generations of the same experiment type via few-shot examples. The demo proof: generate a plan, leave a correction, run a similar hypothesis, and the new plan visibly reflects the correction.

---

## Files to Create

```
frontend/src/components/feedback/
├── ReviewModal.jsx
├── SectionAnnotator.jsx
└── RatingWidget.jsx
```

---

## How It Connects

- `ExperimentPlan.jsx` (from spec 06) renders a "Review & correct" button in its footer.
- Clicking opens `ReviewModal` as a full-screen overlay.
- The modal lists five plan sections (protocol, materials, budget, timeline, validation).
- The scientist selects a section, sees the AI-generated content, enters a correction, gives a rating, and submits.
- On submit, `POST /api/feedback` is called. The modal stays open so the scientist can correct other sections.

---

## `src/components/feedback/RatingWidget.jsx`

```jsx
export default function RatingWidget({ value, onChange }) {
  return (
    <div className="flex gap-1">
      {[1, 2, 3, 4, 5].map(star => (
        <button
          key={star}
          type="button"
          onClick={() => onChange(star)}
          className={`text-xl transition-colors ${
            star <= value ? 'text-amber-400' : 'text-gray-200 hover:text-amber-200'
          }`}
          aria-label={`Rate ${star} out of 5`}
        >
          ★
        </button>
      ))}
    </div>
  )
}
```

---

## `src/components/feedback/SectionAnnotator.jsx`

Renders the AI-generated content for one section alongside a textarea for the scientist's correction.

```jsx
import { useState } from 'react'
import RatingWidget from './RatingWidget'

// Summarize a plan section into a readable string for display
function summarizeSection(section, plan) {
  switch (section) {
    case 'protocol':
      return (plan.protocol ?? [])
        .map(s => `Step ${s.step}: ${s.title} — ${s.description}`)
        .join('\n\n')
    case 'materials':
      return (plan.materials ?? [])
        .map(m => `${m.name} (${m.catalog_number}, ${m.supplier}) — ${m.quantity} — ${m.total_cost}`)
        .join('\n')
    case 'budget':
      const b = plan.budget ?? {}
      return `Total: ${b.total_estimate}\n\nAssumptions:\n${(b.assumptions ?? []).join('\n')}\n\nLine items:\n${(b.line_items ?? []).map(i => `${i.item}: ${i.cost}`).join('\n')}`
    case 'timeline':
      return (plan.timeline ?? [])
        .map(p => `Phase ${p.phase}: ${p.name} (${p.duration_days} days)\n  Milestones: ${(p.milestones ?? []).join(', ')}`)
        .join('\n\n')
    case 'validation':
      const v = plan.validation ?? {}
      return `Success criteria:\n${(v.success_criteria ?? []).join('\n')}\n\nStatistical approach: ${v.statistical_approach}\n\nControls:\n${(v.controls ?? []).join('\n')}`
    default:
      return ''
  }
}

export default function SectionAnnotator({ section, plan, onSubmit, isSubmitting }) {
  const [correction, setCorrection] = useState('')
  const [rating, setRating] = useState(3)

  const originalContent = summarizeSection(section, plan)

  const handleSubmit = () => {
    if (!correction.trim()) return
    onSubmit({
      section,
      original_content: originalContent,
      correction: correction.trim(),
      rating,
    })
    setCorrection('')
    setRating(3)
  }

  return (
    <div className="space-y-4">
      {/* Original AI content */}
      <div>
        <p className="text-xs font-medium text-gray-500 mb-1">AI generated</p>
        <pre className="text-xs text-gray-600 bg-gray-50 rounded-lg p-4 whitespace-pre-wrap leading-relaxed max-h-48 overflow-y-auto border border-gray-100">
          {originalContent || '(empty)'}
        </pre>
      </div>

      {/* Rating */}
      <div className="flex items-center gap-3">
        <span className="text-sm text-gray-600">Rate this section:</span>
        <RatingWidget value={rating} onChange={setRating} />
        <span className="text-xs text-gray-400">{rating}/5</span>
      </div>

      {/* Correction */}
      <div>
        <p className="text-xs font-medium text-gray-500 mb-1">Your correction</p>
        <textarea
          value={correction}
          onChange={e => setCorrection(e.target.value)}
          rows={6}
          placeholder={`Describe what should be different in the ${section} section — be specific. e.g. "The trehalose concentration should be 200mM not 100mM based on published cryopreservation protocols."`}
          className="w-full rounded-lg border border-gray-200 p-3 text-sm leading-relaxed resize-none focus:outline-none focus:ring-2 focus:ring-gray-900"
        />
      </div>

      <button
        onClick={handleSubmit}
        disabled={!correction.trim() || isSubmitting}
        className={`w-full py-2.5 rounded-lg text-sm font-medium transition-colors ${
          !correction.trim() || isSubmitting
            ? 'bg-gray-100 text-gray-400 cursor-not-allowed'
            : 'bg-gray-900 text-white hover:bg-gray-700'
        }`}
      >
        {isSubmitting ? 'Saving…' : 'Save correction'}
      </button>
    </div>
  )
}
```

---

## `src/components/feedback/ReviewModal.jsx`

Full-screen modal with section tabs. Keeps track of which sections have been corrected. Shows a success toast on each saved correction.

```jsx
import { useState, useEffect } from 'react'
import SectionAnnotator from './SectionAnnotator'
import { submitFeedback } from '../../services/api'

const SECTIONS = [
  { id: 'protocol', label: 'Protocol' },
  { id: 'materials', label: 'Materials' },
  { id: 'budget', label: 'Budget' },
  { id: 'timeline', label: 'Timeline' },
  { id: 'validation', label: 'Validation' },
]

export default function ReviewModal({ plan, planId, experimentType, onClose }) {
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

  const handleSubmit = async ({ section, original_content, correction, rating }) => {
    setIsSubmitting(true)
    try {
      await submitFeedback({
        plan_id: planId,
        experiment_type: experimentType ?? 'other',
        section,
        original_content,
        correction,
        rating,
      })
      setCorrectedSections(prev => new Set([...prev, section]))
      showToast(`${section.charAt(0).toUpperCase() + section.slice(1)} correction saved`)
    } catch (e) {
      showToast('Failed to save correction — check connection', 'error')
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
              Corrections are stored and used to improve future plans for {experimentType} experiments.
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

        {/* Annotator */}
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
```

---

## Demo Flow (For Judges)

This is the demo sequence to prove the learning loop works:

1. Submit the **cell biology** hypothesis (HeLa + trehalose).
2. Wait for plan generation.
3. Open Review modal → Materials tab.
4. Rate 2/5. Correction: "Trehalose concentration should be 200 mM not 100 mM — see Crowe et al. 2005."
5. Close modal.
6. Submit the **gut health** hypothesis OR a second cell biology variant.
7. Observe that the new Materials section references corrected concentrations or flags concentration assumptions.

This works because the feedback is stored tagged as `experiment_type: "cell_biology"` and retrieved by `feedback_store.get_relevant_feedback("cell_biology")` before the Planner agent is called.

---

## Do Not

- Do not close the modal on correction submit — the scientist may want to correct multiple sections.
- Do not clear the original content display after submission — the scientist needs it visible while writing the correction.
- Do not allow submitting an empty correction string — validate `correction.trim().length > 0` before enabling the button.
- Do not use `position: fixed` on the toast in a way that conflicts with the modal — both are fixed; the toast uses a higher effective z-index via `fixed bottom-6` inside the same stacking context.
- Do not forget to re-enable `document.body.style.overflow` on modal unmount — the cleanup in `useEffect` handles this.
- Do not store correction state across section tabs — `key={activeSection}` on `SectionAnnotator` resets its local state on tab change. This is intentional.
