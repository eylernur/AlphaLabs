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
    case 'budget': {
      const b = plan.budget ?? {}
      return `Total: ${b.total_estimate}\n\nAssumptions:\n${(b.assumptions ?? []).join('\n')}\n\nLine items:\n${(b.line_items ?? []).map(i => `${i.item}: ${i.cost}`).join('\n')}`
    }
    case 'timeline':
      return (plan.timeline ?? [])
        .map(p => `Phase ${p.phase}: ${p.name} (${p.duration_days} days)\n  Milestones: ${(p.milestones ?? []).join(', ')}`)
        .join('\n\n')
    case 'validation': {
      const v = plan.validation ?? {}
      return `Success criteria:\n${(v.success_criteria ?? []).join('\n')}\n\nStatistical approach: ${v.statistical_approach}\n\nControls:\n${(v.controls ?? []).join('\n')}`
    }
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
