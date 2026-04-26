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
