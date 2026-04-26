import { useState } from 'react'

const MAX = 10

const EXAMPLES = [
  'Supplementing C57BL/6 mice with Lactobacillus rhamnosus GG for 4 weeks will reduce intestinal permeability by at least 30% compared to controls.',
  'Replacing sucrose with trehalose as a cryoprotectant will increase post-thaw viability of HeLa cells by at least 15 percentage points.',
  'A paper-based electrochemical biosensor functionalized with anti-CRP antibodies will detect C-reactive protein below 0.5 mg/L within 10 minutes.',
]

export default function BatchUpload({ onSubmit, isLoading }) {
  const [fields, setFields] = useState(Array(MAX).fill(''))

  const update = (i, val) => {
    setFields(prev => {
      const next = [...prev]
      next[i] = val
      return next
    })
  }

  const filled = fields.map(f => f.trim()).filter(Boolean)
  const isValid = filled.length >= 1

  const handleSubmit = () => {
    if (isValid) onSubmit(filled)
  }

  const loadExamples = () => {
    setFields(prev => {
      const next = [...prev]
      EXAMPLES.forEach((ex, i) => { next[i] = ex })
      return next
    })
  }

  const clearAll = () => setFields(Array(MAX).fill(''))

  return (
    <div className="rounded-xl border border-gray-200 bg-white p-6 space-y-5">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="font-medium text-gray-900">Enter hypotheses</h2>
          <p className="text-xs text-gray-400 mt-0.5">
            At least 1 required · up to {MAX} hypotheses
          </p>
        </div>
        <div className="flex gap-3">
          <button
            onClick={loadExamples}
            disabled={isLoading}
            className="text-xs text-blue-600 hover:underline disabled:opacity-40"
          >
            Load examples
          </button>
          {filled.length > 0 && (
            <button
              onClick={clearAll}
              disabled={isLoading}
              className="text-xs text-gray-400 hover:text-gray-600 disabled:opacity-40"
            >
              Clear all
            </button>
          )}
        </div>
      </div>

      {/* Fields */}
      <div className="space-y-3">
        {fields.map((val, i) => {
          const isFirst = i === 0
          const label = isFirst ? 'Hypothesis 1' : `Hypothesis ${i + 1}`
          const badge = isFirst ? null : 'optional'

          return (
            <div key={i}>
              <div className="flex items-center gap-2 mb-1">
                <label className="text-xs font-medium text-gray-600">{label}</label>
                {badge && (
                  <span className="text-xs text-gray-400 bg-gray-100 px-1.5 py-0.5 rounded">
                    optional
                  </span>
                )}
              </div>
              <textarea
                value={val}
                onChange={e => update(i, e.target.value)}
                disabled={isLoading}
                rows={2}
                placeholder={isFirst
                  ? 'e.g. "Administering 500 mg/day quercetin to C57BL/6 mice for 4 weeks will reduce intestinal permeability…"'
                  : 'Add another hypothesis…'
                }
                className="w-full rounded-lg border border-gray-200 px-3 py-2.5 text-sm leading-relaxed resize-none focus:outline-none focus:ring-2 focus:ring-gray-900 disabled:bg-gray-50 disabled:text-gray-400 placeholder-gray-300 transition-colors"
              />
            </div>
          )
        })}
      </div>

      {/* Footer */}
      <div className="flex items-center justify-between pt-1">
        <span className="text-sm text-gray-500">
          {filled.length === 0
            ? 'No hypotheses entered'
            : <><strong className="text-gray-900">{filled.length}</strong> hypothesis{filled.length !== 1 ? 'es' : ''} ready</>
          }
        </span>
        <button
          onClick={handleSubmit}
          disabled={!isValid || isLoading}
          className="px-6 py-2 text-sm font-medium rounded-lg transition-colors disabled:bg-gray-100 disabled:text-gray-400 disabled:cursor-not-allowed bg-gray-900 text-white hover:bg-gray-700"
        >
          {isLoading ? 'Submitting…' : 'Run pipeline →'}
        </button>
      </div>
    </div>
  )
}
