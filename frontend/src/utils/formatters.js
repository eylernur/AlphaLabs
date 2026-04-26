const STATUS_LABELS = {
  queued:    'Queued',
  parsing:   'Parsing hypothesis…',
  parsed:    'Hypothesis parsed',
  qc_running:'Checking literature…',
  qc_done:   'Literature check complete',
  planning:  'Generating experiment plan…',
  plan_done: 'Experiment plan ready',
  scoring:   'Scoring…',
  complete:  'Complete',
  failed:    'Failed',
}

const STATUS_COLORS = {
  queued:    'text-gray-500',
  parsing:   'text-blue-500',
  parsed:    'text-blue-600',
  qc_running:'text-violet-500',
  qc_done:   'text-violet-600',
  planning:  'text-indigo-500',
  plan_done: 'text-indigo-600',
  scoring:   'text-amber-500',
  complete:  'text-green-600',
  failed:    'text-red-600',
}

export function statusLabel(status) {
  return STATUS_LABELS[status] ?? status ?? '—'
}

export function statusColor(status) {
  return STATUS_COLORS[status] ?? 'text-gray-500'
}

export function formatCurrency(value, currency = 'USD') {
  if (value == null) return '—'
  return new Intl.NumberFormat('en-US', { style: 'currency', currency }).format(value)
}

export function formatDuration(days) {
  if (days == null) return '—'
  if (days < 7) return `${days}d`
  if (days < 30) return `${Math.round(days / 7)}w`
  return `${Math.round(days / 30)}mo`
}
